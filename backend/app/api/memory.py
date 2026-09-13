"""Memory router — paginated history retrieval."""
from fastapi import APIRouter, Depends, Query
from app.core.dependencies import get_current_user
from app.db.models import User, MealLog, SymptomLog, IngredientEvidence

router = APIRouter()


@router.get("/meals")
async def get_meal_history(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    current_user: User = Depends(get_current_user),
):
    skip = (page - 1) * page_size
    meals = await MealLog.find(
        MealLog.user_id == current_user.id
    ).sort(-MealLog.logged_at).skip(skip).limit(page_size).to_list()

    total = await MealLog.find(MealLog.user_id == current_user.id).count()
    return {"meals": [m.model_dump() for m in meals], "total": total, "page": page}


@router.get("/symptoms")
async def get_symptom_history(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    current_user: User = Depends(get_current_user),
):
    skip = (page - 1) * page_size
    symptoms = await SymptomLog.find(
        SymptomLog.user_id == current_user.id
    ).sort(-SymptomLog.logged_at).skip(skip).limit(page_size).to_list()

    total = await SymptomLog.find(SymptomLog.user_id == current_user.id).count()
    return {"symptoms": [s.model_dump() for s in symptoms], "total": total, "page": page}


@router.get("/ingredients")
async def get_ingredient_evidence_summary(current_user: User = Depends(get_current_user)):
    """
    All ingredient evidence records for this user.
    Sorted by reaction_count descending — most reactive ingredients first.
    """
    records = await IngredientEvidence.find(
        IngredientEvidence.user_id == current_user.id
    ).sort(-IngredientEvidence.reaction_count).to_list()
    return {"evidence": [r.model_dump() for r in records]}
