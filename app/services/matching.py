import re

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models import Image, ImageEmbedding, Post, PostEmbedding
from app.services.embedding import cosine_similarity
from app.schemas import MatchResult, MatchingResponse


ANIMAL_TERMS = {
    "fox", "wolf", "dog", "cat", "lion", "tiger", "elephant",
    "bird", "horse", "bear", "deer", "zebra", "giraffe", "seal",
    "eagle", "wildebeest", "monkey", "rabbit", "cow", "pig",
    "sheep", "goat", "fish", "whale", "dolphin", "shark",
}

DOMAIN_TERMS = {
    "animal": {
        "animal", "wildlife", "mammal", "bird", "fox", "wolf",
        "dog", "cat", "lion", "tiger", "elephant", "horse",
        "bear", "deer", "zebra", "giraffe", "seal", "eagle",
        "wildebeest", "monkey", "rabbit", "cow", "pig", "sheep",
        "goat", "fish", "whale", "dolphin", "shark",
    },
    "vehicle": {
        "vehicle", "car", "truck", "bus", "motorcycle",
        "motorbike", "bicycle", "bike", "scooter", "train",
        "airplane", "aircraft", "ship", "boat",
    },
    "food": {
        "food", "fruit", "vegetable", "vegetables", "meal",
        "dish", "cuisine", "burger", "hamburger", "sandwich",
        "pizza", "bread", "salad", "rice", "cake", "grocery",
    },
    "person": {
        "person", "people", "man", "woman", "child", "children",
        "portrait", "photographer", "farmer",
    },
}

VEHICLE_SUBTYPES = {
    "motorcycle": {"motorcycle", "motorbike"},
    "bicycle": {"bicycle", "bike"},
}


def _contains_term(text: str, term: str) -> bool:
    return re.search(rf"\b{re.escape(term)}\b", text) is not None


PLURAL_ALIASES = {
    "foxes": "fox", "wolves": "wolf", "dogs": "dog",
    "cats": "cat", "lions": "lion", "tigers": "tiger",
    "elephants": "elephant", "birds": "bird", "horses": "horse",
    "bears": "bear", "zebras": "zebra", "giraffes": "giraffe",
    "seals": "seal", "eagles": "eagle",
    "wildebeests": "wildebeest", "monkeys": "monkey",
    "rabbits": "rabbit", "cows": "cow", "pigs": "pig",
    "goats": "goat", "whales": "whale", "dolphins": "dolphin",
    "sharks": "shark",
    "vehicles": "vehicle", "cars": "car", "trucks": "truck",
    "buses": "bus", "motorcycles": "motorcycle",
    "motorbikes": "motorbike", "bicycles": "bicycle",
    "bikes": "bike", "scooters": "scooter", "trains": "train",
    "airplanes": "airplane", "ships": "ship", "boats": "boat",
    "fruits": "fruit", "meals": "meal", "dishes": "dish",
    "cuisines": "cuisine", "burgers": "burger",
    "hamburgers": "hamburger", "sandwiches": "sandwich",
    "pizzas": "pizza", "breads": "bread", "salads": "salad",
    "cakes": "cake", "groceries": "grocery",
    "portraits": "portrait", "photographers": "photographer",
    "farmers": "farmer",
}


def _find_terms(text: str, terms: set[str]) -> set[str]:
    words = re.findall(r"\b[a-z]+\b", text.lower())
    normalized = {PLURAL_ALIASES.get(word, word) for word in words}
    return normalized.intersection(terms)


def _image_evidence(image: Image) -> str:
    values = [
        getattr(image, "subject", None),
        getattr(image, "category", None),
        getattr(image, "caption", None),
    ]

    attributes = getattr(image, "attributes", None) or []
    if isinstance(attributes, (list, tuple, set)):
        values.extend(attributes)
    elif isinstance(attributes, str):
        values.append(attributes)

    return " ".join(str(value) for value in values if value).lower()


def _find_domains(text: str) -> set[str]:
    return {
        domain
        for domain, terms in DOMAIN_TERMS.items()
        if _find_terms(text, terms)
    }

def _find_vehicle_subtypes(text: str) -> set[str]:
    found = _find_terms(
        text,
        set().union(*VEHICLE_SUBTYPES.values()),
    )

    return {
        subtype
        for subtype, terms in VEHICLE_SUBTYPES.items()
        if found.intersection(terms)
    }


def check_mismatch(post: Post, image: Image) -> str | None:
    post_text = " ".join(
        str(value)
        for value in (
            getattr(post, "title", None),
            getattr(post, "content", None),
            getattr(post, "category", None),
        )
        if value
    ).lower()

    image_text = _image_evidence(image)

    if not image_text.strip():
        return "Image has no verified visual metadata."

    if getattr(image, "low_confidence", False):
        return "Image rejected because its vision result is flagged as low-confidence."

    confidence = getattr(image, "vision_confidence", None)
    if (
        confidence is not None
        and confidence < settings.vision_confidence_threshold
    ):
        return (
            f"Image rejected because vision confidence ({confidence:.2f}) "
            f"is below the required threshold "
            f"({settings.vision_confidence_threshold:.2f})."
        )

    post_animals = _find_terms(post_text, ANIMAL_TERMS)
    image_animals = _find_terms(image_text, ANIMAL_TERMS)

    if post_animals and not image_animals:
        return (
            "Unable to verify image subject: "
            f"post mentions {', '.join(sorted(post_animals))}, "
            "but image metadata does not identify a specific animal."
        )

    if post_animals and image_animals:
        if not post_animals.intersection(image_animals):
            return (
                "Subject mismatch: post mentions "
                f"{', '.join(sorted(post_animals))}, but image metadata "
                f"identifies {', '.join(sorted(image_animals))}."
            )

    post_domains = _find_domains(post_text)
    image_domains = _find_domains(image_text)

    if post_domains and image_domains and not post_domains.intersection(image_domains):
        return (
            "Category mismatch: post concerns "
            f"{', '.join(sorted(post_domains))}, but image metadata "
            f"indicates {', '.join(sorted(image_domains))}."
        )

    post_vehicles = _find_vehicle_subtypes(post_text)
    image_vehicles = _find_vehicle_subtypes(image_text)

    if post_vehicles and image_vehicles:
        if not post_vehicles.intersection(image_vehicles):
            return (
                "Vehicle subtype mismatch: post concerns "
                f"{', '.join(sorted(post_vehicles))}, but image metadata "
                f"identifies {', '.join(sorted(image_vehicles))}."
            )

    return None


def match_images(
    db: Session,
    post_id: int,
    tenant_id: int,
    limit: int = 10,
) -> MatchingResponse:
    post = db.scalar(
        select(Post).where(
            Post.id == post_id,
            Post.tenant_id == tenant_id,
        )
    )

    if post is None:
        raise ValueError("Post not found for this tenant.")

    post_embedding = db.scalar(
        select(PostEmbedding)
        .join(Post, Post.id == PostEmbedding.post_id)
        .where(
            PostEmbedding.post_id == post_id,
            Post.tenant_id == tenant_id,
        )
    )

    if post_embedding is None:
        return MatchingResponse(
            post_id=post_id,
            matches=[],
            best_match_id=None,
            no_confident_match=True,
            explanation="Post embedding is not available.",
        )

    image_records = db.execute(
        select(Image, ImageEmbedding)
        .join(ImageEmbedding, Image.id == ImageEmbedding.image_id)
        .where(
            Image.tenant_id == tenant_id,
            Image.processing_status == "completed",
            ImageEmbedding.model_name == post_embedding.model_name,
        )
    ).all()

    ranked = []

    for image, image_embedding in image_records:
        score = cosine_similarity(
            post_embedding.vector,
            image_embedding.vector,
        )
        mismatch_reason = check_mismatch(post, image)
        ranked.append((image, score, mismatch_reason))

    ranked.sort(key=lambda item: item[1], reverse=True)

    results = []
    accepted_ids = []

    for rank, (image, score, mismatch_reason) in enumerate(
        ranked[:limit],
        start=1,
    ):
        if mismatch_reason:
            accepted = False
            reason = mismatch_reason
        elif score < settings.match_similarity_threshold:
            accepted = False
            reason = "Semantic similarity is below the confidence threshold."
        else:
            accepted = True
            reason = "Semantic similarity and subject checks passed."

        results.append(
            MatchResult(
                image_id=image.id,
                similarity_score=round(score, 4),
                rank=rank,
                accepted=accepted,
                reason=reason,
            )
        )

        if accepted:
            accepted_ids.append(image.id)

    best_match_id = accepted_ids[0] if accepted_ids else None

    return MatchingResponse(
        post_id=post_id,
        matches=results,
        best_match_id=best_match_id,
        no_confident_match=best_match_id is None,
        explanation=(
            "A confident image match was found."
            if best_match_id is not None
            else "No image passed the semantic similarity and subject checks."
        ),
    )
