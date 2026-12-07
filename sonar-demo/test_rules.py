"""Run with: pytest test_rules.py"""
import pytest

from rules import (Appointment, Settings, recommend, visit_categories,
                   IN_PERSON, VIDEO, PHONE)
from scenarios import SCENARIOS


@pytest.mark.parametrize("sc", SCENARIOS, ids=lambda sc: sc.title)
def test_scenarios(sc):
    r = recommend(sc.appt)
    assert (r.modality, r.needs_review) == (sc.expect_modality, sc.expect_review)


def appt(**kw):
    base = dict(department="PULM HTFD", visit_type="Follow Up", duration_min=30)
    base.update(kw)
    return Appointment(**base)


def test_exactly_40_minutes_is_not_long():
    r = recommend(appt(visit_type="New Patient", duration_min=40))
    assert r.modality == VIDEO
    assert recommend(appt(visit_type="New Patient", duration_min=41)).modality == IN_PERSON


def test_threshold_setting():
    a = appt(visit_type="New Patient", duration_min=30)
    assert recommend(a, Settings(duration_threshold=20)).modality == IN_PERSON


@pytest.mark.parametrize("dept,vtype", [
    ("ENDO FARM [1040800]", "New Patient [1003]"),
    ("GSUR HTFD [2050400]", "Post Op [17109]"),
    ("SLP FARM [3100800]", "Follow Up [1002]"),
    ("AUDIO HTFD [3070400]\nAUDIO HTFD [3070400]", "F/U Audio [3221]"),
    ("GI HTFD [1050400]", "Feeding Team [1]"),
    ("FETAL CARE [3300400]", "Nurse [1015]"),
])
def test_qualifying_types_long_visit_is_in_person(dept, vtype):
    assert visit_categories(dept, vtype)[0]
    assert recommend(appt(department=dept, visit_type=vtype, duration_min=60)).modality == IN_PERSON


def test_plain_followup_does_not_qualify():
    assert visit_categories("PULM HTFD [1]", "Follow Up [1002]") == ([], False)


def test_long_routine_visit_stays_video():
    r = recommend(appt(duration_min=60))
    assert (r.modality, r.needs_review) == (VIDEO, False)


def test_request_without_reason_is_flagged_not_honored():
    r = recommend(appt(requested=IN_PERSON, duration_min=60))
    assert (r.modality, r.needs_review, r.unsupported_request) == (VIDEO, True, True)


def test_request_with_reason_and_low_no_show_long_is_in_person():
    r = recommend(appt(requested=IN_PERSON, reason="Sensitive clinical discussion", ns_chance=0.24, duration_min=60))
    assert (r.modality, r.needs_review) == (IN_PERSON, False)


def test_no_show_threshold_is_inclusive():
    a = appt(requested=IN_PERSON, reason="New diagnosis", duration_min=60, ns_chance=0.25)
    r = recommend(a)
    assert (r.modality, r.needs_review) == (VIDEO, True)


def test_no_show_does_not_override_type_qualification():
    r = recommend(appt(visit_type="New Patient", duration_min=60, requested=IN_PERSON, ns_chance=0.9))
    assert r.modality == IN_PERSON


def test_missing_no_show_chance_does_not_override():
    r = recommend(appt(requested=IN_PERSON, reason="New diagnosis", duration_min=60, ns_chance=None))
    assert r.modality == IN_PERSON


def test_request_with_reason_but_short_is_video_flagged():
    r = recommend(appt(requested=IN_PERSON, reason="Complex family dynamic", duration_min=30))
    assert (r.modality, r.needs_review) == (VIDEO, True)


def test_video_or_phone_request_is_ignored_by_algorithm():
    assert recommend(appt(requested=PHONE)).modality == VIDEO


@pytest.mark.parametrize("minutes,modality", [(30, VIDEO), (60, IN_PERSON)])
def test_hemonc_goes_to_review_leaning_on_length(minutes, modality):
    r = recommend(appt(department="HEM HTFD [1070400]", duration_min=minutes))
    assert (r.modality, r.needs_review) == (modality, True)


def test_hemonc_review_can_be_turned_off():
    r = recommend(appt(department="HEM HTFD [1070400]"), Settings(review_hemonc=False))
    assert (r.modality, r.needs_review) == (VIDEO, False)


def test_no_video_phone_fallback_and_in_person_flag():
    assert recommend(appt(video_feasible=False)).modality == PHONE
    r = recommend(appt(visit_type="New Patient", duration_min=60, video_feasible=False))
    assert (r.modality, r.needs_review) == (IN_PERSON, True)


def test_default_settings_not_shared():
    assert recommend(appt()).modality == recommend(appt(), None).modality
