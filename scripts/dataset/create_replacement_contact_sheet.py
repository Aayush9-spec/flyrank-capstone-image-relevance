import json
from pathlib import Path
from PIL import Image, ImageDraw

manifest = json.loads(
    Path("data/metadata/replacement_candidates.json").read_text()
)

items = manifest
columns = 4
cell_width = 250
cell_height = 210

sheet = Image.new(
    "RGB",
    (columns * cell_width, ((len(items) + columns - 1) // columns) * cell_height),
    "white",
)
draw = ImageDraw.Draw(sheet)

for index, item in enumerate(items):
    image = Image.open(item["filename"]).convert("RGB")
    image.thumbnail((230, 165))

    x = (index % columns) * cell_width + (cell_width - image.width) // 2
    y = (index // columns) * cell_height

    sheet.paste(image, (x, y))
    label = f"{index + 1}. {item['category']} | {item['source_title']}"
    draw.text(
        ((index % columns) * cell_width + 8, y + 170),
        label[:38],
        fill="black",
    )

sheet.save("data/images/replacements/contact-sheet.jpg")
print("Saved: data/images/replacements/contact-sheet.jpg")
