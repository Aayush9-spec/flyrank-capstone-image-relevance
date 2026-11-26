from types import SimpleNamespace

from app.services.matching import check_mismatch


def test_fox_post_matches_fox_image():
    post = SimpleNamespace(
        title="Red Fox in the Forest",
        content="A red fox walking through a forest.",
    )
    image = SimpleNamespace(
        subject="red fox",
        category="wildlife",
    )

    assert check_mismatch(post, image) is None


def test_fox_post_rejects_wolf_image():
    post = SimpleNamespace(
        title="Red Fox in the Forest",
        content="A red fox walking through a forest.",
    )
    image = SimpleNamespace(
        subject="gray wolf",
        category="wildlife wolf",
    )

    reason = check_mismatch(post, image)

    assert reason is not None
    assert "Subject mismatch" in reason


def test_missing_image_metadata_is_rejected():
    post = SimpleNamespace(
        title="Red Fox",
        content="A fox in the forest.",
    )
    image = SimpleNamespace(
        subject=None,
        category=None,
    )

    assert check_mismatch(post, image) is not None


def test_substring_does_not_trigger_animal_mismatch():
    post = SimpleNamespace(
        title="Education in the Forest",
        content="A photograph of a wild animal in its natural habitat."
    )
    image = SimpleNamespace(
        subject="educational wildlife scene",
        category="nature"
    )

    assert check_mismatch(post, image) is None


def test_fox_post_rejects_generic_wildlife_metadata():
    post = SimpleNamespace(
        title="Red Fox in the Forest",
        content="A red fox walking through a forest."
    )
    image = SimpleNamespace(
        subject="wildlife",
        category="nature"
    )

    reason = check_mismatch(post, image)

    assert reason is not None
    assert "Unable to verify image subject" in reason


def test_low_confidence_image_is_rejected():
    post = SimpleNamespace(
        title="Red Fox",
        content="A red fox in the forest.",
    )
    image = SimpleNamespace(
        subject="red fox",
        category="wildlife",
        low_confidence=True,
        vision_confidence=0.95,
    )

    reason = check_mismatch(post, image)

    assert reason is not None
    assert "low-confidence" in reason


def test_vision_confidence_below_threshold_is_rejected():
    post = SimpleNamespace(
        title="Red Fox",
        content="A red fox in the forest.",
    )
    image = SimpleNamespace(
        subject="red fox",
        category="wildlife",
        low_confidence=False,
        vision_confidence=0.30,
    )

    reason = check_mismatch(post, image)

    assert reason is not None
    assert "vision confidence" in reason


def test_vehicle_post_rejects_food_image():
    post = SimpleNamespace(
        title="A Motorcycle on the Road",
        content="A motorcycle travelling through the city.",
    )
    image = SimpleNamespace(
        subject="hamburger",
        category="food",
    )

    reason = check_mismatch(post, image)

    assert reason is not None
    assert "Category mismatch" in reason


def test_food_post_rejects_vehicle_image():
    post = SimpleNamespace(
        title="Fresh Fruit Salad",
        content="A healthy meal made with fresh fruits.",
    )
    image = SimpleNamespace(
        subject="red motorcycle",
        category="vehicle",
    )

    reason = check_mismatch(post, image)

    assert reason is not None
    assert "Category mismatch" in reason


def test_image_attributes_are_used_as_visual_evidence():
    post = SimpleNamespace(
        title="Red Fox",
        content="A red fox in the forest.",
    )
    image = SimpleNamespace(
        subject=None,
        category=None,
        caption=None,
        attributes=["red fox", "forest"],
    )

    assert check_mismatch(post, image) is None


def test_motorcycle_post_rejects_bicycle_image():
    post = SimpleNamespace(
        title="Exploring the World of Motorcycles",
        content="Motorcycles are two-wheeled motor vehicles.",
        category="vehicles",
    )
    image = SimpleNamespace(
        subject="black and white bicycle",
        category="vehicles",
    )

    reason = check_mismatch(post, image)

    assert reason is not None
    assert "Vehicle subtype mismatch" in reason


def test_bicycle_post_rejects_motorcycle_image():
    post = SimpleNamespace(
        title="Bicycles for Everyday Transportation",
        content="Bicycles have two wheels and pedals.",
        category="vehicles",
    )
    image = SimpleNamespace(
        subject="red motorcycle",
        category="vehicle",
    )

    reason = check_mismatch(post, image)

    assert reason is not None
    assert "Vehicle subtype mismatch" in reason


def test_motorcycle_post_accepts_person_riding_motorcycle():
    post = SimpleNamespace(
        title="Exploring the World of Motorcycles",
        content="Motorcycles are two-wheeled motor vehicles.",
        category="vehicles",
    )
    image = SimpleNamespace(
        subject="man",
        category="person",
        caption="A man is riding a motorcycle on a busy street.",
        attributes=["motorcycle", "riding motorcycles"],
    )

    assert check_mismatch(post, image) is None
