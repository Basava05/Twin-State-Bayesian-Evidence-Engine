"""
Insights service — dashboard metrics and trend analysis.
All deterministic — no LLM.
"""
from __future__ import annotations
from datetime import datetime, timezone, timedelta
from app.db.models import (
    MealLog, SymptomLog, ContextLog, IngredientEvidence, AIRecommendation
)
from app.evidence.engine import compute_evidence
from app.core.logging import get_logger

logger = get_logger(__name__)


COMMON_STAPLES = {
    "salt", "oil", "water", "sugar", "spices", "rice", "onion", "wheat flour", "ghee"
}

def filter_ubiquitous_ingredients(ingredients: list[dict]) -> list[dict]:
    """
    Returns the same list without filtering, as ubiquitous ingredients 
    are now visually marked in the UI rather than dropped.
    """
    return ingredients

class InsightsService:

    async def get_dashboard(self, user_id: str) -> dict:
        """
        Dashboard data — answers "How am I today?"
        Everything computed from DB, nothing fabricated.
        """
        now = datetime.now(timezone.utc)
        # Fetch the last 24 hours to avoid UTC timezone boundary issues
        # where local morning meals (e.g., 12 AM - 5 AM IST) fall into the previous UTC day.
        today_start = now - timedelta(hours=24)

        # Today's meals
        today_meals = await MealLog.find(
            MealLog.user_id == user_id,
            MealLog.logged_at >= today_start,
        ).sort(-MealLog.logged_at).to_list()

        # Today's symptoms
        today_symptoms = await SymptomLog.find(
            SymptomLog.user_id == user_id,
            SymptomLog.logged_at >= today_start,
        ).sort(-SymptomLog.logged_at).to_list()

        # Today's context
        today_context = await ContextLog.find_one(
            ContextLog.user_id == user_id,
            ContextLog.logged_at >= today_start,
        )

        # Compute baseline symptom rate and total meals for lift and prevalence
        all_meals = await MealLog.find(MealLog.user_id == user_id).to_list()
        all_symptoms = await SymptomLog.find(SymptomLog.user_id == user_id).to_list()
        
        logged_days = set()
        symptom_days = set()
        
        for m in all_meals:
            logged_days.add(m.logged_at.date())
        for s in all_symptoms:
            logged_days.add(s.logged_at.date())
            symptom_days.add(s.logged_at.date())
            
        total_logged_days = len(logged_days)
        total_symptom_days = len(symptom_days)
        total_meals = len(all_meals)
        
        baseline_rate = (total_symptom_days / total_logged_days) if total_logged_days > 0 else 0

        # Ingredient evidence — top caution ingredients
        all_evidence = await IngredientEvidence.find(
            IngredientEvidence.user_id == user_id
        ).to_list()

        # Calculate prevalences to determine dynamic ubiquitous threshold
        prevalences = []
        if total_meals > 0:
            for ev in all_evidence:
                prevalences.append(ev.exposure_count / total_meals)
        
        import statistics
        ubiquitous_threshold = 1.0 # default if no data
        if prevalences:
            med_prev = statistics.median(prevalences)
            std_prev = statistics.stdev(prevalences) if len(prevalences) > 1 else 0
            ubiquitous_threshold = med_prev + (2 * std_prev)
            # If variance is 0 or very small, use 1.5x median as fallback
            if std_prev < 0.01 and med_prev > 0:
                ubiquitous_threshold = med_prev * 1.5

        caution_ingredients = []
        safe_ingredients = []
        insufficient_data = []

        for ev in all_evidence:
            if ev.exposure_count < 3:
                insufficient_data.append({
                    "ingredient_name": ev.ingredient_name,
                    "exposure_count": ev.exposure_count,
                    "reaction_count": ev.reaction_count
                })
                continue
            record = compute_evidence(
                exposure_count=ev.exposure_count,
                reaction_count=ev.reaction_count,
                no_reaction_count=ev.no_reaction_count,
                ingredient_id=ev.ingredient_id,
                ingredient_name=ev.ingredient_name,
                avg_severity=ev.avg_severity,
                last_exposure_at=ev.last_exposure_at,
            )
            if record.posterior_mean is not None:
                prevalence = ev.exposure_count / total_meals if total_meals > 0 else 0
                lift = (record.posterior_mean / baseline_rate) if baseline_rate > 0 else 1.0
                is_ubiquitous = prevalence > ubiquitous_threshold
                warning_str = "high-frequency ingredient — confidence may be limited by low exposure variance" if is_ubiquitous else None

                if record.posterior_mean >= 0.5:
                    caution_ingredients.append({
                        "ingredient_name": ev.ingredient_name,
                        "reaction_rate": round(record.posterior_mean, 2),
                        "ci_lower": round(record.ci_lower, 2) if record.ci_lower else None,
                        "ci_upper": round(record.ci_upper, 2) if record.ci_upper else None,
                        "exposure_count": ev.exposure_count,
                        "lift": round(lift, 2),
                        "prevalence": round(prevalence, 2),
                        "is_ubiquitous": is_ubiquitous,
                        "warning_str": warning_str
                    })
                elif record.reaction_count == 0 and ev.exposure_count >= 5:
                    safe_ingredients.append({
                        "ingredient_name": ev.ingredient_name,
                        "exposure_count": ev.exposure_count,
                    })

        logging_density = 1.0
        if total_logged_days > 0:
            first_log_date = min(logged_days)
            total_calendar_days = (now.date() - first_log_date).days + 1
            if total_calendar_days > 0:
                logging_density = total_logged_days / total_calendar_days

        data_warning = None
        if logging_density < 0.5 or baseline_rate > 0.7:
            caution_ingredients.sort(
                key=lambda x: (x["ci_lower"] if x["ci_lower"] is not None else 0), 
                reverse=True
            )
            data_warning = "Warning: Sparse Data Baseline — you've logged fewer than half the days in this period (or almost exclusively logged sick days), so these scores may not reflect your true patterns. Try logging meals even on days you feel fine."
        else:
            caution_ingredients.sort(
                key=lambda x: (x["ci_lower"] if x["ci_lower"] is not None else 0) * x["lift"], 
                reverse=True
            )

        caution_ingredients = filter_ubiquitous_ingredients(caution_ingredients)

        # Recent recommendations
        recent_recs = await AIRecommendation.find(
            AIRecommendation.user_id == user_id
        ).sort(-AIRecommendation.created_at).limit(3).to_list()

        # Digestive score — simple heuristic:
        # Start at 100, subtract per symptom severity today
        digestive_score = 100
        for s in today_symptoms:
            digestive_score -= s.severity * 10
        digestive_score = max(0, digestive_score)

        # Fetch resolved foods for meals
        food_ids = [m.food_id for m in today_meals if m.food_id]
        from app.db.models import Food
        from beanie.operators import In
        resolved_foods = {}
        if food_ids:
            foods = await Food.find(In(Food.id, food_ids)).to_list()
            resolved_foods = {f.id: f for f in foods}

        return {
            "today": {
                "date": now.date().isoformat(),
                "meals_count": len(today_meals),
                "symptoms_count": len(today_symptoms),
                "digestive_score": digestive_score,
                "water_ml": today_context.water_ml if today_context else None,
                "sleep_hours": today_context.sleep_hours if today_context else None,
                "mood_score": today_context.mood_score if today_context else None,
                "meals": [
                    {
                        "id": m.id,
                        "food_name_raw": m.food_name_raw,
                        "food_name_resolved": resolved_foods[m.food_id].canonical_name if m.food_id and m.food_id in resolved_foods else None,
                        "decomposition_status": resolved_foods[m.food_id].decomposition_status if m.food_id and m.food_id in resolved_foods else "unknown",
                        "meal_type": m.meal_type,
                        "logged_at": m.logged_at.replace(tzinfo=timezone.utc).isoformat().replace("+00:00", "Z"),
                    }
                    for m in today_meals
                ],
                "symptoms": [
                    {
                        "id": s.id,
                        "symptom_name": s.symptom_name,
                        "severity": s.severity,
                        "logged_at": s.logged_at.replace(tzinfo=timezone.utc).isoformat().replace("+00:00", "Z"),
                    }
                    for s in today_symptoms
                ],
            },
            "insights": {
                "caution_ingredients": caution_ingredients[:5],
                "safe_ingredients": safe_ingredients[:5],
                "insufficient_data": insufficient_data[:5],
                "total_evidence_records": len(all_evidence),
                "total_logged_days": total_logged_days,
                "data_warning": data_warning,
            },
            "recent_recommendations": [
                {
                    "id": r.id,
                    "food_name": r.food_name,
                    "type": r.recommendation_type,
                    "created_at": r.created_at.replace(tzinfo=timezone.utc).isoformat().replace("+00:00", "Z"),
                }
                for r in recent_recs
            ],
        }

    async def get_trends(self, user_id: str, days: int = 30) -> dict:
        """Reaction frequency trends over the last N days."""
        since = datetime.now(timezone.utc) - timedelta(days=days)

        symptoms = await SymptomLog.find(
            SymptomLog.user_id == user_id,
            SymptomLog.logged_at >= since,
        ).sort(+SymptomLog.logged_at).to_list()

        # Group by day
        by_day: dict[str, int] = {}
        for s in symptoms:
            day = s.logged_at.date().isoformat()
            by_day[day] = by_day.get(day, 0) + 1

        # Most common symptoms
        symptom_counts: dict[str, int] = {}
        for s in symptoms:
            symptom_counts[s.symptom_name] = symptom_counts.get(s.symptom_name, 0) + 1

        top_symptoms = sorted(symptom_counts.items(), key=lambda x: x[1], reverse=True)[:5]

        return {
            "period_days": days,
            "symptom_days": by_day,
            "total_symptom_events": len(symptoms),
            "top_symptoms": [{"name": n, "count": c} for n, c in top_symptoms],
        }
