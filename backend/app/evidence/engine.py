"""
Twin-State Evidence Engine using Beta-Binomial Bayesian model.

This module contains ZERO LLM calls. All computations are deterministic.

Statistical Model
-----------------
For each (user, ingredient) pair, we maintain:
    - k  = reaction_count   (number of exposures with a subsequent symptom)
    - n  = exposure_count   (total exposures)

The reaction probability is modelled as:
    P(reaction | data) ~ Beta(α + k, β + (n - k))
    where α = β = 1  (uniform prior, Beta(1,1) = Uniform[0,1])

This gives:
    Posterior mean = (1 + k) / (2 + n)
    95% Credible Interval = scipy.stats.beta.interval(0.95, 1+k, 1+(n-k))

Why Beta-Binomial?
    - Exact for binary outcomes (reacted / did not react)
    - Credible interval WIDENS automatically as n decreases
    - At n=2, k=0: CI ≈ [0.00, 0.71] — correctly says "we don't know"
    - At n=30, k=25: CI ≈ [0.65, 0.94] — correctly says "very likely"
    - Formula is transparent — a reviewer can reproduce any number from counts alone

Why NOT a frequentist approach?
    - Binomial confidence intervals are undefined/invalid for n < 5
    - Wald interval can produce negative lower bounds
    - Beta-Binomial handles n=1 gracefully (wide interval, honest uncertainty)

Reference:
    Gelman et al. (2013). Bayesian Data Analysis, 3rd Edition. CRC Press. Chapter 2.
"""
from __future__ import annotations

import numpy as np
from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional
from scipy import stats
from app.core.logging import get_logger

logger = get_logger(__name__)

# ── Prior parameters ──────────────────────────────────────────────────────────
# Beta(1, 1) = Uniform[0, 1] — makes no assumptions about reaction probability
PRIOR_ALPHA = 1.0
PRIOR_BETA = 1.0

# Minimum exposures before we report a credible interval as "meaningful"
MIN_EXPOSURES_FOR_REPORT = 3

# Red-flag symptom names — these bypass correlation and route to "see a doctor"
RED_FLAG_SYMPTOMS = frozenset({
    "severe pain",
    "persistent pain",
    "blood in stool",
    "blood in vomit",
    "difficulty breathing",
    "throat swelling",
    "fainting",
    "loss of consciousness",
    "high fever",
    "chest pain",
    "anaphylaxis",
})


@dataclass
class EvidenceRecord:
    """
    Complete evidence state for one (user, ingredient) pair.
    This is what the recommendation engine reads. It never fabricates.
    """
    ingredient_id: str
    ingredient_name: str

    # Counts
    exposure_count: int = 0
    reaction_count: int = 0
    no_reaction_count: int = 0

    # Severity (1–4 scale; None until first reaction)
    avg_severity: Optional[float] = None

    # Onset delays in minutes (user-reported)
    onset_delays_minutes: list[int] = field(default_factory=list)

    # Timestamps
    last_exposure_at: Optional[datetime] = None
    last_reaction_at: Optional[datetime] = None

    # Co-occurrence warnings
    co_occurring_ingredient_ids: list[str] = field(default_factory=list)
    co_occurring_ingredient_names: list[str] = field(default_factory=list)

    # Context correlations
    context_correlations: dict = field(default_factory=dict)

    # ── Computed properties (filled by compute()) ─────────────────────────────
    posterior_mean: Optional[float] = None
    ci_lower: Optional[float] = None
    ci_upper: Optional[float] = None
    is_meaningful: bool = False       # True when exposure_count >= MIN_EXPOSURES_FOR_REPORT

    def compute(self, context: Optional[dict] = None) -> "EvidenceRecord":
        """
        Compute posterior statistics from raw counts.
        Call this after updating counts, before returning to callers.
        Returns self for chaining.
        """
        if context:
            self.context_correlations = context
        
        # Sanitize counts to prevent mathematically invalid beta distributions
        # which result in NaN credible intervals and crash JSON serialization
        n = max(self.exposure_count, self.reaction_count)
        k = self.reaction_count

        if n == 0:
            self.posterior_mean = None
            self.ci_lower = None
            self.ci_upper = None
            self.is_meaningful = False
            return self

        alpha_post = PRIOR_ALPHA + k
        beta_post = PRIOR_BETA + (n - k)

        self.posterior_mean = alpha_post / (alpha_post + beta_post)

        ci_low, ci_high = stats.beta.interval(0.95, alpha_post, beta_post)
        self.ci_lower = float(ci_low)
        self.ci_upper = float(ci_high)

        self.is_meaningful = n >= MIN_EXPOSURES_FOR_REPORT

        return self

    @property
    def avg_onset_delay_hours(self) -> Optional[float]:
        if not self.onset_delays_minutes:
            return None
        return round(np.mean(self.onset_delays_minutes) / 60, 1)

    @property
    def has_co_occurrence_warning(self) -> bool:
        return len(self.co_occurring_ingredient_ids) > 0

    def to_explanation_dict(self) -> dict:
        """
        Returns a structured dict suitable for the LLM explanation prompt
        and the UI Evidence Card. No rounding errors — values are pre-rounded.
        """
        return {
            "ingredient_name": self.ingredient_name,
            "exposure_count": self.exposure_count,
            "reaction_count": self.reaction_count,
            "no_reaction_count": self.no_reaction_count,
            "reaction_rate_posterior_mean": round(self.posterior_mean, 3) if self.posterior_mean is not None else None,
            "credible_interval_95": {
                "lower": round(self.ci_lower, 3) if self.ci_lower is not None else None,
                "upper": round(self.ci_upper, 3) if self.ci_upper is not None else None,
            },
            "avg_severity_1_to_4": round(self.avg_severity, 1) if self.avg_severity else None,
            "avg_onset_delay_hours": self.avg_onset_delay_hours,
            "is_meaningful": self.is_meaningful,
            "has_co_occurrence_warning": self.has_co_occurrence_warning,
            "co_occurring_ingredients": self.co_occurring_ingredient_names,
            "last_exposure": self.last_exposure_at.isoformat() if self.last_exposure_at else None,
            "last_reaction": self.last_reaction_at.isoformat() if self.last_reaction_at else None,
            # Statistical note always included — not an afterthought
            "statistical_note": _build_statistical_note(self),
        }


def _build_statistical_note(record: EvidenceRecord) -> str:
    """
    Build a plain-English note about the quality and limitations of the evidence.
    This is always included in the evidence output — never omitted for brevity.
    """
    n = record.exposure_count
    k = record.reaction_count

    if n == 0:
        return "No exposures recorded yet. No conclusion possible."

    if n < MIN_EXPOSURES_FOR_REPORT:
        return (
            f"Only {n} exposure(s) recorded. This is insufficient evidence to draw "
            f"a meaningful conclusion. The credible interval spans nearly the full range [0,1]. "
            f"Continue logging to build evidence."
        )

    note = (
        f"Based on {n} logged exposures with {k} reported reactions. "
        f"Posterior mean reaction probability: {record.posterior_mean:.0%}. "
        f"95%% credible interval: [{record.ci_lower:.2f}, {record.ci_upper:.2f}]. "
        f"This is a statistical summary of your personal history — not a diagnosis."
    )

    if record.has_co_occurrence_warning:
        names = ", ".join(record.co_occurring_ingredient_names[:3])
        note += (
            f" Note: {record.ingredient_name!r} always appears alongside "
            f"{names} in your logs, so the individual effect of each cannot "
            f"be separated from available data."
        )

    return note


def compute_evidence(
    exposure_count: int,
    reaction_count: int,
    no_reaction_count: int,
    ingredient_id: str,
    ingredient_name: str,
    avg_severity: Optional[float] = None,
    onset_delays_minutes: Optional[list[int]] = None,
    last_exposure_at: Optional[datetime] = None,
    last_reaction_at: Optional[datetime] = None,
    co_occurring_ingredient_ids: Optional[list[str]] = None,
    co_occurring_ingredient_names: Optional[list[str]] = None,
    context: Optional[dict] = None,
) -> EvidenceRecord:
    """
    Construct and compute an EvidenceRecord from raw counts.
    This is the primary function used by the recommendation pipeline.
    """
    record = EvidenceRecord(
        ingredient_id=ingredient_id,
        ingredient_name=ingredient_name,
        exposure_count=exposure_count,
        reaction_count=reaction_count,
        no_reaction_count=no_reaction_count,
        avg_severity=avg_severity,
        onset_delays_minutes=onset_delays_minutes or [],
        last_exposure_at=last_exposure_at,
        last_reaction_at=last_reaction_at,
        co_occurring_ingredient_ids=co_occurring_ingredient_ids or [],
        co_occurring_ingredient_names=co_occurring_ingredient_names or [],
    )
    return record.compute(context=context)


def is_red_flag_symptom(symptom_name: str) -> tuple[bool, str | None]:
    """
    Check if a symptom name matches the red-flag list.
    Red-flag symptoms bypass ALL food correlation and route to "see a doctor".

    Returns:
        (is_red_flag: bool, reason: str | None)
    """
    symptom_lower = symptom_name.lower().strip()

    for flag in RED_FLAG_SYMPTOMS:
        if flag in symptom_lower:
            logger.warning(
                "red_flag_symptom_detected",
                symptom=symptom_name,
                matched_flag=flag,
            )
            return True, f"Symptom '{symptom_name}' matches red-flag pattern '{flag}'"

    return False, None


def generate_recommendation_text(
    food_name: str,
    evidence_records: list[EvidenceRecord],
    has_insufficient_data: bool,
) -> str:
    """
    Generate the recommendation classification text.
    This is deterministic logic — NOT LLM output.
    The LLM only writes the conversational explanation around this.

    Classification thresholds:
        caution: posterior_mean >= 0.6 AND is_meaningful AND ci_lower >= 0.4
        watch:   posterior_mean >= 0.3 OR some reactions but insufficient data
        safe:    exposure_count >= 5 AND reaction_count == 0
        insufficient_data: default
    """
    if has_insufficient_data or not evidence_records:
        return "insufficient_data"

    # Compute aggregate signal across all ingredients in the food
    meaningful_records = [r for r in evidence_records if r.is_meaningful]

    if not meaningful_records:
        return "insufficient_data"

    high_signal = [
        r for r in meaningful_records
        if r.posterior_mean is not None
        and r.posterior_mean >= 0.6
        and r.ci_lower is not None
        and r.ci_lower >= 0.4
    ]

    if high_signal:
        return "caution"

    # Safe: at least 5 exposures with zero reactions for the primary ingredients
    safe_records = [
        r for r in meaningful_records
        if r.reaction_count == 0 and r.exposure_count >= 5
    ]
    if len(safe_records) == len(meaningful_records):
        return "safe"

    return "watch"
