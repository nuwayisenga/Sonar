"""Sonar demo: rule-based interpretation modality recommendation (provisional rules)."""
import os

import pandas as pd
import streamlit as st

import replay
from rules import (Appointment, Settings, recommend, IN_PERSON_REASONS, REQUEST_CHOICES,
                   IN_PERSON, VIDEO, PHONE)
from scenarios import SCENARIOS

st.set_page_config(page_title="Sonar", layout="wide")

RAIL = {IN_PERSON: "#3B2F8F", VIDEO: "#1F7A8C", PHONE: "#5B6770"}
REVIEW = "#B7791F"

st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Instrument+Sans:wght@400;500;600;700&display=swap');
html, body, .stApp, .stMarkdown, button, input, label, textarea { font-family: 'Instrument Sans', sans-serif; }
/* Projector-friendly sizing: scale everything rem-based (most of Streamlit) up by 40% */
html { font-size: 140%; }
[data-testid="stSidebar"][aria-expanded="true"] { min-width: 26rem; }
[data-testid="stSidebar"][aria-expanded="false"] { min-width: 0 !important; width: 0 !important; }
[data-testid="stMainBlockContainer"], .block-container { max-width: 100% !important; }
[data-testid="stTab"] p, button[role="tab"] p { font-size: 1.1rem; }
[data-testid="stCaptionContainer"], .stCaption { font-size: 1rem !important; }
h1, h2, h3 { letter-spacing: -0.01em; }
.rec { border-left: 10px solid var(--rail); background: #F2F7F8; color: #0F2A33;
       padding: 1.1rem 1.4rem; border-radius: 4px; margin-bottom: 0.8rem; }
.rec .head { font-size: 1.9rem; font-weight: 700; line-height: 1.2; }
.rec .status { font-size: 1.1rem; margin-top: 0.25rem; font-weight: 600; color: var(--statuscolor); }
.rec ul { margin: 0.7rem 0 0 1.1rem; padding: 0; }
.rec li { margin-bottom: 0.25rem; }
.banner { background: #FFF6E5; color: #5C3B00; border: 1px solid #E6C27A; padding: 0.6rem 0.9rem;
          border-radius: 4px; font-size: 1.00rem; margin-bottom: 1rem; }
</style>
""", unsafe_allow_html=True)


DATA_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "Synthetic Data file.xlsx")


@st.cache_data(show_spinner="Reading the synthetic data file...")
def load_data(path_or_bytes):
    return replay.load(path_or_bytes)


loaded = load_data(DATA_FILE) if os.path.exists(DATA_FILE) else None

FALLBACK_LANGUAGES = ["Spanish", "Portuguese - Brazilian", "Arabic", "Creole", "Chinese (Mandarin)", "Other"]
FALLBACK_DEPTS = ["PULM HTFD", "ENDO FARM", "GI HTFD", "NEURO HTFD", "SLP HTFD 100", "GSUR HTFD", "HEM HTFD"]
FALLBACK_TYPES = ["Follow Up", "New Patient", "Speech Evalu", "Post Op", "Feeding Team"]


def options(column, fallback, top=None):
    if loaded is None:
        return fallback
    counts = loaded.df[column].value_counts()
    return sorted(counts.index[:top]) if top else sorted(counts.index)


LANGUAGES = [l for l in options("Language", FALLBACK_LANGUAGES, 25) if l not in replay.NO_INTERPRETER_LANGUAGES]
DEPTS = options("Department", FALLBACK_DEPTS)
TYPES = options("Visit type", FALLBACK_TYPES)
NONE_REASON = "None recorded"
# No-show chance as bands a scheduler can pick quickly. Each band stands in for one value,
# chosen so the default 25% threshold treats the bands correctly.
NS_BANDS = {"Not available": None, "Under 10%": 0.05, "10% to 24%": 0.17,
            "25% to 49%": 0.37, "50% or more": 0.65}


def ns_band_for(value):
    if value is None:
        return "Not available"
    return ("Under 10%" if value < 0.10 else "10% to 24%" if value < 0.25
            else "25% to 49%" if value < 0.50 else "50% or more")


# ---------- state ----------
DEFAULTS = dict(language="Spanish", needs_interpreter=True, dept=DEPTS[0], vtype=TYPES[0],
                duration=30, ns_band="10% to 24%", requested="No answer", reason=NONE_REASON,
                video_ok=True, scenario_pick="(start blank)")
for k, v in DEFAULTS.items():
    st.session_state.setdefault(k, v)
BY_TITLE = {s.title: s for s in SCENARIOS}


def _pick(value, choices):
    """Use a scenario's value even if the data file's option list doesn't contain it."""
    return value if value in choices else choices[0]


def load_scenario():
    sc = BY_TITLE.get(st.session_state.scenario_pick)
    if sc is None:
        for k, v in DEFAULTS.items():
            if k != "scenario_pick":
                st.session_state[k] = v
        return
    a = sc.appt
    ss = st.session_state
    ss.language = _pick(sc.language, LANGUAGES)
    ss.dept = _pick(a.department, DEPTS)
    ss.vtype = _pick(a.visit_type, TYPES)
    ss.duration = a.duration_min
    ss.ns_band = ns_band_for(a.ns_chance)
    ss.requested = a.requested or "No answer"
    ss.reason = a.reason or NONE_REASON
    ss.video_ok = a.video_feasible


def card(rec):
    rail = RAIL[rec.modality]
    if rec.needs_review:
        head = f"Needs coordinator review: leaning {rec.modality.lower()}"
        status, scolor = "Flagged. Sonar is not confident enough to decide alone.", REVIEW
    else:
        head = f"Recommended: {rec.modality}"
        status, scolor = "Routine. No coordinator review needed.", "#2F6B3A"
    reasons = "".join(f"<li>{r}</li>" for r in rec.reasons)
    st.markdown(
        f'<div class="rec" style="--rail:{rail};--statuscolor:{scolor}">'
        f'<div class="head">{head}</div><div class="status">{status}</div><ul>{reasons}</ul></div>',
        unsafe_allow_html=True)


# ---------- sidebar: rule settings ----------
with st.sidebar:
    st.header("Rule settings")
    st.caption("Defaults follow the hospital's documented algorithm.")
    threshold = st.slider("Visit counts as long when longer than (minutes)", 15, 90, 40, step=5)
    ns_pct_threshold = st.slider("In-person requests at or above this no-show chance go to video (%)", 0, 100, 25, step=5)
    review_hemonc = st.checkbox("Send HemOnc visits to coordinator review", value=True,
                                help="The algorithm says only some HemOnc visits qualify, and which ones is not documented.")
settings = Settings(threshold, ns_pct_threshold / 100, review_hemonc)

# ---------- header ----------
st.title("Sonar")
st.write("Reads appointment information from scheduling and recommends an interpretation modality, "
         "explains why, and flags unclear cases for the coordinator.")

tab_try, tab_cases, tab_replay, tab_data, tab_flow = st.tabs(
    ["Appointment intake", "Scenarios", "Replay on synthetic data", "Data readiness", "Workflow"])

# ---------- tab 1 ----------
def go(view):
    st.session_state.view = view


def reset_form():
    for k, v in DEFAULTS.items():
        st.session_state[k] = v
    st.session_state.view = "form"


with tab_try:
    ss = st.session_state
    ss.setdefault("view", "form")

    if ss.view == "form":
        st.subheader("Appointment information")
        st.caption("Epic fields available at scheduling. Fill them in and submit to see Sonar's recommendation.")
        st.selectbox("Load a sample case (or reset)", ["(start blank)"] + list(BY_TITLE),
                     key="scenario_pick", on_change=load_scenario)
        st.divider()
        col1, col2 = st.columns(2, gap="large")
        with col1:
            st.selectbox("Patient's primary language", LANGUAGES, key="language")
            st.checkbox("Patient or family needs an interpreter", key="needs_interpreter")
            if ss.needs_interpreter:
                st.selectbox("Department", DEPTS, key="dept")
                st.selectbox("Visit type", TYPES, key="vtype")
                st.number_input("Appointment length (minutes)", 5, 240, step=5, key="duration")
        with col2:
            if ss.needs_interpreter:
                st.selectbox("No-show chance (from Epic)", list(NS_BANDS), key="ns_band",
                             help="Pick the band Epic shows for this patient. Choose 'Not available' if Epic has no value.")
                st.radio("Interpretation type requested (questionnaire)", REQUEST_CHOICES,
                         key="requested", horizontal=True,
                         help="If the questionnaire is skipped this can silently default to in-person. 'No answer' covers that.")
                if ss.requested == IN_PERSON:
                    st.selectbox("Reason in-person is needed", [NONE_REASON] + IN_PERSON_REASONS, key="reason")
                st.checkbox("Family has a device and connection for video", key="video_ok")
        st.button("Submit", type="primary", on_click=go, args=("result",))

    else:
        st.subheader("Sonar's recommendation")
        if not ss.needs_interpreter:
            st.success("No interpretation needed for this appointment.")
            st.write(f"Primary language on file: **{ss.language}**. No interpreter has been requested.")
        else:
            requested = None if ss.requested == "No answer" else ss.requested
            reason = ss.reason if requested == IN_PERSON and ss.reason != NONE_REASON else None
            appt = Appointment(ss.dept, ss.vtype, int(ss.duration),
                               NS_BANDS[ss.ns_band], requested, reason, ss.video_ok)
            rec = recommend(appt, settings)
            st.caption(f"Language: **{ss.language}** \u00b7 {ss.dept} \u00b7 {ss.vtype} \u00b7 {int(ss.duration)} min")
            card(rec)
            if rec.categories:
                st.caption("Qualifies by type: " + ", ".join(rec.categories))
            with st.expander("Which rules applied?"):
                for step in rec.trace:
                    mark = "\u2713" if step.applied else "\u25cb"
                    st.markdown(f"{mark} **{step.rule}**: {step.text}")
        b1, b2, _ = st.columns([1, 1, 4])
        b1.button("Edit answers", on_click=go, args=("form",))
        b2.button("New appointment", on_click=reset_form)

# ---------- tab 2 ----------
with tab_cases:
    st.write(f"{len(SCENARIOS)} synthetic cases. Change the sidebar settings and watch the table update.")
    results = [(sc, recommend(sc.appt, settings)) for sc in SCENARIOS]
    st.dataframe(pd.DataFrame([{
        "Case": sc.title, "Department": sc.appt.department, "Visit type": sc.appt.visit_type,
        "Minutes": sc.appt.duration_min, "Requested": sc.appt.requested or "No answer",
        "Sonar says": r.label} for sc, r in results]), hide_index=True, use_container_width=True)
    for sc, r in results:
        with st.expander(f"{sc.title}: {r.label}"):
            st.write(sc.story)
            card(r)

# ---------- tab 3 ----------
with tab_replay:
    st.subheader("What the pipeline will do once real data arrives")
    st.caption("Sonar's rules run on every row of the synthetic file, next to what was requested and what the "
               "coordinator processed. This shows the pipeline working. It is not a finding about hospital behavior.")
    if loaded is None:
        st.warning("Put 'Synthetic Data file.xlsx' next to app.py to enable the replay.")
    else:
        rp = replay.run(loaded.df, settings)
        asked = rp[rp["Requested"] == IN_PERSON]
        unsupported = rp[rp["Unsupported request"]]
        high_ns = unsupported[unsupported["No-show chance"] >= settings.no_show_threshold]
        excluded = len(loaded.df) - len(rp)
        m = st.columns(4)
        m[0].metric("Rows replayed", f"{len(rp):,}", help=f"{excluded:,} rows left out (English, unknown language or no length).")
        m[1].metric("Sonar: in-person", f"{(rp.Sonar == IN_PERSON).sum():,}")
        m[2].metric("Flagged for review", f"{int(rp.Review.sum()):,}")
        m[3].metric("In-person requests not supported", f"{len(unsupported):,}", help="No qualifying type and no recorded reason.")
        st.write(f"Of **{len(asked):,}** in-person requests, **{len(unsupported):,}** are not supported by the written "
                 f"algorithm, and **{len(high_ns):,}** of those also have a no-show chance of "
                 f"{settings.no_show_threshold:.0%} or more. The data has no field for the reason in-person is needed, "
                 "so every request without a qualifying visit type shows as unsupported.")
        c1, c2 = st.columns(2, gap="large")
        with c1:
            st.markdown("**Sonar vs. what was requested**")
            st.dataframe(pd.crosstab(rp.Sonar, rp.Requested), use_container_width=True)
        with c2:
            st.markdown("**Sonar vs. what the coordinator processed**")
            st.dataframe(pd.crosstab(rp.Sonar, rp.Coordinator), use_container_width=True)
        st.caption("'External vendor' means the coordinator sent the request to an outside interpreter vendor. It describes "
                   "who provides the interpreter, not the modality, and the field has no In-Person value. Most rows are blank "
                   "because they are still scheduled. So agreement with coordinators can't be measured yet.")
        st.markdown("**Review list: in-person requests the algorithm doesn't support**")
        only_high = st.checkbox("Only rows at or above the no-show threshold")
        shown = high_ns if only_high else unsupported
        cols = ["Department", "Visit type", "Minutes", "Language", "No-show chance", "Requested", "Sonar", "Coordinator"]
        st.dataframe(shown[cols], hide_index=True, use_container_width=True)
        st.download_button("Download review list (CSV)", shown[cols].to_csv(index=False), "sonar_review_list.csv")

# ---------- tab 4 ----------
with tab_data:
    st.subheader("Data readiness")
    st.caption("Findings from the synthetic extract that shape data preparation and EDA.")
    if loaded is None:
        st.warning("Put 'Synthetic Data file.xlsx' next to app.py to see the findings.")
    else:
        st.dataframe(pd.DataFrame([(k, str(v)) for k, v in loaded.readiness.items()], columns=["Check", "Result"]),
                     hide_index=True, use_container_width=True)
        st.markdown(
            "- The `Int Type Requested` questionnaire can be skipped and silently default to in-person. "
            "A request is not trusted without a recorded reason.\n"
            "- Fill rate can't be computed: assignment status and assigned interpreter type are not columns in the data.\n"
            "- Patients repeat across rows, so any model needs a patient-level train/test split.\n"
            "- `Interpreter` and `Interpreter's Scheduling Notes` can hold staff names or free text. "
            "The app drops them on load. Confirm they are de-identified before showing them anywhere.\n"
            "- Appointments are identified only by month, so scheduling lead time and day-of-week can't be analyzed.")

# ---------- tab 5 ----------
with tab_flow:
    st.caption("Sonar sits at the questionnaire and IS-review step of the current workflow. Steps still need to be "
               "confirmed with Interpretation Services.")
    c1, c2 = st.columns(2, gap="large")
    with c1:
        st.subheader("Today")
        st.markdown(
            "1. Patient or family calls to schedule a visit.\n"
            "2. Scheduler books the visit and answers the interpretation questionnaire, which can be skipped.\n"
            "3. The booking waits for the interpretation coordinator (IS review).\n"
            "4. Coordinator decides in-person or video using the documented algorithm and judgment.\n"
            "5. Coordinator arranges the interpreter.\n"
            "6. Scheduler learns the modality after the fact.")
    with c2:
        st.subheader("With Sonar")
        st.markdown(
            "1. Patient or family provides appointment details at booking.\n"
            "2. Sonar applies the documented algorithm to the Epic fields and recommends a modality immediately.\n"
            "3. Sonar explains its reasoning so the scheduler can see why.\n"
            "4. Clear cases follow the same video or in-person branches without waiting.\n"
            "5. Flagged cases go to the coordinator with Sonar's reasoning attached.")
    st.info("This prototype shows the logic and the pipeline. It does not measure accuracy or fill rate.")
