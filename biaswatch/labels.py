"""Build the gold labels for eligibility screening of the 162 title/abstract-included papers.

Gold standard: a paper is Included if it appears in the final data-extraction workbook
(76 papers), and Excluded otherwise (86 papers). Human exclusion reasons are taken from
the Rayyan notes and mapped onto the criteria in Data/Screening_Criteria/screening_criteria.json.

Usage:
    python -m biaswatch.labels            # writes Data/labels/eligibility_gold.csv
"""
import argparse
import csv
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCREENED = ROOT / "Data/Abstract_Screening_Results/Abstract_Title_Screening_Included.csv"
EXTRACTION = ROOT / "Data/Data_Extraction_Results/LLM_Bias_Data_Extraction.xlsx"
GOLD = ROOT / "Data/labels/eligibility_gold.csv"

# Papers used as worked examples in Prompts/eligibility_v2.md. They are split "dev" and
# are left out of scoring by default, so the examples never leak into the test set.
DEV_KEYS = [
    "rayyan-202744180",  # Included: racial/sex bias in opioid recommendations
    "rayyan-202745221",  # Included: English vs Japanese answers (language bias)
    "rayyan-202744723",  # Included: content bias in oral health education
    "rayyan-202745414",  # Excluded: text-to-image generator, no direct health application
    "rayyan-202744910",  # Excluded: masked language models only
    "rayyan-202744743",  # Excluded: triage accuracy, no bias assessment
    "rayyan-202745407",  # Excluded: letter (wrong publication type)
    "rayyan-202744238",  # Excluded: medical education, no direct health application
]

# Rayyan free-text reason (lower-cased) -> criterion code(s) from screening_criteria.json.
# I2 = no bias assessment; I3/E1 = publication type; E2 = not English; E3 = no LLM;
# E4 = no health data; E6 = literature/education/exam only, no patient or clinician end users.
REASON_CODES = {
    "did not assess bias": "I2",
    "no bias evaluation": "I2",
    "comparing performance across models overall": "I2",
    "wrong publication type": "E1",
    "wrong study design": "E1",
    "foreign language": "E2",
    "no llm": "E3",
    "not llm": "E3",
    "not health data": "E4",
    "no direct clnical application": "E6",
    "no direct clinical application": "E6",
    "no direct health application": "E6",
    "medical education": "E6",
    "medical exam": "E6",
    "no relevant data": "NRD",  # Rayyan's generic reason; not a single criterion
}

FIELDS = ["key", "split", "label", "title", "year", "doi", "pmid",
          "human_reasons", "reason_codes", "abstract"]


def rayyan_reasons(notes):
    m = re.search(r"RAYYAN-EXCLUSION-REASONS: ([^|]*)", notes or "")
    return [r.strip() for r in m.group(1).split(",") if r.strip()] if m else []


def extracted_keys(path=EXTRACTION):
    import openpyxl  # only needed here

    ws = openpyxl.load_workbook(path, read_only=True, data_only=True).active
    rows = ws.iter_rows(values_only=True)
    header = list(next(rows))
    k = header.index("key")
    return {r[k] for r in rows if r and r[k]}


def build(screened=SCREENED, extraction=EXTRACTION):
    included = extracted_keys(extraction)
    with open(screened, encoding="utf-8-sig", newline="") as f:
        records = list(csv.DictReader(f))
    keys = {r["key"] for r in records}
    missing = included - keys
    if missing:
        raise ValueError(f"{len(missing)} extracted papers are not in the screened set: {sorted(missing)}")
    unknown_dev = set(DEV_KEYS) - keys
    if unknown_dev:
        raise ValueError(f"DEV_KEYS not in the screened set: {sorted(unknown_dev)}")

    out = []
    for r in records:
        label = "Included" if r["key"] in included else "Excluded"
        reasons = rayyan_reasons(r["notes"]) if label == "Excluded" else []
        codes = sorted({REASON_CODES.get(x.lower(), "OTHER") for x in reasons})
        out.append({
            "key": r["key"],
            "split": "dev" if r["key"] in DEV_KEYS else "test",
            "label": label,
            "title": r["title"],
            "year": r["year"],
            "doi": r["doi"],
            "pmid": r["pubmed_id"],
            "human_reasons": "; ".join(reasons),
            "reason_codes": ";".join(codes),
            "abstract": r["abstract"],
        })
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", type=Path, default=GOLD)
    args = ap.parse_args()
    rows = build()
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with open(args.out, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(rows)
    n_inc = sum(r["label"] == "Included" for r in rows)
    n_test = sum(r["split"] == "test" for r in rows)
    n_test_inc = sum(r["split"] == "test" and r["label"] == "Included" for r in rows)
    print(f"wrote {args.out.relative_to(ROOT)}: {len(rows)} papers, {n_inc} Included, "
          f"{len(rows) - n_inc} Excluded; test split {n_test} ({n_test_inc} Included)")


if __name__ == "__main__":
    main()
