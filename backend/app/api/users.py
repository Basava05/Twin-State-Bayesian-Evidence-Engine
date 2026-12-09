"""
Users router — user profile endpoints.
"""
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import Response
import json
from pydantic import BaseModel
from typing import Optional, Any
from app.core.dependencies import get_current_user
from app.db.models import (
    AIRecommendation,
    ChatMessage,
    ChatSession,
    ContextLog,
    ExerciseLog,
    IngredientEvidence,
    MealLog,
    MedicineLog,
    SleepLog,
    StressLog,
    SymptomLog,
    User,
    WaterLog,
)

router = APIRouter()

# Keep export and deletion in sync. Only documents owned by a user belong here;
# the shared food, ingredient, and embedding catalogs are not account records.
_USER_DATA_COLLECTIONS = (
    ("meal_logs", MealLog),
    ("symptom_logs", SymptomLog),
    ("context_logs", ContextLog),
    ("sleep_logs", SleepLog),
    ("stress_logs", StressLog),
    ("water_logs", WaterLog),
    ("exercise_logs", ExerciseLog),
    ("medicine_logs", MedicineLog),
    ("ingredient_evidences", IngredientEvidence),
    ("chat_messages", ChatMessage),
    ("chat_sessions", ChatSession),
    ("ai_recommendations", AIRecommendation),
)


class UserProfileUpdate(BaseModel):
    full_name: Optional[str] = None
    email: Optional[str] = None
    profile: Optional[dict[str, Any]] = None


@router.get("/me")
async def get_current_user_profile(user: User = Depends(get_current_user)):
    # Don't return hashed password
    return {
        "id": user.id,
        "email": user.email,
        "full_name": user.full_name,
        "profile": user.profile,
        "is_admin": user.is_admin,
    }


@router.put("/me")
async def update_current_user_profile(
    body: UserProfileUpdate, user: User = Depends(get_current_user)
):
    if body.full_name:
        user.full_name = body.full_name
    if body.email:
        # Check if new email is already taken
        if body.email != user.email:
            existing = await User.find_one(User.email == body.email)
            if existing:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="Email already in use."
                )
        user.email = body.email
    if body.profile is not None:
        user.profile = body.profile

    await user.save()
    
    return {
        "id": user.id,
        "email": user.email,
        "full_name": user.full_name,
        "profile": user.profile,
        "is_admin": user.is_admin,
    }


@router.get("/export")
async def export_user_data(user: User = Depends(get_current_user)):
    """Fetch all user data and return as a downloadable JSON file."""
    owner = {"user_id": user.id}
    export_data = {
        "user_profile": {
            "id": user.id,
            "email": user.email,
            "full_name": user.full_name,
            "profile": user.profile,
            "created_at": user.created_at.isoformat() if user.created_at else None,
        }
    }
    for key, document in _USER_DATA_COLLECTIONS:
        owned_records = await document.find(owner).to_list()
        export_data[key] = [record.model_dump(mode="json") for record in owned_records]

    return Response(
        content=json.dumps(export_data, indent=4, default=str),
        media_type="application/json",
        headers={
            "Content-Disposition": 'attachment; filename="my_data.json"',
            "Cache-Control": "no-store",
        },
    )


@router.delete("/delete-account")
async def delete_user_account(user: User = Depends(get_current_user)):
    """Delete account-owned documents and then the account itself."""
    owner = {"user_id": user.id}
    for _, document in _USER_DATA_COLLECTIONS:
        await document.find(owner).delete()

    await user.delete()
    return {"message": "Your account and its stored records have been deleted."}
