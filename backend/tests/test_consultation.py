from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from app import main, database
from app.models import User
from app.services.auth import hash_password
from app.services import integrations

def test_accounts_consultation_and_admin_boundary(tmp_path, monkeypatch):
    monkeypatch.setattr(integrations,'load',lambda:{'agent_provider':'offline'})
    engine=create_engine('sqlite:///'+str(tmp_path/'test.db'),connect_args={'check_same_thread':False})
    sessions=sessionmaker(bind=engine)
    monkeypatch.setattr(main,'engine',engine)
    monkeypatch.setattr(database,'SessionLocal',sessions)
    monkeypatch.setattr(main,'RUNTIME_DIR',tmp_path)
    def db():
        with sessions() as session: yield session
    main.app.dependency_overrides[database.get_db]=db
    try:
        with TestClient(main.app) as client:
            assert client.post('/api/v1/auth/register',json={'username':'主人 ✨ @ 家','password':'123456'}).status_code==422
            r=client.post('/api/v1/auth/register',json={'username':'主人 ✨ @ 家','password':'Care1234'})
            assert r.status_code==201
            headers={'Authorization':'Bearer '+r.json()['token']}
            assert client.get('/api/v1/admin/integrations',headers=headers).status_code==403
            assert client.get('/api/v1/auth/me',headers=headers).json()['is_admin'] is False
            reply=client.post('/api/v1/agent/ask',headers=headers,json={'question':'应该怎么处理','symptoms':['无法正常进食或饮水'],'duration_days':2,'appetite':'无法进食或饮水'})
            assert reply.status_code==200
            assert '立即联系急诊' in reply.json()['answer']
            history=client.get('/api/v1/agent/history',headers=headers).json()
            assert history[0]['request']['duration_days']==2
            pet=client.post('/api/v1/dogs',headers=headers,json={'name':'测试犬','medical_notes':'既往慢性病待核对'}).json()
            screening=client.post('/api/v1/screenings',headers=headers,params={'dog_id':pet['id']}).json()['id']
            client.post(f'/api/v1/screenings/{screening}/questionnaire',headers=headers,json={'oral_pain':True})
            report=client.post(f'/api/v1/screenings/{screening}/analyze',headers=headers).json()
            assert report['risk_level']=='orange'
            assert len(report['care_plan']['dimensions'])==8
            assert report['analysis_provider']=='mock'
            limited_id=client.post('/api/v1/screenings',headers=headers,params={'dog_id':pet['id']}).json()['id']
            limited=client.post(f'/api/v1/screenings/{limited_id}/analyze',headers=headers).json()
            assert limited['image_analysis_state']=='demo'
            assert '重拍不能解决' in limited['recommended_action']
            assert '演示模式' in limited['triggered_rules'][0]['reason']
            updated=client.post(f'/api/v1/screenings/{screening}/observations',headers=headers,json={'symptom':'visible_mass'}).json()
            assert updated['risk_level']=='red'
            assert {'oral_pain','visible_mass'}<=set(updated['user_symptoms'])
            assert updated['care_plan']['priority_findings'][0]['source']=='主人描述'
            followup=client.post(f'/api/v1/screenings/{screening}/followup',headers=headers,json={'diagnosis':'periodontal','procedure':'extraction','vet_notes':'遵循原医院出院单'}).json()
            assert any(s['title']=='拔牙或口腔手术后' for s in followup['followup']['sections'])
            assert client.get(f'/api/v1/screenings/{screening}',headers=headers).json()['followup']['vet_notes']=='遵循原医院出院单'
            other=client.post('/api/v1/auth/register',json={'username':'另一位主人','password':'Care5678'}).json()
            assert client.get('/api/v1/agent/history',headers={'Authorization':'Bearer '+other['token']}).json()==[]
            for question in ['右侧牙龈有肿块','已经两周，还能吃饭']:
                streamed=client.post('/api/v1/agent/stream',headers=headers,json={'question':question,'conversation_id':'test-session-1'})
                assert streamed.status_code==200
                import json
                events=[json.loads(line[6:]) for line in streamed.text.splitlines() if line.startswith('data: ')]
                assert [e['type'] for e in events]==['delta','done']
            saved=client.get('/api/v1/agent/history',headers=headers).json()
            grouped=[item for item in saved if item['request'].get('conversation_id')=='test-session-1']
            assert len(grouped)==1
            record_id=grouped[0]['id']
            assert client.delete(f'/api/v1/agent/history/{record_id}',headers={'Authorization':'Bearer '+other['token']}).status_code==404
            assert client.delete(f'/api/v1/agent/history/{record_id}',headers=headers).status_code==204
            assert not any(item['request'].get('conversation_id')=='test-session-1' for item in client.get('/api/v1/agent/history',headers=headers).json())
            assert client.post(f'/api/v1/screenings/{screening}/followup',headers={'Authorization':'Bearer '+other['token']},json={'diagnosis':'fracture'}).status_code==404
            assert client.post(f'/api/v1/screenings/{screening}/observations',headers={'Authorization':'Bearer '+other['token']},json={'symptom':'visible_mass'}).status_code==404
            with sessions() as session:
                session.add(User(username='testadmin',display_name='管理',password_hash=hash_password('Admin123'),is_admin=True));session.commit()
            token=client.post('/api/v1/auth/login',json={'username':'testadmin','password':'Admin123'}).json()['token']
            assert client.get('/api/v1/admin/integrations',headers={'Authorization':'Bearer '+token}).status_code==200
    finally:
        main.app.dependency_overrides.clear()
