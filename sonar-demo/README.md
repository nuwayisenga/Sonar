# Sonar demo

Rule-based prototype that recommends an interpretation modality (in-person, video, phone),
explains the recommendation, and flags unclear cases for coordinator review. The rules follow
the hospital's documented algorithm.

## Run
    pip install -r requirements.txt
    streamlit run app.py

Put `Synthetic Data file.xlsx` next to `app.py` to enable the replay and data-readiness tabs.
Keep that file out of any shared repo. The app drops the Interpreter and scheduling-notes columns on load.

## Test
    pip install -r requirements-dev.txt
    pytest test_rules.py

## Files
- `rules.py`: the decision logic (Step 1 qualifies by type or request, Step 2 longer than 40 min,
  no-show override, phone last resort, review flags). `CATEGORY_PATTERNS` is the department / visit-type
  mapping.
- `replay.py`: loads and cleans the synthetic extract, runs the rules on every row.
- `scenarios.py`: synthetic test cases.
- `app.py`: Streamlit interface.

## Still to confirm with Interpretation Services
- The department / visit-type mapping to "new", "surgical", "speech/audiology", "feeding", "fetal care".
- Which HemOnc visits qualify (currently sent to review).
- Whether a recorded reason is needed for by-request in-person, and whether length still applies to it.
- Confirmed: `External` in the coordinator field means an outside interpreter vendor. It names the provider, not the modality, so the field still has no In-Person value. Loading the `Interp Vendor` column (VRI, ITI, Stratus) could show the modality for those rows.
