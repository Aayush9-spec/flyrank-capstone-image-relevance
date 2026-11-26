import pytest

from app.services.embedding import cosine_similarity


def test_identical_vectors():
    assert cosine_similarity([1, 0], [1, 0]) == pytest.approx(1.0)


def test_opposite_vectors():
    assert cosine_similarity([1, 0], [-1, 0]) == pytest.approx(-1.0)


def test_dimension_mismatch():
    with pytest.raises(ValueError, match="dimensions must match"):
        cosine_similarity([1, 2], [1, 2, 3])


def test_zero_vector():
    with pytest.raises(ValueError, match="zero vectors"):
        cosine_similarity([0, 0], [1, 1])
