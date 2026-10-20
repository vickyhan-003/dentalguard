import hashlib
from dataclasses import dataclass
from io import BytesIO
from PIL import Image, ImageOps
import cv2
import numpy as np

ALLOWED = {"image/jpeg", "image/png", "image/webp"}

@dataclass
class QualityResult:
    width: int; height: int; blur: float; brightness: float; status: str
    issues: list[str]; sha256: str; image: Image.Image

def inspect_image(content: bytes, content_type: str) -> QualityResult:
    if content_type not in ALLOWED:
        raise ValueError("仅支持 JPEG、PNG 或 WebP 图片")
    image = ImageOps.exif_transpose(Image.open(BytesIO(content))).convert("RGB")
    width, height = image.size
    gray = cv2.cvtColor(np.array(image), cv2.COLOR_RGB2GRAY)
    blur = float(cv2.Laplacian(gray, cv2.CV_64F).var())
    brightness = float(gray.mean())
    issues = []
    if min(width, height) < 480: issues.append("分辨率不足")
    if blur < 65: issues.append("图片模糊")
    if brightness < 45: issues.append("图片过暗")
    if float((gray > 245).mean()) > .35: issues.append("图片过曝")
    return QualityResult(width, height, blur, brightness, "acceptable" if not issues else "rejected", issues, hashlib.sha256(content).hexdigest(), image)

