"""Read-only checks of synthetic assets, input schemas and current mock-mode rules."""
import json
import sys
from pathlib import Path
from types import SimpleNamespace

repo = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(repo / 'backend'))
from app.schemas import DogCreate, QuestionnaireIn
from app.services.image_quality import inspect_image
from app.services.risk_engine import evaluate

root = repo / 'data/demo/user-test-kits-v2'
manifest = json.loads((root / 'cases.json').read_text(encoding='utf-8'))
photos = []
for path in sorted(root.glob('*/*.png')):
    result = inspect_image(path.read_bytes(), 'image/png')
    photos.append({'path': path.relative_to(root).as_posix(), 'bytes': path.stat().st_size,
                   'width': result.width, 'height': result.height,
                   'quality': result.status, 'issues': result.issues, 'sha256': result.sha256})
assert len(photos) == 9, 'Expected 9 selected images'
assert all(p['quality'] == 'acceptable' and p['bytes'] <= 10*1024*1024 for p in photos)
checks = []
for case in manifest['cases'] + manifest['comparisons']:
    q = QuestionnaireIn.model_validate(case['questionnaire'])
    if 'dog_create' in case:
        DogCreate.model_validate(case['dog_create'])
    paths = list(case['images'].values()) if 'images' in case else case['upload_images']
    assert all((root / path).is_file() for path in paths)
    images = [SimpleNamespace(view=Path(path).stem, quality_status='acceptable') for path in paths]
    risk = evaluate(q, images, [], analysis_failed=True)
    expected = case['expected_current_app']
    expected = expected.get('mock_vision', expected)
    assert risk.level == expected['risk_level'], (case['id'], risk.level)
    checks.append({'id': case['id'], 'risk_level': risk.level, 'passed': True})
print(json.dumps({'scope':'local image QC and software rules only; no clinical or live vision validation',
                  'photos':photos, 'rule_checks':checks}, ensure_ascii=False, indent=2))
