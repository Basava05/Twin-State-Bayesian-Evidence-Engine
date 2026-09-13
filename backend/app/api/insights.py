"""Insights router — dashboard metrics and trends."""
from fastapi import APIRouter, Depends
from app.core.dependencies import get_current_user
from app.db.models import User
from app.services.insights_service import InsightsService

router = APIRouter()


@router.get("/dashboard")
async def get_dashboard(current_user: User = Depends(get_current_user)):
    """
    Dashboard metrics: today's meals, symptoms, context summary,
    top cautionary ingredients, recent recommendations.
    All computed from DB — no LLM involved.
    """
    service = InsightsService()
    return await service.get_dashboard(user_id=current_user.id)


@router.get("/trends")
async def get_trends(
    days: int = 30,
    current_user: User = Depends(get_current_user),
):
    """Reaction frequency trends, safe vs caution ingredient lists."""
    service = InsightsService()
    return await service.get_trends(user_id=current_user.id, days=days)
