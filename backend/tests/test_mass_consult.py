"""The updated scope deliberately no longer offers causes or biopsy decisions."""
from app.services.care_agent import answer_offline
from app.services.assistant_policy import RED_REFERRAL


def test_mass_has_fixed_referral_not_differential_or_treatment():
    reply = answer_offline('牙龈长了个肿块，可能是什么？')
    assert reply['topic'] == 'hard-referral'
    assert reply['answer'] == RED_REFERRAL
    assert all(term not in reply['answer'] for term in ['良性', '恶性', '感染', '取样', '拔牙'])


def test_followup_retains_unresolved_mass_even_when_no_bleeding():
    reply = answer_offline('已经两周了，还能吃饭，没有出血', observations={'history': [{'role': 'user', 'content': '左边牙龈长了一个肿块'}]})
    assert reply['answer'] == RED_REFERRAL


def test_negated_breathing_issue_does_not_clear_actual_mass():
    reply = answer_offline('右边有肿块，没有呼吸异常，能正常喝水')
    assert reply['answer'] == RED_REFERRAL


def test_actual_drinking_problem_has_same_fixed_hard_referral():
    assert answer_offline('肿块变大，不能喝水了')['answer'] == RED_REFERRAL


def test_drinking_update_does_not_erase_unresolved_mass():
    reply = answer_offline('现在能正常喝水，没有呼吸异常', observations={'history': [{'role': 'user', 'content': '牙龈肿块，刚才不能喝水'}]})
    assert reply['answer'] == RED_REFERRAL


def test_explicit_current_resolution_replaces_earlier_history():
    reply = answer_offline('兽医检查后肿块已经消失，现在能正常喝水，没有出血', observations={'history': [{'role': 'user', 'content': '牙龈肿块，刚才不能喝水'}]})
    assert not reply.get('hard_referral')
