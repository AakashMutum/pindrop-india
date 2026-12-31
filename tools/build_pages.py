"""Build a GitHub Pages tree from the verified local game and held-out JPEGs."""
import csv
import json
import math
import shutil
import sys
from pathlib import Path

from PIL import Image

GAME = Path(__file__).resolve().parents[1]


def build(dest):
    if dest.resolve().is_relative_to(GAME):
        raise ValueError("Build in a separate directory outside the source checkout")
    data = json.loads((GAME / "rounds.json").read_bytes())
    cards = data["cards"]
    if len(cards) != 8212 or len({c["id"] for c in cards}) != 8212:
        raise ValueError("Import the complete evaluation deck first")
    dest.mkdir(parents=True, exist_ok=True)
    if (dest / "deck.json").exists():
        raise ValueError("Remove the obsolete public answer file before building")
    public = GAME / "public"

    with (dest / "credits.csv").open("w", encoding="utf8", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(["file", "contributor", "source", "license", "changes"])
        for c in cards:
            key = c["id"]
            if not key.isdecimal() or not c["author"] or not all(map(math.isfinite, c["actual"] + c["guess"])):
                raise ValueError("Invalid card")
            name = f"photos/{key[-2:]}/{key}.jpg"
            src = GAME / "cache" / "test-photos" / f"{key}.jpg"
            with Image.open(src) as image:
                image.load()
                if image.format != "JPEG" or image.getexif():
                    raise ValueError(f"Unexpected image or metadata on {key}")
            target = dest / name
            target.parent.mkdir(parents=True, exist_ok=True)
            if not target.exists() or target.read_bytes() != src.read_bytes():
                shutil.copyfile(src, target)
            writer.writerow([name, c["author"], f"https://www.mapillary.com/app/?pKey={key}",
                             "https://creativecommons.org/licenses/by-sa/4.0/", "Resized, recompressed"])

    report = json.loads((GAME / "benchmark.json").read_bytes())
    if any(report[k] != data["report"][k] for k in report):
        raise ValueError("The benchmark does not match the loaded game")
    report["split"] = data["report"]["split"]
    (dest / "report.json").write_text(json.dumps(dict(report=report, available=len(cards)),
        ensure_ascii=False, allow_nan=False, separators=(",", ":")), encoding="utf8")
    copy_site(public, dest)
    print(f"Built {len(cards)} credited photographs")


def copy_site(public, dest):
    for name in ("style.css", "map.json", "game.js", "pages.js", "oxanium.woff2", "oxanium-license.txt"):
        shutil.copyfile(public / name, dest / name)
    html = (public / "index.html").read_text(encoding="utf8")
    html = html.replace('<script defer src="game.js?v=3">', '<script defer src="pages.js?v=3"></script><script defer src="game.js?v=3">')
    (dest / "index.html").write_text(html, encoding="utf8")
    (dest / ".nojekyll").touch()


if __name__ == "__main__":
    build(Path(sys.argv[1]))
