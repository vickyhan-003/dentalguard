import argparse
import csv
import io
import hashlib
import json
from pathlib import Path
from zipfile import ZipFile

import numpy as np
import torch
from PIL import Image, ImageOps
from torch import nn
from torch.nn import functional as F
from torch.utils.data import DataLoader, TensorDataset

SIGNS = ("visible_deposit", "gingival_redness", "visible_mass",
         "visible_bleeding", "crown_defect")
TARGETS = ("usable", *SIGNS)
VIEWS = ("front", "left", "right")


def pixels(source):
    with Image.open(source) as image:
        image = ImageOps.exif_transpose(image).convert("RGB")
        image.thumbnail((160, 160))
        image = ImageOps.pad(image, (160, 160), color=(127, 127, 127))
        return torch.from_numpy(np.asarray(image).copy()).permute(2, 0, 1).float() / 255


def load_split(archive, validation_ids):
    train, validation = [], []
    if validation_ids is None:
        validation_ids = set()
    seen = set()
    image_splits = {}
    with ZipFile(archive) as bundle:
        rows = csv.DictReader(io.StringIO(bundle.read("annotations.csv").decode("utf-8-sig")))
        for row in rows:
            dog, view = row["case_id"].strip(), row["view"].strip()
            filename = row["image_file"].strip()
            if view not in VIEWS or (dog, filename) in seen or not dog or not filename:
                raise ValueError(f"Invalid or duplicate image: {dog}/{filename}")
            seen.add((dog, filename))
            targets = [float(row[key].strip()) if row[key].strip() in ("0", "1")
                       else float("nan") for key in TARGETS]
            if targets[0] != 1:
                targets[1:] = [float("nan")] * len(SIGNS)
            if not any(np.isfinite(targets)):
                continue
            path = f"photos/{dog}/{row['image_file']}"
            contents = bundle.read(path)
            digest = hashlib.sha256(contents).hexdigest()
            is_validation = dog in validation_ids
            if image_splits.setdefault(digest, is_validation) != is_validation:
                raise ValueError("Identical image files appear in train and validation.")
            sample = (pixels(io.BytesIO(contents)), torch.tensor(targets), path)
            (validation if dog in validation_ids else train).append(sample)
    missing = validation_ids - {dog for dog, _ in seen}
    if missing or not train or (validation_ids and not validation):
        raise ValueError(f"Need labeled images in both splits. Unknown case IDs: {sorted(missing)}")
    return tuple((TensorDataset(torch.stack(images), torch.stack(labels)), list(paths))
                 for images, labels, paths in (zip(*group) for group in (train, validation) if group))


def network():
    return nn.Sequential(
        nn.Conv2d(3, 16, 5, stride=2, padding=2), nn.ReLU(), nn.MaxPool2d(2),
        nn.Conv2d(16, 32, 3, padding=1), nn.ReLU(), nn.MaxPool2d(2),
        nn.Conv2d(32, 64, 3, padding=1), nn.ReLU(),
        nn.AdaptiveAvgPool2d((4, 4)), nn.Flatten(),
        nn.Linear(64 * 4 * 4, len(TARGETS)),
    )


def coverage(labels):
    return {key: {"positive": int((column == 1).sum()), "negative": int((column == 0).sum())}
            for key, column in zip(TARGETS, labels.T)}


def average_precision(actual, scores):
    if not actual.any() or actual.all():
        return None
    order = scores.argsort(descending=True)
    ranked = scores[order]
    correct = actual[order].cumsum(0)
    last = torch.cat((ranked[1:] != ranked[:-1], torch.tensor([True])))
    hits = correct[last]
    precision = hits / torch.arange(1, len(actual) + 1)[last]
    increments = torch.diff(hits, prepend=hits.new_zeros(1))
    return float((precision * increments).sum() / hits[-1])


def dog_coverage(paths, targets):
    dogs = [path.split("/")[1] for path in paths]
    return {
        key: {
            "positive_dogs": len({dog for dog, y in zip(dogs, column) if y == 1}),
            "known_dogs": len({dog for dog, y in zip(dogs, column) if y.isfinite()}),
        }
        for key, column in zip(TARGETS, targets.T)
    }


def image_digests(archive, paths):
    with ZipFile(archive) as bundle:
        return sorted({hashlib.sha256(bundle.read(path)).hexdigest() for path in paths})


@torch.no_grad()
def evaluate(model, dataset, paths, supported, thresholds=None):
    images, targets = dataset.tensors
    logits = torch.cat([model(batch) for batch in images.split(32)])
    scores = logits.sigmoid()
    mask = targets.isfinite() & supported
    thresholds = [0.5] * len(TARGETS) if thresholds is None else thresholds
    statistics = {}
    for index, key in enumerate(TARGETS):
        valid = mask[:, index]
        actual = targets[valid, index] == 1
        predicted = scores[valid, index] >= thresholds[index]
        tp = int((actual & predicted).sum())
        tn = int((~actual & ~predicted).sum())
        fp = int((~actual & predicted).sum())
        fn = int((actual & ~predicted).sum())
        statistics[key] = {
            "tp": tp, "tn": tn, "fp": fp, "fn": fn,
            "sensitivity": tp / (tp + fn) if tp + fn else None,
            "specificity": tn / (tn + fp) if tn + fp else None,
            "precision": tp / (tp + fp) if tp + fp else None,
            "average_precision": average_precision(actual, scores[valid, index]),
        }

    passed_quality = supported[0] & (scores[:, 0] >= thresholds[0])
    gated_signs = {}
    for index, key in enumerate(SIGNS, 1):
        valid = mask[:, index]
        positive = targets[:, index] == 1
        reported = passed_quality & (scores[:, index] >= thresholds[index])
        gated_signs[key] = {
            "positives": int((valid & positive).sum()),
            "reported_positives": int((valid & positive & reported).sum()),
            "reported_false_positives": int((valid & ~positive & reported).sum()),
            "positives_blocked_by_quality": int((valid & positive & ~passed_quality).sum()),
        }

    predictions = []
    for path, expected, estimated in zip(paths, targets, scores):
        predictions.append({
            "image": path,
            "labels": {k: int(y) if y.isfinite() else None for k, y in zip(TARGETS, expected)},
            "scores": {k: float(y) if ok else None
                       for k, y, ok in zip(TARGETS, estimated, supported)},
        })
    loss = F.binary_cross_entropy_with_logits(
        logits[mask], targets[mask]).item() if mask.any() else None
    return {"loss": loss, "thresholds": dict(zip(TARGETS, thresholds)),
            "metrics": statistics, "gated_signs": gated_signs,
            "dog_coverage": dog_coverage(paths, targets), "predictions": predictions}


def train(args):
    if not np.isfinite(args.lr) or args.lr <= 0:
        raise ValueError('Learning rate must be positive and finite.')
    torch.manual_seed(42)
    (training, train_paths), (validation, val_paths) = load_split(args.archive, set(args.val_cases))
    groups = coverage(training.tensors[1])
    supported = torch.tensor([bool(groups[k]["positive"] and groups[k]["negative"])
                              for k in TARGETS])
    positives = torch.tensor([groups[k]["positive"] for k in TARGETS], dtype=torch.float32)
    negatives = torch.tensor([groups[k]["negative"] for k in TARGETS], dtype=torch.float32)
    positive_weight = torch.ones_like(positives)
    negative_weight = torch.ones_like(negatives)
    if args.balance:
        total = positives + negatives
        positive_weight[supported] = total[supported] / (2 * positives[supported])
        negative_weight[supported] = total[supported] / (2 * negatives[supported])
    model = network()
    previous = {}
    development_digests = set(image_digests(args.archive, train_paths + val_paths))
    development_cases = {path.split("/")[1] for path in train_paths + val_paths}
    if args.init_checkpoint:
        previous = torch.load(args.init_checkpoint, map_location="cpu", weights_only=True)
        if not {"development_cases", "development_image_digests"}.issubset(previous):
            raise ValueError("Initialization checkpoint lacks data provenance.")
        if set(args.val_cases).intersection(previous["development_cases"]) or set(
            image_digests(args.archive, val_paths)
        ).intersection(previous["development_image_digests"]):
            raise ValueError("Validation overlaps initialization checkpoint development data.")
        model.load_state_dict(previous["weights"])
        development_cases.update(previous["development_cases"])
        development_digests.update(previous["development_image_digests"])
    optimizer = torch.optim.AdamW(model.parameters(), lr=args.lr, weight_decay=0.01)
    report = {
        "initialization": str(args.init_checkpoint) if args.init_checkpoint else "random",
        "seed": 42, "optimizer": "AdamW", "weight_decay": 0.01,
        "batch_size": 8, "threshold": 0.5, "photometric_augmentation": args.augment,
        "quality_corruption_probability": 0.2 if args.quality_augment else 0.0,
        "validation_cases": sorted(set(args.val_cases)),
        "train_coverage": groups, "val_coverage": coverage(validation.tensors[1]),
        "supported": dict(zip(TARGETS, supported.tolist())),
        "class_weights": {key: {"negative": float(negative_weight[i]),
                                "positive": float(positive_weight[i])}
                          for i, key in enumerate(TARGETS)},
        "epochs": [],
    }
    for epoch in range(args.epochs):
        model.train()
        total, count = 0.0, 0
        for images, targets in DataLoader(training, batch_size=8, shuffle=True):
            if args.quality_augment:
                # Keep the original labeled examples and append training-only degraded copies.
                selected = (targets[:, 0] == 1) & (torch.rand(len(images)) < 0.2)
                degraded = images[selected]
                if len(degraded):
                    blurred = F.avg_pool2d(degraded, 21, stride=1, padding=10, count_include_pad=False)
                    washed_out = (degraded + 0.65).clamp(0, 1)
                    use_blur = torch.rand(len(degraded), 1, 1, 1) < 0.5
                    synthetic_labels = torch.full_like(targets[selected], float("nan"))
                    synthetic_labels[:, 0] = 0
                    images = torch.cat((images, torch.where(use_blur, blurred, washed_out)))
                    targets = torch.cat((targets, synthetic_labels))
            mask = targets.isfinite()
            if args.augment:
                shape = (images.shape[0], 1, 1, 1)
                contrast = 0.85 + 0.30 * torch.rand(shape)
                brightness = 0.16 * torch.rand(shape) - 0.08
                images = ((images - 0.5) * contrast + 0.5 + brightness).clamp(0, 1)
            logits = model(images)
            weights = torch.where(targets == 1, positive_weight, negative_weight)
            loss = F.binary_cross_entropy_with_logits(
                logits[mask], targets[mask], weight=weights[mask], reduction="sum")
            optimizer.zero_grad()
            (loss / mask.sum()).backward()
            optimizer.step()
            total += loss.item()
            count += int(mask.sum())
        model.eval()
        entry = {
            "epoch": epoch + 1,
            "learning_rate": optimizer.param_groups[0]["lr"],
            "optimization_loss": total / count,
            "train": evaluate(model, training, train_paths, supported),
            "validation": evaluate(model, validation, val_paths, supported),
        }
        report["epochs"].append(entry)
        print(json.dumps({"epoch": entry["epoch"], "lr": entry["learning_rate"],
                          "train_loss": entry["optimization_loss"],
                          "val_supported_loss": entry["validation"]["loss"]}))
    args.out.parent.mkdir(parents=True, exist_ok=True)
    torch.save({"weights": model.state_dict(), "supported": supported.tolist(),
                "validation_cases": sorted(set(args.val_cases)),
                "development_image_digests": sorted(development_digests),
                "development_cases": sorted(development_cases)}, args.out)
    report_path = args.report or args.out.with_suffix(".metrics.json")
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")


def predict(args):
    checkpoint = torch.load(args.checkpoint, map_location="cpu", weights_only=True)
    model = network().eval()
    model.load_state_dict(checkpoint["weights"])
    thresholds = checkpoint.get("thresholds", [0.5] * len(TARGETS))
    paths = {view: getattr(args, view) for view in VIEWS}
    if not any(paths.values()):
        raise ValueError("Supply at least one view.")
    result = {}
    with torch.no_grad():
        for view, path in paths.items():
            if path:
                scores = model(pixels(path).unsqueeze(0)).sigmoid()[0]
                result[view] = {key: float(score) if valid else None
                                for key, score, valid in zip(TARGETS, scores, checkpoint["supported"])}
    aggregate = {}
    for key in SIGNS:
        scores = [row[key] for row in result.values()
                  if row["usable"] is not None and row["usable"] >= thresholds[0] and row[key] is not None]
        aggregate[key] = max(scores, default=None)
    print(json.dumps({"experimental": True, "thresholds": dict(zip(TARGETS, thresholds)),
                      "views": result, "visible_sign_max": aggregate}, indent=2))


def test(args):
    checkpoint = torch.load(args.checkpoint, map_location="cpu", weights_only=True)
    ((dataset, paths),) = load_split(args.archive, set())
    cases = {path.split("/")[1] for path in paths}
    overlap = cases.intersection(checkpoint["development_cases"])
    if overlap:
        raise ValueError(f"Test cases overlap training or validation: {sorted(overlap)}")
    model = network().eval()
    model.load_state_dict(checkpoint["weights"])
    result = evaluate(model, dataset, paths, torch.tensor(checkpoint["supported"]),
                      checkpoint.get("thresholds"))
    known_images = checkpoint.get("development_image_digests")
    if known_images is not None and set(image_digests(args.archive, paths)).intersection(known_images):
        raise ValueError("Identical image files appear in development and testing.")
    result["identical_image_check"] = known_images is not None
    result["test_cases"] = sorted(cases)
    result["coverage"] = coverage(dataset.tensors[1])
    args.report.write_text(json.dumps(result, indent=2), encoding="utf-8")


def calibrate(args):
    checkpoint = torch.load(args.checkpoint, map_location="cpu", weights_only=True)
    (_, _), (dataset, paths) = load_split(args.archive, set(args.val_cases))
    expected = checkpoint.get("validation_cases")
    if expected is None or sorted(set(args.val_cases)) != expected:
        raise ValueError("Calibration must reuse the checkpoint's recorded validation cases.")
    model = network().eval()
    model.load_state_dict(checkpoint["weights"])
    supported = torch.tensor(checkpoint["supported"])
    original = evaluate(model, dataset, paths, supported)
    thresholds = []
    for key in TARGETS:
        pairs = [(row["labels"][key], row["scores"][key]) for row in original["predictions"]
                 if row["labels"][key] is not None and row["scores"][key] is not None]
        positives = [score for label, score in pairs if label == 1]
        negatives = [score for label, score in pairs if label == 0]
        if not positives or not negatives:
            thresholds.append(0.5)
            continue
        # Prefer fewer false positives when balanced accuracy ties.
        candidates = {0.5, 0.0, 1.0, *(score for _, score in pairs)}
        def rank(threshold):
            tpr = sum(score >= threshold for score in positives) / len(positives)
            tnr = sum(score < threshold for score in negatives) / len(negatives)
            return ((tpr + tnr) / 2, tnr, -abs(threshold - 0.5), threshold)
        thresholds.append(max(candidates, key=rank))
    checkpoint["thresholds"] = thresholds
    torch.save(checkpoint, args.out)
    result = evaluate(model, dataset, paths, supported, thresholds)
    args.report.write_text(json.dumps({"before": original, "after": result}, indent=2),
                           encoding="utf-8")


def main():
    parser = argparse.ArgumentParser()
    commands = parser.add_subparsers(required=True)
    fit = commands.add_parser("train")
    fit.add_argument("--archive", type=Path, required=True)
    fit.add_argument("--val-cases", nargs="+", required=True)
    fit.add_argument("--epochs", type=int, default=5, choices=range(1, 101), metavar="1-100")
    fit.add_argument("--quality-augment", action="store_true")
    fit.add_argument("--init-checkpoint", type=Path)
    fit.add_argument("--balance", action="store_true")
    fit.add_argument("--augment", action="store_true")
    fit.add_argument("--lr", type=float, default=0.001)
    fit.add_argument("--report", type=Path)
    fit.add_argument("--out", type=Path, required=True)
    fit.set_defaults(run=train)
    calibration = commands.add_parser("calibrate")
    calibration.add_argument("--archive", type=Path, required=True)
    calibration.add_argument("--checkpoint", type=Path, required=True)
    calibration.add_argument("--val-cases", nargs="+", required=True)
    calibration.add_argument("--out", type=Path, required=True)
    calibration.add_argument("--report", type=Path, required=True)
    calibration.set_defaults(run=calibrate)
    holdout = commands.add_parser("test")
    holdout.add_argument("--archive", type=Path, required=True)
    holdout.add_argument("--checkpoint", type=Path, required=True)
    holdout.add_argument("--report", type=Path, required=True)
    holdout.set_defaults(run=test)
    infer = commands.add_parser("predict")
    infer.add_argument("--checkpoint", type=Path, required=True)
    for view in VIEWS:
        infer.add_argument(f"--{view}", type=Path)
    infer.set_defaults(run=predict)
    args = parser.parse_args()
    args.run(args)


if __name__ == "__main__":
    main()
