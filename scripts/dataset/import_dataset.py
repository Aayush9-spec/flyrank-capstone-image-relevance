import json
import time
from pathlib import Path

import httpx


ROOT = Path(__file__).resolve().parents[2]
MANIFEST = ROOT / "data/metadata/images.json"
API_URL = "http://127.0.0.1:8000"
BATCH_SIZE = 5


def main():
    data = json.loads(MANIFEST.read_text(encoding="utf-8"))
    images = data["images"]

    print(f"Dataset images: {len(images)}")
    print(f"Batch size: {BATCH_SIZE}")

    with httpx.Client(timeout=900.0) as client:
        for start in range(0, len(images), BATCH_SIZE):
            batch = images[start:start + BATCH_SIZE]
            files = []

            try:
                for item in batch:
                    path = ROOT / item["filename"]
                    if not path.is_file():
                        raise FileNotFoundError(path)

                    files.append((
                        "files",
                        (path.name, path.open("rb"), "image/jpeg"),
                    ))

                print(
                    f"\nUploading batch "
                    f"{start // BATCH_SIZE + 1}/"
                    f"{(len(images) + BATCH_SIZE - 1) // BATCH_SIZE}"
                )

                response = client.post(
                    f"{API_URL}/images/batch-upload",
                    params={"tenant_id": 1},
                    files=files,
                )
                response.raise_for_status()

                result = response.json()
                print("Batch ID:", result["batch_id"])
                print("Uploaded:", result["total_files"])

                for item in result["items"]:
                    print(
                        item["filename"],
                        "-> image ID:",
                        item["image_id"],
                        "| job ID:",
                        item["job_id"],
                    )

                time.sleep(1)

            finally:
                for _, (_, file_handle, _) in files:
                    file_handle.close()

    print("\nDataset import requests completed.")


if __name__ == "__main__":
    main()
