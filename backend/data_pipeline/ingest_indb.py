import asyncio
import re
import unicodedata
from datetime import datetime, timezone
from pathlib import Path
import pandas as pd

from motor.motor_asyncio import AsyncIOMotorClient
from beanie import init_beanie
from sentence_transformers import SentenceTransformer

BACKEND_ROOT = Path(__file__).parent.parent
PROJECT_ROOT = BACKEND_ROOT.parent
DATA_RAW = PROJECT_ROOT / "data" / "raw" / "indb"
DATA_PROCESSED = PROJECT_ROOT / "data" / "processed"
MERGE_LOG = PROJECT_ROOT / "data" / "merge_log.md"

DATA_PROCESSED.mkdir(parents=True, exist_ok=True)

# ── Normalisation utilities ───────────────────────────────────────────────────

def normalise_name(name: str) -> str:
    if not isinstance(name, str):
        return ""
    name = name.strip()
    name = unicodedata.normalize("NFKD", name)
    name = "".join(c for c in name if not unicodedata.combining(c))
    name = re.sub(r"\s+", " ", name)
    return name.lower()

def normalise_unit(unit: str) -> str | None:
    if not isinstance(unit, str):
        return None
    unit = unit.strip().lower()
    mapping = {
        "g": "g", "gram": "g", "grams": "g",
        "ml": "ml", "milliliter": "ml", "millilitre": "ml",
        "l": "ml", "kg": "g", "tsp": "tsp", "teaspoon": "tsp",
        "tbsp": "tbsp", "tablespoon": "tbsp", "cup": "cup",
        "piece": "piece", "pieces": "piece", "nos": "piece",
    }
    return mapping.get(unit)

REGIONAL_ALIASES: dict[str, list[str]] = {
    "curd rice": ["mosaranna", "thayir sadam", "daddojanam", "perugu annam", "bagala bath"],
    "idli": ["idly", "steamed rice cake"],
    "dosa": ["dose", "dosai"],
    "masala dosa": ["masale dose", "masala dosai", "masale dosa"],
    "sambar": ["sambhar", "sambar dal"],
    "rasam": ["saaru", "charu", "pepper water"],
    "upma": ["uppma", "uppittu"],
    "poha": ["avalakki", "aval", "beaten rice", "flattened rice"],
    "dal tadka": ["dal fry", "tarka dal"],
    "rajma": ["kidney beans curry", "rajma masala"],
    "palak paneer": ["spinach cottage cheese", "saag paneer"],
    "biryani": ["biriyani", "biriani"],
    "khichdi": ["khichri", "kitchdi", "kichadi", "pongal"],
    "urad dal": ["black lentil", "uzhunnu parippu", "minapa pappu", "urd dal", "black gram"],
    "toor dal": ["arhar dal", "pigeon pea", "kandhi pappu", "thuvaram parippu"],
    "chana dal": ["bengal gram", "split chickpea", "senagapappu"],
}

def get_aliases(canonical: str) -> list[str]:
    return REGIONAL_ALIASES.get(canonical, [])

MANUAL_OVERRIDE: dict[str, list[str]] = {
    "chicken biryani": ["rice", "chicken", "onion", "curd", "garam masala", "saffron", "ghee", "spices"],
    "biryani": ["rice", "chicken", "onion", "curd", "garam masala", "spices"],
    "idli": ["rice", "urad dal"],
    "dosa": ["rice", "urad dal"],
    "masala dosa": ["rice", "urad dal", "potato", "mustard seeds", "onion"],
    "paneer butter masala": ["paneer", "tomato", "onion", "butter", "cream", "cashew", "garam masala"],
    "dal makhani": ["urad dal", "rajma", "butter", "cream", "tomato", "garam masala"],
    "sambar": ["toor dal", "tamarind", "tomato", "onion", "sambar powder", "mustard seeds", "vegetables"],
    "rasam": ["tomato", "tamarind", "black pepper", "cumin", "garlic", "coriander leaves"],
    "chole bhature": ["chickpeas", "onion", "tomato", "chole masala", "wheat flour", "oil", "curd"],
    "palak paneer": ["spinach", "paneer", "onion", "tomato", "garam masala", "garlic", "cream"],
    "rajma chawal": ["rajma", "rice", "onion", "tomato", "garam masala"],
    "butter chicken": ["chicken", "tomato", "butter", "cream", "cashew", "garam masala"],
    "aloo paratha": ["wheat flour", "potato", "ghee", "green chilli", "coriander leaves", "spices"],
    "poha": ["flattened rice", "onion", "peanut", "mustard seeds", "curry leaves", "turmeric", "lemon"],
    "upma": ["semolina", "onion", "green chilli", "mustard seeds", "urad dal", "curry leaves", "oil"],
    "vada": ["urad dal", "green chilli", "ginger", "curry leaves", "oil"],
    "pongal": ["rice", "moong dal", "black pepper", "cumin", "ghee", "cashew", "ginger"],
    "curd rice": ["rice", "curd", "mustard seeds", "curry leaves", "ginger", "green chilli"],
    "pav bhaji": ["potato", "tomato", "onion", "peas", "capsicum", "pav bhaji masala", "butter", "bread"],
    "pani puri": ["wheat flour", "potato", "chickpeas", "tamarind", "mint leaves", "coriander leaves", "spices"],
    "dhokla": ["gram flour", "curd", "lemon", "mustard seeds", "green chilli", "oil"],
    "gulab jamun": ["milk powder", "all purpose flour", "ghee", "sugar", "cardamom", "rose water"],
    "gajar ka halwa": ["carrot", "milk", "sugar", "ghee", "cashew", "almond", "cardamom"],
    "rasgulla": ["milk", "sugar", "cardamom", "rose water"],
    "kheer": ["rice", "milk", "sugar", "cardamom", "cashew", "almond", "raisin"],
    "chicken tikka masala": ["chicken", "curd", "tomato", "onion", "cream", "garam masala"],
    "mutton biryani": ["rice", "mutton", "onion", "curd", "garam masala", "ghee", "spices"],
    "fish curry": ["fish", "onion", "tomato", "tamarind", "mustard seeds", "coconut", "spices"],
    "egg curry": ["egg", "onion", "tomato", "garam masala", "oil", "spices"]
}

_merge_log_entries: list[str] = []
def log_merge(action: str, detail: str) -> None:
    timestamp = datetime.now(timezone.utc).isoformat()
    _merge_log_entries.append(f"- [{timestamp}] **{action}**: {detail}")
    
def write_merge_log() -> None:
    with open(MERGE_LOG, "a", encoding="utf-8") as f:
        f.write(f"\n## INDB Ingestion — {datetime.now(timezone.utc).date()}\n\n")
        f.write("\n".join(_merge_log_entries))
        f.write("\n")
    print(f"Merge log written to {MERGE_LOG}")

def _parse_float(val) -> float | None:
    if pd.isna(val):
        return None
    try:
        return float(val)
    except (ValueError, TypeError):
        return None

async def ingest_all() -> None:
    from app.db.models import Ingredient, Food, FoodIngredientEntry, FoodEmbedding, NutritionInfo, Provenance, IngredientFlags

    print("Loading CSVs...")
    foods_df = pd.read_csv(DATA_RAW / "indb_foods.csv")
    recipes_df = pd.read_csv(DATA_RAW / "indb_recipes.csv")
    ingredients_df = pd.read_csv(DATA_RAW / "indb_ingredients.csv")

    # Ingest Ingredients
    print("Ingesting ingredients...")
    name_to_id = {}
    for _, row in ingredients_df.iterrows():
        raw_name = row.get("ingredient_name", "")
        if pd.isna(raw_name) or not str(raw_name).strip():
            continue
        canonical = normalise_name(str(raw_name))
        
        category = str(row.get("category", "")).lower()
        if category == "nan": category = ""
            
        flags = IngredientFlags(
            is_dairy="dairy" in category or "milk" in canonical or "curd" in canonical or "paneer" in canonical,
            is_gluten="wheat" in canonical or "maida" in canonical or "atta" in canonical,
            is_fermented="ferment" in category or canonical in ["idli", "dosa", "curd", "yoghurt", "tempeh"],
            is_high_oil="oil" in canonical or "ghee" in canonical or "butter" in canonical,
            is_high_fibre="bran" in canonical or "ragi" in canonical or "bajra" in canonical,
        )
        nutrition = NutritionInfo(
            calories_kcal=_parse_float(row.get("energy_kcal")),
            protein_g=_parse_float(row.get("protein_g")),
            fat_g=_parse_float(row.get("fat_g")),
            carbs_g=_parse_float(row.get("carbohydrate_g")),
            fibre_g=_parse_float(row.get("fibre_g")),
        )
        
        ingredient = Ingredient(
            canonical_name=canonical,
            aliases=get_aliases(canonical),
            category=category if category else None,
            flags=flags,
            nutrition=nutrition,
            provenance=Provenance(source_dataset="INDB", source_id=str(row.get("id", "")))
        )
        
        # Idempotent insert:
        existing = await Ingredient.find_one({"canonical_name": canonical})
        if existing:
            ingredient.id = existing.id
            await ingredient.replace()
            name_to_id[canonical] = ingredient.id
        else:
            await ingredient.insert()
            name_to_id[canonical] = ingredient.id
            
    # Load recipes into a dict keyed by canonical food name
    recipes = {}
    for _, row in recipes_df.iterrows():
        food_name = normalise_name(str(row.get("food_name", "")))
        if not food_name: continue
        if food_name not in recipes:
            recipes[food_name] = []
        recipes[food_name].append(row)

    # Ingest Foods
    print("Ingesting foods...")
    for _, row in foods_df.iterrows():
        raw_name = row.get("food_name", "")
        if pd.isna(raw_name) or not str(raw_name).strip():
            continue
        canonical = normalise_name(str(raw_name))
        
        nutrition = NutritionInfo(
            calories_kcal=_parse_float(row.get("energy_kcal")),
            protein_g=_parse_float(row.get("protein_g")),
            fat_g=_parse_float(row.get("fat_g")),
            carbs_g=_parse_float(row.get("carbohydrate_g")),
            fibre_g=_parse_float(row.get("fibre_g")),
        )
        
        food_ingredients = []
        decomposition_status = "unknown"
        
        if canonical in recipes:
            all_resolved = True
            for recipe_row in recipes[canonical]:
                ing_raw = str(recipe_row.get("ingredient_name", ""))
                ing_canon = normalise_name(ing_raw)
                
                ing_id = name_to_id.get(ing_canon)
                if not ing_id:
                    ing_doc = await Ingredient.find_one({"canonical_name": ing_canon})
                    if ing_doc:
                        ing_id = ing_doc.id
                        name_to_id[ing_canon] = ing_id
                    else:
                        from app.db.models import new_id, IngredientFlags, NutritionInfo, Provenance
                        ing_doc = Ingredient(
                            canonical_name=ing_canon,
                            aliases=get_aliases(ing_canon),
                            flags=IngredientFlags(),
                            nutrition=NutritionInfo(),
                            provenance=Provenance(source_dataset="AUTO_GENERATED")
                        )
                        await ing_doc.insert()
                        ing_id = ing_doc.id
                        name_to_id[ing_canon] = ing_id
                
                qty = _parse_float(recipe_row.get("quantity"))
                unit = normalise_unit(str(recipe_row.get("unit", "")))
                if unit == "nan": unit = None
                
                food_ingredients.append(FoodIngredientEntry(
                    ingredient_id=ing_id,
                    ingredient_name=ing_canon,
                    quantity_g=qty if unit == "g" else None,
                    quantity_unit=unit,
                    source_dataset="INDB",
                    confidence=0.9
                ))

        if not food_ingredients and canonical in MANUAL_OVERRIDE:
            # Fallback to MANUAL_OVERRIDE to avoid OpenFoodFacts generic junk
            for ing_canon in MANUAL_OVERRIDE[canonical]:
                ing_id = name_to_id.get(ing_canon)
                if not ing_id:
                    ing_doc = await Ingredient.find_one({"canonical_name": ing_canon})
                    if ing_doc:
                        ing_id = ing_doc.id
                        name_to_id[ing_canon] = ing_id
                    else:
                        from app.db.models import new_id, IngredientFlags, NutritionInfo, Provenance
                        ing_doc = Ingredient(
                            canonical_name=ing_canon,
                            aliases=get_aliases(ing_canon),
                            flags=IngredientFlags(),
                            nutrition=NutritionInfo(),
                            provenance=Provenance(source_dataset="AUTO_GENERATED")
                        )
                        await ing_doc.insert()
                        ing_id = ing_doc.id
                        name_to_id[ing_canon] = ing_id
                        
                food_ingredients.append(FoodIngredientEntry(
                    ingredient_id=ing_id,
                    ingredient_name=ing_canon,
                    source_dataset="MANUAL_OVERRIDE",
                    confidence=1.0
                ))

        category_raw = str(row.get("food_group", "")).lower()
        if category_raw == "nan": category_raw = ""
        
        cuisine = None
        if any(k in category_raw for k in ["south indian", "karnataka", "tamil", "kerala", "andhra"]):
            cuisine = "South Indian"
        elif any(k in category_raw for k in ["north indian", "punjabi", "gujarati", "rajasthani"]):
            cuisine = "North Indian"
        elif "indian" in category_raw:
            cuisine = "Indian"
            
        is_decomposable = len(food_ingredients) > 0
        
        food = Food(
            canonical_name=canonical,
            aliases=get_aliases(canonical),
            cuisine=cuisine,
            category=category_raw if category_raw else None,
            ingredients=food_ingredients,
            is_decomposable=is_decomposable,
            nutrition=nutrition,
            is_vegetarian=True,
            provenance=Provenance(source_dataset="INDB", source_id=str(row.get("id", "")))
        )
        
        existing_food = await Food.find_one({"canonical_name": canonical})
        if existing_food:
            food.id = existing_food.id
            await food.replace()
        else:
            await food.insert()
            
    # Generate Semantic Embeddings (Task 1)
    print("Generating semantic embeddings...")
    model = SentenceTransformer("all-MiniLM-L6-v2")
    
    foods = await Food.find_all().to_list()
    for food in foods:
        # Example format: Food Name. South Indian cuisine. Contains rice, urad dal, potato, oil. Breakfast.
        parts = []
        parts.append(food.canonical_name.title() + ".")
        if food.cuisine:
            parts.append(f"{food.cuisine} cuisine.")
        if food.ingredients:
            ing_names = [fi.ingredient_name for fi in food.ingredients]
            parts.append(f"Contains {', '.join(ing_names)}.")
        if food.category:
            parts.append(f"{food.category.title()}.")
            
        embedding_text = " ".join(parts)
        embedding_vector = model.encode(embedding_text).tolist()
        
        emb_doc = FoodEmbedding(
            food_id=food.id,
            food_name=food.canonical_name,
            embedding=embedding_vector,
            embedding_text=embedding_text,
            embedding_model="all-MiniLM-L6-v2"
        )
        
        existing_emb = await FoodEmbedding.find_one(FoodEmbedding.food_id == food.id)
        if existing_emb:
            emb_doc.id = existing_emb.id
            await emb_doc.replace()
        else:
            await emb_doc.insert()
            
async def main() -> None:
    import sys
    sys.path.insert(0, str(BACKEND_ROOT))

    from app.core.config import get_settings
    from app.db.models import (
        User, Ingredient, Food, FoodEmbedding,
        MealLog, SymptomLog, ContextLog, MedicineLog, IngredientEvidence,
        AIRecommendation, ChatSession, ChatMessage,
    )

    settings = get_settings()
    client = AsyncIOMotorClient(settings.mongodb_url)
    db = client[settings.mongodb_db_name]
    await init_beanie(database=db, document_models=[
        User, Ingredient, Food, FoodEmbedding,
        MealLog, SymptomLog, ContextLog, MedicineLog, IngredientEvidence,
        AIRecommendation, ChatSession, ChatMessage,
    ])

    print("=" * 60)
    print("INDB Ingestion Pipeline (Pandas / Idempotent / Real Embeddings)")
    print("=" * 60)

    await ingest_all()

    write_merge_log()
    client.close()
    print("\n✓ Ingestion complete.")

if __name__ == "__main__":
    asyncio.run(main())
