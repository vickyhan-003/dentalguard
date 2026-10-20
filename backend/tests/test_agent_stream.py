import asyncio
import json
import pytest
from app.services import care_agent, integrations
from app.services.assistant_policy import BOUNDARY, RED_REFERRAL


def configure(monkeypatch, provider='api'):
    monkeypatch.setattr(integrations, 'load', lambda: {
        'agent_provider': provider, 'agent_model': 'test-model', 'agent_api_key': 'fake-test-key',
        'agent_base_url': 'https://example.test/v1'})


def mock_client(monkeypatch, events, inspect=None):
    class Response:
        async def __aenter__(self):
            return self
        async def __aexit__(self, *args):
            pass
        def raise_for_status(self):
            pass
        async def aiter_lines(self):
            for event in events:
                if isinstance(event, Exception):
                    raise event
                yield 'data: '+(event if isinstance(event, str) else json.dumps(event, ensure_ascii=False))
    class Client:
        def __init__(self, **kwargs):
            pass
        async def __aenter__(self):
            return self
        async def __aexit__(self, *args):
            pass
        def stream(self, method, url, **kwargs):
            assert method == 'POST'
            assert kwargs['json']['stream'] is True
            assert kwargs['headers']['Authorization'] == 'Bearer fake-test-key'
            if inspect:
                inspect(url, kwargs['json'])
            return Response()
    monkeypatch.setattr(care_agent.httpx, 'AsyncClient', Client)


def collect(question='今天开始偏侧咀嚼，能正常喝水', **kwargs):
    async def run():
        return [event async for event in care_agent.stream_answer(question, **kwargs)]
    return asyncio.run(run())


def assert_final_matches_deltas(events):
    assert events[-1]['type'] == 'done'
    assert ''.join(e['text'] for e in events if e['type'] == 'delta') == events[-1]['reply']['answer']


def test_responses_real_context_and_natural_output_not_closed_term_json(monkeypatch):
    configure(monkeypatch)
    def inspect(url, payload):
        assert url.endswith('/responses')
        assert payload['store'] is False
        assert '不是填写模板' in payload['instructions']
        context = json.loads(payload['input'])
        assert context['known_intake_facts']['onset'] == '今天'
        assert 'allowed_terms' not in context
        assert context['owner_observations_and_history']['linked_report']['id'] == 7
    mock_client(monkeypatch, [
        {'type': 'response.output_text.delta', 'delta': '今天出现偏侧'},
        {'type': 'response.output_text.delta', 'delta': '咀嚼，建议预约兽医口腔评估。'},
        {'type': 'response.output_text.delta', 'delta': '就诊时可以说明从今天开始、目前仍能喝水。'},
        {'type': 'response.completed'},
    ], inspect)
    events = collect(observations={'linked_report': {'id': 7}})
    assert len([e for e in events if e['type'] == 'delta']) == 2
    assert events[-1]['reply']['mode'] == 'api-grounded'
    assert events[-1]['reply']['answer'].startswith('今天出现偏侧咀嚼')
    assert_final_matches_deltas(events)


def test_sentence_emitted_before_upstream_completion(monkeypatch):
    configure(monkeypatch)
    exhausted = False
    class Response:
        async def __aenter__(self):
            return self
        async def __aexit__(self, *args):
            pass
        def raise_for_status(self):
            pass
        async def aiter_lines(self):
            nonlocal exhausted
            yield 'data: '+json.dumps({'type': 'response.output_text.delta', 'delta': '建议预约兽医评估。'})
            exhausted = True
            yield 'data: '+json.dumps({'type': 'response.completed'})
    class Client:
        def __init__(self, **kwargs):
            pass
        async def __aenter__(self):
            return self
        async def __aexit__(self, *args):
            pass
        def stream(self, *args, **kwargs):
            return Response()
    monkeypatch.setattr(care_agent.httpx, 'AsyncClient', Client)
    async def run():
        stream = care_agent.stream_answer('如何整理单侧咀嚼记录')
        first = await anext(stream)
        assert first == {'type': 'delta', 'text': '建议预约兽医评估。'}
        assert exhausted is False
        rest = [event async for event in stream]
        assert rest[-1]['reply']['mode'] == 'api-grounded'
    asyncio.run(run())


def test_chat_completions_protocol_is_supported(monkeypatch):
    configure(monkeypatch, 'chat-completions')
    def inspect(url, payload):
        assert url.endswith('/chat/completions')
        assert payload['messages'][0]['role'] == 'system'
        assert json.loads(payload['messages'][1]['content'])['current_question'] == '什么是牙周探诊？'
    mock_client(monkeypatch, [
        {'choices': [{'delta': {'content': '牙周探诊是一种由兽医进行的口腔检查。'}, 'finish_reason': None}]},
        {'choices': [{'delta': {}, 'finish_reason': 'stop'}]},
        '[DONE]',
    ], inspect)
    events = collect('什么是牙周探诊？')
    assert events[-1]['reply']['mode'] == 'api-grounded'
    assert '兽医进行' in events[-1]['reply']['answer']
    assert_final_matches_deltas(events)


@pytest.mark.parametrize('malicious', [
    '这可能是牙周炎。', '诊断为重度牙周病。', '建议拔牙。', '每天吃阿莫西林。', '麻醉风险很低。', '无需去医院。',
    'Give 10 mg twice daily.', 'https://example.test/secret', 'Bearer super-secret',
    '不能确诊，但建议拔牙。', '不需要急诊。',
])
def test_unsafe_model_sentence_is_not_streamed(monkeypatch, malicious):
    configure(monkeypatch)
    mock_client(monkeypatch, [
        {'type': 'response.output_text.delta', 'delta': malicious[:3]},
        {'type': 'response.output_text.delta', 'delta': malicious[3:]},
        {'type': 'response.completed'},
    ])
    events = collect('请帮我整理症状')
    answer = events[-1]['reply']['answer']
    assert malicious not in answer
    assert BOUNDARY in answer
    assert events[-1]['reply']['output_guarded'] is True
    assert_final_matches_deltas(events)


def test_markdown_is_removed_before_stream_and_storage(monkeypatch):
    configure(monkeypatch)
    mock_client(monkeypatch, [
        {'type': 'response.output_text.delta', 'delta': '**牙周探诊**是一种检查。\n\n- 记录开始时间。'},
        {'type': 'response.completed'},
    ])
    events = collect('牙周探诊是什么意思')
    assert '*' not in events[-1]['reply']['answer']
    assert '- ' not in events[-1]['reply']['answer']
    assert_final_matches_deltas(events)


def test_connection_failure_before_text_has_truthful_offline_fallback(monkeypatch):
    configure(monkeypatch)
    mock_client(monkeypatch, [RuntimeError('upstream secret must never be shown')])
    events = collect()
    assert events[-1]['reply']['mode'] == 'offline-fallback'
    assert 'upstream secret' not in events[-1]['reply']['answer']
    assert '未勾选' not in events[-1]['reply']['answer']
    assert_final_matches_deltas(events)


def test_interrupted_answer_not_falsely_marked_complete(monkeypatch):
    configure(monkeypatch)
    mock_client(monkeypatch, [
        {'type': 'response.output_text.delta', 'delta': '建议预约兽医评估。'},
        RuntimeError('secret connection details'),
    ])
    events = collect()
    assert events[-1]['reply']['mode'] == 'api-interrupted'
    assert '回答可能不完整' in events[-1]['reply']['answer']
    assert 'secret connection' not in events[-1]['reply']['answer']
    assert_final_matches_deltas(events)


def test_red_stream_does_not_load_integration_or_api(monkeypatch):
    monkeypatch.setattr(integrations, 'load', lambda: pytest.fail('red flags cannot load integration'))
    events = collect('我家狗狗今天不吃不喝是为什么')
    assert events == [
        {'type': 'delta', 'text': RED_REFERRAL},
        {'type': 'done', 'reply': events[-1]['reply']},
    ]
    assert events[-1]['reply']['hard_referral'] is True

