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
