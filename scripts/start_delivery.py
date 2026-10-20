"""Run only the isolated delivery Compose project; never remove volumes."""
import argparse
import shutil
import subprocess
from pathlib import Path

root = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser()
parser.add_argument('--stop', action='store_true')
parser.add_argument('--accounts', action='store_true')
args = parser.parse_args()
env = root / '.env'
if not env.exists():
    shutil.copyfile(root / '.env.example', env)
compose = root / 'compose.delivery.yml'
base = ['docker', 'compose', '-p', 'dentalguard-delivery', '-f', str(compose)]
if args.accounts:
    command = ['exec', '-T', 'backend', 'python', '-c', "from pathlib import Path; print(Path('/app/runtime/delivery-accounts.json').read_text())"]
elif args.stop:
    command = ['stop']
else:
    command = ['up', '-d', '--build']
subprocess.run(base + command, cwd=root, check=True)
if not args.accounts and not args.stop:
    print('Open http://localhost:28080 (unless DELIVERY_WEB_PORT was changed).')
    print('Read local-only passwords: python scripts/start_delivery.py --accounts')
