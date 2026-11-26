import base64
import json
import time
from pathlib import Path

import httpx
from pydantic import ValidationError

from app.core.config import settings
from app.schemas import ImageMetadata
from app.services.cost_tracking import log_ai_call


class VisionServiceError(Exception):
    pass


def _generate(
    client: httpx.Client,
    model: str,
    payload: dict,
) -> str:
    start_time = time.perf_counter()
    success = False

    try:
        response = client.post(
            f"http://{settings.ollama_host}/api/generate",
            json=payload,
        )
        response.raise_for_status()

        output = response.json().get("response", "").strip()

        if not output:
            raise VisionServiceError(
                f"{model} returned an empty response."
            )

        success = True
        return output

    finally:
        duration_ms = int(
            (time.perf_counter() - start_time) * 1000
        )

        log_ai_call(
            operation="vision",
            model_name=model,
            duration_ms=duration_ms,
            success=success,
            details={
                "provider": "ollama",
                "estimated_cost": "free",
            },
        )


def analyze_image(image_path: str) -> tuple[ImageMetadata, int]:
    path = Path(image_path)

    if not path.is_file():
        raise VisionServiceError("Image file does not exist.")

    encoded_image = base64.b64encode(
        path.read_bytes()
    ).decode("utf-8")

    start_time = time.perf_counter()

    try:
        with httpx.Client(timeout=180.0) as client:
            description = _generate(
                client,
                settings.ollama_vision_model,
                {
                    "model": settings.ollama_vision_model,
                    "prompt": (
                        "Describe the main visible subject, its appearance, "
                        "and the surroundings in 2 to 3 factual sentences."
                    ),
                    "images": [encoded_image],
                    "stream": False,
                },
            )

            if len(description) < 15:
                raise VisionServiceError(
                    "Vision model returned a short description."
                )

            formatting_prompt = f"""
Convert this image description into one JSON object.

Description: {description}

Required fields:
- subject: specific main subject as a string
- category: broad category as a string
- attributes: array of 3 to 8 descriptive strings
- caption: one factual sentence
- confidence: number between 0 and 1

Use actual visual descriptions.
Do not use placeholders.
Do not put numbers in attributes.
Return JSON only.
"""

            raw_output = _generate(
                client,
                "gemma3:1b",
                {
                    "model": "gemma3:1b",
                    "prompt": formatting_prompt,
                    "stream": False,
                    "format": "json",
                },
            )

        metadata = ImageMetadata.model_validate(
            json.loads(raw_output)
        )

        invalid_values = {
            "specific main subject",
            "broad category",
            "visual attribute 1",
            "visual attribute 2",
        }

        if (
            metadata.subject.lower() in invalid_values
            or metadata.category.lower() in invalid_values
            or any(
                item.lower() in invalid_values
                for item in metadata.attributes
            )
        ):
            raise VisionServiceError(
                "Model returned placeholder metadata."
            )

        duration_ms = int(
            (time.perf_counter() - start_time) * 1000
        )

        return metadata, duration_ms

    except (
        httpx.HTTPError,
        json.JSONDecodeError,
        ValidationError,
    ) as exc:
        raise VisionServiceError(
            f"Image analysis failed: {exc}"
        ) from exc


def is_low_confidence(metadata: ImageMetadata) -> bool:
    return metadata.confidence < settings.vision_confidence_threshold
