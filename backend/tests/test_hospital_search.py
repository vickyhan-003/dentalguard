import asyncio
import httpx
import pytest
from fastapi import HTTPException
from app.services import hospital_search


def run_search(monkeypatch, codes, pois):
    calls = []
    def handle(request):
        calls.append(request)
        data = {'status': '1', 'geocodes': [{'adcode': code, 'province': '浙江省', 'city': '杭州市', 'district': '余杭区'} for code in codes]} if request.url.path.endswith('/geo') else {'status': '1', 'pois': pois}
        return httpx.Response(200, json=data)
    original = httpx.AsyncClient
    monkeypatch.setattr(hospital_search.httpx, 'AsyncClient', lambda **kwargs: original(transport=httpx.MockTransport(handle)))
    result = asyncio.run(hospital_search.find_hospitals('杭州良渚', 'test-key'))
    return result, calls


def test_liangzhu_rejects_beijing_and_other_districts(monkeypatch):
    result, calls = run_search(monkeypatch, ['330110'], [
        {'id': 'local', 'name': '良渚宠物医院', 'adcode': '330110'},
        {'id': 'wrong', 'name': '月坛宠物医院中心医院', 'adcode': '110102'},
        {'id': 'other', 'adcode': '330106'}, {'id': 'unknown'},
    ])
    assert [p['id'] for p in result['items']] == ['local']
    assert result['region']['adcode'] == '330110'
    assert calls[1].url.params['city'] == '330110'
    assert calls[1].url.params['citylimit'] == 'true'


def test_city_scope_accepts_its_districts(monkeypatch):
    result, _ = run_search(monkeypatch, ['330100'], [{'id': 'local', 'adcode': '330110'}, {'id': 'beijing', 'adcode': '110102'}])
    assert [p['id'] for p in result['items']] == ['local']


@pytest.mark.parametrize('codes', [[], ['330110', '110105'], ['330000']])
def test_unresolved_or_ambiguous_location_does_not_search_nationwide(monkeypatch, codes):
    with pytest.raises(HTTPException) as err:
        run_search(monkeypatch, codes, [])
    assert err.value.status_code == 422
