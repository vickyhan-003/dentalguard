"""Resolve locations first and reject out-of-area results."""
import httpx
from fastapi import HTTPException

def scalar(value):
    return value if isinstance(value, str) else ''

async def find_hospitals(query: str, key: str):
    async with httpx.AsyncClient(timeout=15) as client:
        response = await client.get('https://restapi.amap.com/v3/geocode/geo', params={'key': key, 'address': query})
        response.raise_for_status()
        geo = response.json()
        if geo.get('status') != '1': raise ValueError('geocoding failed')
        candidates = [g for g in geo.get('geocodes', []) if len(scalar(g.get('adcode'))) == 6]
        if not candidates or len({g['adcode'] for g in candidates}) != 1:
            raise HTTPException(422, '无法唯一确定地区，请补充城市和区县，例如“杭州市余杭区良渚”。')
        region = candidates[0]
        code = region['adcode']
        if code.endswith('0000'):
            raise HTTPException(422, '请填写具体城市或区县，不要只填写省份。')
        response = await client.get('https://restapi.amap.com/v3/place/text', params={
            'key': key, 'keywords': '宠物医院', 'city': code,
            'citylimit': 'true', 'extensions': 'all', 'offset': 20,
        })
        response.raise_for_status()
        data = response.json()
        if data.get('status') != '1': raise ValueError('place search failed')
    items = []
    for p in data.get('pois', []):
        actual = scalar(p.get('adcode'))
        if not actual or not (actual.startswith(code[:4]) if code.endswith('00') else actual == code): continue
        items.append({'id': p.get('id'), 'name': scalar(p.get('name')), 'address': scalar(p.get('address')),
                      'region': ''.join(scalar(p.get(k)) for k in ('pname', 'cityname', 'adname')),
                      'adcode': actual, 'rating': (p.get('biz_ext') or {}).get('rating') or None,
                      'location': scalar(p.get('location')), 'source': '高德地图'})
    return {'configured': True, 'items': items, 'region': {
        'name': ''.join(scalar(region.get(k)) for k in ('province', 'city', 'district')),
        'adcode': code, 'location': scalar(region.get('location'))}}
