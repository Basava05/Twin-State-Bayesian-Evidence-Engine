"""Deterministically rebuild journal-derived evidence from recorded exposures."""
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Iterable

from app.db.models import FoodIngredientEntry, MealLog, SymptomLog


def utc(dt: datetime) -> datetime:
    """Mongo reads UTC timestamps without an offset by default."""
    return dt.astimezone(timezone.utc) if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def unique_entries(entries: Iterable[FoodIngredientEntry]) -> list[FoodIngredientEntry]:
    result = {}
    for entry in entries:
        result.setdefault(entry.ingredient_id, entry)
    return list(result.values())


def first_reactions_by_meal(
    meals: Iterable[MealLog], symptoms: Iterable[SymptomLog]
) -> dict[str, SymptomLog]:
    meal_ids = {meal.id for meal in meals}
    result: dict[str, SymptomLog] = {}
    # A meal reacts at most once, independent of duplicate symptoms/linked IDs.
    # Preserve original journal processing order when several symptoms qualify.
    for symptom in sorted(symptoms, key=lambda item: (utc(item.created_at), item.id)):
        if symptom.is_red_flag:
            continue
        for meal_id in symptom.linked_meal_ids:
            if meal_id in meal_ids:
                result.setdefault(meal_id, symptom)
    return result


@dataclass
class IngredientHistory:
    ingredient_name: str
    exposure_count: int = 0
    reaction_count: int = 0
    severity_sum: int = 0
    onset_delays: list[int] = field(default_factory=list)
    last_exposure: datetime | None = None
    last_reaction: datetime | None = None
    pairs: Counter[str] = field(default_factory=Counter)
    pair_names: dict[str, str] = field(default_factory=dict)


def collect_evidence(
    meals: Iterable[MealLog],
    entries_by_meal: dict[str, list[FoodIngredientEntry]],
    reacted_meals: dict[str, SymptomLog],
) -> dict[str, IngredientHistory]:
    histories: dict[str, IngredientHistory] = {}
    for meal in sorted(meals, key=lambda item: (utc(item.logged_at), item.id)):
        ingredients = unique_entries(entries_by_meal.get(meal.id, []))
        reacted = reacted_meals.get(meal.id)
        for item in ingredients:
            history = histories.setdefault(item.ingredient_id, IngredientHistory(item.ingredient_name))
            history.exposure_count += 1
            history.last_exposure = utc(meal.logged_at)
            for companion in ingredients:
                if companion.ingredient_id != item.ingredient_id:
                    history.pairs[companion.ingredient_id] += 1
                    history.pair_names.setdefault(companion.ingredient_id, companion.ingredient_name)
            if reacted:
                history.reaction_count += 1
                history.severity_sum += reacted.severity
                if reacted.onset_delay_minutes is not None:
                    history.onset_delays.append(reacted.onset_delay_minutes)
                timestamp = utc(reacted.logged_at)
                if history.last_reaction is None or timestamp > history.last_reaction:
                    history.last_reaction = timestamp
    return histories
