"""Portable, allowlist-only public handoff. Never copies live DBs or credentials."""
import argparse
import hashlib
import json
import re
import uuid
import zipfile
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOCS = {'API.md', 'ARCHITECTURE.md', 'DATA_SOURCES.md', 'SAFETY.md', 'TEST_REPORT.md',
        'USER_GUIDE.md', 'DEMO_SCRIPT.md', '临床参照与数据边界.md', '交付与API部署指南.md', '交付测试清单.md'}
SCRIPTS = {'build_submission.py', 'build_submission.ps1', 'build_submission.sh',
           'start_delivery.py', 'verify_user_test_kit.py', 'verify_delivery.py', 'smoke_delivery.py'}
DENIED_PARTS = {'node_modules', '__pycache__', '.git', 'dist', 'runtime', 'workflow-qa', 'backups', '.venv', '.taste-skill', '.agents', '.codex'}


def selected(relative):
    parts = relative.parts
    if any(p in DENIED_PARTS or p.startswith('.pytest') for p in parts):
        return False
    name = relative.name
    if name.startswith('.env') or re.search(r'(?i)\.(db|sqlite|sqlite3)(-wal|-shm)?$|\.(pyc|log|pem|key|pfx)$', name):
        return False
    if parts[0] in {'backend', 'frontend', 'nginx'}:
        if parts[0] == 'frontend' and len(parts) > 2 and parts[1] not in {'src', 'public'}:
            return False
        if parts[0] == 'backend' and len(parts) > 2 and parts[1] not in {'app', 'tests'}:
            return False
        return name in {'Dockerfile', '.dockerignore'} or relative.suffix.lower() in {'.py', '.txt', '.json', '.ts', '.vue', '.css', '.html', '.svg', '.png', '.jpg', '.jpeg', '.webp', '.ico', '.woff', '.woff2', '.md', '.conf'}
    if len(parts) == 2 and parts[0] == 'docs':
        return name in DOCS
    if len(parts) == 2 and parts[0] == 'scripts':
        return name in SCRIPTS
    if len(parts) >= 4 and parts[:3] == ('data', 'demo', 'user-test-kits-v2'):
        return name != '校验结果.json' and relative.suffix.lower() in {'.png', '.md', '.json'}
    return str(relative) in {'LICENSE', 'Makefile'}


def entries():
    files = {}
    for path in sorted(ROOT.rglob('*')):
        # Links must never pull files from elsewhere into a public package.
        relative = path.relative_to(ROOT)
        if not selected(relative):
            continue
        if path.is_symlink() or any(parent.is_symlink() for parent in path.parents if parent != ROOT.parent):
            raise ValueError('Refusing linked path: ' + relative.as_posix())
        if path.is_file():
            files[relative.as_posix()] = path.read_bytes()
    files['docker-compose.yml'] = (ROOT / 'compose.delivery.yml').read_bytes()
    files['compose.delivery.yml'] = files['docker-compose.yml']
    files['README.md'] = (ROOT / 'docs/交付与API部署指南.md').read_text('utf-8').replace('](交付测试清单.md)', '](docs/交付测试清单.md)').encode('utf-8')
    example = (ROOT / '.env.example').read_text('utf-8-sig')
    example = re.sub(r'(?im)^([A-Z0-9_]*(?:API_KEY|PASSWORD|SECRET|TOKEN)[A-Z0-9_]*\s*=).*$', r'\1', example)
    files['.env.example'] = example.encode('utf-8')
    files['.gitignore'] = ('''# Never publish local state or API credentials
.env
.env.*
!.env.example
runtime/
dist/
node_modules/
__pycache__/
.pytest*/
.venv/
*.db
*.sqlite*
*.db-wal
*.db-shm
*.log
*.pem
*.key
*.tsbuildinfo
data/raw/
data/processed/*.csv
data/processed/*.parquet
delivery-accounts.json
''').encode('utf-8')
    # Rights to redistribute local research derivatives are not confirmed.
    files['data/processed/morris_summary.json'] = json.dumps({
        'available': False, 'source': 'Research data excluded from public delivery',
        'scope_warning': '研究数据未随公开源码分发；不影响档案、规则和合成素材体验。'
    }, ensure_ascii=False, indent=2).encode('utf-8')
    files['data/README.md'] = ('# Public delivery data\n\nOnly synthetic user-test-kits-v2 fixtures are included. '
        'No original research rows, restricted derivatives, private pets, uploads or databases are redistributed. '
        'These fixtures are software workflow tests, NOT clinical validation or training data.\n').encode('utf-8')
    return files


def build(list_only=False):
    files = entries()
    if list_only:
        print('\n'.join(sorted(files)))
        return
    for name, content in files.items():
        if len(content) >= 95 * 1024 * 1024:
            raise ValueError('File too large for ordinary GitHub upload: ' + name)
        if re.search(r'(?i)(^|/)(BP[^/]*|[^/]*商业计划[^/]*)(/|$)', name):
            raise ValueError('Business plan cannot enter delivery')
        if Path(name).suffix.lower() in {'.py', '.json', '.md', '.yml', '.ts', '.vue', '.example'}:
            text = content.decode('utf-8-sig', errors='replace')
            if re.search(r'(?i)(?:sk-[a-z0-9_-]{20,}|-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----)', text):
                raise ValueError('Potential secret detected; inspect privately: ' + name)
    manifest = {'product': 'DentalGuard', 'created_at_utc': datetime.now(timezone.utc).isoformat(),
        'policy': 'No BP, live state, private keys, research rows, obsolete fixtures or generated credentials',
        'files': [{'path': name, 'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest()} for name, data in sorted(files.items())]}
    files['DELIVERY_MANIFEST.json'] = json.dumps(manifest, ensure_ascii=False, indent=2).encode('utf-8')
    output = ROOT / 'dist'
    output.mkdir(exist_ok=True)
    target = output / ('DentalGuard_GitHub_Delivery_' + datetime.now().strftime('%Y%m%d-%H%M%S') + '_' + uuid.uuid4().hex[:6] + '.zip')
    with zipfile.ZipFile(target, 'x', compression=zipfile.ZIP_DEFLATED) as archive:
        for name, data in sorted(files.items()):
            archive.writestr(name, data)
    digest = hashlib.sha256(target.read_bytes()).hexdigest()
    target.with_suffix('.zip.sha256').write_text(digest + '  ' + target.name + '\n', encoding='utf-8')
    print(json.dumps({'zip': str(target), 'sha256': digest, 'files': len(files), 'bytes': target.stat().st_size}, ensure_ascii=False))
    return target


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--list-only', action='store_true')
    build(parser.parse_args().list_only)
