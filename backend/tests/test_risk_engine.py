from types import SimpleNamespace as O
from app.services.risk_engine import evaluate

def q(**kw):
    base={x:False for x in ['cannot_eat_or_drink','facial_swelling','visible_mass','breathing_abnormal','bleeding','traumatic_fracture','oral_pain','food_difficulty','halitosis']};base['duration_days']=0;base.update(kw);return O(**base)
def good_images(): return [O(view=x,quality_status='acceptable') for x in ['front','left','right']]
def test_red_overrides_missing_images(): assert evaluate(q(cannot_eat_or_drink=True),[],[]).level=='red'
def test_persistent_bleeding_is_red(): assert evaluate(q(bleeding=True,duration_days=2),good_images(),[]).level=='red'
def test_bad_quality_never_green(): assert evaluate(q(),good_images()[:2],[]).level=='gray'
def test_service_failure_is_gray(): assert evaluate(q(),good_images(),[],True).level=='gray'
def test_all_clear_is_green(): assert evaluate(q(),good_images(),[]).level=='green'
def test_visible_redness_is_orange(): assert evaluate(q(),good_images(),[O(type='gingival_redness',severity='moderate')]).level=='orange'
def test_pain_never_green_with_normal_photos(): assert evaluate(q(oral_pain=True),good_images(),[]).level=='orange'
def test_pain_still_requires_review_without_photos(): assert evaluate(q(oral_pain=True),[],[]).level=='orange'
def test_visible_mass_overrides_missing_angles():
    finding=O(type='suspected_mass_or_ulcer',severity='moderate',confidence='medium')
    result=evaluate(q(),good_images()[:1],[finding])
    assert result.level=='orange'
    assert '肿块' in result.action
def test_severe_visible_mass_has_priority():
    finding=O(type='suspected_mass_or_ulcer',severity='severe',confidence='high')
    assert evaluate(q(),good_images()[:1],[finding]).level=='red'

