"""Food router — search, detail, similar foods."""
from fastapi import APIRouter, Depends, Query
from app.core.dependencies import get_current_user
from app.db.models import User, Food
from app.services.food_service import FoodService

router = APIRouter()


@router.get("/search")
async def search_food(
    q: str = Query(..., min_length=1),
    limit: int = Query(10, ge=1, le=50),
    current_user: User = Depends(get_current_user),
):
    """
    Text search across food canonical names and aliases.
    Uses MongoDB text index — no LLM involved.
    """
    service = FoodService()
    results = await service.search(query=q, limit=limit)
    return {"results": results}


@router.get("/{food_id}")
async def get_food_detail(food_id: str, current_user: User = Depends(get_current_user)):
    """Food detail — name, ingredients, nutrition, decomposition status."""
    food = await Food.find_one(Food.id == food_id)
    if not food:
        from fastapi import HTTPException, status
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Food not found.")
        
    if not food.ingredients:
        service = FoodService()
        updated_food = await service.resolve_food_ingredients(food.canonical_name, current_user.id)
        if updated_food:
            food = updated_food
            
    return food.model_dump()


@router.get("/{food_id}/similar")
async def get_similar_foods(
    food_id: str,
    top_k: int = Query(5, ge=1, le=20),
    current_user: User = Depends(get_current_user),
):
    """Semantic similarity search — returns top_k foods most similar by ingredient profile."""
    service = FoodService()
    similar = await service.get_similar(food_id=food_id, top_k=top_k)
    return {"similar": similar}
