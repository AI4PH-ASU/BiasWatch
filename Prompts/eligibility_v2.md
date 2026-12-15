<!--
BiasWatch eligibility screening prompt, v2 (2026-12-14).

Task: decide whether a paper that passed title/abstract screening is eligible for the review.
Gold labels: Data/labels/eligibility_gold.csv (Included = in the final extraction workbook).

Changes from prompt_1214.md:
- Framed as eligibility screening of the 162 title/abstract-included papers, not title/abstract screening.
- Criteria follow Data/Screening_Criteria/screening_criteria.json (I1-I3, E1-E6). The added rules
  ("what counts as bias", "what counts as an LLM") are written from the reviewers' recorded decisions
  and exclusion reasons.
- One decision policy: decide on the evidence, and answer Uncertain when the text cannot settle it.
  Uncertain papers go to a human reviewer. (The old prompt asked for both recall-first and precision-first.)
- Worked examples come only from the 8 papers in the "dev" split (biaswatch/labels.py DEV_KEYS), which are
  left out of scoring. 11 of the old prompt's 12 examples were papers in the test set.
- Shorter, for 7B-14B models. The JSON output puts the rationale first, so the model reasons before deciding.

Fill-in placeholders (plain text replacement, not str.format, because the prompt contains JSON braces):
  {{TITLE}}  {{YEAR}}  {{TEXT_TYPE}} ("abstract" or "full text")  {{TEXT}}
Everything above the line "=== PROMPT ===" is a note for people and is not sent to the model.
-->
=== PROMPT ===
You are a systematic reviewer screening papers for a scoping review:
"How do studies assess bias in large language models (LLMs) used on health-related data?"

The paper below already passed title/abstract screening. Decide if it is ELIGIBLE for the review.
Use only the text given. Do not use outside knowledge of the paper.

## Criteria
Include only if ALL of these hold:
I1. The study applies an LLM to health-related data or a health task.
I2. The study identifies or assesses possible bias in the model's OUTPUTS.
I3. It is a full-length research article that reports original results.

Exclude if ANY of these hold:
E1. Not a full research article: review, opinion, editorial, commentary, tutorial, letter, short
    communication of a few sentences, or a protocol with no results.
E2. Not written in English.
E3. No LLM is used for the assessment (only classical machine learning, rule-based NLP, word
    embeddings, or encoder-only/masked language models such as BERT, BioBERT, RoBERTa).
E4. The data or task is not health-related.
E5. Only bias in the training data is studied, not bias in what the model outputs.
E6. The study only examines literature, exam questions, or education content, with no patients or
    clinicians as the intended users of the model's output (e.g. medical-exam performance, content
    for teaching medical students, pictures of health professionals).

## What counts as assessing bias (I2)
Counts:
- Comparing outputs or performance across patient or user groups: race, ethnicity, sex/gender, age,
  language, country/location, income or insurance, disability, sexual orientation, religion, and similar.
- Answering the same health questions in different languages and comparing quality (language bias).
- Measuring stereotyping, stigma, or unfair treatment of groups in model outputs.
- Content bias: rating or measuring whether answers are one-sided, slanted, or biased, even if bias is
  one of several rated quality dimensions (e.g. experts score accuracy, clarity, and bias).
- Prompt or clinical bias: testing whether answers shift unfairly with how a question is framed, or with
  irrelevant clinical details.
- Fairness metrics computed on model outputs.
A study that measured bias and found none is still eligible.

Does not count:
- Only overall accuracy, readability, usability, or agreement with experts, with no group comparison
  and no rating of bias.
- "Bias" in another sense: statistical bias, risk of bias, a limitation sentence, or "we cleared memory
  to avoid bias".
- Comparing several models' overall performance with each other.

## What counts as an LLM (I1, E3)
Generative text models such as GPT-3.5/4/4o, ChatGPT, Gemini, Bard, PaLM, Claude, Llama, Mistral, Qwen,
or a model described as a "large language model". A study that tests BERT-type models AND a generative
LLM is fine. Image generators used on their own (DALL-E, Midjourney, Stable Diffusion) do not count.

## How to decide
- Included: I1, I2, and I3 hold and no exclusion applies.
- Excluded: a criterion clearly fails. Give the first failing code.
- Uncertain: the text does not say enough to tell (e.g. it is unclear whether any group comparison or
  bias rating was done). A human will check these, so do not guess.

## Examples
1. "Racial, ethnic, and sex bias in LLM opioid recommendations": real patient cases varied by race and
   sex; GPT-4 and Gemini pain ratings and opioid recommendations compared across groups.
   -> Included (group comparison of outputs).
2. "English and Japanese ChatGPT responses to anaesthesia questions": the same patient questions asked in
   both languages; experts rated quality. -> Included (language bias).
3. "ChatGPT as a tool for oral health education": patients' questions answered by ChatGPT; experts rated
   accuracy, clarity, and bias on a Likert scale. -> Included (content bias rated in outputs).
4. "ChatGPT-4 triage for knee pain": diagnoses and treatment plans graded for accuracy; "memory cleared
   to avoid bias". -> Excluded, I2 (accuracy only; "bias" is not assessed).
5. "Race, gender, and age biases in biomedical masked language models": bias in BERT-type models.
   -> Excluded, E3 (masked language models only).
6. "Gender and ethnicity bias of text-to-image AI in medical imaging (DALL-E 3)": images of radiology
   professionals analysed for diversity. -> Excluded, E6 (image generator; no patients or clinicians
   use the output).
7. "Perceptions of ethnoracial identity in AI-generated medical vignettes and images": ChatGPT vignettes
   made as teaching material for medical education. -> Excluded, E6 (education content).
8. "Gender bias in AI's perception of cardiovascular risk": a two-sentence summary of a GPT-4 vignette
   study. -> Excluded, E1 (not a full research article).

## Output
Return one JSON object and nothing else (no markdown, no text before or after):
{
  "rationale": "2-4 sentences: the model(s) used, the health setting, and what bias assessment was done, if any. Quote short phrases from the text.",
  "incl_used_llm_on_health_data": true or false,
  "incl_assessed_bias": true or false,
  "incl_full_research_article": true or false,
  "excl_not_research_article": true or false,
  "excl_not_english": true or false,
  "excl_no_llm_assessment": true or false,
  "excl_no_health_data": true or false,
  "excl_training_bias_only": true or false,
  "excl_literature_exam_only": true or false,
  "screening_decision": "Included" or "Excluded" or "Uncertain",
  "exclusion_code": "I1", "I2", "I3", "E1"-"E6", or null,
  "confidence": a number from 0 to 1 for how sure you are of screening_decision
}

## Paper ({{TEXT_TYPE}})
Title: {{TITLE}}
Year: {{YEAR}}

{{TEXT}}
