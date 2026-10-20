from ..schemas import VisionResult

class MockVisionProvider:
    async def analyze(self, images, context: dict) -> VisionResult:
        findings = []
        if context.get("case") == "orange" or any("orange" in p.name.lower() for p in images):
            findings = [
                {"type": "yellow_brown_deposit", "location": "后牙区域", "severity": "moderate", "confidence": "medium", "evidence": "牙冠表面可见连续黄褐色覆盖"},
                {"type": "gingival_redness", "location": "后牙龈缘", "severity": "moderate", "confidence": "medium", "evidence": "局部牙龈缘较周围明显发红"},
            ]
        return VisionResult(image_quality={"status":"acceptable","issues":[],"view":"multiple"}, visible_findings=findings, limitations=["无法观察牙龈下方、牙根及牙槽骨", "不能依据普通照片确认疾病或临床分期"])

