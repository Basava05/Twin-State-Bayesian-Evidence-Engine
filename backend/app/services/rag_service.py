"""
RAG Service — the full recommendation pipeline.

Pipeline (every chat message goes through this):
  Step 1: Extract food/symptom entities from user message (LLM)
  Step 2: Decompose food → ingredients (deterministic, knowledge graph)
  Step 3: Retrieve ingredient evidence records (deterministic, MongoDB)
  Step 4: Retrieve similar past meals (deterministic, vector search)
  Step 5: Retrieve linked symptom logs (deterministic, MongoDB)
  Step 6: Construct evidence context (deterministic)
  Step 7: LLM generates natural language explanation (LLM — language only)
  Step 8: Save recommendation + chat message with evidence snapshot

The LLM is called TWICE — once for extraction, once for explanation.
It never touches the statistical calculations.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from app.db.models import (
    Food, IngredientEvidence, MealLog, SymptomLog,
    AIRecommendation, ChatSession, ChatMessage, RecommendationType
)
from app.embeddings.search import get_vector_search_provider
from app.evidence.engine import (
    compute_evidence, generate_recommendation_text,
    is_red_flag_symptom, EvidenceRecord
)
from app.llm.factory import get_llm_provider
from app.core.logging import get_logger

logger = get_logger(__name__)

PROMPTS_DIR = Path(__file__).parent.parent / "prompts"


class RAGService:

    async def chat(self, user_id: str, message: str, session_id: Optional[str] = None) -> dict:
        """
        Full RAG pipeline. Returns a dict ready to send to the frontend.
        """
        # ── Step 0: Ingredient-learning flow (user provides ingredients for an unknown food) ──
        if session_id:
            prev_messages = await ChatMessage.find(
                ChatMessage.session_id == session_id,
                ChatMessage.user_id == user_id,
                ChatMessage.role == "assistant",
            ).sort(-ChatMessage.created_at).limit(1).to_list()
            
            if prev_messages and prev_messages[0].evidence and prev_messages[0].evidence.get("unknown_food"):
                # The user is providing ingredients for an unknown food
                missing_foods = prev_messages[0].evidence.get("missing_foods", [])
                if missing_foods:
                    # Parse the ingredient list from the user's message
                    raw_ingredients = [
                        part.strip().lower() 
                        for part in message.replace(" and ", ",").replace(";", ",").split(",") 
                        if part.strip()
                    ]
                    
                    if raw_ingredients:
                        from app.db.models import FoodIngredientEntry, Provenance
                        for food_name in missing_foods:
                            # Find or create the food
                            food = await Food.find_one({"canonical_name": {"$regex": f"^{food_name}$", "$options": "i"}})
                            if food:
                                from app.db.models import Ingredient, IngredientFlags, NutritionInfo
                                new_ingredients = []
                                for ing_name in raw_ingredients:
                                    ing = await Ingredient.find_one({"canonical_name": {"$regex": f"^{ing_name}$", "$options": "i"}})
                                    if not ing:
                                        ing = Ingredient(
                                            canonical_name=ing_name,
                                            aliases=get_aliases(ing_name) if 'get_aliases' in globals() else [],
                                            flags=IngredientFlags(),
                                            nutrition=NutritionInfo(),
                                            provenance=Provenance(source_dataset="USER_PROVIDED")
                                        )
                                        await ing.insert()
                                        
                                    new_ingredients.append(FoodIngredientEntry(
                                        ingredient_id=ing.id,
                                        ingredient_name=ing_name,
                                        source_dataset="USER_PROVIDED",
                                        confidence=0.8
                                    ))
                                
                                food.ingredients = new_ingredients
                                food.is_decomposable = True
                                await food.replace()
                                logger.info("ingredients_learned_from_user", food=food_name, count=len(raw_ingredients))
                        
                        session = await self._get_or_create_session(user_id, session_id, message)
                        user_msg = ChatMessage(session_id=session.id, user_id=user_id, role="user", content=message)
                        await user_msg.insert()
                        
                        ing_list = ", ".join(raw_ingredients)
                        response_text = (
                            f"Thank you! I've saved the ingredients for {', '.join(missing_foods)}: {ing_list}. "
                            f"I'll use this information to track your responses going forward. "
                            f"Log this food again next time you eat it, and note any symptoms afterward — "
                            f"I'll start building your personal evidence."
                        )
                        assistant_msg = ChatMessage(
                            session_id=session.id, user_id=user_id, role="assistant",
                            content=response_text, evidence={"ingredients_learned": True}
                        )
                        await assistant_msg.insert()
                        
                        return {
                            "session_id": session.id,
                            "message_id": assistant_msg.id,
                            "recommendation_type": "insufficient_data",
                            "response": response_text,
                            "evidence": {"ingredients_learned": True},
                        }

        llm = get_llm_provider()

        # ── Step 1: Entity extraction ─────────────────────────────────────────
        extraction_system = (PROMPTS_DIR / "extraction_v1.txt").read_text()
        extraction_prompt = f"Extract food and symptom entities from:\n{message}"

        extracted = {}
        try:
            extracted = await llm.extract_json(extraction_prompt, system=extraction_system)
        except (ValueError, Exception) as e:
            logger.warning("extraction_failed", error=str(e))

        mentioned_foods = [m.get("food_name", "") for m in extracted.get("meals", []) if m.get("food_name")]
        mentioned_symptoms = [s.get("symptom_name", "") for s in extracted.get("symptoms", []) if s.get("symptom_name")]

        # ── Regex fallback: if LLM extraction returned nothing, try pattern matching ──
        if not mentioned_foods and not mentioned_symptoms:
            import re
            # Common question patterns about food
            food_patterns = [
                r"(?:can\s+i\s+eat|is\s+|should\s+i\s+(?:eat|have|try)|what\s+about|tell\s+me\s+about|how\s+(?:is|about))\s+(.+?)(?:\?|$|for\s+me)",
                r"(?:had|ate|eaten|having)\s+(.+?)(?:\s+(?:for|at|in|this|today|yesterday)|$|\?|\.)",
                r"^(.+?)(?:\s+(?:safe|ok|okay|good|bad)\s*(?:for\s+me)?)\s*\??$",
            ]
            msg_lower = message.strip().lower()
            for pattern in food_patterns:
                match = re.search(pattern, msg_lower, re.IGNORECASE)
                if match:
                    food_name = match.group(1).strip().rstrip("?.,! ")
                    if food_name and len(food_name) > 1:
                        mentioned_foods = [food_name]
                        logger.info("regex_fallback_extracted", food=food_name)
                        break

        if not mentioned_foods and not mentioned_symptoms:
            session = await self._get_or_create_session(user_id, session_id, message)
            
            user_msg = ChatMessage(session_id=session.id, user_id=user_id, role="user", content=message)
            await user_msg.insert()
            
            # Build a contextual response using the user's history instead of a generic fallback
            recent_meals = await MealLog.find(
                MealLog.user_id == user_id
            ).sort(-MealLog.logged_at).limit(5).to_list()
            
            recent_symptoms = await SymptomLog.find(
                SymptomLog.user_id == user_id
            ).sort(-SymptomLog.logged_at).limit(5).to_list()
            
            context_parts = []
            if recent_meals:
                meal_names = [m.food_name_raw for m in recent_meals[:3]]
                context_parts.append(f"Your recent meals include: {', '.join(meal_names)}.")
            if recent_symptoms:
                sym_info = [f"{s.symptom_name} (severity {s.severity}/4)" for s in recent_symptoms[:3]]
                context_parts.append(f"Your recent symptoms: {', '.join(sym_info)}.")
            
            if context_parts:
                history_summary = " ".join(context_parts)
                fallback_msg = (
                    f"I wasn't able to identify a specific food or symptom in your message. "
                    f"{history_summary} "
                    f"You can ask me about a specific food (e.g., 'Can I eat idli?') "
                    f"or tell me about symptoms you're experiencing."
                )
            else:
                fallback_msg = (
                    "I wasn't able to identify a specific food or symptom in your message. "
                    "Try asking about a specific food (e.g., 'Can I eat idli?') "
                    "or tell me about symptoms you're experiencing."
                )
            
            assistant_msg = ChatMessage(
                session_id=session.id, 
                user_id=user_id,
                role="assistant", 
                content=fallback_msg,
                evidence={}
            )
            await assistant_msg.insert()

            return {
                "session_id": session.id,
                "message_id": assistant_msg.id,
                "recommendation_type": "insufficient_data",
                "response": fallback_msg,
                "evidence": {},
            }

        # ── Red-flag check ────────────────────────────────────────────────────
        for sym in mentioned_symptoms:
            is_flag, reason = is_red_flag_symptom(sym)
            if is_flag:
                return await self._red_flag_response(
                    user_id=user_id, session_id=session_id,
                    message=message, symptom=sym
                )

        # ── Step 2: Decompose mentioned foods → ingredients ───────────────────
        evidence_records: list[EvidenceRecord] = []
        foods_checked: list[dict] = []
        co_occurrence_warnings: list[str] = []
        limitations: list[str] = []

        from app.services.food_service import FoodService
        food_service = FoodService()

        resolved_foods = []
        missing_foods = []
        
        for food_name in mentioned_foods:
            food = await food_service.resolve_food_ingredients(food_name, user_id)
            if food:
                resolved_foods.append(food)
            else:
                missing_foods.append(food_name)

        # Move foods with no ingredients to missing_foods
        valid_resolved = []
        for food in resolved_foods:
            if not food.ingredients:
                missing_foods.append(food.canonical_name)
            else:
                valid_resolved.append(food)
        
        resolved_foods = valid_resolved

        # If everything they asked for is missing (or has no ingredients), intercept to ask for ingredients
        if not resolved_foods and missing_foods:
            # FIX 2: Journal Lookup for Unknown Foods
            from beanie.operators import In
            past_logs = await MealLog.find(
                MealLog.user_id == user_id,
                In(MealLog.food_name_raw, missing_foods)
            ).sort(-MealLog.logged_at).to_list()

            if past_logs:
                dates = [log.logged_at.strftime("%Y-%m-%d") for log in past_logs[:2]]
                dates_str = ", ".join(dates)
                missing_str = ", ".join(missing_foods)
                fallback_msg = f"I see you have logged {missing_str} before (on {dates_str}), but I don't have its ingredients in my database. To provide evidence-based advice, please list the ingredients you typically consume in it. Once you do, I can analyze your personal responses."
            else:
                fallback_msg = f"I don't have {', '.join(missing_foods)} in my verified database. To help you track your response, please list the ingredients you consumed."
            
            session = await self._get_or_create_session(user_id, session_id, message)
            
            user_msg = ChatMessage(session_id=session.id, user_id=user_id, role="user", content=message)
            await user_msg.insert()
            
            assistant_msg = ChatMessage(
                session_id=session.id, 
                user_id=user_id,
                role="assistant", 
                content=fallback_msg,
                evidence={"unknown_food": True, "missing_foods": missing_foods}
            )
            await assistant_msg.insert()

            return {
                "session_id": session.id,
                "message_id": assistant_msg.id,
                "recommendation_type": "insufficient_data",
                "response": fallback_msg,
                "evidence": {"unknown_food": True, "missing_foods": missing_foods},
            }

        if missing_foods:
            limitations.append(f"I don't have {', '.join(missing_foods)} in my database, so they were excluded from the analysis.")

        processed_ingredient_ids = set()

        for food in resolved_foods:
            if not getattr(food, "is_decomposable", True):
                limitations.append(
                    f"Ingredient decomposition for '{food.canonical_name}' is not available. "
                    f"Evidence cannot be assessed at the ingredient level."
                )
            else:

                foods_checked.append({"food_id": food.id, "name": food.canonical_name})

                for fi in food.ingredients:
                    if fi.ingredient_id in processed_ingredient_ids:
                        continue
                    processed_ingredient_ids.add(fi.ingredient_id)

                    ev_doc = await IngredientEvidence.find_one(
                        IngredientEvidence.user_id == user_id,
                        IngredientEvidence.ingredient_id == fi.ingredient_id,
                    )

                    if ev_doc:
                        record = compute_evidence(
                            exposure_count=ev_doc.exposure_count,
                            reaction_count=ev_doc.reaction_count,
                            no_reaction_count=ev_doc.no_reaction_count,
                            ingredient_id=fi.ingredient_id,
                            ingredient_name=fi.ingredient_name,
                            avg_severity=ev_doc.avg_severity,
                            onset_delays_minutes=ev_doc.onset_delays_minutes,
                            last_exposure_at=ev_doc.last_exposure_at,
                            last_reaction_at=ev_doc.last_reaction_at,
                            co_occurring_ingredient_ids=ev_doc.co_occurring_ingredient_ids,
                            co_occurring_ingredient_names=ev_doc.co_occurring_ingredient_names,
                        )
                        evidence_records.append(record)

                        if record.has_co_occurrence_warning and hasattr(ev_doc, 'co_occurring_counts'):
                            for idx, c_id in enumerate(ev_doc.co_occurring_ingredient_ids[:5]):  # check top 5
                                c_name = ev_doc.co_occurring_ingredient_names[idx]
                                pair_count = ev_doc.co_occurring_counts.get(c_id, 0)
                                if pair_count > 0:
                                    c_ev_doc = await IngredientEvidence.find_one(
                                        IngredientEvidence.user_id == user_id,
                                        IngredientEvidence.ingredient_id == c_id,
                                    )
                                    if c_ev_doc:
                                        rate = pair_count / min(ev_doc.exposure_count, c_ev_doc.exposure_count)
                                        if rate >= 0.8:
                                            co_occurrence_warnings.append(f"'{fi.ingredient_name}' almost always appears alongside {c_name} in your logs, so its individual effect cannot be cleanly separated.")
                                        elif rate >= 0.4:
                                            co_occurrence_warnings.append(f"'{fi.ingredient_name}' frequently appears alongside {c_name} in your logs, so its individual effect cannot be cleanly separated.")
                                        elif rate >= 0.15:
                                            co_occurrence_warnings.append(f"'{fi.ingredient_name}' occasionally appears alongside {c_name} in your logs, so its individual effect cannot be cleanly separated.")

        combo_food_name = ", ".join([f.canonical_name for f in resolved_foods]) if resolved_foods else "this meal"

        # ── Step 4: Similar past meals (vector search) ────────────────────────
        similar_meals: list[dict] = []
        if resolved_foods:
            from app.db.models import FoodEmbedding
            emb_doc = await FoodEmbedding.find_one(FoodEmbedding.food_id == resolved_foods[0].id)
            if emb_doc:
                searcher = get_vector_search_provider()
                similar = await searcher.search(emb_doc.embedding, top_k=5)
                for s in similar:
                    similar_meals.append({"food_id": s.food_id, "food_name": s.food_name, "score": s.similarity_score})

        # ── Step 5: Retrieve past symptom logs for this user ──────────────────
        recent_symptoms = await SymptomLog.find(
            SymptomLog.user_id == user_id
        ).sort(-SymptomLog.logged_at).limit(10).to_list()

        # ── Step 6: Determine recommendation type (deterministic) ─────────────
        has_insufficient_data = len(evidence_records) == 0
        rec_type_str = generate_recommendation_text(
            food_name=combo_food_name,
            evidence_records=evidence_records,
            has_insufficient_data=has_insufficient_data,
        )
        rec_type = RecommendationType(rec_type_str)

        # ── Step 6.5: Sparse Logging Check ────────────────────────────────────
        all_meals = await MealLog.find(MealLog.user_id == user_id).to_list()
        all_symptoms = await SymptomLog.find(SymptomLog.user_id == user_id).to_list()
        
        logged_days = set()
        for m in all_meals:
            logged_days.add(m.logged_at.date())
        for s in all_symptoms:
            logged_days.add(s.logged_at.date())
            
        total_logged_days = len(logged_days)
        if total_logged_days > 0:
            from datetime import datetime, timezone
            now = datetime.now(timezone.utc)
            first_log_date = min(logged_days)
            total_calendar_days = (now.date() - first_log_date).days + 1
            if total_calendar_days > 0:
                logging_density = total_logged_days / total_calendar_days
                if logging_density < 0.5:
                    limitations.append("Warning: Sparse Data Baseline — you've logged fewer than half the days in this period, so these scores may not reflect your true patterns. Try logging meals even on days you feel fine.")

        # ── Step 7: Build evidence context for LLM ────────────────────────────
        evidence_context = {
            "food_queried": combo_food_name,
            "food_found_in_db": len(resolved_foods) > 0,
            "recommendation_type": rec_type_str,
            "evidence_records": [r.to_explanation_dict() for r in evidence_records],
            "similar_foods": similar_meals[:3],
            "recent_symptoms": [
                {"symptom": s.symptom_name, "severity": s.severity, "logged_at": s.logged_at.isoformat()}
                for s in recent_symptoms[:5]
            ],
            "co_occurrence_warnings": co_occurrence_warnings,
            "limitations": limitations,
        }

        # ── Step 8: LLM generates natural language explanation ─────────────────
        reasoning_system = (PROMPTS_DIR / "reasoning_v1.txt").read_text()
        reasoning_prompt = f"""
User asked: {message}

Evidence context (retrieved from the user's personal history — do not invent anything beyond this):
{json.dumps(evidence_context, indent=2, default=str)}

Generate a recommendation response following the system instructions.
"""
        ai_text = ""
        try:
            ai_response = await llm.complete(reasoning_prompt, system=reasoning_system)
            ai_text = ai_response.content
        except Exception as e:
            logger.error("llm_reasoning_failed", error=str(e))
            # Build a deterministic response from the evidence data directly —
            # no LLM needed, no misleading "overloaded" message.
            food_names = ", ".join(mentioned_foods) if mentioned_foods else "this food"
            
            rec_type_formatted = rec_type_str.replace("_", " ")
            ai_text = f"Here is what your personal food log shows for {food_names}:\n\n"
            ai_text += f"Status: {rec_type_formatted}\n\n"
            
            if evidence_context.get("evidence_records"):
                for record in evidence_context["evidence_records"]:
                    ing_name = record.get("ingredient_name", "Unknown")
                    rate = record.get("reaction_rate", 0)
                    exposures = record.get("exposure_count", 0)
                    ci = record.get("credible_interval_95", {})
                    ci_str = ""
                    if ci:
                        ci_str = f" (95% CI: {ci.get('lower', '?')}-{ci.get('upper', '?')})"
                    ai_text += f"- {ing_name}: {rate}% reaction rate over {exposures} exposures{ci_str}\n"
            else:
                ai_text += "You have no logged history for this food yet. Try logging it next time you eat it, and note any symptoms afterward.\n"
            
            if evidence_context.get("limitations"):
                ai_text += "\nLimitations:\n"
                for lim in evidence_context["limitations"]:
                    ai_text += f"- {lim}\n"
                    
            if evidence_context.get("co_occurrence_warnings"):
                ai_text += "\nNote:\n"
                for warn in evidence_context["co_occurrence_warnings"]:
                    ai_text += f"- {warn}\n"

        # ── Step 9: Persist recommendation + chat messages ────────────────────
        session = await self._get_or_create_session(user_id, session_id, message)

        rec = AIRecommendation(
            user_id=user_id,
            query_text=message,
            food_id=resolved_foods[0].id if resolved_foods else None,
            food_name=combo_food_name,
            recommendation_type=rec_type,
            recommendation_text=ai_text,
            evidence_snapshot=evidence_context,
            llm_provider=llm.provider_name,
            llm_model=llm.model_name,
            prompt_version="reasoning_v1",
        )
        await rec.insert()

        user_msg = ChatMessage(
            session_id=session.id, user_id=user_id, role="user", content=message
        )
        await user_msg.insert()

        assistant_msg = ChatMessage(
            session_id=session.id,
            user_id=user_id,
            role="assistant",
            content=ai_text,
            recommendation_id=rec.id,
            evidence=evidence_context,
        )
        await assistant_msg.insert()

        return {
            "session_id": session.id,
            "message_id": assistant_msg.id,
            "recommendation_type": rec_type_str,
            "response": ai_text,
            "evidence": evidence_context,
        }

    async def _get_or_create_session(
        self, user_id: str, session_id: Optional[str], first_message: str
    ) -> ChatSession:
        if session_id:
            session = await ChatSession.find_one(
                ChatSession.id == session_id,
                ChatSession.user_id == user_id,
            )
            if session:
                return session

        session = ChatSession(
            user_id=user_id,
            title=first_message[:80] + ("..." if len(first_message) > 80 else ""),
        )
        await session.insert()
        return session

    async def _red_flag_response(
        self, user_id: str, session_id: Optional[str],
        message: str, symptom: str
    ) -> dict:
        """
        Red-flag path: bypass food correlation entirely.
        Return a 'see a doctor' message with no evidence analysis.
        """
        session = await self._get_or_create_session(user_id, session_id, message)

        response_text = (
            f"I've noted that you mentioned '{symptom}'. "
            f"This type of symptom warrants medical attention rather than food pattern analysis. "
            f"Please consult a doctor or visit a healthcare facility. "
            f"I've logged this entry for your records, but I'm not the right tool for this situation."
        )

        user_msg = ChatMessage(session_id=session.id, user_id=user_id, role="user", content=message)
        await user_msg.insert()
        assistant_msg = ChatMessage(
            session_id=session.id, user_id=user_id,
            role="assistant", content=response_text,
            evidence={"red_flag": True, "symptom": symptom}
        )
        await assistant_msg.insert()

        return {
            "session_id": session.id,
            "message_id": assistant_msg.id,
            "recommendation_type": "red_flag",
            "response": response_text,
            "evidence": {"red_flag": True, "symptom": symptom},
        }
