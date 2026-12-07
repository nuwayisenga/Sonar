"""Sonar rule engine, built on the hospital's documented scheduling algorithm.

The documented algorithm:
  Step 1  Does the visit qualify for in-person, by visit type or by request?
          Types: new visit, surgical, speech/audiology, feeding, fetal care, some HemOnc.
  Step 2  Is the visit longer than 40 minutes?
          Qualifying AND long -> in-person. Everything else -> video.
  By-request rules:
          * A patient with a no-show / late-cancel chance of 25% or more is served by video.
          * Schedulers record WHY a visit needs in-person (sensitive clinical discussion,
            new diagnosis, or complex family dynamic).

Sonar adds: phone as a last resort when video can't be used, and "needs coordinator
review" for cases the written rules can't settle.

STILL TO CONFIRM WITH ROSS DAVIS: the department/visit-type mapping in CATEGORY_PATTERNS
below. It is our reading of the algorithm, not a hospital-provided list.
"""
import re
from dataclasses import dataclass, field
from typing import Optional

IN_PERSON, VIDEO, PHONE = "In-person", "Video", "Phone"

IN_PERSON_REASONS = ["Sensitive clinical discussion", "New diagnosis", "Complex family dynamic"]
REQUEST_CHOICES = ["No answer", IN_PERSON, VIDEO, PHONE]

# --- Mapping from Epic Dept / Visit Type text to the algorithm's categories. -------------
# (category, regex on department, regex on visit type). Matched case-insensitively against
# names with the trailing Epic code (e.g. "[1003]") removed. Edit here to match Ross's list.
CATEGORY_PATTERNS = [
    ("New visit",         None,                         r"\bnew|init|nutrition in$|bariatric ne|^neof$|^neug$|^fe new"),
    ("Surgical",          r"^(GSUR|CVSUR|NEUSG|PLASTIC)", r"post.?op|pre op|^surg|offsite sur|pre cath|laser"),
    ("Speech/audiology",  r"^(SLP|AUDIO|PULSLP)",        r"speech|audio|cochlear|hearing|voice|baer|ci map|cran slp"),
    ("Feeding",           None,                         r"feeding"),
    ("Fetal care",        r"^FETAL",                    r"fetal"),
]
# "Some HemOnc" qualifies, but which visits is not documented, so these are sent to review.
HEMONC_PATTERN = (r"^(HEM|HTC)|CARD ONC", r"hemophilia|htc|hemangioma|oncology")


def clean_name(text: str) -> str:
    """Drop the trailing Epic code and repeated lines: 'New Patient [1003]' -> 'New Patient'."""
    first = str(text).split("\n")[0]
    return re.sub(r"\s*\[\d+\]\s*$", "", first).strip()


def _hit(pattern, text):
    return bool(pattern) and re.search(pattern, text, re.I) is not None


def visit_categories(department: str, visit_type: str):
    """Return (qualifying categories, is_hemonc) for a department and visit type."""
    dept, vtype = clean_name(department), clean_name(visit_type)
    cats = [c for c, dp, tp in CATEGORY_PATTERNS if _hit(dp, dept) or _hit(tp, vtype)]
    hemonc = _hit(HEMONC_PATTERN[0], dept) or _hit(HEMONC_PATTERN[1], vtype)
    return cats, hemonc


@dataclass
class Settings:
    duration_threshold: int = 40     # "longer than 40 minutes" is long
    no_show_threshold: float = 0.25  # in-person requests at or above this chance go to video
    review_hemonc: bool = True       # send HemOnc visits with no other basis to review


@dataclass
class Appointment:
    department: str
    visit_type: str
    duration_min: int
    ns_chance: Optional[float] = None      # 0..1, None if Epic has no value
    requested: Optional[str] = None        # IN_PERSON / VIDEO / PHONE, None = skipped or blank
    reason: Optional[str] = None           # one of IN_PERSON_REASONS, None = not recorded
    video_feasible: bool = True


@dataclass
class Step:
    rule: str
    text: str
    applied: bool


@dataclass
class Recommendation:
    modality: str
    needs_review: bool
    reasons: list = field(default_factory=list)
    trace: list = field(default_factory=list)
    categories: list = field(default_factory=list)
    unsupported_request: bool = False   # in-person asked for, but the algorithm doesn't back it

    @property
    def label(self) -> str:
        if self.needs_review:
            return f"Needs review (leaning {self.modality.lower()})"
        return self.modality


def recommend(a: Appointment, s: Optional[Settings] = None) -> Recommendation:
    if s is None:
        s = Settings()
    trace, reasons = [], []
    modality, review = VIDEO, False
    trace.append(Step("Default", "Video is the default modality.", True))

    # Step 1: does the visit qualify for in-person?
    cats, hemonc = visit_categories(a.department, a.visit_type)
    by_type = bool(cats)
    asked_in_person = a.requested == IN_PERSON
    by_request = asked_in_person and a.reason is not None
    unsupported = asked_in_person and not by_type and a.reason is None
    trace.append(Step("Step 1: qualifies by visit type",
                      "New, surgical, speech/audiology, feeding or fetal care visits qualify.", by_type))
    trace.append(Step("Step 1: qualifies by request",
                      "In-person requested AND a reason recorded (sensitive discussion, new diagnosis, complex family dynamic).",
                      by_request))

    # Step 2: long visit?
    long_visit = a.duration_min > s.duration_threshold
    trace.append(Step("Step 2: long visit", f"Longer than {s.duration_threshold} minutes.", long_visit))

    qualifies = by_type or by_request
    ns_high = a.ns_chance is not None and a.ns_chance >= s.no_show_threshold
    ns_override = by_request and not by_type and ns_high
    trace.append(Step("No-show override",
                      f"An in-person request that rests only on the request, with no-show chance of "
                      f"{s.no_show_threshold:.0%} or more, goes to video.", ns_override))

    if qualifies:
        if by_type:
            reasons.append(f"Qualifies by visit type: {', '.join(c.lower() for c in cats)}.")
        if by_request:
            reasons.append(f"In-person requested; reason recorded: {a.reason.lower()}.")
        if ns_override:
            reasons.append(f"No-show chance is {a.ns_chance:.0%} (threshold {s.no_show_threshold:.0%}), "
                           "so the request alone doesn't earn in-person. Video.")
            review = True
            reasons.append("A documented clinical reason conflicts with the no-show rule. A coordinator should confirm.")
        elif long_visit:
            modality = IN_PERSON
            reasons.append(f"Visit is long ({a.duration_min} min, over {s.duration_threshold}). Qualifying and long means in-person.")
        else:
            reasons.append(f"Visit is {a.duration_min} min, not over {s.duration_threshold}. Qualifying but short means video.")
            if by_request and not by_type:
                review = True
                reasons.append("The recorded in-person reason isn't enough by itself for a short visit. A coordinator should confirm.")
    else:
        reasons.append("Visit does not qualify for in-person by type" +
                       (" or by a recorded request." if asked_in_person else "."))
        if unsupported:
            review = True
            reasons.append("In-person was requested but no reason is recorded. The questionnaire can default to "
                           "in-person if it is skipped, so a coordinator should check.")
        elif hemonc and s.review_hemonc:
            review = True
            if long_visit:
                modality = IN_PERSON
            reasons.append("HemOnc visit. The algorithm says only 'some' HemOnc visits qualify, so a coordinator should decide. "
                           f"Leaning {modality.lower()} on length ({a.duration_min} min).")
        else:
            reasons.append("Video is the default.")
    trace.append(Step("HemOnc review", "HemOnc visit with no other basis: coordinator decides which qualify.",
                      (not qualifies) and hemonc and s.review_hemonc and not unsupported))
    trace.append(Step("Unsupported request", "In-person requested with no qualifying type and no recorded reason.", unsupported))

    # Phone is a last resort, only when video would otherwise be recommended.
    fallback = modality == VIDEO and not a.video_feasible
    trace.append(Step("Phone last resort", "If video is recommended but the family can't use video, fall back to phone.", fallback))
    if fallback:
        modality, review = PHONE, True
        reasons.append("The family can't use video. Phone is a last resort, so a coordinator should confirm that.")

    if modality == IN_PERSON and not a.video_feasible:
        review = True
        reasons.append("The family also can't use video, so no fallback exists if in-person can't be staffed. "
                       "A coordinator should confirm the plan.")

    return Recommendation(modality, review, reasons, trace, cats, unsupported)
