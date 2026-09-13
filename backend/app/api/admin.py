"""
Admin router — statistics and user management.
"""
from fastapi import APIRouter, Depends, HTTPException, status
from app.core.dependencies import get_current_user
from app.db.models import User, MealLog, SymptomLog

router = APIRouter()


async def get_admin_user(user: User = Depends(get_current_user)):
    if not user.is_admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin privileges required."
        )
    return user


@router.get("/stats")
async def get_admin_stats(admin: User = Depends(get_admin_user)):
    total_users = await User.count()
    total_meals = await MealLog.count()
    total_symptoms = await SymptomLog.count()
    
    return {
        "total_users": total_users,
        "total_meals": total_meals,
        "total_symptoms": total_symptoms,
        "system_health": "Healthy",
    }


@router.get("/users")
async def list_users(admin: User = Depends(get_admin_user)):
    users = await User.find_all().to_list()
    return [
        {
            "id": u.id,
            "email": u.email,
            "full_name": u.full_name,
            "is_admin": u.is_admin,
            "created_at": u.created_at,
        }
        for u in users
    ]
