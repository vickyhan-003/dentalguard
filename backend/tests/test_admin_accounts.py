"""Account management regressions: isolated SQLite, fake accounts, no live APIs."""
from types import SimpleNamespace

import pytest
from fastapi import HTTPException
from PIL import Image as PILImage
from sqlalchemy import text

from test_workflow import workflow
from app import main
from app.models import AuthSession, Dog, Screening, User
from app.schemas import AdminAccountUpdate
from app.services.auth import hash_password


def admin_account(env):
    with env.sessions() as session:
        account = User(username='隔离测试管理员', display_name='隔离测试管理员',
                       password_hash=hash_password('Admin12345'), is_admin=True, is_active=True)
        session.add(account); session.flush(); identifier = account.id; session.commit()
    response = env.client.post('/api/v1/auth/login', json={'username': '隔离测试管理员', 'password': 'Admin12345'})
    assert response.status_code == 200
    return identifier, {'Authorization': 'Bearer '+response.json()['token']}


def account_id(env, headers):
    response = env.client.get('/api/v1/auth/me', headers=headers)
    assert response.status_code == 200
    return response.json()['id']


def login(env, username='测试主人 甲', password='Care12345'):
    return env.client.post('/api/v1/auth/login', json={'username': username, 'password': password})


def test_regular_users_cannot_list_create_change_or_reset_accounts(workflow):
    e = workflow; target = account_id(e, e.other)
    requests = [
        ('GET', '/api/v1/admin/accounts', None),
        ('POST', '/api/v1/admin/accounts', {'username': '不能创建的账号', 'password': 'Secret12345', 'is_admin': True}),
        ('PATCH', f'/api/v1/admin/accounts/{target}', {'is_admin': True, 'is_active': False}),
        ('POST', f'/api/v1/admin/accounts/{target}/password', {'password': 'Reset12345'}),
    ]
    for method, path, payload in requests:
        for headers, expected in [({}, 401), (e.owner, 403)]:
            options = {'headers': headers}
            if payload is not None: options['json'] = payload
            assert e.client.request(method, path, **options).status_code == expected
    assert login(e, '测试主人 乙').status_code == 200
    assert e.client.get(f'/api/v1/dogs/{e.dog["id"]}/timeline', headers=e.other).status_code == 404
    with e.sessions() as session:
        assert session.query(User).count() == 2
        assert session.get(User, target).is_active is True
        assert session.get(User, target).is_admin is False


def test_admin_listing_has_only_account_metadata_and_real_pet_counts(workflow):
    e = workflow; _, admin = admin_account(e); owner_id = account_id(e, e.owner)
    with e.sessions() as session:
        session.add(Dog(user_id=owner_id, is_demo=True, name='不计入个人档案的演示犬'))
        session.commit()
    response = e.client.get('/api/v1/admin/accounts', headers=admin)
    assert response.status_code == 200
    allowed = {'id', 'username', 'display_name', 'is_admin', 'is_active', 'created_at', 'pet_count'}
    assert all(set(item) == allowed for item in response.json())
    owner = next(item for item in response.json() if item['id'] == owner_id)
    assert owner['pet_count'] == 1 and owner['is_active'] is True and owner['is_admin'] is False
    for forbidden in ['password_hash', 'password', 'token', 'pbkdf2_sha256', e.dog['name'], e.owner['Authorization']]:
        assert forbidden not in response.text
    with e.sessions() as session:
        assert session.query(User).count() == len(response.json())


def test_admin_create_supports_text_usernames_and_validates_password(workflow):
    e = workflow; _, admin = admin_account(e); name = '测试 主人 ✨ @ 海底'
    result = e.client.post('/api/v1/admin/accounts', headers=admin, json={'username': name, 'password': 'Ocean12345'})
    assert result.status_code == 201
    assert set(result.json()) == {'id', 'username'}
    logged_in = login(e, name, 'Ocean12345')
    assert logged_in.status_code == 200
    new_headers = {'Authorization': 'Bearer '+logged_in.json()['token']}
    assert e.client.get('/api/v1/admin/accounts', headers=new_headers).status_code == 403
    assert e.client.get('/api/v1/dogs', headers=new_headers).json() == []
    assert e.client.post('/api/v1/admin/accounts', headers=admin, json={'username': name, 'password': 'Ocean12345'}).status_code == 409
    assert e.client.post('/api/v1/admin/accounts', headers=admin, json={'username': '   ', 'password': 'Ocean12345'}).status_code == 422
    for index, bad_password in enumerate(['12345678', 'onlyletters', 'HasBang123!', 'Aa1']):
        assert e.client.post('/api/v1/admin/accounts', headers=admin, json={
            'username': f'无效密码测试{index}', 'password': bad_password
        }).status_code == 422
    with e.sessions() as session:
        user = session.get(User, result.json()['id'])
        assert user.is_active is True and user.is_admin is False
        assert user.password_hash.startswith('pbkdf2_sha256$') and user.password_hash != 'Ocean12345'


def test_disabling_and_reenabling_revokes_sessions_without_deleting_pet_data(workflow):
    e = workflow; _, admin = admin_account(e); identifier = account_id(e, e.owner)
    second = login(e)
    assert second.status_code == 200
    old_headers = [e.owner, {'Authorization': 'Bearer '+second.json()['token']}]
    path = f'/api/v1/admin/accounts/{identifier}'
    assert e.client.patch(path, headers=admin, json={'is_active': False}).status_code == 200
    for headers in old_headers:
        assert e.client.get('/api/v1/auth/me', headers=headers).status_code == 401
        assert e.client.get('/api/v1/dogs', headers=headers).status_code == 401
    assert login(e).status_code == 403
    with e.sessions() as session:
        assert session.query(AuthSession).filter_by(user_id=identifier).count() == 0
        assert session.get(Dog, e.dog['id']).user_id == identifier
        assert session.get(Screening, e.screening).dog_id == e.dog['id']
    assert e.client.patch(path, headers=admin, json={'is_active': True}).status_code == 200
    assert all(e.client.get('/api/v1/auth/me', headers=headers).status_code == 401 for headers in old_headers)
    fresh = login(e)
    assert fresh.status_code == 200
    headers = {'Authorization': 'Bearer '+fresh.json()['token']}
    assert e.dog['id'] in [dog['id'] for dog in e.client.get('/api/v1/dogs', headers=headers).json()]
    assert e.client.get(f'/api/v1/screenings/{e.screening}/report', headers=headers).status_code == 200


def test_password_reset_invalidates_old_password_and_sessions_preserves_pet(workflow):
    e = workflow; _, admin = admin_account(e); identifier = account_id(e, e.owner)
    for bad in ['12345678', 'LettersOnly', 'Bad!1234', 'Aa1']:
        assert e.client.post(f'/api/v1/admin/accounts/{identifier}/password', headers=admin, json={'password': bad}).status_code == 422
    assert e.client.get('/api/v1/auth/me', headers=e.owner).status_code == 200
    response = e.client.post(f'/api/v1/admin/accounts/{identifier}/password', headers=admin, json={'password': 'Changed54321'})
    assert response.status_code == 200 and response.json()['sessions_revoked'] is True
    assert e.client.get('/api/v1/auth/me', headers=e.owner).status_code == 401
    assert login(e).status_code == 401
    fresh = login(e, password='Changed54321')
    assert fresh.status_code == 200
    headers = {'Authorization': 'Bearer '+fresh.json()['token']}
    assert [dog['id'] for dog in e.client.get('/api/v1/dogs', headers=headers).json()] == [e.dog['id']]
    assert e.client.get(f'/api/v1/screenings/{e.screening}/report', headers=headers).status_code == 200


def test_admin_role_changes_revoke_target_sessions_and_update_permissions(workflow):
    e = workflow; _, admin = admin_account(e); identifier = account_id(e, e.owner)
    path = f'/api/v1/admin/accounts/{identifier}'
    assert e.client.patch(path, headers=admin, json={'is_admin': True}).status_code == 200
    assert e.client.get('/api/v1/auth/me', headers=e.owner).status_code == 401
    promoted = login(e)
    assert promoted.status_code == 200
    promoted_headers = {'Authorization': 'Bearer '+promoted.json()['token']}
    assert e.client.get('/api/v1/admin/accounts', headers=promoted_headers).status_code == 200
    assert e.client.patch(path, headers=admin, json={'is_admin': False}).status_code == 200
    assert e.client.get('/api/v1/auth/me', headers=promoted_headers).status_code == 401
    downgraded = login(e)
    assert downgraded.status_code == 200
    assert e.client.get('/api/v1/admin/accounts', headers={'Authorization': 'Bearer '+downgraded.json()['token']}).status_code == 403


def test_current_and_last_admin_cannot_be_disabled_demoted_or_password_reset(workflow):
    e = workflow; identifier, admin = admin_account(e)
    for payload in [{'is_active': False}, {'is_admin': False}, {'is_admin': False, 'is_active': False}]:
        result = e.client.patch(f'/api/v1/admin/accounts/{identifier}', headers=admin, json=payload)
        assert result.status_code == 422
    assert e.client.post(f'/api/v1/admin/accounts/{identifier}/password', headers=admin, json={'password': 'SelfReset123'}).status_code == 422
    assert e.client.get('/api/v1/admin/accounts', headers=admin).status_code == 200
    # Exercise the last-admin invariant independently of the earlier self-edit
    # guard, representing an already-authorized stale request during a role change.
    with e.sessions() as session:
        for payload in [{'is_active': False}, {'is_admin': False}]:
            with pytest.raises(HTTPException) as error:
                main.admin_update_account(identifier, AdminAccountUpdate(**payload), user=SimpleNamespace(id=-1), db=session)
            assert error.value.status_code == 422
            assert '至少一个可用管理员' in error.value.detail
        assert session.query(User).filter_by(is_admin=True, is_active=True).count() == 1
        assert session.get(User, identifier).is_active is True


def test_admin_can_create_second_admin_and_missing_targets_are_not_found(workflow):
    e = workflow; _, admin = admin_account(e)
    created = e.client.post('/api/v1/admin/accounts', headers=admin,
                            json={'username': '第二个测试管理员', 'password': 'Second12345', 'is_admin': True})
    assert created.status_code == 201
    second = login(e, '第二个测试管理员', 'Second12345')
    assert second.status_code == 200
    assert e.client.get('/api/v1/admin/accounts', headers={'Authorization': 'Bearer '+second.json()['token']}).status_code == 200
    assert e.client.patch('/api/v1/admin/accounts/999999', headers=admin, json={'is_active': False}).status_code == 404
    assert e.client.post('/api/v1/admin/accounts/999999/password', headers=admin, json={'password': 'Other12345'}).status_code == 404


def test_admin_logo_mutation_removed_public_legacy_logo_is_read_only(workflow):
    e = workflow; _, admin = admin_account(e)
    public = '/api/v1/team-logo'
    assert e.client.get(public).status_code == 404
    path = e.tmp / 'team-logo.png'
    PILImage.new('RGB', (4, 4), 'blue').save(path)
    original = path.read_bytes()
    for headers in [{}, e.owner, admin]:
        assert e.client.get('/api/v1/admin/logo', headers=headers).status_code in {404, 405}
        assert e.client.post('/api/v1/admin/logo', headers=headers, files={'file': ('replacement.png', b'not-a-logo', 'image/png')}).status_code in {404, 405}
    assert path.read_bytes() == original
    assert e.client.get(public).status_code == 200
    assert e.client.get(public).content == original


def test_existing_sqlite_user_is_backfilled_active_without_data_loss(workflow):
    e = workflow; identifier = account_id(e, e.owner)
    engine = e.sessions.kw['bind']
    # This deliberately modifies only the fixture's temporary database, never
    # production paths. The old users table had no is_active column.
    with engine.begin() as connection:
        connection.execute(text('ALTER TABLE users DROP COLUMN is_active'))
        assert 'is_active' not in {row[1] for row in connection.execute(text('PRAGMA table_info(users)'))}
    main.startup()
    main.startup()  # Migration must also be idempotent.
    with e.sessions() as session:
        user = session.get(User, identifier)
        assert user.username == '测试主人 甲' and user.is_active is True
        assert user.is_admin is False
        assert session.get(Dog, e.dog['id']).user_id == identifier
        assert session.get(Screening, e.screening).dog_id == e.dog['id']
    assert e.client.get('/api/v1/auth/me', headers=e.owner).status_code == 200
    assert e.client.get('/api/v1/dogs', headers=e.owner).json()[0]['id'] == e.dog['id']
