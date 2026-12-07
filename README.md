# Sonar

Rule-based prototype that recommends an interpretation modality (in-person, video, phone) for
scheduled appointments, explains why, and flags unclear cases for the interpretation coordinator.
The rules follow the hospital's documented scheduling algorithm.

## Layout
- `sonar-demo/`: the Streamlit demo (rules, replay on synthetic data, tests). See its README.
- `docs/`, `notebooks/`: reserved for write-ups and data analysis.

## Run the demo
    cd sonar-demo
    pip install -r requirements.txt
    streamlit run app.py

Deploying on Streamlit Community Cloud: main file path `sonar-demo/app.py`.

## Data
The synthetic scheduling extract is not in this repo. Place `Synthetic Data file.xlsx` in `sonar-demo/`
to enable the replay and data-readiness tabs. It is git-ignored on purpose.
