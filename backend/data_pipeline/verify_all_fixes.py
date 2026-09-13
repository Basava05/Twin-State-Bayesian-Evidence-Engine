"""
verify_all_fixes.py — End-to-end verification of all bug fixes.
Queries MongoDB directly to confirm data integrity.
"""
import asyncio
from motor.motor_asyncio import AsyncIOMotorClient
from beanie import init_beanie
from app.db.models import (
    Food, Ingredient, FoodEmbedding,
    User, MealLog, SymptomLog, ContextLog, MedicineLog,
    IngredientEvidence, AIRecommendation, ChatSession, ChatMessage,
    SleepLog, StressLog, WaterLog, ExerciseLog,
)
from app.core.config import get_settings
from app.services.food_service import resolve_alias, MANUAL_INGREDIENTS, REGIONAL_ALIASES


PASS = "PASS"
FAIL = "FAIL"
results = []


def check(name: str, condition: bool, detail: str = ""):
    status = PASS if condition else FAIL
    results.append((name, condition))
    print(f"  {status} {name}" + (f" — {detail}" if detail else ""))


async def verify():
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

    print("=" * 60)
    print("VERIFICATION: Food Database Integrity")
    print("=" * 60)

    # Test 1: Idli has correct ingredients
    idli = await Food.find_one({"canonical_name": "idli"})
    check(
        "Idli exists in DB",
        idli is not None,
    )
    if idli:
        ing_names = [i.ingredient_name.lower() for i in (idli.ingredients or [])]
        check(
            "Idli has 'rice' ingredient",
            "rice" in ing_names,
            f"ingredients: {ing_names}"
        )
        check(
            "Idli has 'urad dal' ingredient",
            "urad dal" in ing_names,
            f"ingredients: {ing_names}"
        )
        check(
            "Idli decomposition_status is 'complete'",
            idli.decomposition_status == "complete",
            f"status: {idli.decomposition_status}"
        )

    # Test 2: Chicken Biryani has correct ingredients
    biryani = await Food.find_one({"canonical_name": "chicken biryani"})
    check(
        "Chicken Biryani exists in DB",
        biryani is not None,
    )
    if biryani:
        ing_names = [i.ingredient_name.lower() for i in (biryani.ingredients or [])]
        check(
            "Chicken Biryani has 'rice'",
            "rice" in ing_names,
            f"ingredients: {ing_names}"
        )
        check(
            "Chicken Biryani has 'chicken'",
            "chicken" in ing_names,
            f"ingredients: {ing_names}"
        )
        check(
            "Chicken Biryani does NOT have generic 'salt, water, spices' only",
            not (set(ing_names) <= {"salt", "water", "spices", "oil", "sugar"}),
            f"ingredients: {ing_names}"
        )

    # Test 3: Curd Rice has correct ingredients
    curd_rice = await Food.find_one({"canonical_name": "curd rice"})
    check(
        "Curd Rice exists in DB",
        curd_rice is not None,
    )
    if curd_rice:
        ing_names = [i.ingredient_name.lower() for i in (curd_rice.ingredients or [])]
        check(
            "Curd Rice has 'rice'",
            "rice" in ing_names,
            f"ingredients: {ing_names}"
        )
        check(
            "Curd Rice has 'curd'",
            "curd" in ing_names,
            f"ingredients: {ing_names}"
        )

    print()
    print("=" * 60)
    print("VERIFICATION: Alias Resolution")
    print("=" * 60)

    # Test 4: Alias resolution
    canonical, alias = resolve_alias("Mosaranna")
    check(
        "Mosaranna resolves to 'curd rice'",
        canonical == "curd rice",
        f"resolved to: '{canonical}'"
    )

    canonical2, alias2 = resolve_alias("Thayir Sadam")
    check(
        "Thayir Sadam resolves to 'curd rice'",
        canonical2 == "curd rice",
        f"resolved to: '{canonical2}'"
    )

    canonical3, alias3 = resolve_alias("Idli")
    check(
        "Idli (already canonical) resolves to 'idli'",
        canonical3 == "idli",
        f"resolved to: '{canonical3}'"
    )

    canonical4, alias4 = resolve_alias("chicken 65")
    check(
        "chicken 65 resolves to itself",
        canonical4 == "chicken 65",
        f"resolved to: '{canonical4}'"
    )

    print()
    print("=" * 60)
    print("VERIFICATION: No Generic Contamination")
    print("=" * 60)

    # Test 5: No food has ONLY generic ingredients
    all_foods = await Food.find_all().to_list()
    generic_only_count = 0
    generic_foods = []
    for food in all_foods:
        if food.ingredients:
            ing_names = {i.ingredient_name.lower() for i in food.ingredients}
            if ing_names and ing_names <= {"salt", "water", "spices", "oil", "sugar"}:
                generic_only_count += 1
                generic_foods.append(food.canonical_name)

    check(
        "No foods have ONLY generic 'salt, water, spices' ingredients",
        generic_only_count == 0,
        f"count: {generic_only_count}" + (f" ({', '.join(generic_foods[:5])})" if generic_foods else "")
    )

    # Test 6: Manual overrides are all present with correct ingredients
    override_mismatch_count = 0
    for name, expected_ings in list(MANUAL_INGREDIENTS.items())[:10]:
        food = await Food.find_one({"canonical_name": {"$regex": f"^{name}$", "$options": "i"}})
        if food and food.ingredients:
            actual_ings = {i.ingredient_name.lower() for i in food.ingredients}
            expected_set = {i.lower() for i in expected_ings}
            if actual_ings != expected_set:
                override_mismatch_count += 1

    check(
        "Top 10 manual overrides match expected ingredients",
        override_mismatch_count == 0,
        f"mismatches: {override_mismatch_count}"
    )

    print()
    print("=" * 60)
    print("VERIFICATION: Model Field Integrity")
    print("=" * 60)

    # Test 7: IngredientEvidence model has correct fields
    sample = IngredientEvidence(
        user_id="test", ingredient_id="test", ingredient_name="test"
    )
    check(
        "IngredientEvidence has 'last_exposure_at' field",
        hasattr(sample, "last_exposure_at"),
    )
    check(
        "IngredientEvidence has 'last_reaction_at' field",
        hasattr(sample, "last_reaction_at"),
    )
    check(
        "IngredientEvidence has 'credible_interval_lower' field",
        hasattr(sample, "credible_interval_lower"),
    )
    check(
        "IngredientEvidence has 'evidence_count' field",
        hasattr(sample, "evidence_count"),
    )

    print()
    print("=" * 60)
    total = len(results)
    passed = sum(1 for _, ok in results if ok)
    failed = total - passed
    print(f"RESULTS: {passed}/{total} passed, {failed} failed")
    if failed == 0:
        print(f"{PASS} ALL CHECKS PASSED")
    else:
        print(f"{FAIL} SOME CHECKS FAILED")
    print("=" * 60)

    client.close()


if __name__ == "__main__":
    asyncio.run(verify())
