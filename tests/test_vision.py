from types import SimpleNamespace

from app.services.vision import is_low_confidence


def test_low_confidence_below_threshold():
    metadata = SimpleNamespace(confidence=0.45)
    assert is_low_confidence(metadata) is True


def test_confidence_at_threshold_is_not_low():
    metadata = SimpleNamespace(confidence=0.60)
    assert is_low_confidence(metadata) is False


def test_high_confidence_is_not_low():
    metadata = SimpleNamespace(confidence=0.95)
    assert is_low_confidence(metadata) is False
