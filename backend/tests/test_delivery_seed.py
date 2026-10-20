import json
from pathlib import Path
import pytest
from sqlalchemy import create_engine, select, func
from sqlalchemy.orm import sessionmaker
from app import main, delivery_seed
from app.database import Base
from app.models import User, Dog, Image, Screening
from app.services.auth import verify_password


@pytest.fixture
def isolated_delivery(tmp_path, monkeypatch):
    engine = create_engine('sqlite:///' + str(tmp_path / 'delivery.db'))
    sessions = sessionmaker(bind=engine)
    monkeypatch.setattr(main, 'engine', engine)
    monkeypatch.setattr(main.settings, 'database_url', 'sqlite:///' + str(tmp_path / 'delivery.db'))
    monkeypatch.setattr(main.settings, 'app_env', 'demo')
    monkeypatch.setattr(delivery_seed, 'SessionLocal', sessions)
    for name in ['RUNTIME_DIR', 'UPLOAD_DIR', 'THUMB_DIR']:
        path = tmp_path / name; path.mkdir()
        monkeypatch.setattr(delivery_seed, name, path)
    monkeypatch.setenv('DELIVERY_BOOTSTRAP', '1')
    yield sessions, tmp_path
    engine.dispose()


def test_seed_is_private_and_idempotent(isolated_delivery):
    sessions, tmp = isolated_delivery
    fixtures = Path(__file__).resolve().parents[2] / 'data/demo/user-test-kits-v2'
    delivery_seed.initialize(fixtures)
    receipt = tmp / 'RUNTIME_DIR/delivery-accounts.json'
    before = receipt.read_bytes()
    with sessions() as db:
        assert db.scalar(select(func.count()).select_from(User)) == 3
        assert db.scalar(select(func.count()).select_from(Dog)) == 3
        assert db.scalar(select(func.count()).select_from(Image)) == 9
        assert {s.risk_level for s in db.scalars(select(Screening))} == {'gray', 'orange', 'red'}
        for entry in json.loads(before)['accounts']:
            user = db.scalar(select(User).where(User.username == entry['username']))
            assert verify_password(entry['password'], user.password_hash)
        db.add(User(username='later_user', display_name='later_user', password_hash='unused', is_admin=False)); db.commit()
    delivery_seed.initialize(fixtures)
    assert receipt.read_bytes() == before
    with sessions() as db:
        assert db.scalar(select(func.count()).select_from(User)) == 4


def test_seed_refuses_existing_accounts(isolated_delivery):
    sessions, tmp = isolated_delivery
    main.startup()
    with sessions() as db:
        db.add(User(username='do_not_touch', display_name='keep', password_hash='original', is_admin=True)); db.commit()
    with pytest.raises(RuntimeError, match='Nonempty database'):
        delivery_seed.initialize(tmp)
    with sessions() as db:
        users = list(db.scalars(select(User)))
        assert len(users) == 1 and users[0].password_hash == 'original'
    assert not (tmp / 'RUNTIME_DIR/delivery-accounts.json').exists()


def test_seed_requires_explicit_opt_in(isolated_delivery, monkeypatch):
    monkeypatch.delenv('DELIVERY_BOOTSTRAP')
    with pytest.raises(RuntimeError, match='explicit opt-in'):
        delivery_seed.initialize(Path('.'))
