"""Orchestrate chat explanations without changing the Bayesian evidence engine."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import TypedDict

from langchain_core.prompts import PromptTemplate
from langchain_core.runnables import RunnableLambda
from langgraph.graph import END, START, StateGraph
from langgraph.runtime import Runtime
from langsmith import tracing_context

from app.core.logging import get_logger
from app.llm.base import LLMProvider

logger = get_logger(__name__)
_REASONING_SYSTEM = Path(__file__).resolve().parents[1] / "prompts" / "reasoning_v1.txt"
_REASONING_PROMPT = PromptTemplate.from_template(
    "\nUser asked: {message}\n\n"
    "Evidence context (retrieved from the user's personal history — "
    "do not invent anything beyond this):\n"
    "{evidence_json}\n\n"
    "Generate a recommendation response following the system instructions.\n"
)


class ExplanationState(TypedDict, total=False):
    message: str
    evidence: dict
    food_names: str
    response: str


@dataclass(frozen=True)
class ExplanationContext:
    provider: LLMProvider


def _entry_route(state: ExplanationState) -> str:
    evidence = state["evidence"]
    if evidence["recommendation_type"] == "insufficient_data" or not evidence["evidence_records"]:
        return "fallback"
    return "generate"


async def _generate(state: ExplanationState, runtime: Runtime[ExplanationContext]) -> dict:
    async def complete(prompt):
        result = await runtime.context.provider.complete(
            prompt.to_string(), system=_REASONING_SYSTEM.read_text(encoding="utf-8")
        )
        return result.content

    chain = _REASONING_PROMPT | RunnableLambda(complete)
    try:
        text = await chain.ainvoke(
            {
                "message": state["message"],
                "evidence_json": json.dumps(state["evidence"], indent=2, default=str),
            }
        )
    except Exception as exc:
        # Report the error type, not provider messages that might contain diary data.
        logger.warning("llm_reasoning_failed", error_type=type(exc).__name__)
        return {"response": ""}
    return {"response": text if isinstance(text, str) and text.strip() else ""}


def _after_generation(state: ExplanationState) -> str:
    return "done" if state.get("response") else "fallback"


def _fallback(state: ExplanationState) -> dict:
    evidence = state["evidence"]
    status = evidence["recommendation_type"].replace("_", " ")
    parts = [
        f"Here is what your personal food log shows for {state['food_names']}:\n\n",
        f"Status: {status}\n\n",
    ]
    records = evidence["evidence_records"]
    if records:
        for record in records:
            ingredient = record.get("ingredient_name", "Unknown")
            exposures = record["exposure_count"]
            reactions = record["reaction_count"]
            mean = record.get("reaction_rate_posterior_mean")
            ci = record.get("credible_interval_95", {})
            summary = f"- {ingredient}: {reactions} reaction(s) over {exposures} logged exposure(s)"
            if record.get("is_meaningful") and mean is not None:
                summary += f"; estimated reaction probability {mean:.1%}"
                lower, upper = ci.get("lower"), ci.get("upper")
                if lower is not None and upper is not None:
                    summary += f" (95% credible interval: {lower:.1%}–{upper:.1%})"
            parts.append(summary + ".\n")
    else:
        parts.append(
            "You have no logged history for this food yet. Try logging it next time "
            "you eat it, and note any symptoms afterward.\n"
        )
    for field, label in (("limitations", "Limitations"), ("co_occurrence_warnings", "Note")):
        if evidence.get(field):
            parts.append(f"\n{label}:\n")
            parts.extend(f"- {note}\n" for note in evidence[field])
    return {"response": "".join(parts)}


_builder = StateGraph(ExplanationState, context_schema=ExplanationContext)
_builder.add_node("generate", _generate)
_builder.add_node("fallback", _fallback)
_builder.add_conditional_edges(START, _entry_route, {"generate": "generate", "fallback": "fallback"})
_builder.add_conditional_edges("generate", _after_generation, {"done": END, "fallback": "fallback"})
_builder.add_edge("fallback", END)
_explanation_graph = _builder.compile()


async def explain_chat_evidence(
    *, message: str, evidence: dict, food_names: str, provider: LLMProvider
) -> str:
    # No graph checkpointing or third-party tracing for personal diary data.
    with tracing_context(enabled=False):
        result = await _explanation_graph.ainvoke(
            {"message": message, "evidence": evidence, "food_names": food_names},
            context=ExplanationContext(provider),
        )
    return result["response"]
