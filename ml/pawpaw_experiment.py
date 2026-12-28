"""Compare weak supervision and semi-supervised consistency on PawPawHealth."""
import argparse
import copy
import io
import json
from collections import defaultdict
from pathlib import Path
from zipfile import ZipFile

import torch
from torch.nn import functional as F

from oral_screen import TARGETS, image_digests, load_split, network, pixels

CATEGORIES = {"sarro": 1, "gingi": 2}


def public_samples(archive):
    groups = {}
    with ZipFile(archive) as bundle:
        for member in sorted(bundle.namelist()):
            if not member.endswith("_annotations.coco.json"):
                continue
            split = member.split("/")[0]
            data = json.loads(bundle.read(member))
            categories = {c["id"]: CATEGORIES[c["name"]] for c in data["categories"]
                          if c["name"] in CATEGORIES}
            labels = defaultdict(set)
            for annotation in data["annotations"]:
                category = categories.get(annotation["category_id"])
                if category is not None and annotation.get("segmentation"):
                    labels[annotation["image_id"]].add(category)
            for image in data["images"]:
                filename = image["file_name"]
                key = filename.split(".rf.", 1)[0].casefold()
                path = f"{split}/{filename}"
                present = labels[image["id"]]
                # Prefer a labeled export and keep only one representative per filename.
                rank = (len(present), split != "train", path)
                if key not in groups or rank > groups[key][0]:
                    groups[key] = (rank, path, present)
        paths, images, targets = [], [], []
        for _, path, present in groups.values():
            paths.append(path)
            images.append(pixels(io.BytesIO(bundle.read(path))))
            target = torch.full((len(TARGETS),), float("nan"))
            for column in present:
                target[column] = 1
            targets.append(target)
    return torch.stack(images), torch.stack(targets), paths


def run(args):
    torch.set_num_threads(2)
    checkpoint = torch.load(args.checkpoint, map_location="cpu", weights_only=True)
    (training, _), _ = load_split(args.development, set(checkpoint["validation_cases"]))
    external_images, labels, paths = public_samples(args.public)
    external_digests = set(image_digests(args.public, paths))
    if external_digests.intersection(checkpoint["development_image_digests"]):
        raise ValueError("Public images overlap the base development data.")
    print(json.dumps({"filename_groups": len(paths), "positive_images": {
        TARGETS[i]: int((labels[:, i] == 1).sum()) for i in CATEGORIES.values()},
        "images_without_either_annotation": int((~labels.isfinite().any(1)).sum())}), flush=True)
    with ZipFile(args.holdout) as bundle:
        holdout_paths = [n for n in bundle.namelist() if n.startswith("photos/") and not n.endswith("/")]
    if external_digests.intersection(image_digests(args.holdout, holdout_paths)):
        raise ValueError("Public images overlap the holdout.")
    args.output.mkdir(parents=True, exist_ok=True)
    for mode in ("weak", "semi"):
        torch.manual_seed(42)
        model = network()
        model.load_state_dict(checkpoint["weights"])
        optimizer = torch.optim.AdamW(model.parameters(), lr=0.0002)
        log = []
        for epoch in range(3):
            counts = {"weak_labels": 0, "pseudo_labels": 0, "pseudo_positive": 0}
            totals = torch.zeros(3)
            for indices in torch.randperm(len(paths)).split(16):
                syn_images, syn_labels = training[torch.randint(len(training), (8,))]
                public = external_images[indices]
                known = labels[indices, 1:3]
                gain = 0.85 + 0.30 * torch.rand(len(indices), 1, 1, 1)
                augmented = ((public - 0.5) * gain + 0.5).clamp(0, 1)
                scores = model(augmented)[:, 1:3]
                mask = syn_labels.isfinite()
                supervised = F.binary_cross_entropy_with_logits(model(syn_images)[mask], syn_labels[mask])
                annotated = known.isfinite()
                weak = F.softplus(-scores[annotated]).sum() / max(1, int(annotated.sum()))
                consistency = scores.sum() * 0
                counts["weak_labels"] += int(annotated.sum())
                if mode == "semi":
                    with torch.no_grad():
                        teacher = model(public)[:, 1:3].sigmoid()
                        confident = ~annotated & ((teacher >= .8) | (teacher <= .2))
                    consistency = F.binary_cross_entropy_with_logits(
                        scores[confident], teacher[confident], reduction="sum"
                    ) / max(1, int(confident.sum()))
                    counts["pseudo_labels"] += int(confident.sum())
                    counts["pseudo_positive"] += int((confident & (teacher >= .8)).sum())
                loss = supervised + 0.25 * weak + 0.1 * consistency
                optimizer.zero_grad()
                loss.backward()
                optimizer.step()
                totals += torch.tensor([supervised.item(), weak.item(), consistency.item()])
            log.append({"epoch": epoch + 1, **counts, "loss_components": (totals / len(torch.randperm(len(paths)).split(16))).tolist()})
            print(mode, log[-1], flush=True)
        result = copy.copy(checkpoint)
        result.pop("thresholds", None)
        result["weights"] = model.state_dict()
        result["development_image_digests"] = sorted(external_digests.union(checkpoint["development_image_digests"]))
        torch.save(result, args.output / f"{mode}.pt")
        (args.output / f"{mode}.training.json").write_text(json.dumps(log, indent=2), encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("public", "development", "checkpoint", "holdout", "output"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    run(parser.parse_args())
