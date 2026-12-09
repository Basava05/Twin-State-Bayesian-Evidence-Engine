"""
Journal service — handles meal/symptom logging and the critical
twin-state evidence update that happens after a symptom is linked to a meal.

This is entirely deterministic — no LLM calls.
"""
from __future__ import annotations
from asyncio import Lock
from datetime import datetime, timedelta, timezone
from weakref import WeakValueDictionary
from typing import Any
from beanie.operators import In
from app.core.config import get_settings
from app.db.models import (
    MealLog, SymptomLog, Food, IngredientEvidence, Provenance
)
from app.evidence.engine import (
    compute_evidence, is_red_flag_symptom
)
from app.llm.factory import get_llm_provider
from app.core.logging import get_logger
from app.services.food_service import FoodService
from app.services.journal_evidence import collect_evidence, first_reactions_by_meal, unique_entries, utc

logger = get_logger(__name__)
_mutations: WeakValueDictionary[str, Lock] = WeakValueDictionary()


class InvalidMealLinks(ValueError):
    """A manual meal link was not found in the account's own journal."""


def journal_mutation(user_id: str) -> Lock:
    """Serialize one account's journal mutations within this API process."""
    return _mutations.setdefault(user_id, Lock())


class JournalService:

    async def _resolve_food(self, name: str, user_id: str) -> Food:
        resolved = await FoodService().resolve_food_ingredients(name, user_id)
        if resolved is not None:
            return resolved
        resolved = Food(
            canonical_name=name.strip().lower(),
            is_verified=False,
            decomposition_status="unknown",
            ingredients=[],
            provenance=Provenance(source_dataset="USER_JOURNAL"),
        )
        await resolved.insert()
        return resolved

    async def _linked_meals(
        self, user_id: str, logged_at: datetime, manual_ids: list[str], lookback: int | None
    ) -> list[str]:
        if lookback is None:
            requested = list(dict.fromkeys(manual_ids))
            if not requested:
                return []
            meals = await MealLog.find(
                MealLog.user_id == user_id, In(MealLog.id, requested)
            ).to_list()
            if len(meals) != len(requested):
                raise InvalidMealLinks("One or more linked meals are not in your journal.")
            return requested
        endpoint = utc(logged_at)
        meals = await MealLog.find(
            MealLog.user_id == user_id,
            MealLog.logged_at >= endpoint - timedelta(hours=lookback),
            MealLog.logged_at <= endpoint,
        ).sort(+MealLog.logged_at, +MealLog.id).to_list()
        return [meal.id for meal in meals]

    async def edit_meal(self, meal: MealLog, data: Any) -> None:
        if meal.food_name_raw.strip().casefold() != data.food_name.strip().casefold():
            food = await self._resolve_food(data.food_name, meal.user_id)
            meal.food_id = food.id
            meal.ingredient_snapshot = unique_entries(food.ingredients)
        time_changed = utc(meal.logged_at) != utc(data.logged_at)
        meal.food_name_raw = data.food_name
        meal.meal_type = data.meal_type
        meal.portion_description = data.portion_description
        meal.logged_at = data.logged_at
        meal.notes = data.notes
        await meal.save()
        if time_changed:
            # Re-evaluate only this meal's membership in recorded auto links.
            # Never reinterpret old symptoms using today's configured cutoff.
            symptoms = await SymptomLog.find(
                SymptomLog.user_id == meal.user_id,
                SymptomLog.auto_link_lookback_hours != None,  # noqa: E711 (Beanie query)
            ).to_list()
            for symptom in symptoms:
                lookback = symptom.auto_link_lookback_hours
                if lookback is None:
                    continue
                end = utc(symptom.logged_at)
                in_window = end - timedelta(hours=lookback) <= utc(meal.logged_at) <= end
                if in_window and meal.id not in symptom.linked_meal_ids:
                    symptom.linked_meal_ids.append(meal.id)
                    await symptom.save()
                elif not in_window and meal.id in symptom.linked_meal_ids:
                    symptom.linked_meal_ids = [item for item in symptom.linked_meal_ids if item != meal.id]
                    await symptom.save()
        await self.rebuild_evidence(meal.user_id)

    async def remove_meal(self, meal: MealLog) -> None:
        await meal.delete()
        linked = await SymptomLog.find(
            SymptomLog.user_id == meal.user_id,
            SymptomLog.linked_meal_ids == meal.id,
        ).to_list()
        for symptom in linked:
            symptom.linked_meal_ids = [item for item in symptom.linked_meal_ids if item != meal.id]
            await symptom.save()
        await self.rebuild_evidence(meal.user_id)

    async def edit_symptom(self, symptom: SymptomLog, data: Any) -> None:
        if "linked_meal_ids" in data.model_fields_set:
            lookback = None if data.linked_meal_ids else get_settings().evidence_lookback_hours
            symptom.linked_meal_ids = await self._linked_meals(
                symptom.user_id, data.logged_at, data.linked_meal_ids, lookback
            )
            symptom.auto_link_lookback_hours = lookback
        elif (
            utc(symptom.logged_at) != utc(data.logged_at)
            and symptom.auto_link_lookback_hours is not None
        ):
            symptom.linked_meal_ids = await self._linked_meals(
                symptom.user_id, data.logged_at, [], symptom.auto_link_lookback_hours
            )
        # An omitted list preserves manual/legacy links. An explicit [] asks
        # to auto-link again using the current setting.
        symptom.symptom_name = data.symptom_name.lower().strip()
        symptom.symptom_name_raw = data.symptom_name
        symptom.is_red_flag, symptom.red_flag_reason = is_red_flag_symptom(data.symptom_name)
        symptom.severity = data.severity
        symptom.onset_description = data.onset_description
        symptom.onset_delay_minutes = data.onset_delay_minutes
        symptom.logged_at = data.logged_at
        symptom.notes = data.notes
        await symptom.save()
        await self.rebuild_evidence(symptom.user_id)

    async def remove_symptom(self, symptom: SymptomLog) -> None:
        await symptom.delete()
        await self.rebuild_evidence(symptom.user_id)

    async def rebuild_evidence(self, user_id: str) -> None:
        """Rebuild only this user's evidence, from current records and saved links."""
        meals = await MealLog.find(MealLog.user_id == user_id).to_list()
        symptoms = await SymptomLog.find(SymptomLog.user_id == user_id).to_list()
        legacy_food_ids = {
            meal.food_id for meal in meals if meal.ingredient_snapshot is None and meal.food_id
        }
        legacy_foods = {
            food.id: food.ingredients
            for food in (await Food.find(In(Food.id, list(legacy_food_ids))).to_list() if legacy_food_ids else [])
        }
        entries_by_meal = {
            meal.id: (
                meal.ingredient_snapshot
                if meal.ingredient_snapshot is not None
                else legacy_foods.get(meal.food_id, [])
            )
            for meal in meals
        }
        reacted = first_reactions_by_meal(meals, symptoms)
        histories = collect_evidence(meals, entries_by_meal, reacted)
        existing = {
            row.ingredient_id: row
            for row in await IngredientEvidence.find(IngredientEvidence.user_id == user_id).to_list()
        }

        for ingredient_id, history in histories.items():
            exposure_count, reactions = history.exposure_count, history.reaction_count
            avg_severity = history.severity_sum / reactions if reactions else None
            estimated = compute_evidence(
                exposure_count, reactions, exposure_count - reactions,
                ingredient_id, history.ingredient_name, avg_severity=avg_severity,
            )
            record = existing.pop(ingredient_id, None)
            if record is None:
                record = IngredientEvidence(
                    user_id=user_id, ingredient_id=ingredient_id, ingredient_name=history.ingredient_name
                )
            record.ingredient_name = history.ingredient_name
            record.exposure_count = exposure_count
            record.evidence_count = exposure_count
            record.reaction_count = reactions
            record.no_reaction_count = exposure_count - reactions
            record.avg_severity = avg_severity
            record.onset_delays_minutes = history.onset_delays
            record.last_reaction_at = history.last_reaction
            record.last_occurrence = history.last_reaction
            record.last_exposure_at = history.last_exposure
            record.credible_interval_lower = estimated.ci_lower
            record.credible_interval_upper = estimated.ci_upper
            record.co_occurring_counts = dict(history.pairs)
            record.co_occurring_ingredient_ids = list(history.pairs)
            record.co_occurring_ingredient_names = [history.pair_names[key] for key in history.pairs]
            record.updated_at = datetime.now(timezone.utc)
            await record.save()

        for stale in existing.values():
            await stale.delete()
        for meal in meals:
            flag = meal.id in reacted
            if meal.has_triggered_reaction != flag:
                meal.has_triggered_reaction = flag
                await meal.save()

    async def log_meal(self, user_id: str, data: Any) -> MealLog:
        """Log a meal. Attempt to resolve food_id from the DB."""
        resolved_food = await self._resolve_food(data.food_name, user_id)
        snapshot = unique_entries(resolved_food.ingredients)
        meal = MealLog(
            user_id=user_id,
            food_id=resolved_food.id,
            ingredient_snapshot=snapshot,
            food_name_raw=data.food_name,
            meal_type=data.meal_type,
            portion_description=data.portion_description,
            logged_at=data.logged_at,
            source=data.source,
            raw_input=data.raw_input,
            notes=data.notes,
        )
        await meal.insert()
        logger.info("meal_logged", user_id=user_id, food=data.food_name, food_resolved=resolved_food is not None)
        
        # An exposure is counted once per meal and ingredient.
        co_ids = [item.ingredient_id for item in snapshot]
        co_names = [item.ingredient_name for item in snapshot]
        for item in snapshot:
            await self._update_ingredient_evidence(
                user_id=user_id,
                ingredient_id=item.ingredient_id,
                ingredient_name=item.ingredient_name,
                had_reaction=False,
                co_occurring_ids=co_ids,
                co_occurring_names=co_names,
            )

        return meal

    async def log_symptom(self, user_id: str, data: Any) -> SymptomLog:
        """Log a symptom. Check for red-flag status and auto-link recent meals."""
        is_flag, flag_reason = is_red_flag_symptom(data.symptom_name)

        lookback = None if data.linked_meal_ids else get_settings().evidence_lookback_hours
        linked_meal_ids = await self._linked_meals(user_id, data.logged_at, data.linked_meal_ids, lookback)

        symptom = SymptomLog(
            user_id=user_id,
            symptom_name=data.symptom_name.lower().strip(),
            symptom_name_raw=data.symptom_name,
            severity=data.severity,
            is_red_flag=is_flag,
            red_flag_reason=flag_reason,
            onset_description=data.onset_description,
            onset_delay_minutes=data.onset_delay_minutes,
            linked_meal_ids=linked_meal_ids,
            auto_link_lookback_hours=lookback,
            logged_at=data.logged_at,
            source=data.source,
            notes=data.notes,
        )
        await symptom.insert()

        if is_flag:
            logger.warning("red_flag_symptom_logged", user_id=user_id, symptom=data.symptom_name)

        return symptom

    async def update_evidence_for_symptom(self, user_id: str, symptom: SymptomLog) -> None:
        """
        After a symptom is linked to meals, update the Beta-Binomial
        evidence records for every ingredient in those meals.

        This is the core twin-state update loop — entirely deterministic.
        """
        if symptom.is_red_flag:
            # Red-flag symptoms do not update ingredient evidence
            logger.info("evidence_skip_red_flag", symptom=symptom.symptom_name)
            return

        ingredients_updated_count = 0

        for meal_id in symptom.linked_meal_ids:
            meal = await MealLog.find_one(MealLog.id == meal_id, MealLog.user_id == user_id)
            if not meal or not meal.food_id:
                continue
                
            # Bug 1 Fix: Ensure a meal only ever contributes ONE reaction per ingredient,
            # even if it falls within the lookback window of multiple future symptoms.
            if meal.has_triggered_reaction:
                continue
                
            meal.has_triggered_reaction = True
            await meal.save()

            snapshot = meal.ingredient_snapshot
            if snapshot is None:
                food = await Food.get(meal.food_id)
                snapshot = food.ingredients if food else []
            ingredients = unique_entries(snapshot)
            ingredients_updated_count += len(ingredients)

            for fi in ingredients:
                await self._update_ingredient_evidence(
                    user_id=user_id,
                    ingredient_id=fi.ingredient_id,
                    ingredient_name=fi.ingredient_name,
                    had_reaction=True,
                    severity=symptom.severity,
                    onset_delay_minutes=symptom.onset_delay_minutes,
                    reaction_at=symptom.logged_at,
                    is_conversion=True,
                )

        if ingredients_updated_count == 0:
            logger.info("evidence_update_skip_no_new_ingredients", meal_ids=symptom.linked_meal_ids)
            return

        logger.info(
            "evidence_updated",
            user_id=user_id,
            ingredients_updated=ingredients_updated_count,
            symptom=symptom.symptom_name,
        )

    async def record_exposure_no_reaction(self, user_id: str, meal_id: str) -> None:
        """Reconcile a known meal without recording a duplicate exposure."""
        meal = await MealLog.find_one(MealLog.id == meal_id, MealLog.user_id == user_id)
        if meal:
            await self.rebuild_evidence(user_id)

    async def _update_ingredient_evidence(
        self,
        user_id: str,
        ingredient_id: str,
        ingredient_name: str,
        had_reaction: bool,
        severity: int | None = None,
        onset_delay_minutes: int | None = None,
        reaction_at: datetime | None = None,
        co_occurring_ids: list[str] | None = None,
        co_occurring_names: list[str] | None = None,
        is_conversion: bool = False,
    ) -> IngredientEvidence:
        """
        Upsert the IngredientEvidence record and recompute Beta-Binomial stats.
        """
        from scipy import stats as scipy_stats
        from app.evidence.engine import PRIOR_ALPHA, PRIOR_BETA

        record = await IngredientEvidence.find_one(
            IngredientEvidence.user_id == user_id,
            IngredientEvidence.ingredient_id == ingredient_id,
        )

        if record is None:
            record = IngredientEvidence(
                user_id=user_id,
                ingredient_id=ingredient_id,
                ingredient_name=ingredient_name,
            )

        # Update counts
        if not is_conversion:
            record.exposure_count += 1
            record.evidence_count = record.exposure_count
            
        if had_reaction:
            if is_conversion and record.no_reaction_count > 0:
                record.no_reaction_count -= 1
                
            record.reaction_count += 1
            record.last_reaction_at = reaction_at or datetime.now(timezone.utc)
            record.last_occurrence = record.last_reaction_at
            if severity:
                # Incremental mean update
                n = record.reaction_count
                record.avg_severity = (
                    ((record.avg_severity or 0) * (n - 1) + severity) / n
                )
            if onset_delay_minutes:
                record.onset_delays_minutes.append(onset_delay_minutes)
        else:
            record.no_reaction_count += 1

        if not is_conversion:
            record.last_exposure_at = datetime.now(timezone.utc)
        record.updated_at = datetime.now(timezone.utc)

        # Update co-occurrence list (union) and tracking counts
        if co_occurring_ids and not is_conversion:
            if not getattr(record, 'co_occurring_counts', None):
                record.co_occurring_counts = {}
            companions = dict(zip(co_occurring_ids, co_occurring_names or []))
            for c_id, c_name in companions.items():
                if c_id == ingredient_id:
                    continue
                if c_id not in record.co_occurring_ingredient_ids:
                    record.co_occurring_ingredient_ids.append(c_id)
                    record.co_occurring_ingredient_names.append(c_name)
                record.co_occurring_counts[c_id] = record.co_occurring_counts.get(c_id, 0) + 1

        # Recompute Beta-Binomial credible interval
        k = record.reaction_count
        n = record.exposure_count
        alpha_post = PRIOR_ALPHA + k
        beta_post = PRIOR_BETA + (n - k)
        ci_low, ci_high = scipy_stats.beta.interval(0.95, alpha_post, beta_post)

        record.credible_interval_lower = float(ci_low)
        record.credible_interval_upper = float(ci_high)

        await record.save()
        return record

    async def extract_from_text(self, raw_text: str, logged_at: datetime) -> dict:
        """
        Use LLM to extract structured meal/symptom/context data from free text.
        Returns the extracted dict for user confirmation — not auto-saved.
        """
        from pathlib import Path
        llm = get_llm_provider()

        prompt_path = Path(__file__).parent.parent / "prompts" / "extraction_v1.txt"
        system_prompt = prompt_path.read_text(encoding="utf-8")

        user_prompt = f"""
Extract structured information from the following user input.
Logged at: {logged_at.isoformat()}

User input:
{raw_text}
"""
        result = await llm.extract_json(user_prompt, system=system_prompt)
        result["logged_at"] = logged_at.isoformat()
        result["raw_input"] = raw_text
        return result
