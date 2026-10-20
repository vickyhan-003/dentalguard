"""Offline workflow and privacy regressions, isolated from real data and API keys."""
import io
import json
import zipfile
from datetime import date, datetime
from pathlib import Path
from types import SimpleNamespace
from xml.etree import ElementTree as ET

import pytest
from fastapi.testclient import TestClient
from PIL import Image as PILImage
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app import database, main
from app.models import Image, Screening
from app.services import integrations
from app.services.assistant_policy import RED_REFERRAL
from app.services.visit_packet import calendar_bytes, safe_image_path


@pytest.fixture
def workflow(tmp_path, monkeypatch):
    engine = create_engine('sqlite:///' + str(tmp_path / 'workflow.db'), connect_args={'check_same_thread': False})
    sessions = sessionmaker(bind=engine)
    uploads, thumbs = tmp_path / 'uploads', tmp_path / 'thumbs'
    uploads.mkdir(); thumbs.mkdir()
    monkeypatch.setattr(main, 'engine', engine)
    monkeypatch.setattr(database, 'SessionLocal', sessions)
    monkeypatch.setattr(main, 'UPLOAD_DIR', uploads)
    monkeypatch.setattr(main, 'THUMB_DIR', thumbs)
    monkeypatch.setattr(main, 'RUNTIME_DIR', tmp_path)
    monkeypatch.setattr(main.settings, 'vision_provider', 'mock')
    monkeypatch.setattr(integrations, 'load', lambda: {'agent_provider': 'offline', 'vision_provider': 'mock'})
    def db():
        with sessions() as session:
            yield session
    main.app.dependency_overrides[database.get_db] = db
    try:
        with TestClient(main.app) as client:
            def register(name):
                value = client.post('/api/v1/auth/register', json={'username': name, 'password': 'Care12345'})
                assert value.status_code == 201
                return {'Authorization': 'Bearer ' + value.json()['token']}
            owner, other = register('测试主人 甲'), register('测试主人 乙')
            dog = client.post('/api/v1/dogs', headers=owner, json={
                'name': '安安测试犬', 'breed': '混种犬', 'birth_date': '2015-01-02', 'sex': 'female',
                'neuter_status': 'yes', 'weight_kg': 12.5, 'last_cleaning_date': '2025-02-03',
                'medical_notes': '主人填写慢性病史待医院核对', 'dental_history': '主人记得去年检查过牙齿',
            }).json()
            screening = client.post('/api/v1/screenings', headers=owner, params={'dog_id': dog['id']}).json()['id']
            with sessions() as session:
                session.get(Screening, screening).created_at = datetime(2026, 10, 19, 1, 2, 3)
                session.commit()
            yield SimpleNamespace(client=client, owner=owner, other=other, dog=dog, screening=screening,
                                  sessions=sessions, uploads=uploads, tmp=tmp_path)
    finally:
        main.app.dependency_overrides.clear()
        engine.dispose()


def add_photos(env):
    ids = []
    with env.sessions() as session:
        for index, view in enumerate(['front', 'left', 'right']):
            path = env.uploads / (view + '.png')
            # Distinct solid-color software fixtures, not purported clinical photos.
            PILImage.new('RGB', (800, 600), (80 + index * 50, 120, 180)).save(path)
            photo = Image(screening_id=env.screening, view=view, original_path=str(path), thumbnail_path='',
                          sha256=str(index) * 64, width=800, height=600, blur_score=100, brightness_score=120,
                          quality_status='acceptable', issues='软件测试图，不是病例')
            session.add(photo); session.flush(); ids.append(photo.id)
        session.commit()
    return ids


@pytest.mark.parametrize('provider,with_photos,limits', [
    ('mock', True, '[]'),
    ('compatible', True, '["分析服务暂时不可用"]'),
    ('compatible', False, '[]'),
])
def test_incomplete_real_report_never_reassures_green(workflow, provider, with_photos, limits):
    env = workflow
    if with_photos:
        add_photos(env)
    with env.sessions() as session:
        screening = session.get(Screening, env.screening)
        screening.model_provider = provider
        screening.limitations_json = limits
        screening.risk_level = 'green'
        screening.status = 'completed'
        session.commit()
    response = env.client.get(f'/api/v1/screenings/{env.screening}', headers=env.owner)
    assert response.status_code == 200
    report = response.json()
    assert report['initial_screening'] != '未发现明显异常'
    assert report['risk_level'] == 'gray'


def unpack_docx(response):
    assert response.status_code == 200, response.text[:300] if response.status_code != 200 else ''
    assert response.headers['cache-control'] == 'no-store'
    archive = zipfile.ZipFile(io.BytesIO(response.content))
    xml = ET.fromstring(archive.read('word/document.xml'))
    return archive, ''.join(xml.itertext()), xml


def test_visit_note_contains_pet_symptoms_three_actual_photos_and_provenance(workflow):
    e = workflow; c = e.client; sid = e.screening; ids = add_photos(e)
    signals = {'halitosis': True, 'unilateral_chewing': True, 'food_shifting': True, 'rotten_breath': True,
               'duration_days': 8, 'gum_redness': 'expanded', 'deposit_extent': 'obvious'}
    assert c.post(f'/api/v1/screenings/{sid}/questionnaire', headers=e.owner, json=signals).status_code == 200
    prep = {'chief_complaint': '最近从一侧换到另一侧吃饭', 'onset_date': '2026-10-11',
            'progression': '前天开始更明显', 'appetite': '吃得慢，量暂时没变', 'medications': '现用药待原医院核对',
            'weight_change': '由13公斤变为12.5公斤，测量日期待补充', 'water_change': '饮水较以往多',
            'questions': ['需要补充哪些记录', '什么时候复诊', '照片哪些地方看不清']}
    saved = c.put(f'/api/v1/screenings/{sid}/visit-preparation', headers=e.owner, json=prep)
    assert saved.status_code == 200
    assert c.post(f'/api/v1/screenings/{sid}/followup', headers=e.owner, json={
        'diagnosis': 'other', 'procedure': 'none', 'vet_notes': '原医院告知两周后复诊'
    }).status_code == 200
    archive, text, xml = unpack_docx(c.get(f'/api/v1/screenings/{sid}/visit.docx', headers=e.owner))
    for expected in ['安安测试犬', '混种犬', '2015-01-02', '11 岁', '母', '已绝育', '12.5 kg', '2025-02-03',
                     '2026-10-19', '2026-10-11', '持续天数：8', '口臭明显增加', '偏侧咀嚼', '食物在两侧间移动',
                     '口臭变为腐烂样', '主人已勾选', '近期食欲和进食变化', '牙龈发红范围：范围扩大',
                     '牙垢程度：明显可见', '全身病史', '现用药待原医院核对', '饮水较以往多',
                     '原医院告知两周后复诊', '主人转录', '未提供拍摄时间', '不能判断牙龈下方附着丧失和骨丢失',
                     *prep['questions']]:
        assert expected in text
    assert len([name for name in archive.namelist() if name.startswith('word/media/')]) == 3
    ns = {'wp': 'http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing'}
    assert len(xml.findall('.//wp:docPr', ns)) == 3
    assert str(e.uploads) not in text and 'api_key' not in text and 'Bearer' not in text
    assert '拔牙方案' not in text and '麻醉风险' not in text
    for identifier in ids:
        result = c.get(f'/api/v1/images/{identifier}/content', headers=e.owner)
        assert result.status_code == 200 and result.headers['cache-control'] == 'no-store'


def test_workflow_endpoints_are_private(workflow):
    e = workflow; c = e.client; sid = e.screening; did = e.dog['id']; image = add_photos(e)[0]
    reminder = c.post(f'/api/v1/dogs/{did}/reminders', headers=e.owner,
                      json={'due_date': '2026-11-01', 'type': 'recheck', 'title': '按医院医嘱复诊'}).json()['id']
    paths = [f'/api/v1/images/{image}/content', f'/api/v1/screenings/{sid}/report',
             f'/api/v1/screenings/{sid}/visit.docx', f'/api/v1/dogs/{did}/timeline',
             f'/api/v1/dogs/{did}/care-logs', f'/api/v1/reminders/{reminder}/calendar']
    for path in paths:
        assert c.get(path).status_code == 401
        assert c.get(path, headers=e.other).status_code == 404
    for headers, code in [({}, 401), (e.other, 404)]:
        assert c.put(f'/api/v1/screenings/{sid}/visit-preparation', headers=headers, json={}).status_code == code
        assert c.post(f'/api/v1/dogs/{did}/care-logs', headers=headers,
                      json={'date': '2026-10-19', 'method': 'rest'}).status_code == code
        assert c.post(f'/api/v1/dogs/{did}/reminders', headers=headers,
                      json={'due_date': '2026-11-02'}).status_code == code
        assert c.patch(f'/api/v1/reminders/{reminder}', headers=headers, json={'status': 'completed'}).status_code == code
        assert c.post('/api/v1/agent/ask', headers=headers,
                      json={'question': '帮我准备就诊信息', 'screening_id': sid}).status_code == code
        assert c.post('/api/v1/agent/stream', headers=headers,
                      json={'question': '帮我准备就诊信息', 'screening_id': sid}).status_code == code
    assert c.get('/api/v1/reminders', headers=e.other).json() == []
    assert c.get('/api/v1/reminders', headers=e.other, params={'dog_id': did}).status_code == 404


def test_report_context_and_mismatched_dog(workflow, monkeypatch):
    e = workflow; c = e.client; sid = e.screening
    c.post(f'/api/v1/screenings/{sid}/questionnaire', headers=e.owner,
           json={'unilateral_chewing': True, 'food_shifting': True, 'duration_days': 4})
    c.put(f'/api/v1/screenings/{sid}/visit-preparation', headers=e.owner,
          json={'appetite': '吃饭速度变慢', 'medications': '原医院用药记录'})
    c.post(f'/api/v1/screenings/{sid}/followup', headers=e.owner,
           json={'diagnosis': 'other', 'procedure': 'none', 'vet_notes': '主人转录医院说明'})
    captured = {}
    async def answer(question, dog, context):
        captured.update(context)
        return {'answer': '信息已记录', 'mode': 'offline-test'}
    monkeypatch.setattr(main, 'answer', answer)
    reply = c.post('/api/v1/agent/ask', headers=e.owner, json={'question': '接着这份报告整理信息', 'screening_id': sid})
    assert reply.status_code == 200
    assert captured['linked_report']['id'] == sid
    # Historical report observations stay distinct from this turn's editable checklist.
    assert captured['symptoms'] == []
    assert {'偏侧咀嚼', '食物在两侧间移动'} <= set(captured['linked_report']['owner_symptoms'])
    assert captured['duration_days'] == 4 and captured['appetite'] == '吃饭速度变慢'
    assert captured['linked_report']['image_observations'] == []
    clinical = captured['linked_report']['owner_transcribed_vet_notes']
    assert clinical['vet_notes'] == '主人转录医院说明'
    assert 'sections' not in clinical and 'sources' not in clinical
    second = c.post('/api/v1/dogs', headers=e.owner, json={'name': '另一只犬'}).json()['id']
    for endpoint in ['/api/v1/agent/ask', '/api/v1/agent/stream']:
        assert c.post(endpoint, headers=e.owner, json={
            'question': '请引用本次筛查', 'dog_id': second, 'screening_id': sid
        }).status_code == 422


@pytest.mark.parametrize('question,signals', [
    ('帮我整理近期的情况', ['口腔出血']), ('看到牙齿明显松动', []),
    ('最近体重下降了', []), ('脸部出现肿胀', []), ('现在不能喝水', []),
])
def test_red_referral_is_fixed_for_ask_and_stream(workflow, question, signals):
    e = workflow
    for endpoint in ['/api/v1/agent/ask', '/api/v1/agent/stream']:
        response = e.client.post(endpoint, headers=e.owner, json={'question': question, 'symptoms': signals})
        assert response.status_code == 200
        if endpoint.endswith('/stream'):
            events = [json.loads(line[6:]) for line in response.text.splitlines() if line.startswith('data: ')]
            reply = events[-1]['reply']
            assert ''.join(event['text'] for event in events if event['type'] == 'delta') == RED_REFERRAL
        else:
            reply = response.json()
        assert reply['answer'] == RED_REFERRAL and reply['hard_referral'] is True


@pytest.mark.parametrize('question,expected', [
    ('牙结石是什么意思', '矿化'), ('怎么准备就诊单', 'Word'),
    ('今天刚开始抗拒碰嘴怎么办', '预约'), ('我的犬只应该用什么药', '不能'),
])
def test_non_red_templates_stay_within_scope(workflow, question, expected):
    response = workflow.client.post('/api/v1/agent/ask', headers=workflow.owner, json={'question': question})
    assert response.status_code == 200
    reply = response.json()
    assert not reply.get('hard_referral') and expected in reply['answer']
    assert '牙龈下方附着丧失和骨丢失' in reply['disclaimer']


def test_reminders_and_nonpunitive_care_log_lifecycle(workflow):
    e = workflow; c = e.client; did = e.dog['id']
    saved = c.post(f'/api/v1/dogs/{did}/care-logs', headers=e.owner,
                   json={'date': '2026-10-19', 'method': 'rest', 'notes': '今天没有强行刷牙，先记录情况'})
    assert saved.status_code == 201
    assert c.get(f'/api/v1/dogs/{did}/care-logs', headers=e.owner).json()[0]['method'] == 'rest'
    item = c.post(f'/api/v1/dogs/{did}/reminders', headers=e.owner,
                  json={'due_date': '2026-11-02', 'type': 'care', 'title': '记录护理情况', 'notes': '按医院说明'}).json()
    identifier = item['id']
    assert item['status'] == 'pending'
    for payload in [{'due_date': '2026-11-09'}, {'status': 'completed'}, {'status': 'cancelled'}]:
        updated = c.patch(f'/api/v1/reminders/{identifier}', headers=e.owner, json=payload)
        assert updated.status_code == 200
        for key, value in payload.items(): assert updated.json()[key] == value
    calendar = c.get(f'/api/v1/reminders/{identifier}/calendar', headers=e.owner)
    assert 'DTSTART;VALUE=DATE:20261109' in calendar.text and 'STATUS:CANCELLED' in calendar.text


def test_calendar_folds_chinese_and_escapes_content():
    reminder = SimpleNamespace(id=9, title='复诊记录' * 30, notes='第一行,说明;\\原文\r\n第二行\r第三行',
                               due_date=date(2026, 12, 31), status='cancelled')
    raw = calendar_bytes(reminder, '宠物测试犬')
    assert all(len(line) <= 75 for line in raw.split(b'\r\n'))
    unfolded = raw.decode().replace('\r\n ', '')
    assert 'DTSTART;VALUE=DATE:20261231' in unfolded
    assert 'DTEND;VALUE=DATE:20270101' in unfolded
    assert 'STATUS:CANCELLED' in unfolded
    assert 'DESCRIPTION:第一行\\,说明\\;\\\\原文\\n第二行\\n第三行' in unfolded
    assert 'DTSTAMP:20000101' not in unfolded


def test_missing_corrupt_and_escaped_images_do_not_leak_paths(workflow):
    e = workflow; ids = add_photos(e)
    external = e.tmp / 'private-outside-upload.png'
    PILImage.new('RGB', (32, 32), 'red').save(external)
    with e.sessions() as session:
        session.get(Image, ids[0]).original_path = str(external)
        Path(session.get(Image, ids[1]).original_path).unlink()
        # A legacy original may become unreadable; export should remain usable.
        Path(session.get(Image, ids[2]).original_path).touch()
        session.get(Image, ids[2]).original_path = str(e.uploads / 'empty.png')
        (e.uploads / 'empty.png').touch()
        session.commit()
    assert safe_image_path(SimpleNamespace(original_path=str(external)), e.uploads) is None
    assert safe_image_path(SimpleNamespace(original_path='\x00invalid'), e.uploads) is None
    for identifier in ids[:2]:
        assert e.client.get(f'/api/v1/images/{identifier}/content', headers=e.owner).status_code == 404
    archive, text, _ = unpack_docx(e.client.get(f'/api/v1/screenings/{e.screening}/visit.docx', headers=e.owner))
    assert '未上传或原文件不可用' in text and '图片文件无法读取' in text
    assert str(external) not in text and str(e.uploads) not in text
    assert not [name for name in archive.namelist() if name.startswith('word/media/')]


def test_visit_input_rejects_more_than_three_or_overlong_questions(workflow):
    e = workflow; path = f'/api/v1/screenings/{e.screening}/visit-preparation'
    assert e.client.put(path, headers=e.owner, json={'questions': ['问题'] * 4}).status_code == 422
    assert e.client.put(path, headers=e.owner, json={'questions': ['问' * 501]}).status_code == 422
