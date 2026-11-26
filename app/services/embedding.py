import math
import time

import httpx

from app.core.config import settings
from app.services.cost_tracking import log_ai_call


class EmbeddingServiceError(Exception):
    pass


def generate_embedding(text: str) -> tuple[list[float], int]:
    if not text or not text.strip():
        raise EmbeddingServiceError("Input text cannot be empty.")

    start_time = time.perf_counter()
    success = False

    try:
        with httpx.Client(timeout=180.0) as client:
            response = client.post(
                f"http://{settings.ollama_host}/api/embed",
                json={
                    "model": settings.ollama_embedding_model,
                    "input": text.strip(),
                },
            )
            response.raise_for_status()

        embeddings = response.json().get("embeddings", [])

        if not embeddings or len(embeddings[0]) != 384:
            raise EmbeddingServiceError(
                "Invalid embedding vector returned."
            )

        success = True
        return embeddings[0], int(
            (time.perf_counter() - start_time) * 1000
        )

    except httpx.HTTPError as exc:
        raise EmbeddingServiceError(
            f"Embedding generation failed: {exc}"
        ) from exc

    finally:
        duration_ms = int(
            (time.perf_counter() - start_time) * 1000
        )

        log_ai_call(
            operation="embedding",
            model_name=settings.ollama_embedding_model,
            duration_ms=duration_ms,
            success=success,
            details={
                "provider": "ollama",
                "estimated_cost": "free",
            },
        )


def cosine_similarity(
    vector_a: list[float],
    vector_b: list[float],
) -> float:
    if len(vector_a) != len(vector_b):
        raise ValueError("Embedding dimensions must match.")

    dot_product = sum(a * b for a, b in zip(vector_a, vector_b))
    magnitude_a = math.sqrt(sum(a * a for a in vector_a))
    magnitude_b = math.sqrt(sum(b * b for b in vector_b))

    if magnitude_a == 0 or magnitude_b == 0:
        raise ValueError("Embedding vectors cannot be zero vectors.")

    return dot_product / (magnitude_a * magnitude_b)
