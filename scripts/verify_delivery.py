"""Audit a public ZIP without extracting or running its contents."""
import hashlib
import json
from pathlib import PurePosixPath, Path
import sys
import zipfile


def verify(path):
    with zipfile.ZipFile(path) as archive:
        names = archive.namelist()
        assert len(names) == len(set(names)), 'Duplicate ZIP members'
        for name in names:
            p = PurePosixPath(name)
            assert not p.is_absolute() and '..' not in p.parts and '\\' not in name and ':' not in name, name
            assert not any(x in p.parts for x in ['runtime', 'node_modules', '__pycache__', 'backups', 'user-test-kit', 'user-test-kits-v2-rejected']), name
            assert not name.endswith(('.db', '.sqlite', '.parquet', '.csv', '.zip', '.pyc')), name
            assert '商业计划' not in name and not p.name.startswith('BP_'), name
            assert p.name != '.env' and p.name != 'delivery-accounts.json', name
        manifest = json.loads(archive.read('DELIVERY_MANIFEST.json'))
        expected = {f['path'] for f in manifest['files']} | {'DELIVERY_MANIFEST.json'}
        assert set(names) == expected, 'Manifest mismatch'
        for item in manifest['files']:
            data = archive.read(item['path'])
            assert len(data) == item['bytes']
            assert hashlib.sha256(data).hexdigest() == item['sha256'], item['path']
        for required in ['.gitignore', '.env.example', 'README.md', 'docker-compose.yml', 'compose.delivery.yml',
                         'backend/app/delivery_seed.py', 'frontend/package-lock.json', 'scripts/start_delivery.py', 'nginx/default.conf']:
            assert required in names, required
        assert len([n for n in names if n.startswith('data/demo/') and n.endswith('.png')]) == 9
        assert json.loads(archive.read('data/processed/morris_summary.json'))['available'] is False
        assert b'dentalguard-delivery' in archive.read('docker-compose.yml')
    print(json.dumps({'archive': str(path), 'files': len(names), 'audit': 'passed'}, ensure_ascii=False))


if __name__ == '__main__':
    verify(Path(sys.argv[1]))
