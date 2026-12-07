"""Load the synthetic scheduling extract, clean it, and replay the rules over every row.

Privacy: the Interpreter and Interpreter's Scheduling Notes columns can hold staff names or
free text, so they are dropped on load and never reach the app.
"""
import re
from dataclasses import dataclass

import pandas as pd

from rules import Appointment, Settings, recommend, clean_name, IN_PERSON, VIDEO, PHONE

DROP_COLUMNS = ["Interpreter", "Interpreter's Scheduling Notes"]
VALID_REQUESTS = {"in-person": IN_PERSON, "video": VIDEO, "phone": PHONE}
NO_INTERPRETER_LANGUAGES = {"English", "Unknown"}
MISSING_COLUMNS = ["Interpreter Assignment Status", "Assigned Interpreter Type"]


def parse_request(raw):
    """'2, In-Person' -> In-person. Blank, '2', 'None', 'Referring MD' -> None."""
    if pd.isna(raw):
        return None
    for token in str(raw).split(","):
        t = VALID_REQUESTS.get(token.strip().lower())
        if t:
            return t
    return None


def parse_minutes(raw):
    m = re.match(r"\s*(\d+)\s*(hour|hr|min)", str(raw), re.I)
    if not m:
        return None
    n = int(m.group(1))
    return n * 60 if m.group(2).lower().startswith("h") else n


@dataclass
class Loaded:
    df: pd.DataFrame        # cleaned rows used for the replay
    readiness: dict         # data-readiness findings, computed on the raw file


def load(path_or_file) -> Loaded:
    raw = pd.read_excel(path_or_file, sheet_name="Synthetic Data")
    n_raw = len(raw)
    dups = int(raw.duplicated().sum())
    patient = raw["MRN (Deidentified)"]
    per_patient = patient.value_counts()
    req_raw = raw["Int Type Requested"]
    req_parsed = req_raw.map(parse_request)
    messy = int((req_raw.notna() & (req_raw.astype(str).str.strip().str.lower().map(VALID_REQUESTS.get).isna())).sum())

    safe = raw.drop(columns=[c for c in DROP_COLUMNS if c in raw.columns]).drop_duplicates().copy()
    df = pd.DataFrame({
        "Patient": safe["MRN (Deidentified)"],
        "Department": safe["Dept"].map(clean_name),
        "Visit type": safe["Type"].map(clean_name),
        "Minutes": safe["Appt Duration"].map(parse_minutes),
        "Language": safe["Language"],
        "No-show chance": safe["NS Chance"],
        "Requested": safe["Int Type Requested"].map(parse_request),
        "Coordinator": safe["Interp Type"],
        "Status": safe["Appt Status"],
    })

    readiness = {
        "Rows in file": n_raw,
        "Exact duplicate rows": dups,
        "Visit Date blank": f"{raw['Visit Date'].isna().mean():.0%}",
        "Months covered": ", ".join(sorted(f"{int(y)}-{int(m):02d}" for y, m in
                                           raw[["Year", "Month"]].dropna().drop_duplicates().itertuples(index=False))),
        "Int Type Requested blank": f"{req_raw.isna().mean():.0%}",
        "Int Type Requested with messy values (e.g. '2, In-Person')": messy,
        "Interp Type (coordinator outcome) blank": f"{raw['Interp Type'].isna().mean():.0%}",
        "NS Chance blank": f"{raw['NS Chance'].isna().mean():.0%}",
        "Patients appearing more than once": int((per_patient > 1).sum()),
        "Most rows for one patient": int(per_patient.max()),
        "Variables listed in the data dictionary but missing from the data": ", ".join(MISSING_COLUMNS),
    }
    return Loaded(df.reset_index(drop=True), readiness)


def run(df: pd.DataFrame, settings: Settings) -> pd.DataFrame:
    """Scope to rows that plausibly need an interpreter, then apply the rules to each."""
    scope = df[~df["Language"].isin(NO_INTERPRETER_LANGUAGES) & df["Minutes"].notna()].copy()
    out = []
    for r in scope.itertuples(index=False):
        ns = None if pd.isna(r[5]) else float(r[5])
        a = Appointment(r.Department, r[2], int(r.Minutes), ns, r.Requested, None)
        rec = recommend(a, settings)
        out.append((rec.modality, rec.needs_review, rec.unsupported_request,
                    ", ".join(rec.categories), rec.reasons[0]))
    scope[["Sonar", "Review", "Unsupported request", "Category", "Why"]] = pd.DataFrame(out, index=scope.index)
    scope["Coordinator"] = (scope["Coordinator"].replace({"External": "External vendor"})
                            .fillna("(no outcome yet)"))
    scope["Requested"] = scope["Requested"].fillna("(blank or skipped)")
    return scope
