import hashlib
import json
import time
from pathlib import Path

import httpx
from PIL import Image as PILImage, UnidentifiedImageError


ROOT = Path(__file__).resolve().parents[2]
IMAGE_DIR = ROOT / "data" / "images" / "dataset"
MANIFEST_PATH = ROOT / "data" / "metadata" / "images.json"

API_URL = "https://commons.wikimedia.org/w/api.php"
TARGET_PER_CATEGORY = 10
MAX_IMAGE_SIZE = 10 * 1024 * 1024
MAX_PIXELS = 25_000_000

CATEGORIES = {
    "wildlife": "fox OR wolf OR deer OR elephant OR tiger OR bird animal",
    "vehicles": "car OR motorcycle OR bicycle OR bus OR train vehicle",
    "food": "pizza OR burger OR fruit OR vegetables OR bread food",
    "nature": "forest OR mountain OR waterfall OR ocean OR landscape",
}

HEADERS = {
    "User-Agent": "FlyRankImageRelevanceCapstone/1.0 (educational dataset downloader)"
}


def load_manifest():
    if MANIFEST_PATH.exists():
        return json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))

    return {
        "dataset_name": "FlyRank Image Relevance Dataset",
        "version": "1.0",
        "minimum_images": 40,
        "categories": list(CATEGORIES),
        "images": [],
    }


def download_category(client, category, search_term, manifest):
    existing = {
        item["filename"]
        for item in manifest["images"]
    }

    existing_hashes = {
        item["sha256"]
        for item in manifest["images"]
        if item.get("sha256")
    }

    current_count = sum(
        item["category"] == category
        for item in manifest["images"]
    )

    if current_count >= TARGET_PER_CATEGORY:
        print(f"{category}: already has {current_count} images")
        return

    params = {
        "action": "query",
        "generator": "search",
        "gsrsearch": search_term,
        "gsrnamespace": 6,
        "gsrlimit": 50,
        "prop": "imageinfo",
        "iiprop": "url|extmetadata|mime",
        "iiurlwidth": 1200,
        "format": "json",
    }

    response = client.get(API_URL, params=params)
    response.raise_for_status()

    pages = response.json().get("query", {}).get("pages", {})

    for page in pages.values():
        if current_count >= TARGET_PER_CATEGORY:
            break

        image_info = page.get("imageinfo", [{}])[0]
        image_url = image_info.get("thumburl")
        mime_type = image_info.get("mime", "")

        if not image_url or not mime_type.startswith("image/"):
            continue

        metadata = image_info.get("extmetadata", {})

        license_name = metadata.get("LicenseShortName", {}).get("value", "")
        license_url = metadata.get("LicenseUrl", {}).get("value", "")
        artist = metadata.get("Artist", {}).get("value", "")
        description = metadata.get("ImageDescription", {}).get("value", "")
        source_url = image_info.get("descriptionurl", "")

        if not license_name:
            continue

        try:
            image_response = client.get(image_url)
            image_response.raise_for_status()
            content = image_response.content

            if not content or len(content) > MAX_IMAGE_SIZE:
                continue

            digest = hashlib.sha256(content).hexdigest()

            if digest in existing_hashes:
                continue

            with PILImage.open(__import__("io").BytesIO(content)) as image:
                image.verify()

            with PILImage.open(__import__("io").BytesIO(content)) as image:
                width, height = image.size
                image_format = image.format

            if (
                not width
                or not height
                or width * height > MAX_PIXELS
                or image_format not in {"JPEG", "PNG", "WEBP"}
            ):
                continue

            extension = {
                "JPEG": "jpg",
                "PNG": "png",
                "WEBP": "webp",
            }[image_format]

            filename = f"{digest[:20]}.{extension}"
            relative_path = f"data/images/dataset/{filename}"
            destination = IMAGE_DIR / filename

            if relative_path in existing:
                continue

            destination.write_bytes(content)

            manifest["images"].append({
                "filename": relative_path,
                "category": category,
                "subject": page.get("title", "").replace("File:", ""),
                "source_url": source_url,
                "license": license_name,
                "license_url": license_url,
                "author": artist,
                "description": description,
                "sha256": digest,
                "width": width,
                "height": height,
                "mime_type": mime_type,
            })

            existing.add(relative_path)
            existing_hashes.add(digest)
            current_count += 1

            print(f"Downloaded {category}: {filename}")
            time.sleep(0.2)

        except (
            httpx.HTTPError,
            UnidentifiedImageError,
            OSError,
            ValueError,
        ) as exc:
            print(f"Skipped {page.get('title', 'unknown')}: {exc}")

    print(f"{category}: {current_count}/{TARGET_PER_CATEGORY} images")


def main():
    IMAGE_DIR.mkdir(parents=True, exist_ok=True)
    MANIFEST_PATH.parent.mkdir(parents=True, exist_ok=True)

    manifest = load_manifest()

    with httpx.Client(
        headers=HEADERS,
        timeout=45.0,
        follow_redirects=True,
    ) as client:
        for category, search_term in CATEGORIES.items():
            print(f"\nSearching category: {category}")
            download_category(
                client,
                category,
                search_term,
                manifest,
            )

            MANIFEST_PATH.write_text(
                json.dumps(manifest, indent=2, ensure_ascii=False),
                encoding="utf-8",
            )

    print("\nDataset download finished.")

    for category in CATEGORIES:
        count = sum(
            item["category"] == category
            for item in manifest["images"]
        )
        print(f"{category}: {count} images")

    print(f"Total manifest images: {len(manifest['images'])}")


if __name__ == "__main__":
    main()
