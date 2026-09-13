"""
heal_food_ingredients.py — Fix contaminated food documents in MongoDB.

This script:
1. Connects to the local MongoDB
2. For every Food document, checks if it has correct ingredients
3. If the food matches a MANUAL_OVERRIDE entry, replaces its ingredients
4. If a food has no ingredients and no override, marks it as is_decomposable=false
5. Reports what it fixed

Run from backend directory:
    python -m data_pipeline.heal_food_ingredients
"""
import asyncio
from motor.motor_asyncio import AsyncIOMotorClient
from beanie import init_beanie
from app.db.models import (
    Food, FoodIngredientEntry, Ingredient, FoodEmbedding,
    User, MealLog, SymptomLog, ContextLog, MedicineLog,
    IngredientEvidence, AIRecommendation, ChatSession, ChatMessage,
    SleepLog, StressLog, WaterLog, ExerciseLog, new_id,
)
from app.core.config import get_settings

# Import the canonical ingredient overrides from food_service
from app.services.food_service import MANUAL_INGREDIENTS, REGIONAL_ALIASES


GENERIC_INGREDIENTS = {"salt", "water", "spices", "oil", "sugar"}


async def heal():
    settings = get_settings()
    client = AsyncIOMotorClient(settings.mongodb_url)
    db = client[settings.mongodb_db_name]
    
    await init_beanie(
        database=db,
        document_models=[
            Food, Ingredient, FoodEmbedding,
            User, MealLog, SymptomLog, ContextLog, MedicineLog,
            IngredientEvidence, AIRecommendation, ChatSession, ChatMessage,
            SleepLog, StressLog, WaterLog, ExerciseLog,
        ],
    )
    
    all_foods = await Food.find_all().to_list()
    print(f"Found {len(all_foods)} food documents in database.\n")
    
    fixed_count = 0
    already_good_count = 0
    no_override_count = 0
    
    for food in all_foods:
        canonical = food.canonical_name.lower().strip()
        
        # Check if this food has a manual override
        override_key = None
        if canonical in MANUAL_INGREDIENTS:
            override_key = canonical
        else:
            # Check if any alias maps to a known override
            for alias, target_canonical in REGIONAL_ALIASES.items():
                if alias == canonical:
                    if target_canonical in MANUAL_INGREDIENTS:
                        override_key = target_canonical
                    break
        
        if override_key:
            expected_ingredients = MANUAL_INGREDIENTS[override_key]
            
            # Check if current ingredients match
            current_ing_names = {
                ing.ingredient_name.lower().strip() 
                for ing in (food.ingredients or [])
            }
            expected_ing_names = {name.lower().strip() for name in expected_ingredients}
            
            # Check if current ingredients are the generic "salt, water, spices" set
            is_generic = current_ing_names.issubset(GENERIC_INGREDIENTS) if current_ing_names else True
            is_already_correct = expected_ing_names == current_ing_names
            
            if is_already_correct:
                already_good_count += 1
                continue
            
            # Fix it!
            print(f"  FIXING: '{food.canonical_name}'")
            if food.ingredients:
                old_names = [ing.ingredient_name for ing in food.ingredients]
                print(f"    OLD: {old_names}")
            else:
                print(f"    OLD: (empty)")
            print(f"    NEW: {expected_ingredients}")
            
            food.ingredients = [
                FoodIngredientEntry(
                    ingredient_id=new_id(),
                    ingredient_name=ing,
                    source_dataset="MANUAL_OVERRIDE",
                    confidence=1.0
                )
                for ing in expected_ingredients
            ]
            food.decomposition_status = "complete"
            food.is_verified = True
            await food.replace()
            fixed_count += 1
        else:
            # No override available
            if not food.ingredients:
                # Food has no ingredients and no override — mark as unknown
                if food.decomposition_status != "unknown":
                    food.decomposition_status = "unknown"
                    await food.replace()
                no_override_count += 1
            else:
                # Food has ingredients from CSV recipes — check if they're generic
                current_ing_names = {
                    ing.ingredient_name.lower().strip() 
                    for ing in food.ingredients
                }
                if current_ing_names.issubset(GENERIC_INGREDIENTS) and len(current_ing_names) <= 3:
                    # These are the contaminated "salt, water, spices" entries
                    print(f"  CLEARING GENERIC: '{food.canonical_name}' had {list(current_ing_names)}")
                    food.ingredients = []
                    food.decomposition_status = "unknown"
                    await food.replace()
                    fixed_count += 1
                else:
                    already_good_count += 1
    
    print(f"\n{'='*60}")
    print(f"HEAL COMPLETE")
    print(f"  Fixed:         {fixed_count} foods")
    print(f"  Already good:  {already_good_count} foods")
    print(f"  No override:   {no_override_count} foods (marked as 'unknown')")
    print(f"  Total:         {len(all_foods)} foods")
    print(f"{'='*60}")
    
    client.close()


if __name__ == "__main__":
    asyncio.run(heal())
