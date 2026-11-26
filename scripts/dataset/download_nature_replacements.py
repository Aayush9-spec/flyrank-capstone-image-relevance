import hashlib
import json
import time
from io import BytesIO
from pathlib import Path

import httpx
from PIL import Image, UnidentifiedImageError

ROOT = Path(__file__).resolve().parents[2]
OUTPUT = ROOT / "data/images/replacements"
MANIFEST = ROOT / "data/metadata/replacement_candidates.json"
API = "https://commons.wikimedia.org/w/api.php"

QUERIES = [
    "mountain lake landscape photograph",
    "green forest landscape photograph",
    "waterfall natural landscape photograph",
    "river valley landscape photograph",
    "mountain valley landscape photograph",
]

HEADERS = {
    "User-Agent": "FlyRankImageRelevanceCapstone/1.0 (educational project)"
}


def main():
    OUTPUT.mkdir(parents=True, exist_ok=True)
    records = json.loads(MANIFEST.read_text(encoding="utf-8"))
    seen = {item["sha256"] for item in records}
    downloaded = 0

    with httpx.Client(
        headers=HEADERS, timeout=60, follow_redirects=True
    ) as client:
        for query in QUERIES:
            if downloaded >= 3:
                break

            print(f"\nSearching: {query}")

            for attempt in range(4):
                try:
                    response = client.get(API, params={
                        "action": "query",
                        "generator": "search",
                        "gsrsearch": query,
                        "gsrnamespace": 6,
                        "gsrlimit": 50,
                        "prop": "imageinfo",
                        "iiprop": "url|extmetadata|mime",
                        "iiurlwidth": 1200,
                        "format": "json",
                    })

                    if response.status_code == 429:
                        wait = 30 * (attempt + 1)
                        print(f"Rate limited. Waiting {wait} seconds.")
                        time.sleep(wait)
                        continue

                    response.raise_for_status()
                    pages = response.json().get("query", {}).get("pages", {})

                    for page in pages.values():
                        info = page.get("imageinfo", [{}])[0]
                        metadata = info.get("extmetadata", {})
                        url = info.get("thumburl")
                        license_name = metadata.get(
                            "LicenseShortName", {}
                        ).get("value", "")
                        source_url = info.get("descriptionurl", "")

                        if not url or not license_name or not source_url:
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
                                fmt = image.format
                        except (UnidentifiedImageError, OSError):
                            continue

                        if (
                            width * height > 25_000_000
                            or fmt not in {"JPEG", "PNG", "WEBP"}
                        ):
                            continue

                        extension = {
                            "JPEG": "jpg",
                            "PNG": "png",
                            "WEBP": "webp",
                        }[fmt]

                        filename = f"{digest[:20]}.{extension}"
                        (OUTPUT / filename).write_bytes(content)

                        records.append({
                            "filename": f"data/images/replacements/{filename}",
                            "category": "nature",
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
                            "mime_type": info.get("mime", ""),
                        })

                        seen.add(digest)
                        downloaded += 1
                        print("Downloaded:", filename)
                        print("Source:", page.get("title", ""))
                        break

                    break

                except (httpx.HTTPError, OSError, ValueError) as exc:
                    print("Request failed:", exc)
                    time.sleep(15)

            time.sleep(15)

    MANIFEST.write_text(
        json.dumps(records, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    print(f"\nNew nature images downloaded: {downloaded}")
    print(f"Total candidates: {len(records)}")


if __name__ == "__main__":
    main()
