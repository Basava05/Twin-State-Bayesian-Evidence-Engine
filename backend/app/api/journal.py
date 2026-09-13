"""Journal router — meal, symptom, context, medicine logging."""
from fastapi import APIRouter, Depends, status
from pydantic import BaseModel
from datetime import datetime
from typing import Optional
from app.core.dependencies import get_current_user
from app.db.models import User, MealLog, SymptomLog, ContextLog, MedicineLog, LogSource, MealType, SleepLog, StressLog, WaterLog, ExerciseLog
from app.services.journal_service import JournalService

router = APIRouter()


class LogMealRequest(BaseModel):
    food_name: str
    meal_type: MealType
    portion_description: Optional[str] = None
    logged_at: datetime
    notes: Optional[str] = None
    raw_input: Optional[str] = None
    source: LogSource = LogSource.manual


class LogSymptomRequest(BaseModel):
    symptom_name: str
    severity: int   # 1–4
    onset_description: Optional[str] = None
    onset_delay_minutes: Optional[int] = None
    linked_meal_ids: list[str] = []
    logged_at: datetime
    notes: Optional[str] = None
    source: LogSource = LogSource.manual


class LogContextRequest(BaseModel):
    logged_at: datetime
    sleep_hours: Optional[float] = None
    sleep_quality: Optional[int] = None
    stress_level: Optional[int] = None
    water_ml: Optional[int] = None
    exercise_minutes: Optional[int] = None
    exercise_type: Optional[str] = None
    mood_score: Optional[int] = None
    notes: Optional[str] = None


class LogSleepRequest(BaseModel):
    date: datetime
    hours_slept: float
    quality_score: int

class LogStressRequest(BaseModel):
    date: datetime
    stress_level: int
    notes: Optional[str] = None

class LogWaterRequest(BaseModel):
    date: datetime
    glasses_consumed: int

class LogExerciseRequest(BaseModel):
    date: datetime
    type: str
    duration_minutes: int


class VoiceExtractRequest(BaseModel):
    """Raw voice/text input → AI extracts structured data."""
    raw_text: str
    logged_at: datetime


@router.post("/meal", status_code=status.HTTP_201_CREATED)
async def log_meal(body: LogMealRequest, current_user: User = Depends(get_current_user)):
    service = JournalService()
    meal = await service.log_meal(user_id=current_user.id, data=body)
    return {"id": meal.id, "status": "logged"}


@router.post("/symptom", status_code=status.HTTP_201_CREATED)
async def log_symptom(body: LogSymptomRequest, current_user: User = Depends(get_current_user)):
    service = JournalService()
    symptom = await service.log_symptom(user_id=current_user.id, data=body)
    # After logging a symptom, update twin-state evidence for linked meals
    if symptom.linked_meal_ids:
        await service.update_evidence_for_symptom(user_id=current_user.id, symptom=symptom)
    return {"id": symptom.id, "status": "logged", "is_red_flag": symptom.is_red_flag}



from datetime import timezone, timedelta

def get_day_bounds(dt):
    # Ensure UTC to avoid tzinfo mismatch if dt is naive
    if not dt.tzinfo:
        dt = dt.replace(tzinfo=timezone.utc)
    start = dt.replace(hour=0, minute=0, second=0, microsecond=0)
    end = start + timedelta(days=1, microseconds=-1)
    return start, end

@router.post("/context", status_code=status.HTTP_201_CREATED)
async def log_context(body: LogContextRequest, current_user: User = Depends(get_current_user)):
    start, end = get_day_bounds(body.logged_at)
    existing = await ContextLog.find_one(
        ContextLog.user_id == current_user.id,
        ContextLog.logged_at >= start,
        ContextLog.logged_at <= end
    )
    if existing:
        update_data = body.model_dump(exclude_unset=True)
        for k, v in update_data.items():
            setattr(existing, k, v)
        await existing.save()
        return {"id": existing.id, "status": "updated"}
        
    log = ContextLog(user_id=current_user.id, **body.model_dump())
    await log.insert()
    return {"id": log.id, "status": "logged"}


@router.post("/sleep", status_code=status.HTTP_201_CREATED)
async def log_sleep(body: LogSleepRequest, current_user: User = Depends(get_current_user)):
    start, end = get_day_bounds(body.date)
    existing = await SleepLog.find_one(
        SleepLog.user_id == current_user.id,
        SleepLog.date >= start,
        SleepLog.date <= end
    )
    if existing:
        existing.hours_slept = body.hours_slept
        existing.quality_score = body.quality_score
        await existing.save()
        return {"id": existing.id, "status": "updated"}

    log = SleepLog(user_id=current_user.id, **body.model_dump())
    await log.insert()
    return {"id": log.id, "status": "logged"}


@router.post("/stress", status_code=status.HTTP_201_CREATED)
async def log_stress(body: LogStressRequest, current_user: User = Depends(get_current_user)):
    start, end = get_day_bounds(body.date)
    existing = await StressLog.find_one(
        StressLog.user_id == current_user.id,
        StressLog.date >= start,
        StressLog.date <= end
    )
    if existing:
        existing.stress_level = body.stress_level
        existing.notes = body.notes
        await existing.save()
        return {"id": existing.id, "status": "updated"}

    log = StressLog(user_id=current_user.id, **body.model_dump())
    await log.insert()
    return {"id": log.id, "status": "logged"}


@router.post("/water", status_code=status.HTTP_201_CREATED)
async def log_water(body: LogWaterRequest, current_user: User = Depends(get_current_user)):
    start, end = get_day_bounds(body.date)
    existing = await WaterLog.find_one(
        WaterLog.user_id == current_user.id,
        WaterLog.date >= start,
        WaterLog.date <= end
    )
    if existing:
        existing.glasses_consumed = body.glasses_consumed
        await existing.save()
        return {"id": existing.id, "status": "updated"}

    log = WaterLog(user_id=current_user.id, **body.model_dump())
    await log.insert()
    return {"id": log.id, "status": "logged"}


@router.post("/exercise", status_code=status.HTTP_201_CREATED)
async def log_exercise(body: LogExerciseRequest, current_user: User = Depends(get_current_user)):
    start, end = get_day_bounds(body.date)
    existing = await ExerciseLog.find_one(
        ExerciseLog.user_id == current_user.id,
        ExerciseLog.date >= start,
        ExerciseLog.date <= end
    )
    if existing:
        existing.type = body.type
        existing.duration_minutes = body.duration_minutes
        await existing.save()
        return {"id": existing.id, "status": "updated"}

    log = ExerciseLog(user_id=current_user.id, **body.model_dump())
    await log.insert()
    return {"id": log.id, "status": "logged"}


@router.post("/extract", status_code=status.HTTP_200_OK)
async def extract_from_voice(body: VoiceExtractRequest, current_user: User = Depends(get_current_user)):
    """
    AI-powered extraction from free text/voice input.
    Returns structured data for the user to confirm before saving.
    """
    service = JournalService()
    extracted = await service.extract_from_text(raw_text=body.raw_text, logged_at=body.logged_at)
    return extracted


@router.get("/meals")
async def get_meals(current_user: User = Depends(get_current_user)):
    meals = await MealLog.find(MealLog.user_id == current_user.id).sort(-MealLog.logged_at).to_list()
    return meals

@router.put("/meals/{meal_id}")
async def update_meal(meal_id: str, body: LogMealRequest, current_user: User = Depends(get_current_user)):
    meal = await MealLog.get(meal_id)
    if not meal or meal.user_id != current_user.id:
        from fastapi import HTTPException
        raise HTTPException(status_code=404, detail="Meal not found")
    
    meal.food_name_raw = body.food_name
    meal.meal_type = body.meal_type
    meal.portion_description = body.portion_description
    meal.logged_at = body.logged_at
    meal.notes = body.notes
    
    await meal.save()
    return {"id": meal.id, "status": "updated"}

@router.delete("/meals/{meal_id}")
async def delete_meal(meal_id: str, current_user: User = Depends(get_current_user)):
    meal = await MealLog.get(meal_id)
    if not meal or meal.user_id != current_user.id:
        from fastapi import HTTPException
        raise HTTPException(status_code=404, detail="Meal not found")
    
    await meal.delete()
    return {"id": meal_id, "status": "deleted"}

@router.get("/symptoms")
async def get_symptoms(current_user: User = Depends(get_current_user)):
    symptoms = await SymptomLog.find(SymptomLog.user_id == current_user.id).sort(-SymptomLog.logged_at).to_list()
    return symptoms

@router.put("/symptoms/{symptom_id}")
async def update_symptom(symptom_id: str, body: LogSymptomRequest, current_user: User = Depends(get_current_user)):
    symptom = await SymptomLog.get(symptom_id)
    if not symptom or symptom.user_id != current_user.id:
        from fastapi import HTTPException
        raise HTTPException(status_code=404, detail="Symptom not found")
    
    symptom.symptom_name = body.symptom_name
    symptom.severity = body.severity
    symptom.onset_description = body.onset_description
    symptom.onset_delay_minutes = body.onset_delay_minutes
    symptom.logged_at = body.logged_at
    symptom.notes = body.notes
    
    await symptom.save()
    return {"id": symptom.id, "status": "updated"}

@router.delete("/symptoms/{symptom_id}")
async def delete_symptom(symptom_id: str, current_user: User = Depends(get_current_user)):
    symptom = await SymptomLog.get(symptom_id)
    if not symptom or symptom.user_id != current_user.id:
        from fastapi import HTTPException
        raise HTTPException(status_code=404, detail="Symptom not found")
    
    await symptom.delete()
    return {"id": symptom_id, "status": "deleted"}
