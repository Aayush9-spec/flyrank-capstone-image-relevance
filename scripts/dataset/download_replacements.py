import hashlib
import json
import time
from io import BytesIO
from pathlib import Path

import httpx
from PIL import Image, UnidentifiedImageError

ROOT = Path(__file__).resolve().parents[2]
OUTPUT_DIR = ROOT / "data/images/replacements"
MANIFEST = ROOT / "data/metadata/replacement_candidates.json"
API_URL = "https://commons.wikimedia.org/w/api.php"

SEARCHES = {
    "wildlife": [
        "red fox wildlife photograph",
        "gray wolf wildlife photograph",
        "wild deer photograph",
        "elephant in natural habitat photograph",
        "wild tiger photograph",
        "eagle bird wildlife photograph",
        "lion wildlife photograph",
        "bear wildlife photograph",
        "giraffe wildlife photograph",
        "zebra wildlife photograph",
    ],
    "vehicles": ["car automobile photograph"],
    "food": ["fresh food meal photograph", "prepared food on plate photograph"],
    "nature": [
        "mountain landscape photograph",
        "lake landscape photograph",
        "river nature photograph",
    ],
}

HEADERS = {
    "User-Agent": "FlyRankImageRelevanceCapstone/1.0 (educational project)"
}


def main():
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    records = []
    seen = set()

    with httpx.Client(
        headers=HEADERS, timeout=45, follow_redirects=True
    ) as client:
        for category, queries in SEARCHES.items():
            for query in queries:
                print(f"\nSearching: {query}")

                params = {
                    "action": "query",
                    "generator": "search",
                    "gsrsearch": query,
                    "gsrnamespace": 6,
                    "gsrlimit": 50,
                    "prop": "imageinfo",
                    "iiprop": "url|extmetadata|mime",
                    "iiurlwidth": 1200,
                    "format": "json",
                }

                try:
                    response = client.get(API_URL, params=params)
                    response.raise_for_status()
                    pages = response.json().get("query", {}).get("pages", {})

                    downloaded = False

                    for page in pages.values():
                        info = page.get("imageinfo", [{}])[0]
                        url = info.get("thumburl")
                        mime = info.get("mime", "")
                        metadata = info.get("extmetadata", {})

                        license_name = metadata.get(
                            "LicenseShortName", {}
                        ).get("value", "")
                        source_url = info.get("descriptionurl", "")

                        if not url or not mime.startswith("image/"):
                            continue
                        if not license_name or not source_url:
                            continue

                        image_response = client.get(url)
                        image_response.raise_for_status()
                        content = image_response.content

                        if not content or len(content) > 10 * 1024 * 1024:
                            continue

                        digest = hashlib.sha256(content).hexdigest()
                        if digest in seen:
                            continue

                        try:
                            with Image.open(BytesIO(content)) as image:
                                image.verify()
                            with Image.open(BytesIO(content)) as image:
                                width, height = image.size
                                image_format = image.format
                        except (UnidentifiedImageError, OSError):
                            continue

                        if (
                            width * height > 25_000_000
                            or image_format not in {"JPEG", "PNG", "WEBP"}
                        ):
                            continue

                        extension = {
                            "JPEG": "jpg",
                            "PNG": "png",
                            "WEBP": "webp",
                        }[image_format]

                        filename = f"{digest[:20]}.{extension}"
                        (OUTPUT_DIR / filename).write_bytes(content)
                        seen.add(digest)

                        records.append({
                            "filename": f"data/images/replacements/{filename}",
                            "category": category,
                            "search_query": query,
                            "source_title": page.get("title", ""),
                            "source_url": source_url,
                            "license": license_name,
                            "license_url": metadata.get(
                                "LicenseUrl", {}
                            ).get("value", ""),
                            "author": metadata.get(
                                "Artist", {}
                            ).get("value", ""),
                            "sha256": digest,
                            "width": width,
                            "height": height,
                            "mime_type": mime,
                        })

                        print("Downloaded:", filename)
                        downloaded = True
                        break

                    if not downloaded:
                        print("No suitable candidate found for this query.")

                except (httpx.HTTPError, OSError, ValueError) as exc:
                    print("Search failed:", exc)

                time.sleep(0.3)

    MANIFEST.write_text(
        json.dumps(records, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    print(f"\nDownloaded candidates: {len(records)}")
    print(f"Candidate manifest: {MANIFEST}")


if __name__ == "__main__":
    main()
