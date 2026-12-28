"""Pack a reviewed image manifest into disjoint DentalGuard archives."""
import argparse
import csv
import hashlib
import io
import json
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

from PIL import Image

LABELS = ("usable", "visible_deposit", "gingival_redness", "visible_mass",
          "visible_bleeding", "crown_defect")
FIELDS = ("case_id", "visit_id", "view", "file", "split", "source", "license",
          "reviewed_by", *LABELS)


def pack(manifest, output):
    with manifest.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        if not set(FIELDS).issubset(reader.fieldnames or []):
            raise ValueError(f"Manifest requires columns: {', '.join(FIELDS)}")
        records = [dict((key, (row[key] or "").strip()) for key in FIELDS) for row in reader]

    root = manifest.resolve().parent
    dogs, digests, images = {}, {}, set()
    groups = {"development": [], "holdout": []}
    validation = set()
    for row in records:
        dog = row["case_id"]
        if not dog or any(c not in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-" for c in dog):
            raise ValueError(f"Invalid case ID: {dog!r}")
        view, split = row["view"], row["split"]
        if view not in {"front", "left", "right"} or split not in {"train", "validation", "test"}:
            raise ValueError(f"Invalid view or split for {dog}")
        if not all(row[field] for field in ("visit_id", "source", "license", "reviewed_by")):
            raise ValueError(f"Missing review or provenance for {dog}")
        if dogs.setdefault(dog, split) != split:
            raise ValueError(f"Dog appears in multiple splits: {dog}")
        for key in LABELS:
            if row[key] not in {"0", "1", "uncertain", ""}:
                raise ValueError(f"Invalid {key} for {dog}")
        if row["usable"] not in {"0", "1"}:
            raise ValueError(f"Review image quality before including {dog}")
        if row["usable"] == "0":
            row.update({key: "uncertain" for key in LABELS[1:]})

        path = (root / row["file"]).resolve()
        if not path.is_relative_to(root):
            raise ValueError(f"Image path escapes the manifest directory: {row['file']}")
        image = path.read_bytes()
        with Image.open(io.BytesIO(image)) as decoded:
            decoded.verify()
        digest = hashlib.sha256(image).hexdigest()
        if digest in digests:
            raise ValueError(f"Duplicate image for {dog} and {digests[digest]}")
        digests[digest] = dog
        filename = path.name
        target = f"photos/{dog}/{filename}"
        if target in images:
            raise ValueError(f"Duplicate archive path: {target}")
        images.add(target)
        row["image_file"] = filename
        groups["holdout" if split == "test" else "development"].append((target, image, row))
        if split == "validation":
            validation.add(dog)

    if set(dogs.values()) != {"train", "validation", "test"}:
        raise ValueError("Supply reviewed images in all three splits.")
    output.mkdir(parents=True, exist_ok=False)
    for group, entries in groups.items():
        data = io.StringIO(newline="")
        writer = csv.DictWriter(data, fieldnames=(*FIELDS, "image_file"))
        writer.writeheader()
        with ZipFile(output / f"{group}.zip", "x", ZIP_DEFLATED) as bundle:
            for target, image, row in entries:
                bundle.writestr(target, image)
                writer.writerow(row)
            bundle.writestr("annotations.csv", data.getvalue().encode("utf-8-sig"))
    (output / "split.json").write_text(json.dumps({"validation_cases": sorted(validation),
                                                    "dog_splits": dogs}, indent=2), encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    pack(args.manifest, args.output)
