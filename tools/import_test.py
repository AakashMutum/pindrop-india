"""Build a local game deck from the two private notebook outputs."""
import sys
from pathlib import Path
from zipfile import ZipFile

import train


def main(photos, results):
    dest = train.game / "cache" / "test-photos"
    dest.mkdir(parents=True, exist_ok=True)
    with ZipFile(photos) as archive:
        for split in ("train", "test"):
            name = f"india_{split}.csv"
            path = train.root / name
            raw = archive.read(name)
            if path.exists() and path.read_bytes().splitlines() != raw.splitlines():
                raise ValueError(f"Conflicting metadata in {name}")
            if not path.exists():
                path.write_bytes(raw)
        meta, part = train.metadata()
        report, predictions = train.read_kaggle(results, meta, part)
        if len(predictions) != 8212:
            raise ValueError("Expected the complete 8,212-photo evaluation")
        for key, _ in predictions:
            photo_id = meta[key]["id"]
            if not photo_id.isdecimal():
                raise ValueError("Invalid photo ID")
            image = archive.read(f"ph/{key}.jpg")
            if not (image.startswith(b"\xff\xd8") and image.endswith(b"\xff\xd9")):
                raise ValueError(f"Invalid JPEG for {key}")
            target = dest / f"{photo_id}.jpg"
            tmp = target.with_suffix(".tmp")
            tmp.write_bytes(image)
            tmp.replace(target)
    train.export(report, predictions, meta, part)


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("Usage: python tools/import_test.py india_photos.zip india_result.zip")
    main(*map(Path, sys.argv[1:]))
