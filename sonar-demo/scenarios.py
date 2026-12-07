"""Illustrative scenarios built on Epic-style fields. Fully synthetic; no patient data."""
from dataclasses import dataclass
from rules import Appointment, IN_PERSON, VIDEO, PHONE


@dataclass
class Scenario:
    title: str
    story: str
    language: str
    appt: Appointment
    expect_modality: str
    expect_review: bool


SCENARIOS = [
    Scenario("A. Routine follow-up",
             "Short follow-up. Nothing qualifies it for in-person.",
             "Spanish", Appointment("PULM HTFD", "Follow Up", 30),
             VIDEO, False),
    Scenario("B. New patient, long visit",
             "A new visit that runs over 40 minutes. Qualifying and long means in-person.",
             "Spanish", Appointment("ENDO FARM", "New Patient", 60),
             IN_PERSON, False),
    Scenario("C. New patient, short visit",
             "A new visit qualifies by type, but 30 minutes isn't long. Video.",
             "Arabic", Appointment("ENDO FARM", "New Patient", 30),
             VIDEO, False),
    Scenario("D. Speech evaluation, 45 minutes",
             "Speech and audiology visits qualify by type.",
             "Portuguese - Brazilian", Appointment("SLP HTFD 100", "Speech Evalu", 45),
             IN_PERSON, False),
    Scenario("E. Post-op visit, 45 minutes",
             "Surgical visits qualify by type.",
             "Spanish", Appointment("GSUR HTFD", "Post Op", 45),
             IN_PERSON, False),
    Scenario("F. In-person requested, no reason",
             "Routine visit with in-person ticked on the questionnaire and no reason. "
             "The questionnaire can default to in-person when skipped, so this is flagged.",
             "Spanish", Appointment("GI HTFD", "Follow Up", 30, ns_chance=0.2, requested=IN_PERSON),
             VIDEO, True),
    Scenario("G. In-person requested, new diagnosis, long visit",
             "The scheduler recorded a new diagnosis and the visit is long.",
             "Spanish", Appointment("NEURO HTFD", "Follow Up", 60, ns_chance=0.1,
                                    requested=IN_PERSON, reason="New diagnosis"),
             IN_PERSON, False),
    Scenario("H. Same request, high no-show chance",
             "Same as G, but the patient has a 40% no-show chance. The no-show rule sends it to video, "
             "and the conflict with the recorded reason is flagged.",
             "Spanish", Appointment("NEURO HTFD", "Follow Up", 60, ns_chance=0.40,
                                    requested=IN_PERSON, reason="New diagnosis"),
             VIDEO, True),
    Scenario("I. HemOnc follow-up",
             "The algorithm says only some HemOnc visits qualify, so a coordinator decides.",
             "Spanish", Appointment("HEM HTFD", "Follow Up", 30),
             VIDEO, True),
    Scenario("J. Routine, family can't use video",
             "Same as A, but the family has no video-capable device or connection.",
             "Spanish", Appointment("PULM HTFD", "Follow Up", 30, video_feasible=False),
             PHONE, True),
]
