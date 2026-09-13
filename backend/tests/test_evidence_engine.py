import pytest
from app.evidence.engine import compute_evidence

def test_evidence_insufficient_exposures():
    """Test Case 1: Less than 3 exposures should not be meaningful."""
    record = compute_evidence(
        exposure_count=1,
        reaction_count=1,
        no_reaction_count=0,
        ingredient_id="ing_1",
        ingredient_name="Test Ingredient"
    )
    
    assert record.is_meaningful is False
    assert record.posterior_mean is not None
    assert record.ci_lower is not None
    assert record.ci_upper is not None

def test_evidence_meaningful_exposures():
    """Test Case 2: 5 exposures, 4 reactions should be meaningful and calculate CI."""
    record = compute_evidence(
        exposure_count=5,
        reaction_count=4,
        no_reaction_count=1,
        ingredient_id="ing_2",
        ingredient_name="Test Ingredient 2"
    )
    
    assert record.is_meaningful is True
    # Alpha = 1 + 4 = 5, Beta = 1 + (5 - 4) = 2
    # Mean = 5 / 7 ≈ 0.714
    assert record.posterior_mean is not None
    assert round(record.posterior_mean, 3) == 0.714
    
    assert record.ci_lower is not None
    assert record.ci_upper is not None
    assert record.ci_lower >= 0.0
    assert record.ci_upper <= 1.0
    assert record.ci_lower < record.ci_upper

def test_evidence_zero_exposures():
    """Test Case 3: Zero exposures gracefully handles math without crashing."""
    record = compute_evidence(
        exposure_count=0,
        reaction_count=0,
        no_reaction_count=0,
        ingredient_id="ing_3",
        ingredient_name="Test Ingredient 3"
    )
    
    assert record.is_meaningful is False
    assert record.posterior_mean is None
    assert record.ci_lower is None
    assert record.ci_upper is None
