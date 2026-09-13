"""
Users router — user profile endpoints.
"""
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import JSONResponse, Response
import json
from pydantic import BaseModel
from typing import Optional, Any
from app.core.dependencies import get_current_user
from app.db.models import (
    User, MealLog, SymptomLog, SleepLog, StressLog, WaterLog, ExerciseLog, IngredientEvidence
)

router = APIRouter()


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
    user_id = user.id
    
    meal_logs = await MealLog.find(MealLog.user_id == user_id).to_list()
    symptom_logs = await SymptomLog.find(SymptomLog.user_id == user_id).to_list()
    sleep_logs = await SleepLog.find(SleepLog.user_id == user_id).to_list()
    stress_logs = await StressLog.find(StressLog.user_id == user_id).to_list()
    water_logs = await WaterLog.find(WaterLog.user_id == user_id).to_list()
    exercise_logs = await ExerciseLog.find(ExerciseLog.user_id == user_id).to_list()
    evidences = await IngredientEvidence.find(IngredientEvidence.user_id == user_id).to_list()
    
    export_data = {
        "user_profile": {
            "id": user.id,
            "email": user.email,
            "full_name": user.full_name,
            "profile": user.profile,
            "created_at": user.created_at.isoformat() if hasattr(user, "created_at") else None,
        },
        "meal_logs": [log.model_dump(mode="json") for log in meal_logs],
        "symptom_logs": [log.model_dump(mode="json") for log in symptom_logs],
        "sleep_logs": [log.model_dump(mode="json") for log in sleep_logs],
        "stress_logs": [log.model_dump(mode="json") for log in stress_logs],
        "water_logs": [log.model_dump(mode="json") for log in water_logs],
        "exercise_logs": [log.model_dump(mode="json") for log in exercise_logs],
        "ingredient_evidences": [log.model_dump(mode="json") for log in evidences],
    }
    
    headers = {
        "Content-Disposition": 'attachment; filename="my_data.json"'
    }
    
    formatted_json = json.dumps(export_data, indent=4, default=str)
    return Response(content=formatted_json, media_type="application/json", headers=headers)


@router.delete("/delete-account")
async def delete_user_account(user: User = Depends(get_current_user)):
    """Delete all documents belonging to the user across all collections."""
    user_id = user.id
    
    await MealLog.find(MealLog.user_id == user_id).delete()
    await SymptomLog.find(SymptomLog.user_id == user_id).delete()
    await SleepLog.find(SleepLog.user_id == user_id).delete()
    await StressLog.find(StressLog.user_id == user_id).delete()
    await WaterLog.find(WaterLog.user_id == user_id).delete()
    await ExerciseLog.find(ExerciseLog.user_id == user_id).delete()
    await IngredientEvidence.find(IngredientEvidence.user_id == user_id).delete()
    
    # Finally, delete the user document itself
    await user.delete()
    
    return {"message": "Your account and all associated data have been permanently deleted."}
