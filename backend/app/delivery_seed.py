"""Initialize an EMPTY, explicitly opted-in delivery instance. Never resets accounts."""
import argparse
import json
import os
import secrets
from pathlib import Path

from sqlalchemy import select, func, text
from .config import settings, UPLOAD_DIR, THUMB_DIR, RUNTIME_DIR
from .database import Base, SessionLocal
from .models import User, Dog, Screening, Questionnaire, Image, TriggeredRule
from .services.auth import hash_password
from .services.image_quality import inspect_image
from .services.risk_engine import evaluate
from .schemas import DogCreate, QuestionnaireIn

ACCOUNTS = [('delivery_admin', True), ('demo_owner_a', False), ('demo_owner_b', False)]


def initialize(fixtures: Path):
    if os.environ.get('DELIVERY_BOOTSTRAP') != '1' or settings.app_env != 'demo':
        raise RuntimeError('Delivery bootstrap requires explicit opt-in and demo mode')
    from .main import startup
    startup()
    receipt = RUNTIME_DIR / 'delivery-accounts.json'
    with SessionLocal() as db:
        existing = set(db.scalars(select(User.username)).all())
        if existing:
            if receipt.exists() and existing.issuperset({name for name, _ in ACCOUNTS}):
                print('Delivery already initialized; accounts and passwords unchanged.')
                return
            raise RuntimeError('Nonempty database: refusing to create, delete or reset any accounts')
        # Refuse even an orphaned or previously used instance.
        for table in Base.metadata.sorted_tables:
            if db.scalar(select(func.count()).select_from(table)):
                raise RuntimeError('Nonempty database: refusing initialization')
        if db.scalar(text('SELECT COUNT(*) FROM consultations')):
            raise RuntimeError('Existing consultations: refusing initialization')
        if receipt.exists():
            raise RuntimeError('Existing credentials receipt: refusing overwrite')
        manifest = json.loads((fixtures / 'cases.json').read_text('utf-8'))
        if manifest.get('synthetic') is not True:
            raise RuntimeError('Only explicitly synthetic fixtures can be seeded')
        credentials, users = [], []
        for name, admin in ACCOUNTS:
            password = 'Dg' + secrets.token_hex(10) + '7'
            user = User(username=name, display_name=name, password_hash=hash_password(password), is_admin=admin, is_active=True)
            db.add(user); db.flush(); users.append(user)
            credentials.append({'username': name, 'password': password, 'is_admin': admin})
        for index, case in enumerate(manifest['cases']):
            dog_fields = DogCreate.model_validate(case['dog_create']).model_dump()
            dog = Dog(**dog_fields, user_id=users[1 if index < 2 else 2].id, is_demo=False)
            db.add(dog); db.flush()
            screening = Screening(dog_id=dog.id, status='completed', model_provider='mock',
                                  limitations_json=json.dumps(['合成软件测试素材；没有真实图像识别结果', '不能观察牙龈下方病变'], ensure_ascii=False))
            db.add(screening); db.flush()
            q = Questionnaire(screening_id=screening.id, **QuestionnaireIn.model_validate(case['questionnaire']).model_dump())
            db.add(q)
            images = []
            for view, relative in case['images'].items():
                source = (fixtures / relative).resolve()
                if not source.is_relative_to(fixtures.resolve()):
                    raise RuntimeError('Fixture path outside test directory')
                quality = inspect_image(source.read_bytes(), 'image/png')
                if quality.status != 'acceptable':
                    raise RuntimeError('Rejected fixture: ' + relative)
                target = UPLOAD_DIR / f'delivery-{screening.id}-{view}.jpg'
                thumb = THUMB_DIR / target.name
                quality.image.save(target, 'JPEG', quality=94)
                preview = quality.image.copy(); preview.thumbnail((480, 360)); preview.save(thumb, 'JPEG')
                image = Image(screening_id=screening.id, view=view, original_path=str(target), thumbnail_path=str(thumb),
                              sha256=quality.sha256, width=quality.width, height=quality.height,
                              blur_score=quality.blur, brightness_score=quality.brightness,
                              quality_status=quality.status, issues='合成测试图，不是病例')
                db.add(image); images.append(image)
            risk = evaluate(q, images, [], analysis_failed=True)
            screening.risk_level, screening.recommended_action = risk.level, risk.action
            for code, priority, reason in risk.rules:
                db.add(TriggeredRule(screening_id=screening.id, rule_code=code, priority=priority, reason=reason))
        db.commit()
    # Local-only generated passwords: no fixed or deploy-time credentials in source control.
    with receipt.open('x', encoding='utf-8') as stream:
        json.dump({'warning': 'Local demo credentials; never commit or expose this file', 'accounts': credentials}, stream, ensure_ascii=False, indent=2)
    try:
        receipt.chmod(0o600)
    except OSError:
        pass
    print('Created exactly three delivery accounts and three synthetic records. Read /app/runtime/delivery-accounts.json locally.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--fixtures', type=Path, required=True)
    initialize(parser.parse_args().fixtures)
