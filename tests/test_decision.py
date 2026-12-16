from strategy.decision import score_setup


def test_fully_aligned_setup_scores_100():
    result = score_setup("UP", "UP", 60)
    assert result["alignment_score"] == 100
    assert result["assessment"] == "STRONG ALIGNMENT"
    assert result["warnings"] == []


def test_extended_rsi_reduces_score_and_adds_warning():
    result = score_setup("UP", "UP", 68)
    assert result["alignment_score"] == 80
    assert any("extended" in warning for warning in result["warnings"])


def test_overbought_rsi_does_not_receive_momentum_points():
    result = score_setup("UP", "UP", 75)
    assert result["alignment_score"] == 60
    assert result["assessment"] == "PARTIAL ALIGNMENT"
    assert any("overbought" in warning for warning in result["warnings"])


def test_mixed_trends_have_weak_alignment():
    result = score_setup("DOWN", "UP", 45)
    assert result["alignment_score"] == 35
    assert result["assessment"] == "WEAK ALIGNMENT"


def test_score_is_not_described_as_profit_probability():
    result = score_setup("UP", "UP", 60)
    assert "not win probability" in result["score_type"]



def test_decision_contains_explanation_and_score_breakdown():
    result = score_setup("UP", "UP", 60)
    assert result["breakdown"] == {"trend_4h": 35, "trend_15m": 25, "rsi_1h": 40}
    assert "monitor only" in result["summary"]
    assert result["orders_enabled"] is False


def test_invalid_trend_is_rejected():
    import pytest
    with pytest.raises(ValueError):
        score_setup("BULLISH", "UP", 60)


def test_invalid_rsi_is_rejected():
    import pytest
    with pytest.raises(ValueError):
        score_setup("UP", "UP", 105)
