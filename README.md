# Sonar

**Sonar is a decision-support tool that recommends how an interpreter should be provided for a scheduled
pediatric visit (in-person, video or phone) at the moment the visit is booked.** It explains its
recommendation and flags unclear cases for a human coordinator.

Team: Gabriela Scavenius and Noella Uwayisenga (Trinity College senior project, with Connecticut Children's
Interpretation Services as the partner).

## The problem
At Connecticut Children's, schedulers book a visit without knowing which kind of interpretation it will get.
The booking waits for an interpretation coordinator, who reviews it by hand and decides the modality. That adds
manual work and cost, and it makes it harder to save the limited in-person interpreters for the visits that
need them. The hospital wants to raise the fill rate for appointments needing in-person interpretation from
93% to 95%, and choosing the modality more accurately is one way to get there.

## What Sonar does
- Reads the information available at scheduling (department, visit type, length, language, no-show chance,
  and the interpretation questionnaire).
- Recommends a modality, with video as the default and phone as a last resort.
- Shows the reasons, so a scheduler can see why without waiting.
- Sends cases the rules can't settle to the coordinator, with Sonar's reasoning attached.
- Keeps the coordinator in charge of complex and clinically sensitive cases.

## Approach
Work is staged, because real data access is still being arranged:

| Stage | What | Status |
|---|---|---|
| 1. Rules-based prototype | Encode the hospital's documented scheduling algorithm and test it on synthetic data | **Built (this repo)** |
| 2. Data preparation and EDA | Clean historical Epic data, check data quality, set a rules baseline | Planned, early spring |
| 3. Model evaluation | Compare a prediction model with the rules baseline, review disagreements with Interpretation Services | Planned, mid-spring |
| 4. Interactive prototype | Evaluate and assess operational impact | Planned, April |

## The rules
Taken from the hospital's documented algorithm (see `sonar-demo/rules.py`):
1. A visit qualifies for in-person by type (new visit, surgical, speech/audiology, feeding, fetal care, some
   HemOnc) or by request, with a recorded reason (sensitive clinical discussion, new diagnosis, or complex
   family dynamic).
2. If it qualifies and is longer than 40 minutes, in-person. Otherwise video.
3. A patient with a no-show or late-cancel chance of 25% or more is served by video, when in-person rests only
   on the request.
4. If video isn't possible, phone, flagged for review.

Cases the rules can't settle are flagged for a coordinator: HemOnc visits, in-person requests with no recorded
reason (the questionnaire can be skipped and silently default to in-person), and conflicts between a recorded
reason and the no-show rule.

## The demo
A Streamlit app that applies the rules, **live at https://sonardemo.streamlit.app/**. It has five tabs:
- **Appointment intake:** fill in an appointment, click Submit, and see the recommendation, the reasons, and
  which rules applied.
- **Scenarios:** ten synthetic cases, with the sidebar settings adjustable.
- **Replay on synthetic data:** runs the rules on every row of the synthetic file and compares Sonar with what
  was requested and what the coordinator processed. It shows what the pipeline will do on real data. It does
  not measure accuracy or say anything about hospital behavior.
- **Data readiness:** findings about the data that shape the next stage (blank fields, duplicates, repeat
  patients, missing variables).
- **Workflow:** where Sonar sits in the current process.

The replay and data-readiness tabs need the synthetic data file, which is not in this repo (see Data). On the
deployed app they show a message instead.

## What is confirmed and what is not
Confirmed with the hospital: video is the default, phone is a last resort, and `External` in the coordinator
field means an outside interpreter vendor.

Still to confirm with Interpretation Services:
- The mapping from departments and visit types to the algorithm's categories (our reading, in `CATEGORY_PATTERNS`).
- Which HemOnc visits qualify.
- Whether visit length still applies to a by-request in-person visit.
- Which success measure to lead with: the 93% to 95% fill rate, or the hospital's own measures (satisfaction,
  incidents, Press Ganey).

Known data limits: fill rate can't be computed (assignment status and assigned interpreter type are not in the
data); the coordinator field has no in-person value; visit dates are blank; and the questionnaire answer is
unreliable when skipped.

## Repo layout
```
README.md          this file
sonar-demo/        the Streamlit app
  app.py           interface
  rules.py         decision logic and the department/visit-type mapping
  replay.py        loads and cleans the synthetic data, runs the rules on every row
  scenarios.py     synthetic test cases
  test_rules.py    tests for the rules
docs/, notebooks/  reserved for write-ups and data analysis
```

## Run it locally
```
cd sonar-demo
pip install -r requirements.txt
streamlit run app.py
```
Run the tests with `pip install -r requirements-dev.txt` then `pytest test_rules.py`.
To deploy on Streamlit Community Cloud, use the main file path `sonar-demo/app.py`.

## Data
The synthetic scheduling extract from the hospital is **not** in this repo and is git-ignored on purpose
(`*.xlsx`, `*.csv`). To enable the replay and data-readiness tabs locally, put `Synthetic Data file.xlsx` in
`sonar-demo/`. The app drops the Interpreter and scheduling-notes columns on load because they can hold staff
names or free text. Do not commit data, and do not enter real patient information in the demo.
