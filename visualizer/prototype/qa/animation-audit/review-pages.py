"""Build small, contiguous review pages from the numbered native-frame contact sheets."""
import argparse
import json
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("decoded", type=Path, help="Full-motion decoder's decoded.json")
parser.add_argument("output", type=Path)
parser.add_argument("--regions", nargs="+", default=[])
args = parser.parse_args()
report = json.loads(args.decoded.read_text(encoding="utf-8"))
names = args.regions or list(report["sheets"])
timestamps = report["ptsSeconds"]
font = ImageFont.truetype("C:/Windows/Fonts/arial.ttf", 11)
columns, page_rows, thumb_width, margin = 20, 10, 71, 68
on_page = columns * page_rows

for name in names:
    sheet = report["sheets"][name]
    target = args.output / name
    target.mkdir(parents=True, exist_ok=True)
    if any(target.iterdir()):
        raise SystemExit(f"Choose an empty directory for {name}.")
    crop_width, crop_height = sheet["crop"][:2]
    thumb_height = max(32, round(thumb_width * crop_height / crop_width))
    n = 0
    for file_name in sheet["files"]:
        with Image.open(args.decoded.parent / name / file_name) as source:
            cell_width = (source.width - (sheet["columns"] - 1)) // sheet["columns"]
            cell_height = (source.height - (sheet["rows"] - 1)) // sheet["rows"]
            for i in range(sheet["columns"] * sheet["rows"]):
                if n == len(timestamps):
                    break
                if n % on_page == 0:
                    canvas = Image.new("RGB", (margin + columns * thumb_width, 20 + page_rows * (thumb_height + 1)), "#202020")
                    draw = ImageDraw.Draw(canvas)
                    last = min(n + on_page, len(timestamps)) - 1
                    draw.text((3, 2), f"{report['event']}  {report['cast']} / {report['room']}  {name}   frames {n}–{last}  sequential, left to right", fill="white", font=font)
                source_row, source_column = divmod(i, sheet["columns"])
                left = source_column * (cell_width + 1)
                top = source_row * (cell_height + 1)
                thumb = source.crop((left, top, left + cell_width, top + cell_height))
                thumb = thumb.resize((thumb_width, thumb_height), Image.Resampling.LANCZOS)
                row, column = divmod(n % on_page, columns)
                canvas.paste(thumb, (margin + column * thumb_width, 18 + row * (thumb_height + 1)))
                if column == 0:
                    draw.text((2, 19 + row * (thumb_height + 1)), f"{n} / {timestamps[n]:.2f}", fill="white", font=font)
                n += 1
                if n % on_page == 0 or n == len(timestamps):
                    canvas.save(target / f"{(n - 1) // on_page + 1:03d}.jpg", quality=80)
    assert n == report["frames"], f"Incomplete region {name}"
print(f"{len(names)} regions, {len(timestamps)} timestamped frames apiece")
