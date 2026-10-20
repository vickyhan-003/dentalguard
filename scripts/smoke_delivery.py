"""Run INSIDE an isolated delivery backend. Never prints passwords or tokens."""
import json
from pathlib import Path
import httpx


def run():
    receipt = json.loads(Path('/app/runtime/delivery-accounts.json').read_text())
    from app.database import SessionLocal
    from app.models import User
    with SessionLocal() as db:
        assert {u.username for u in db.query(User).all()} == {'delivery_admin', 'demo_owner_a', 'demo_owner_b'}, 'Unexpected accounts'
    assert not Path('/app/runtime/integrations.json').exists(), 'Unexpected preconfigured integrations'
    with httpx.Client(base_url='http://nginx', timeout=30) as client:
        assert client.get('/').status_code == 200
        assert client.get('/api/v1/health').json()['vision_provider'] == 'mock'
        headers = {}
        for account in receipt['accounts']:
            result = client.post('/api/v1/auth/login', json={'username': account['username'], 'password': account['password']})
            assert result.status_code == 200
            headers[account['username']] = {'Authorization': 'Bearer ' + result.json()['token']}
        admin, a, b = (headers[x] for x in ['delivery_admin', 'demo_owner_a', 'demo_owner_b'])
        assert len(client.get('/api/v1/admin/accounts', headers=admin).json()) == 3
        assert client.get('/api/v1/admin/accounts', headers=a).status_code == 403
        dogs_a = client.get('/api/v1/dogs', headers=a).json()
        dogs_b = client.get('/api/v1/dogs', headers=b).json()
        assert len(dogs_a) == 2 and len(dogs_b) == 1
        assert client.get('/api/v1/dogs/' + str(dogs_b[0]['id']), headers=a).status_code == 404
        records = []
        for dog, owner, stranger in [(d, a, b) for d in dogs_a] + [(dogs_b[0], b, a)]:
            timeline = client.get(f"/api/v1/dogs/{dog['id']}/timeline", headers=owner).json()
            assert len(timeline) == 1
            report = timeline[0]
            assert report['image_analysis_state'] == 'demo' and len(report['photos']) == 3
            records.append(report['risk_level'])
            image = f"/api/v1/images/{report['photos'][0]['id']}/content"
            assert client.get(image, headers=owner).status_code == 200
            assert client.get(image, headers=stranger).status_code == 404
            word = client.get(f"/api/v1/screenings/{report['id']}/visit.docx", headers=owner)
            assert word.status_code == 200 and word.content[:2] == b'PK'
            assert client.get(f"/api/v1/screenings/{report['id']}/visit.docx", headers=stranger).status_code == 404
        assert set(records) == {'gray', 'orange', 'red'}
    print(json.dumps({'home': 'passed', 'login_accounts': 3, 'synthetic_pets': 3, 'synthetic_photos': 9,
                      'ownership': 'passed', 'word_export': 'passed', 'live_api_calls': 0}))


if __name__ == '__main__':
    run()
