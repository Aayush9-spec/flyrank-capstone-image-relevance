import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

ORIGINAL_MANIFEST = ROOT / "data/metadata/images.json"
CANDIDATE_MANIFEST = ROOT / "data/metadata/replacement_candidates.json"
OUTPUT = ROOT / "data/metadata/curation_plan.json"

# Database image IDs and corresponding candidate numbers (1-based).
SELECTION = {
    **{image_id: candidate for image_id, candidate in zip(range(5, 15), range(1, 11))},
    15: 11,
    33: 12,
    34: 13,
    35: 15,
    36: 18,
    39: 19,
}


def sha256_file(path):
    digest = hashlib.sha256()
    with path.open("rb") as file:
        for chunk in iter(lambda: file.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main():
    original = json.loads(ORIGINAL_MANIFEST.read_text(encoding="utf-8"))
    candidates = json.loads(CANDIDATE_MANIFEST.read_text(encoding="utf-8"))

    if len(original["images"]) != 40:
        raise ValueError("Expected exactly 40 original manifest images.")

    if len(SELECTION) != 16:
        raise ValueError("Expected exactly 16 replacements.")

    plan = []

    for image_id, candidate_number in SELECTION.items():
        old = original["images"][image_id - 5]
        new = candidates[candidate_number - 1]

        new_path = ROOT / new["filename"]

        if not new_path.is_file():
            raise FileNotFoundError(new_path)

        actual_hash = sha256_file(new_path)

        if actual_hash != new["sha256"]:
            raise ValueError(f"Hash mismatch for candidate {candidate_number}")

        if old["category"] != new["category"]:
            raise ValueError(
                f"Category mismatch for image ID {image_id}: "
                f"{old['category']} vs {new['category']}"
            )

        plan.append({
            "image_id": image_id,
            "old_filename": old["filename"],
            "new_filename": new["filename"],
            "category": new["category"],
            "sha256": new["sha256"],
            "source_title": new["source_title"],
            "source_url": new["source_url"],
            "license": new["license"],
            "license_url": new["license_url"],
            "author": new["author"],
            "width": new["width"],
            "height": new["height"],
            "mime_type": new["mime_type"],
        })

    result = {
        "description": "Proposed 16-image replacement plan",
        "database_modified": False,
        "total_replacements": len(plan),
        "replacements": plan,
    }

    OUTPUT.write_text(
        json.dumps(result, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    print("Replacement plan created:", OUTPUT)
    print("Verified replacements:", len(plan))
    print("Database modified: No")


if __name__ == "__main__":
    main()
