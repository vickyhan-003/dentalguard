import asyncio
import base64
from app.services import multimodal_vision, integrations

def test_actual_image_and_view_are_sent(tmp_path,monkeypatch):
    photo=tmp_path/'left.jpg';photo.write_bytes(b'fixture-image')
    captured={}
    monkeypatch.setattr(integrations,'load',lambda:{'vision_base_url':'https://example.test/v1','vision_api_key':'test-only','vision_model':'vision-test'})
    class Response:
        def raise_for_status(self): pass
        def json(self):
            return {'choices':[{'message':{'content':'{"image_quality":{},"visible_findings":[],"limitations":["单张照片"]}'}}]}
    class Client:
        def __init__(self,**kwargs): pass
        async def __aenter__(self): return self
        async def __aexit__(self,*args): pass
        async def post(self,url,**kwargs): captured.update(kwargs);return Response()
    monkeypatch.setattr(multimodal_vision.httpx,'AsyncClient',Client)
    asyncio.run(multimodal_vision.OpenAICompatibleVisionProvider().analyze([photo],{'views':{str(photo):'left'}}))
    content=captured['json']['messages'][0]['content']
    assert any(x.get('text')=='拍摄角度：left' for x in content)
    image=next(x['image_url']['url'] for x in content if x['type']=='image_url')
    assert base64.b64decode(image.split(',')[1])==b'fixture-image'
