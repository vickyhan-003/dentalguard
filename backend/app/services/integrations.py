import json
from ..config import RUNTIME_DIR

PATH = RUNTIME_DIR / 'integrations.json'
FIELDS = {'agent_provider','agent_base_url','agent_model','agent_api_key','amap_api_key','vision_provider','vision_base_url','vision_model','vision_api_key'}

def load():
    return json.loads(PATH.read_text('utf-8')) if PATH.exists() else {}

def save(values):
    current = load()
    for key, value in values.items():
        if key in FIELDS and isinstance(value, str) and value.strip():
            current[key] = value.strip()
    PATH.write_text(json.dumps(current, ensure_ascii=False), 'utf-8')

def public():
    values = load()
    return {**{k:v for k,v in values.items() if 'key' not in k},
            'agent_key_configured': bool(values.get('agent_api_key')),
            'amap_key_configured': bool(values.get('amap_api_key')),
            'vision_key_configured': bool(values.get('vision_api_key'))}
