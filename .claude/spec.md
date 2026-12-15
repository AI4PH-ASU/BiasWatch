# Biaswatch – Spec

> Status: draft v0.1 (Dec 2026). Items marked **[TBD]** need a decision before the related build step.

## 1. Goal

Biaswatch is a human-in-the-loop (HITL) system for literature reviews. LLM agents do the first pass of
**title/abstract screening** and **data extraction**, and they send uncertain cases to human reviewers.
We are building it from a completed manual scoping review on LLM bias, which serves as the gold standard.

The repo supports two papers:

1. **Multi-agent paper:** can a team of LLM agents act as independent annotators, the way two human
   reviewers and an adjudicator do, and get closer to human reliability than a single LLM?
2. **System paper:** the full Biaswatch pipeline (screening → confidence routing → human review → extraction),
   evaluated on retrospective and prospective literature for a methods journal (JAMIA, JMIR Med Inform,
   or *Systematic Reviews*).

The research code needs to be reproducible: every number in either paper should come from one command
run against a tagged version of this repo.

## 2. Users

- **Review team (PI and students):** run the pipelines, configure the agents, and read the evaluation reports.
- **Human judges:** look at cases routed to them and record include/exclude decisions or corrected extractions.
- **Readers and reviewers of the papers:** get the released code, prompts, and configs.

## 3. Data

| Asset | What it is | Role | Status |
|---|---|---|---|
| A1 | Completed scoping review (search run 2025-03-31): records + inclusion decisions + extracted fields | Gold standard (retrospective) | In `Data/` |
| A2 | PubMed papers retrieved 2026-03-03, after the original search date | Prospective test set | In `Data/`. LLM-screened; no human labels |
| A3 | Human judge annotations on a subset of A2 | Human comparison and HITL evaluation | **Not yet in `Data/`** |

### 3.1 A1: retrospective gold standard

| Stage | Records | File (under `Data/`) |
|---|---|---|
| PubMed search | 634 | `Search_Results/PubMed_0331.txt` (MEDLINE format, has abstracts). The `.csv` export has no abstracts |
| Scopus search | 951 | `Search_Results/Scopus_0331.ris` (RIS). **The `.csv` is a truncated export (100 rows); do not use it** |
| Total before de-duplication | 1,585 | **[TBD: de-duplicated count from Rayyan]** |
| Included at title/abstract | 162 | `Abstract_Screening_Results/Abstract_Title_Screening_Included.csv` (Rayyan export) |
| Included at full text and extracted | 76 | `Data_Extraction_Results/LLM_Bias_Data_Extraction.xlsx` |

- Search strings: `Query/query.json`.
  - PubMed covers 2018–2025 and excludes reviews.
  - Scopus covers 2017–2025, articles and conference papers only.
  - Both are English only. The year windows differ between the two databases.
- Eligibility criteria: `Screening_Criteria/screening_criteria.json`.
  - Inclusion: I1 used LLMs on health data, I2 assessed bias in outputs, I3 full peer-reviewed article.
  - Exclusion: E1 review/opinion/letter/tutorial, E2 not English, E3 no LLM, E4 no health data,
    E5 only bias in training data, E6 only literature or exam material, with no patient or clinician end users.
  - The JSON has typos ("pee-reviewed", "They study"). Fix them in the prompt files.
- **Title/abstract gold labels.** A record is included if it is one of the 162, and excluded otherwise.
  - Match records to the 162 by DOI (148 of them have one), then PMID (90), then normalised title.
  - The export contains only the agreed includes: all 162 show `"Lu"=>"Included", "Phoenix"=>"Included"`
    in the `notes` column. Per-reviewer exclusions and conflicts are not in the export. **[TBD: export
    the full Rayyan project]**, which is needed to compute human inter-rater κ for the multi-agent paper.
- **Full-text decisions.** 76 of the 162 were included at full text, and all 76 link back to the 162 by Rayyan `key`.
  - 64 of the 86 full-text exclusions have reasons in the `notes` column (`RAYYAN-EXCLUSION-REASONS`),
    for example "Did not assess bias", "No relevant data", "No LLM". These are free text and need mapping onto E1–E6.
- The extraction workbook names PDFs in its `PDF files` column, but **the PDFs are not in `Data/`**.

### 3.2 A2: prospective set
- `Prospective_Validation/Search_Results/pubmed_search_results_03032026.csv`: 654 records, mostly 2025–2026,
  with title and abstract. Only 4 have PMC full text, and only 2 have the `full_text` column filled in.
- `Prospective_Validation/Pubmed_2026_LLM_Screened.csv`: the **single-agent baseline**
  (`llama3.1-70b`, prompt `V4-fewshot`) applied to 613 of the 654 records.
  - Decisions: INCLUDE 357, EXCLUDE 232, UNCERTAIN 24.
  - One boolean column per criterion (`INCL_*` and `EXCL_*`, matching I1–I3 and E1–E6), plus `RATIONALE`.
  - **41 records were not screened.**
  - The INCLUDE rate is 58%. That seems high for this topic, so the prompt may lean too far toward inclusion.
  - There is no confidence score, so this run cannot be used for the routing experiments.

### 3.3 Input format
- Loaders are needed for MEDLINE/NBIB (`.txt`), RIS, and the Rayyan CSV.
- The standard record has: id, source, title, abstract, authors, journal, year, doi, pmid, publication types.

### 3.4 Extraction fields (from the A1 workbook; 21 fields)
| Field | Type |
|---|---|
| Clinical_or_Patient_facing, pre_training_domain, Open_or_close_sourced, Commercial_or_academic, Evaluation_method, Methods_for_bias_identification, Experimental_or_observational | multi-label, controlled vocabulary |
| Bias_assessment_major_objective_of_study | Yes/No |
| Bias_conceptuatlization *(sic)* | multi-label: Behavior output bias (± Stereotyping), Predictive outcome bias (Internal / External accuracy), Representational bias (Real-world), Other (free text) |
| Model_tuning_prompting | multi-label, semi-controlled: basic prompt, few-shot, CoT, fine-tuning, RAG, PEFT, agent |
| Model, Health_topic, Task, Test_data, Gold_standard_data, Evaluation_metric, Type_of_bias_assessed | free text or list |
| Was_bias_reported | Yes/No, plus which model |
| Summary_of_bias, If_no_bias_summary | free-text summary |
| Conceptualization of bias | filled for only 25 of 76 studies. **[TBD: drop, or merge into Bias_conceptuatlization?]** |

Before this can be used as gold standard:
- Normalise case, whitespace and order ("No " → "No"; "Close, Open" = "Open, Close").
- Treat "N/A" as null.
- Score multi-label fields as sets.

### 3.5 Storage
- The real data stays in `Data/`, which `.gitignore` keeps out of git (all PDFs are ignored too).
  **[TBD: rename to lowercase `data/`?]**
- The repo contains only a small **synthetic sample** in `data/synthetic/` with the same structure,
  for development and tests.

## 4. Core flows

### 4.1 Screening (title/abstract)
1. Load records from an export file into a standard format.
2. Each **screener agent** independently decides include/exclude for each record. Its output is a
   decision, a confidence score (0–1), a short rationale citing the inclusion criteria, and the model + prompt version.
3. An **adjudicator agent** resolves disagreements between screeners, as a third human reviewer would.
4. **Routing:** records whose agents disagree, or whose confidence falls below a configurable threshold,
   go to the human review queue. All other records are decided automatically.

Agent setups to compare (configurable, not hard-coded):
- single agent (baseline, already done on A2: `llama3.1-70b` + `V4-fewshot`, see §3.2. It still needs
  re-running on A1, and with confidence scores)
- 2 independent agents + adjudicator
- agents with different "personas" or criteria focus **[TBD: which designs to test]**
- prompting options: zero-shot, few-shot with hard negatives, two-stage

### 4.2 Data extraction
1. For included papers, **extractor agents** fill in the extraction form fields from the paper text.
2. Each field gets a value, a supporting quote from the source, and a confidence score.
3. Fields with low confidence or disagreement between agents go to human review.

**[TBD: does extraction use abstracts only, or full text (PDFs)?]**
Constraints from the data:
- A1 has abstracts for all 76 studies, but its PDFs are not in `Data/`.
- A2 has almost no full text (4 of 654 records in PMC).
- Several fields (for example Test_data, Evaluation_metric, Summary_of_bias) probably cannot be
  answered from an abstract alone.

### 4.3 Human review
- Version 1: export the review queue to a CSV/spreadsheet that judges fill in, then import it back.
- Later (system paper): a simple web interface showing the record, the agents' decisions and rationales,
  and buttons to accept or override.
- Every human decision is logged with reviewer ID, time, and time spent (for the efficiency analysis).

### 4.4 Evaluation harness (the six experiments)
One command per experiment, each writing tables and figures to `outputs/`:
1. Retrospective screening performance against A1 (sensitivity, specificity, F1, κ)
2. Confidence calibration and routing thresholds (calibration curves, workload vs. recall trade-off)
3. Prospective screening of A2
4. HITL value-add: LLM-only vs. human-only vs. LLM + human (using A3)
5. Data extraction accuracy by field
6. Efficiency: estimated human time saved at each routing threshold

## 5. What gets stored

- For every LLM call: record ID, agent role, model name and version, prompt version, settings
  (temperature etc.), raw response, parsed output, token counts, cost, timestamp.
- Results in a local SQLite database (gitignored) plus CSV exports for analysis.
- Prompts are versioned files in `prompts/`. No prompt text is hard-coded in the Python code.
- Each run is defined by a config file (YAML) in `configs/`, so any run can be repeated exactly.

## 6. Out of scope (for now)

- Full-text **screening** (future work)
- Running the literature search itself. We start from export files.
- Fine-tuning models (low payoff for this project; prompting strategies come first)
- User accounts, authentication, or deployment as a public service
- A polished web interface before the multi-agent experiments are done

## 7. Tech preferences

- Python 3.11, dependencies managed with `uv`
- LLM access through a thin wrapper so models can be swapped by config **[TBD: which models/providers]**
- API keys read from `.env`, never committed
- pandas for analysis; matplotlib for figures
- Tests run on the synthetic sample only

## 8. Done looks like

- **Milestone 1 (multi-agent paper):** screening pipeline with configurable agent setups, results logged,
  and experiments 1–3 run end to end on A1 and A2.
- **Milestone 2 (system paper):** routing, human review import/export, extraction, and experiments 4–6.
- **Milestone 3:** simple review web interface, a tagged release, and a README good enough for the
  code to be released with the papers.

## 9. Open questions

- [ ] Which models (and how many) for screener, adjudicator, and extractor agents?
- [ ] Which multi-agent designs to compare?
- [x] Final list of extraction fields? See §3.4. Decide what happens to `Conceptualization of bias`.
- [ ] Abstract-only or full-text extraction? If full text, add the A1 PDFs to `Data/`.
- [x] How many records are in A1, A2, A3? A1: 1,585 before de-duplication → 162 → 76.
      A2: 654 (613 screened by the LLM). A3: not provided yet.
- [ ] Full Rayyan export with per-reviewer decisions and conflicts, for human κ?
- [ ] De-duplicated record count for A1?
- [ ] Where are the A3 human annotations, and how big is the subset?
- [ ] Is the `V4-fewshot` prompt text (and V1–V3) available to put in `prompts/`?
- [ ] Is there an API budget cap per run?