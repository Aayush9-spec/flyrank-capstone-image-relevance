import json
import re
from html import unescape
from pathlib import Path


MANIFEST = Path("data/metadata/images.json")

LICENSE_REFERENCES = {
    "CC0": (
        "https://creativecommons.org/publicdomain/zero/1.0/"
    ),
    "Public domain": (
        "https://creativecommons.org/publicdomain/mark/1.0/"
    ),
}


def clean_html(value):
    value = re.sub(r"<[^>]*>", " ", value or "")
    value = unescape(value)
    return " ".join(value.split())


def main():
    data = json.loads(MANIFEST.read_text(encoding="utf-8"))

    for image in data["images"]:
        image["author"] = clean_html(image.get("author", ""))

        if not image["author"]:
            image["author"] = "Not credited in source metadata"
            image["author_attribution_status"] = "not_listed"
        else:
            image["author_attribution_status"] = "listed"

        license_name = image.get("license", "")

        if not image.get("license_url"):
            reference = LICENSE_REFERENCES.get(license_name)

            if reference:
                image["license_url"] = reference

                if license_name == "Public domain":
                    image["license_url_type"] = (
                        "public_domain_mark_reference"
                    )
                else:
                    image["license_url_type"] = "license"

    MANIFEST.write_text(
        json.dumps(data, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    print("Attribution cleanup completed.")
    print("Total records:", len(data["images"]))
    print(
        "Missing license URLs:",
        sum(not x.get("license_url") for x in data["images"]),
    )
    print(
        "Missing authors:",
        sum(not x.get("author") for x in data["images"]),
    )


if __name__ == "__main__":
    main()
