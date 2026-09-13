"""
Journal service — handles meal/symptom logging and the critical
twin-state evidence update that happens after a symptom is linked to a meal.

This is entirely deterministic — no LLM calls.
"""
from __future__ import annotations
from datetime import datetime, timezone
from typing import Any
from app.db.models import (
    MealLog, SymptomLog, ContextLog, Food, FoodIngredientEntry,
    IngredientEvidence, LogSource, MealType
)
from app.evidence.engine import (
    compute_evidence, is_red_flag_symptom, EvidenceRecord
)
from app.llm.factory import get_llm_provider
from app.core.logging import get_logger
from app.services.food_service import FoodService
import json

logger = get_logger(__name__)
class JournalService:

    async def log_meal(self, user_id: str, data: Any) -> MealLog:
        """Log a meal. Attempt to resolve food_id from the DB."""
        # Try to find matching food in DB (by canonical name or alias) or OpenFoodFacts
        food_service = FoodService()
        resolved_food = await food_service.resolve_food_ingredients(data.food_name, user_id)
        
        if resolved_food is None:
            from app.db.models import Provenance
            resolved_food = Food(
                canonical_name=data.food_name.strip().lower(),
                is_verified=False,
                decomposition_status="unknown",
                ingredients=[],
                provenance=Provenance(source_dataset="USER_JOURNAL")
            )
            await resolved_food.insert()
            
        food_id = resolved_food.id

        meal = MealLog(
            user_id=user_id,
            food_id=food_id,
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
        
        # Log initial exposures assuming no reaction yet
        if resolved_food and resolved_food.ingredients:
            co_ids = [fi.ingredient_id for fi in resolved_food.ingredients]
            co_names = [fi.ingredient_name for fi in resolved_food.ingredients]
            for fi in resolved_food.ingredients:
                await self._update_ingredient_evidence(
                    user_id=user_id,
                    ingredient_id=fi.ingredient_id,
                    ingredient_name=fi.ingredient_name,
                    had_reaction=False,
                    co_occurring_ids=co_ids,
                    co_occurring_names=co_names
                )
                
        return meal

    async def log_symptom(self, user_id: str, data: Any) -> SymptomLog:
        """Log a symptom. Check for red-flag status and auto-link recent meals."""
        is_flag, flag_reason = is_red_flag_symptom(data.symptom_name)

        linked_meal_ids = data.linked_meal_ids or []
        
        # Auto-link meals from the configured lookback window if none are explicitly provided
        if not linked_meal_ids:
            from datetime import timedelta
            from app.core.config import get_settings
            lookback_hours = get_settings().evidence_lookback_hours
            time_window_start = data.logged_at - timedelta(hours=lookback_hours)
            recent_meals = await MealLog.find(
                MealLog.user_id == user_id,
                MealLog.logged_at >= time_window_start,
                MealLog.logged_at <= data.logged_at
            ).to_list()
            linked_meal_ids = [m.id for m in recent_meals]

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

            food = await Food.find_one(Food.id == meal.food_id)
            if not food or not food.ingredients:
                continue

            co_ids = [fi.ingredient_id for fi in food.ingredients]
            co_names = [fi.ingredient_name for fi in food.ingredients]
            
            ingredients_updated_count += len(food.ingredients)

            for fi in food.ingredients:
                await self._update_ingredient_evidence(
                    user_id=user_id,
                    ingredient_id=fi.ingredient_id,
                    ingredient_name=fi.ingredient_name,
                    had_reaction=True,
                    severity=symptom.severity,
                    onset_delay_minutes=symptom.onset_delay_minutes,
                    reaction_at=symptom.logged_at,
                    co_occurring_ids=[i for i in co_ids if i != fi.ingredient_id],
                    co_occurring_names=[n for i, n in zip(co_ids, co_names) if i != fi.ingredient_id],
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
        """
        Mark a meal as 'no reaction' — called when user explicitly says they felt fine.
        Updates evidence with no_reaction_count.
        """
        meal = await MealLog.find_one(MealLog.id == meal_id, MealLog.user_id == user_id)
        if not meal or not meal.food_id:
            return

        food = await Food.find_one(Food.id == meal.food_id)
        if not food:
            return

        co_ids = [fi.ingredient_id for fi in food.ingredients]
        co_names = [fi.ingredient_name for fi in food.ingredients]

        for fi in food.ingredients:
            await self._update_ingredient_evidence(
                user_id=user_id,
                ingredient_id=fi.ingredient_id,
                ingredient_name=fi.ingredient_name,
                had_reaction=False,
                co_occurring_ids=[i for i in co_ids if i != fi.ingredient_id],
                co_occurring_names=[n for i, n in zip(co_ids, co_names) if i != fi.ingredient_id],
            )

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

        record.last_exposure_at = datetime.now(timezone.utc)
        record.updated_at = datetime.now(timezone.utc)

        # Update co-occurrence list (union) and tracking counts
        if co_occurring_ids:
            if not getattr(record, 'co_occurring_counts', None):
                record.co_occurring_counts = {}
            for c_id, c_name in zip(co_occurring_ids, co_occurring_names or []):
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
