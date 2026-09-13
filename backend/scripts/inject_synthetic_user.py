import asyncio
import json
from datetime import datetime, timedelta, timezone
from pydantic import BaseModel
from typing import Any
import math

from app.db.database import init_db
from app.db.models import (
    User, MealLog, SymptomLog, Food, Ingredient, FoodIngredientEntry,
    IngredientFlags, NutritionInfo, Provenance, IngredientEvidence, MealType, LogSource
)
from app.services.journal_service import JournalService
with open("scripts/payload.json", "r") as f:
    USER_DATA = json.load(f)

async def process_user_data():
    await init_db()
    
    # CLEAR DB BEFORE RUNNING SO RESULTS ARE CLEAN FOR THE NEW RUN
    await User.find_all().delete()
    await MealLog.find_all().delete()
    await SymptomLog.find_all().delete()
    await IngredientEvidence.find_all().delete()
    await Food.find_all().delete()
    await Ingredient.find_all().delete()
    
    journal_service = JournalService()
    
    user_email = f"{USER_DATA['user_id']}@example.com"
    from app.core.security import hash_password
    user = User(
        email=user_email,
        full_name=USER_DATA["user_id"].replace("_", " ").title(),
        hashed_password=hash_password("password123"),
    )
    await user.insert()
        
    user_id = user.id
    
    # Base date
    base_date = datetime(2026, 1, 1, tzinfo=timezone.utc)
    
    # Process logs
    for log_day in USER_DATA["logs"]:
        day_offset = log_day["day"] - 1
        current_date = base_date + timedelta(days=day_offset)
        
        # We need to simulate the day.
        # First meals
        meal_docs = []
        for meal in log_day["meals"]:
            # Parse time
            time_str = meal["time"]
            parsed_time = datetime.strptime(time_str, "%I:%M %p").time()
            meal_logged_at = datetime.combine(current_date.date(), parsed_time).replace(tzinfo=timezone.utc)
            
            # Ensure ingredients exist
            food_ingredients = []
            for ing_name in meal["ingredients"]:
                ing = await Ingredient.find_one({"canonical_name": ing_name})
                if not ing:
                    ing = Ingredient(
                        canonical_name=ing_name,
                        provenance=Provenance(source_dataset="SYNTHETIC")
                    )
                    await ing.insert()
                food_ingredients.append(FoodIngredientEntry(
                    ingredient_id=ing.id,
                    ingredient_name=ing_name,
                    source_dataset="SYNTHETIC"
                ))
                
            # Ensure Food exists
            food_name = meal["food_name"]
            food = await Food.find_one({"canonical_name": food_name})
            if not food:
                food = Food(
                    canonical_name=food_name,
                    ingredients=food_ingredients,
                    decomposition_status="complete",
                    provenance=Provenance(source_dataset="SYNTHETIC")
                )
                await food.insert()
            else:
                # Update ingredients if needed
                food.ingredients = food_ingredients
                await food.replace()
                
            # Create MealLog directly and simulate journal_service initial update
            meal_log = MealLog(
                user_id=user_id,
                food_id=food.id,
                food_name_raw=food_name,
                meal_type=MealType.other,
                logged_at=meal_logged_at,
                source=LogSource.manual
            )
            await meal_log.insert()
            meal_docs.append(meal_log)
            
            # Initial exposure update (no reaction yet)
            co_ids = [fi.ingredient_id for fi in food.ingredients]
            co_names = [fi.ingredient_name for fi in food.ingredients]
            for fi in food.ingredients:
                await journal_service._update_ingredient_evidence(
                    user_id=user_id,
                    ingredient_id=fi.ingredient_id,
                    ingredient_name=fi.ingredient_name,
                    had_reaction=False,
                    co_occurring_ids=[i for i in co_ids if i != fi.ingredient_id],
                    co_occurring_names=[n for i, n in zip(co_ids, co_names) if i != fi.ingredient_id]
                )
                
        # Now Symptoms
        for symp in log_day["symptoms"]:
            time_str = symp["time"]
            parsed_time = datetime.strptime(time_str, "%I:%M %p").time()
            symp_logged_at = datetime.combine(current_date.date(), parsed_time).replace(tzinfo=timezone.utc)
            
            # Find meals in the configured lookback window before symptom
            from app.core.config import get_settings
            lookback_hours = get_settings().evidence_lookback_hours
            time_window_start = symp_logged_at - timedelta(hours=lookback_hours)
            recent_meals = await MealLog.find(
                MealLog.user_id == user_id,
                MealLog.logged_at >= time_window_start,
                MealLog.logged_at <= symp_logged_at
            ).to_list()
            linked_meal_ids = [m.id for m in recent_meals]
            
            symptom_log = SymptomLog(
                user_id=user_id,
                symptom_name=symp["symptom"].lower().strip(),
                symptom_name_raw=symp["symptom"],
                severity=symp["severity"],
                linked_meal_ids=linked_meal_ids,
                logged_at=symp_logged_at,
                source=LogSource.manual
            )
            await symptom_log.insert()
            
            # Trigger twin-state update
            await journal_service.update_evidence_for_symptom(user_id=user_id, symptom=symptom_log)
            
    # Compute baseline
    all_meals = await MealLog.find(MealLog.user_id == user_id).to_list()
    all_symptoms = await SymptomLog.find(SymptomLog.user_id == user_id).to_list()
    logged_days = set(m.logged_at.date() for m in all_meals) | set(s.logged_at.date() for s in all_symptoms)
    symptom_days = set(s.logged_at.date() for s in all_symptoms)
    
    total_logged_days = len(logged_days)
    total_symptom_days = len(symptom_days)
    total_meals = len(all_meals)
    baseline_rate = (total_symptom_days / total_logged_days) if total_logged_days > 0 else 0

    # Compute output
    evidences = await IngredientEvidence.find(IngredientEvidence.user_id == user_id).to_list()
    
    output_evidences = []
    for ev in evidences:
        mean = ((ev.reaction_count + 1) / (ev.exposure_count + 2))
        lift = (mean / baseline_rate) if baseline_rate > 0 else 1.0
        prevalence = ev.exposure_count / total_meals if total_meals > 0 else 0
        is_ubiquitous = prevalence > 0.85
        
        output_evidences.append({
            "ingredient_name": ev.ingredient_name,
            "exposure_count": ev.exposure_count,
            "reaction_count": ev.reaction_count,
            "ci_lower": ev.credible_interval_lower,
            "ci_upper": ev.credible_interval_upper,
            "mean": mean,
            "lift": lift,
            "prevalence": prevalence,
            "is_ubiquitous": is_ubiquitous
        })
    
    # Sort by combination of lower bound and lift
    output_evidences.sort(key=lambda e: (e["ci_lower"] or 0) * e["lift"], reverse=True)
    
    print("\n--- RESULTS ---")
    for ev in output_evidences[:10]:
        ci_low = (ev["ci_lower"] or 0) * 100
        ci_high = (ev["ci_upper"] or 0) * 100
        mean = ev["mean"] * 100
        ubi_str = " [UBIQUITOUS]" if ev["is_ubiquitous"] else ""
        print(f"Ingredient: {ev['ingredient_name']}{ubi_str}")
        print(f"  Score: {mean:.1f}%")
        print(f"  Interval: {ci_low:.1f}% - {ci_high:.1f}%")
        print(f"  Exposures: {ev['exposure_count']}, Reactions: {ev['reaction_count']}")
        print(f"  Lift: {ev['lift']:.2f}, Prevalence: {ev['prevalence']*100:.1f}%")

if __name__ == "__main__":
    asyncio.run(process_user_data())
