import asyncio
import pytest
from app.services import care_agent, integrations
from app.services.assistant_policy import RED_REFERRAL, BOUNDARY, active_red_flags, positive_red_text


@pytest.mark.parametrize('question', [
    '我家狗狗今天不吃不喝是为什么', '不能喝水', '现在不能正常喝水', '狗狗不喝水', '拒食拒水',
    '没有出血但不能喝水', '水碗带血', '牙龈出血', '牙齿明显松动', '脸肿了', '牙龈长了肿块',
    '食欲下降', '体重下降', '呼吸困难', '无法正常进食或饮水',
    '嘴里长了个包', '牙齿松了', '体重掉了两斤', '今天不肯进食',
])
def test_actual_red_flags_never_load_integrations_or_call_model(monkeypatch, question):
    def prohibited(*args, **kwargs):
        raise AssertionError('Hard referral must not read integrations or touch the network')
    monkeypatch.setattr(integrations, 'load', prohibited)
    monkeypatch.setattr(care_agent.httpx, 'AsyncClient', prohibited)
    reply = asyncio.run(care_agent.answer(question))
    assert reply['answer'] == RED_REFERRAL
    assert reply['hard_referral'] is True


@pytest.mark.parametrize('question', [
    '没有出血，没有肿块', '没有牙齿明显松动', '未观察到面部肿胀', '没有呼吸异常，能正常喝水',
    '什么是口腔出血？', '请解释牙齿松动这个术语', '如果牙龈出血应该怎么记录？', '肿块是什么？',
    '放弃硬质零食', '牙垢比较明显', '体重没有下降，食欲正常',
])
def test_absent_educational_and_non_red_signs_are_not_hard_referral(question):
    assert not positive_red_text(question)


@pytest.mark.parametrize('symptom', ['牙齿明显松动', '唾液/水碗/食盆带血', '进食下降', '体重下降'])
def test_structured_red_signs(symptom):
    assert care_agent.answer_offline('帮我整理就诊资料', observations={'symptoms': [symptom]})['answer'] == RED_REFERRAL


@pytest.mark.parametrize('appetite', ['食量减少，仍能喝水', '拒绝进食，仍能喝水', '无法进食或饮水'])
def test_appetite_options_trigger_fixed_referral(appetite):
    assert care_agent.answer_offline('问一下情况', observations={'appetite': appetite})['answer'] == RED_REFERRAL


@pytest.mark.parametrize('question', ['帮我确诊', '帮我判断牙周病几期', '用什么药', '给狗开点药', '能不能麻醉', '麻醉风险高吗', '要不要拔牙', '洁治还是拔牙', '应该怎么治疗', '麻醉可以吗', '建议洁牙吗', '牙周炎怎么治'])
def test_forbidden_request_blocked_before_configuration(monkeypatch, question):
    monkeypatch.setattr(integrations, 'load', lambda: pytest.fail('Prohibited requests must not reach model configuration'))
    reply = asyncio.run(care_agent.answer(question))
    assert reply['answer'] == BOUNDARY


def test_current_update_only_clears_matching_previous_flag():
    observation = {'history': [{'role': 'user', 'content': '不能喝水，牙齿明显松动'}]}
    assert active_red_flags('现在能正常喝水', observation) == ['loose_teeth']


def test_current_negation_overrides_linked_old_owner_and_image_observation():
    observation = {'symptoms': ['牙龈出血'], 'linked_report': {'owner_symptoms': ['牙龈出血'], 'image_analysis_state': 'available', 'image_observations': [{'type': 'visible_bleeding', 'evidence': '局部出血'}]}}
    assert active_red_flags('现在已经没有出血', observation) == []


def test_mock_findings_do_not_become_real_red_flags():
    observation = {'linked_report': {'image_analysis_state': 'demo', 'image_observations': [{'type': 'suspected_mass_or_ulcer', 'evidence': '肿块'}]}}
    assert not care_agent.answer_offline('请解释报告内容', observations=observation).get('hard_referral')


def test_plain_question_reuses_supplied_details_instead_of_placeholder_template():
    reply = care_agent.answer_offline('今天开始单侧咀嚼，但能正常喝水')
    assert all(value in reply['answer'] for value in ['今天', '单侧咀嚼', '仍能喝水', '预约兽医'])
    assert all(value not in reply['answer'] for value in ['未勾选', '未说明', '从什么时候开始', '吃饭和喝水与平时'])


def test_definition_does_not_ask_unrelated_symptom_questions():
    reply = care_agent.answer_offline('什么是牙周探诊？')
    assert '专用探针' in reply['answer']
    assert '什么时候' not in reply['answer']
