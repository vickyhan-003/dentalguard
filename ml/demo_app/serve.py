"""Local DentalGuard demonstration using a synthetic-only checkpoint."""
import argparse
import base64
import binascii
import io
import json
import shutil
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from zipfile import ZipFile
from urllib.parse import urlsplit

import torch
from PIL import Image

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent))
from oral_screen import SIGNS, TARGETS, VIEWS, network, pixels

DATA = ROOT.parent / "study_v7"
BOARD = {
    "/hardware.html": (ROOT / "hardware.html", "text/html; charset=utf-8"),
    "/board/hardware-interactive.html": (ROOT / "board" / "hardware-interactive.html", "text/html; charset=utf-8"),
    **{f"/board/hardware-{i}.png": (ROOT / "board" / f"hardware-{i}.png", "image/png") for i in range(1, 4)},
    "/board/hardware.pdf": (ROOT / "board" / "hardware.pdf", "application/pdf"),
    "/board/loss.png": (ROOT / "board" / "loss.png", "image/png"),
    "/board/development.zip": (DATA / "development.zip", "application/zip"),
    "/board/holdout.zip": (DATA / "holdout.zip", "application/zip"),
    "/board/model.metrics.json": (ROOT / "model.metrics.json", "application/json"),
    "/board/evaluation.json": (ROOT / "evaluation.json", "application/json"),
}
MAX_IMAGE = 8 * 1024 * 1024
MAX_REQUEST = 4 * MAX_IMAGE + 8192
MAX_PIXELS = 24_000_000
SAMPLES = {
    "three": ("三视角示例 · 训练数据", "development", {view: f"A/A-{view}.png" for view in VIEWS}),
    "deposit": ("清晰 · 可见沉积", "holdout", {"right": "V7-07/V7-07-right.png"}),
    "bleeding": ("清晰 · 可见血迹", "holdout", {"left": "V7-03/V7-03-left.png"}),
    "blur": ("差图 · 运动模糊", "holdout", {"left": "V7-06/V7-06-left.png"}),
}


def sample_bytes(sample, view):
    _, archive, views = SAMPLES[sample]
    with ZipFile(DATA / f"{archive}.zip") as bundle:
        return bundle.read(f"photos/{views[view]}")


def decode_image(value):
    if not isinstance(value, str):
        raise ValueError("图片编码无效")
    data = base64.b64decode(value, validate=True)
    if not data or len(data) > MAX_IMAGE:
        raise ValueError("每张图片须小于或等于 8 MB")
    with Image.open(io.BytesIO(data)) as image:
        if image.format not in {"JPEG", "PNG", "WEBP"}:
            raise ValueError("支持 JPG、PNG 和 WebP")
        if image.width * image.height > MAX_PIXELS:
            raise ValueError("图片不能超过 2400 万像素")
    return data


def handler(checkpoint, evaluation, training):
    model = network().eval()
    model.load_state_dict(checkpoint["weights"])
    thresholds = dict(zip(TARGETS, checkpoint.get("thresholds", [0.5] * len(TARGETS))))
    supported = checkpoint["supported"]

    class DemoHandler(BaseHTTPRequestHandler):
        def send_body(self, body, content_type, status=200):
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            self.wfile.write(body)

        def send_json(self, payload, status=200):
            self.send_body(json.dumps(payload, ensure_ascii=False).encode(), "application/json", status)

        def do_GET(self):
            route = urlsplit(self.path).path
            if route in {"/", "/models.html"}:
                self.send_body((ROOT / "index.html").read_bytes(), "text/html; charset=utf-8")
            elif route in BOARD:
                path, content_type = BOARD[route]
                with path.open("rb") as stream:
                    self.send_response(200)
                    self.send_header("Content-Type", content_type)
                    self.send_header("Content-Length", str(path.stat().st_size))
                    self.send_header("X-Content-Type-Options", "nosniff")
                    if path.name == "hardware-interactive.html":
                        self.send_header("Content-Security-Policy", "sandbox allow-scripts; default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src data: blob:;")
                    if path.suffix == ".zip":
                        self.send_header("Content-Disposition", f'attachment; filename="{path.name}"')
                    self.end_headers()
                    shutil.copyfileobj(stream, self.wfile)
            elif route == "/api/info":
                epochs = training["epochs"]
                self.send_json({
                    "samples": {key: {"title": title, "views": list(views)}
                                for key, (title, _, views) in SAMPLES.items()},
                    "thresholds": thresholds,
                    "training": {"epochs": len(epochs), "validation_loss": epochs[-1]["validation"]["loss"],
                                 "train_images": len(epochs[-1]["train"]["predictions"]),
                                 "validation_images": len(epochs[-1]["validation"]["predictions"]),
                                 "curve": [e["validation"]["loss"] for e in epochs]},
                    "evaluation": {key: evaluation[key] for key in
                                   ("loss", "metrics", "gated_signs", "test_cases")},
                })
            elif route.startswith("/samples/"):
                parts = route.split("/")
                if len(parts) == 4 and parts[2] in SAMPLES and parts[3] in SAMPLES[parts[2]][2]:
                    self.send_body(sample_bytes(parts[2], parts[3]), "image/png")
                else:
                    self.send_error(404)
            else:
                self.send_error(404)

        def do_POST(self):
            if self.path != "/api/predict":
                self.send_error(404)
                return
            try:
                length = int(self.headers.get("Content-Length", 0))
                if not 0 < length <= MAX_REQUEST or self.headers.get_content_type() != "application/json":
                    raise ValueError("无效请求或图片过大")
                payload = json.loads(self.rfile.read(length))
                if not isinstance(payload, dict):
                    raise ValueError("无效的推理请求")
                if set(payload) == {"sample"} and isinstance(payload["sample"], str) and payload["sample"] in SAMPLES:
                    key = payload["sample"]
                    inputs = {view: sample_bytes(key, view) for view in SAMPLES[key][2]}
                elif set(payload) == {"images"} and isinstance(payload["images"], dict):
                    images = payload["images"]
                    if not images or not set(images) <= set(VIEWS):
                        raise ValueError("请选择一到三张图片")
                    inputs = {view: decode_image(value) for view, value in images.items()}
                else:
                    raise ValueError("请选择内置示例或上传图片")
                batch = torch.stack([pixels(io.BytesIO(data)) for data in inputs.values()])
            except (ValueError, TypeError, OSError, binascii.Error, Image.DecompressionBombError) as exc:
                self.send_json({"error": str(exc) if isinstance(exc, ValueError) else "图片无法读取"}, 400)
                return

            with torch.inference_mode():
                scores = model(batch).sigmoid().tolist()
            views = {view: {k: v if ok else None for k, v, ok in zip(TARGETS, row, supported)}
                     for view, row in zip(inputs, scores)}
            passed = [row for row in views.values()
                      if row["usable"] is not None and row["usable"] >= thresholds["usable"]]
            aggregate = {key: max((row[key] for row in passed if row[key] is not None), default=None)
                         for key in SIGNS}
            self.send_json({"views": views, "aggregate": aggregate})

    return DemoHandler


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()
    torch.set_num_threads(2)
    checkpoint = torch.load(ROOT / "model.pt", map_location="cpu", weights_only=True)
    evaluation = json.loads((ROOT / "evaluation.json").read_text())
    training = json.loads((ROOT / "model.metrics.json").read_text())
    with ThreadingHTTPServer((args.host, args.port), handler(checkpoint, evaluation, training)) as server:
        print(f"DentalGuard demo: http://127.0.0.1:{args.port}", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
