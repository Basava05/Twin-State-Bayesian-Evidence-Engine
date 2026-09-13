"""
Food service — text search, detail retrieval, and semantic similarity.
All deterministic — no LLM.
"""
from __future__ import annotations
from typing import Optional
from app.db.models import Food, FoodEmbedding, Provenance, FoodIngredientEntry
from app.embeddings.search import get_vector_search_provider, SimilarFood
import httpx
from app.core.logging import get_logger

logger = get_logger(__name__)

# ── Backend-level alias resolution ────────────────────────────────────────────
# This runs BEFORE any DB query. When a user types "Mosaranna", we translate
# it to "curd rice" and query the DB for "curd rice". The raw input is preserved
# in MealLog.food_name_raw.
REGIONAL_ALIASES: dict[str, str] = {}  # alias → canonical name (reverse map)
_ALIAS_GROUPS: dict[str, list[str]] = {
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
    "khichdi": ["khichri", "kitchdi", "kichadi"],
    "pongal": ["ven pongal"],
    "chapati": ["chapathi", "roti", "phulka"],
    "paratha": ["parotta", "parota"],
    "vada": ["medu vada", "vadai"],
    "uttapam": ["uthappam", "utthapam"],
    "puri": ["poori"],
    "dal makhani": ["dal makhni"],
    "chole": ["chana masala", "chhole"],
    "paneer butter masala": ["paneer makhani", "butter paneer"],
    "aloo gobi": ["aloo gobhi"],
    "chicken 65": ["chicken sixty five"],
    "chicken biryani": ["chicken dum biryani"],
    "mutton biryani": ["gosht biryani"],
    "egg biryani": ["anda biryani"],
}

# Build the reverse map: alias → canonical
for canonical, aliases in _ALIAS_GROUPS.items():
    for alias in aliases:
        REGIONAL_ALIASES[alias.lower().strip()] = canonical

# ── Manual ingredient overrides for core dishes ──────────────────────────────
# These are the ground truth ingredients. If a food matches one of these,
# we use this list instead of whatever was ingested (which may be wrong).
MANUAL_INGREDIENTS: dict[str, list[str]] = {
    "idli": ["rice", "urad dal"],
    "dosa": ["rice", "urad dal"],
    "masala dosa": ["rice", "urad dal", "potato", "mustard seeds", "onion"],
    "vada": ["urad dal", "green chilli", "ginger", "curry leaves", "oil"],
    "sambar": ["toor dal", "tamarind", "tomato", "onion", "sambar powder", "mustard seeds", "vegetables"],
    "rasam": ["tomato", "tamarind", "black pepper", "cumin", "garlic", "coriander leaves"],
    "curd rice": ["rice", "curd", "mustard seeds", "curry leaves", "ginger", "green chilli"],
    "upma": ["semolina", "onion", "green chilli", "mustard seeds", "urad dal", "curry leaves", "oil"],
    "poha": ["flattened rice", "onion", "peanut", "mustard seeds", "curry leaves", "turmeric", "lemon"],
    "pongal": ["rice", "moong dal", "black pepper", "cumin", "ghee", "cashew", "ginger"],
    "uttapam": ["rice", "urad dal", "onion", "tomato", "green chilli"],
    "chapati": ["wheat flour"],
    "paratha": ["wheat flour", "ghee"],
    "puri": ["wheat flour", "oil"],
    "aloo paratha": ["wheat flour", "potato", "ghee", "green chilli", "coriander leaves", "spices"],
    "dal tadka": ["toor dal", "onion", "tomato", "ghee", "cumin", "garlic", "turmeric"],
    "dal makhani": ["urad dal", "rajma", "butter", "cream", "tomato", "garam masala"],
    "rajma": ["rajma", "onion", "tomato", "garam masala", "oil"],
    "chole": ["chickpeas", "onion", "tomato", "chole masala", "oil"],
    "palak paneer": ["spinach", "paneer", "onion", "tomato", "garam masala", "garlic", "cream"],
    "paneer butter masala": ["paneer", "tomato", "onion", "butter", "cream", "cashew", "garam masala"],
    "butter chicken": ["chicken", "tomato", "butter", "cream", "cashew", "garam masala"],
    "chicken biryani": ["rice", "chicken", "onion", "curd", "garam masala", "saffron", "ghee", "spices"],
    "biryani": ["rice", "chicken", "onion", "curd", "garam masala", "spices"],
    "mutton biryani": ["rice", "mutton", "onion", "curd", "garam masala", "ghee", "spices"],
    "egg biryani": ["rice", "egg", "onion", "curd", "garam masala", "spices"],
    "chicken 65": ["chicken", "corn flour", "rice flour", "ginger garlic paste", "red chilli powder", "curry leaves", "oil"],
    "chicken tikka masala": ["chicken", "curd", "tomato", "onion", "cream", "garam masala"],
    "fish curry": ["fish", "onion", "tomato", "tamarind", "mustard seeds", "coconut", "spices"],
    "egg curry": ["egg", "onion", "tomato", "garam masala", "oil", "spices"],
    "khichdi": ["rice", "moong dal", "turmeric", "ghee", "cumin"],
    "rajma chawal": ["rajma", "rice", "onion", "tomato", "garam masala"],
    "chole bhature": ["chickpeas", "onion", "tomato", "chole masala", "wheat flour", "oil", "curd"],
    "pav bhaji": ["potato", "tomato", "onion", "peas", "capsicum", "pav bhaji masala", "butter", "bread"],
    "pani puri": ["wheat flour", "potato", "chickpeas", "tamarind", "mint leaves", "coriander leaves", "spices"],
    "dhokla": ["gram flour", "curd", "lemon", "mustard seeds", "green chilli", "oil"],
    "gulab jamun": ["milk powder", "all purpose flour", "ghee", "sugar", "cardamom", "rose water"],
    "gajar ka halwa": ["carrot", "milk", "sugar", "ghee", "cashew", "almond", "cardamom"],
    "rasgulla": ["milk", "sugar", "cardamom", "rose water"],
    "kheer": ["rice", "milk", "sugar", "cardamom", "cashew", "almond", "raisin"],
    "aloo gobi": ["potato", "cauliflower", "onion", "tomato", "turmeric", "cumin", "oil"],
    "baingan bharta": ["eggplant", "onion", "tomato", "green chilli", "mustard oil", "garlic"],
    "bhindi masala": ["okra", "onion", "tomato", "turmeric", "red chilli powder", "oil"],
    "matar paneer": ["paneer", "peas", "onion", "tomato", "garam masala", "cream"],
    "aloo matar": ["potato", "peas", "onion", "tomato", "cumin", "turmeric", "oil"],
    "jeera rice": ["rice", "cumin", "ghee"],
    "lemon rice": ["rice", "lemon", "peanut", "mustard seeds", "curry leaves", "turmeric", "oil"],
    "tamarind rice": ["rice", "tamarind", "peanut", "sesame seeds", "curry leaves", "oil"],
    "tomato rice": ["rice", "tomato", "onion", "mustard seeds", "curry leaves", "oil"],
    "coconut rice": ["rice", "coconut", "mustard seeds", "curry leaves", "urad dal", "oil"],
    "pulao": ["rice", "mixed vegetables", "ghee", "cumin", "bay leaf"],
    "fried rice": ["rice", "mixed vegetables", "soy sauce", "oil"],
    "naan": ["refined flour", "curd", "butter"],
    "garlic naan": ["refined flour", "garlic", "butter", "curd"],
    "roti": ["wheat flour"],
    "tandoori chicken": ["chicken", "curd", "ginger garlic paste", "red chilli powder", "lemon"],
    "chicken korma": ["chicken", "curd", "cashew", "onion", "cream", "garam masala"],
    "mutton rogan josh": ["mutton", "curd", "ginger", "fennel powder", "red chilli powder", "oil"],
    "keema": ["minced meat", "onion", "tomato", "peas", "garam masala", "oil"],
}

# ── Manual nutrition overrides for core dishes (per 100g) ────────────────────
# Prevents UI from showing "0" for common un-scanned foods.
MANUAL_NUTRITION: dict[str, dict[str, float]] = {
    "idli": {"calories_kcal": 105, "protein_g": 3, "fat_g": 0.5, "carbs_g": 22, "fibre_g": 2},
    "dosa": {"calories_kcal": 168, "protein_g": 3.9, "fat_g": 3.7, "carbs_g": 29, "fibre_g": 0.9},
    "masala dosa": {"calories_kcal": 180, "protein_g": 4, "fat_g": 5, "carbs_g": 30, "fibre_g": 2.5},
    "vada": {"calories_kcal": 297, "protein_g": 9.5, "fat_g": 11, "carbs_g": 40, "fibre_g": 5},
    "sambar": {"calories_kcal": 130, "protein_g": 5, "fat_g": 3.5, "carbs_g": 20, "fibre_g": 6},
    "rasam": {"calories_kcal": 40, "protein_g": 1.5, "fat_g": 1, "carbs_g": 6, "fibre_g": 1},
    "curd rice": {"calories_kcal": 120, "protein_g": 3, "fat_g": 3, "carbs_g": 20, "fibre_g": 1},
    "upma": {"calories_kcal": 150, "protein_g": 4, "fat_g": 4, "carbs_g": 25, "fibre_g": 2},
    "poha": {"calories_kcal": 130, "protein_g": 2.5, "fat_g": 4, "carbs_g": 22, "fibre_g": 1.5},
    "pongal": {"calories_kcal": 170, "protein_g": 5, "fat_g": 6, "carbs_g": 24, "fibre_g": 2.5},
    "chapati": {"calories_kcal": 297, "protein_g": 10, "fat_g": 3, "carbs_g": 60, "fibre_g": 10},
    "paratha": {"calories_kcal": 330, "protein_g": 8, "fat_g": 12, "carbs_g": 48, "fibre_g": 6},
    "aloo paratha": {"calories_kcal": 280, "protein_g": 6, "fat_g": 10, "carbs_g": 42, "fibre_g": 5},
    "dal tadka": {"calories_kcal": 120, "protein_g": 6, "fat_g": 4, "carbs_g": 16, "fibre_g": 5},
    "dal makhani": {"calories_kcal": 280, "protein_g": 9, "fat_g": 15, "carbs_g": 27, "fibre_g": 8},
    "rajma": {"calories_kcal": 140, "protein_g": 6, "fat_g": 5, "carbs_g": 18, "fibre_g": 6},
    "chole": {"calories_kcal": 150, "protein_g": 6, "fat_g": 6, "carbs_g": 20, "fibre_g": 5},
    "palak paneer": {"calories_kcal": 230, "protein_g": 10, "fat_g": 18, "carbs_g": 7, "fibre_g": 3},
    "paneer butter masala": {"calories_kcal": 290, "protein_g": 10, "fat_g": 22, "carbs_g": 12, "fibre_g": 2},
    "butter chicken": {"calories_kcal": 250, "protein_g": 14, "fat_g": 18, "carbs_g": 8, "fibre_g": 1},
    "chicken biryani": {"calories_kcal": 220, "protein_g": 12, "fat_g": 8, "carbs_g": 26, "fibre_g": 1},
    "mutton biryani": {"calories_kcal": 250, "protein_g": 14, "fat_g": 10, "carbs_g": 26, "fibre_g": 1},
}
def resolve_alias(food_name: str) -> tuple[str, str | None]:
    """
    Resolve a food name through the alias map.
    Returns (canonical_name, original_alias_or_None).
    """
    normalised = food_name.strip().lower()
    if normalised in REGIONAL_ALIASES:
        canonical = REGIONAL_ALIASES[normalised]
        return canonical, food_name  # Return the original as the alias
    return normalised, None


class FoodService:

    async def search(self, query: str, limit: int = 10) -> list[dict]:
        """
        Autocomplete search:
        1. Try prefix match (starts with)
        2. Fallback to $text search (full words)
        3. Fallback to substring match (contains)
        """
        import re
        safe_query = re.escape(query)

        # 1. Prefix match (best for autocomplete typing)
        results = await Food.find(
            {"$or": [
                {"canonical_name": {"$regex": f"^{safe_query}", "$options": "i"}},
                {"aliases": {"$regex": f"^{safe_query}", "$options": "i"}},
            ]}
        ).limit(limit).to_list()

        # 2. Text index match
        if not results:
            results = await Food.find(
                {"$text": {"$search": query}}
            ).limit(limit).to_list()

        # 3. Substring match fallback
        if not results:
            results = await Food.find(
                {"$or": [
                    {"canonical_name": {"$regex": safe_query, "$options": "i"}},
                    {"aliases": {"$regex": safe_query, "$options": "i"}},
                ]}
            ).limit(limit).to_list()

        response = []
        for f in results:
            canonical_lower = f.canonical_name.lower()
            
            nut_dict = f.nutrition.model_dump(exclude_none=True) if f.nutrition else {}
            if not nut_dict and canonical_lower in MANUAL_NUTRITION:
                nut_dict = MANUAL_NUTRITION[canonical_lower]
                
            ing_list = [i.model_dump() for i in f.ingredients] if f.ingredients else []
            if not ing_list and canonical_lower in MANUAL_INGREDIENTS:
                ing_list = [{"ingredient_name": i} for i in MANUAL_INGREDIENTS[canonical_lower]]
                
            response.append({
                "id": f.id,
                "canonical_name": f.canonical_name,
                "aliases": f.aliases[:3],
                "cuisine": f.cuisine,
                "decomposition_status": f.decomposition_status,
                "image_url": f.image_url,
                "nutrition": nut_dict,
                "ingredients": ing_list,
            })

        if len(response) < limit:
            existing_names = {r["canonical_name"].lower() for r in response}
            lower_query = query.lower()
            
            for canonical, ings in MANUAL_INGREDIENTS.items():
                if len(response) >= limit:
                    break
                    
                if canonical in existing_names:
                    continue
                    
                match = False
                if lower_query in canonical:
                    match = True
                else:
                    for alias, target in REGIONAL_ALIASES.items():
                        if target == canonical and lower_query in alias:
                            match = True
                            break
                            
                if match:
                    aliases = [a for a, t in REGIONAL_ALIASES.items() if t == canonical]
                    response.append({
                        "id": f"manual_{canonical.replace(' ', '_')}",
                        "canonical_name": canonical.title(),
                        "aliases": aliases[:3],
                        "cuisine": "Indian",
                        "decomposition_status": "complete",
                        "image_url": None,
                        "nutrition": MANUAL_NUTRITION.get(canonical, {}),
                        "ingredients": [{"ingredient_name": i} for i in ings],
                    })
                    
        return response

    async def get_similar(self, food_id: str, top_k: int = 5) -> list[dict]:
        """
        Find similar foods using vector similarity on ingredient-profile embeddings.
        Returns foods sorted by similarity score descending.
        """
        emb_doc = await FoodEmbedding.find_one(FoodEmbedding.food_id == food_id)
        if not emb_doc:
            logger.info("no_embedding_for_food", food_id=food_id)
            return []

        searcher = get_vector_search_provider()
        similar: list[SimilarFood] = await searcher.search(
            query_embedding=emb_doc.embedding,
            top_k=top_k + 1,  # +1 because results include the food itself
        )

        # Filter out the food itself
        similar = [s for s in similar if s.food_id != food_id][:top_k]

        return [
            {"food_id": s.food_id, "food_name": s.food_name, "similarity_score": s.similarity_score}
            for s in similar
        ]

    async def resolve_food_ingredients(self, food_name: str, user_id: str) -> Optional[Food]:
        """
        Master resolution pipeline:
        1. Resolve alias (e.g., "Mosaranna" → "curd rice")
        2. Check exact canonical name in DB (case-insensitive)
        3. Check alias field in DB
        4. If food found but has NO ingredients → apply manual override
        5. If food NOT found → try OpenFoodFacts API
        6. If all fails → return None (caller decides what to do)
        """
        import httpx
        from app.db.models import Provenance, FoodIngredientEntry, new_id

        # Step 1: Alias resolution
        canonical_name, was_alias = resolve_alias(food_name)
        logger.info("food_resolution_start", raw=food_name, canonical=canonical_name, was_alias=was_alias is not None)

        # Step 2: Exact canonical name match (case-insensitive)
        food = await Food.find_one({"canonical_name": {"$regex": f"^{canonical_name}$", "$options": "i"}})

        # Step 3: Alias match in DB if not found
        if not food:
            food = await Food.find_one({"aliases": {"$regex": f"^{canonical_name}$", "$options": "i"}})
        
        # Also try the original name if alias resolution changed it
        if not food and was_alias:
            food = await Food.find_one({"canonical_name": {"$regex": f"^{food_name}$", "$options": "i"}})
            if not food:
                food = await Food.find_one({"aliases": {"$regex": f"^{food_name}$", "$options": "i"}})

        # Step 4: If food found but has no ingredients, try manual override
        if food and not food.ingredients:
            override_key = food.canonical_name.lower().strip()
            if override_key in MANUAL_INGREDIENTS:
                from app.db.models import Ingredient, IngredientFlags, NutritionInfo
                ingredients = []
                for ing_name in MANUAL_INGREDIENTS[override_key]:
                    ing = await Ingredient.find_one({"canonical_name": {"$regex": f"^{ing_name}$", "$options": "i"}})
                    if not ing:
                        ing = Ingredient(
                            canonical_name=ing_name,
                            aliases=get_aliases(ing_name),
                            flags=IngredientFlags(),
                            nutrition=NutritionInfo(),
                            provenance=Provenance(source_dataset="MANUAL_OVERRIDE")
                        )
                        await ing.insert()
                    
                    ingredients.append(FoodIngredientEntry(
                        ingredient_id=ing.id,
                        ingredient_name=ing_name,
                        source_dataset="MANUAL_OVERRIDE",
                        confidence=1.0
                    ))
                    
                food.ingredients = ingredients
                food.is_decomposable = True
                food.decomposition_status = "full"
                if override_key in MANUAL_NUTRITION:
                    food.nutrition = NutritionInfo(**MANUAL_NUTRITION[override_key])
                await food.replace()
                logger.info("food_manual_override_applied", food=food.canonical_name, ingredients=len(food.ingredients))
                return food

        # If food exists and has ingredients, return it
        if food and food.ingredients:
            return food

        # Step 4b: Food found in DB but no ingredients AND no manual override — try OpenFoodFacts
        # Step 5: Food NOT found at all — also try OpenFoodFacts, then manual override for the raw name
        
        # Check manual override for the canonical name even if food doesn't exist in DB yet
        lookup_key = canonical_name.lower().strip()
        if lookup_key in MANUAL_INGREDIENTS:
            if not food:
                food = Food(
                    canonical_name=canonical_name,
                    aliases=[was_alias] if was_alias else [],
                    is_verified=True,
                    is_decomposable=True,
                    decomposition_status="full",
                    provenance=Provenance(source_dataset="MANUAL_OVERRIDE")
                )
                
            from app.db.models import Ingredient, IngredientFlags, NutritionInfo
            ingredients = []
            for ing_name in MANUAL_INGREDIENTS[lookup_key]:
                ing = await Ingredient.find_one({"canonical_name": {"$regex": f"^{ing_name}$", "$options": "i"}})
                if not ing:
                    ing = Ingredient(
                        canonical_name=ing_name,
                        aliases=[],
                        flags=IngredientFlags(),
                        nutrition=NutritionInfo(),
                        provenance=Provenance(source_dataset="MANUAL_OVERRIDE")
                    )
                    await ing.insert()
                
                ingredients.append(FoodIngredientEntry(
                    ingredient_id=ing.id,
                    ingredient_name=ing_name,
                    source_dataset="MANUAL_OVERRIDE",
                    confidence=1.0
                ))
                
            food.ingredients = ingredients
            food.is_decomposable = True
            if lookup_key in MANUAL_NUTRITION:
                food.nutrition = NutritionInfo(**MANUAL_NUTRITION[lookup_key])
            if getattr(food, "id", None) and await Food.find_one(Food.id == food.id):
                await food.replace()
            else:
                await food.insert()
            logger.info("food_created_from_override", food=canonical_name)
            return food

        # Step 6: OpenFoodFacts API call (last resort for known packaged foods)
        api_url = f"https://in.openfoodfacts.org/cgi/search.pl?search_terms={food_name}&search_simple=1&action=process&json=1"
        try:
            async with httpx.AsyncClient() as client:
                response = await client.get(api_url, timeout=5.0)
                if response.status_code == 200:
                    data = response.json()
                    products = data.get("products", [])
                    if products:
                        for product in products:
                            ingredients_text = product.get("ingredients_text_en") or product.get("ingredients_text")
                            if ingredients_text:
                                parts = [p.strip() for p in ingredients_text.split(",") if p.strip()]
                                
                                if not food:
                                    food = Food(
                                        canonical_name=canonical_name,
                                        aliases=[was_alias] if was_alias else [],
                                        is_verified=False,
                                        is_decomposable=True,
                                        provenance=Provenance(source_dataset="OpenFoodFacts")
                                    )
                                else:
                                    food.is_decomposable = True
                                
                                from app.db.models import Ingredient, IngredientFlags, NutritionInfo
                                ingredients = []
                                for part in parts:
                                    ing = await Ingredient.find_one({"canonical_name": {"$regex": f"^{part}$", "$options": "i"}})
                                    if not ing:
                                        ing = Ingredient(
                                            canonical_name=part,
                                            aliases=get_aliases(part),
                                            flags=IngredientFlags(),
                                            nutrition=NutritionInfo(),
                                            provenance=Provenance(source_dataset="OpenFoodFacts")
                                        )
                                        await ing.insert()
                                        
                                    ingredients.append(FoodIngredientEntry(
                                        ingredient_id=ing.id,
                                        ingredient_name=part,
                                        source_dataset="OpenFoodFacts"
                                    ))
                                
                                food.ingredients = ingredients
                                
                                if getattr(food, "id", None) and await Food.find_one(Food.id == food.id):
                                    await food.replace()
                                else:
                                    await food.insert()
                                return food
        except Exception as e:
            logger.error("openfoodfacts_api_error", error=str(e), food_name=food_name)
            
        # 7. If all fails but food exists, return it anyway (it'll just have no ingredients)
        if food:
            return food
            
        return None

