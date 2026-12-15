"""Score eligibility-screening predictions against the human gold labels.

Predictions file: a CSV with one row per paper. It needs
  - an id column: `key` (rayyan-...), or else `doi`, `pmid` or `title` (matched in that order), and
  - a decision column: `screening_decision`, `decision` or `DECISION`, with values
    Included/Include, Excluded/Exclude or Uncertain (case-insensitive).
Gold papers with no prediction, or an unreadable decision, count as "missing" (e.g. parse failures).

Uncertain and missing answers are reported, then scored two ways:
  - routed:   treated as Included (they go to a human, so nothing is lost; the HITL setting)
  - strict:   treated as Excluded (what happens if the model's answer is taken as final)

Usage:
    python -m biaswatch.score PRED.csv [--split test|dev|all] [--name RUN_NAME] [--save]
"""
import argparse
import csv
import json
import re
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
GOLD = ROOT / "Data/labels/eligibility_gold.csv"
SCORES = ROOT / "Output/screening_scores.csv"

DECISION_COLUMNS = ["screening_decision", "decision", "DECISION"]


def norm_title(s):
    return re.sub(r"[^a-z0-9]", "", (s or "").lower())


def norm_doi(s):
    s = (s or "").strip().lower()
    return re.sub(r"^https?://(dx\.)?doi\.org/", "", s)


def parse_decision(v):
    v = (v or "").strip().lower()
    if v.startswith("incl"):
        return "I"
    if v.startswith("excl"):
        return "E"
    if v.startswith("uncert") or v == "maybe":
        return "U"
    return None


def read_csv(path):
    with open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def match_predictions(gold, preds):
    """Return {gold key: 'I' | 'E' | 'U' | None}, plus the number of prediction rows not matched."""
    if not preds:
        return {g["key"]: None for g in gold}, 0
    dcol = next((c for c in DECISION_COLUMNS if c in preds[0]), None)
    if dcol is None:
        raise ValueError(f"no decision column; expected one of {DECISION_COLUMNS}")
    idx = {"key": {}, "doi": {}, "pmid": {}, "title": {}}
    for g in gold:
        idx["key"][g["key"]] = g["key"]
        if g["doi"]:
            idx["doi"][norm_doi(g["doi"])] = g["key"]
        if g["pmid"]:
            idx["pmid"][g["pmid"].strip()] = g["key"]
        idx["title"][norm_title(g["title"])] = g["key"]
    out = {g["key"]: None for g in gold}
    unmatched = 0
    for p in preds:
        k = None
        for col, f in (("key", str.strip), ("doi", norm_doi), ("pmid", str.strip), ("title", norm_title)):
            for name in (col, col.upper(), col.capitalize()):
                if p.get(name) and f(p[name]) in idx[col]:
                    k = idx[col][f(p[name])]
                    break
            if k:
                break
        if k is None:
            unmatched += 1
        else:
            out[k] = parse_decision(p[dcol])
    return out, unmatched


def metrics(y_true, y_pred):
    """Binary metrics with Included as the positive class. Inputs are lists of True/False."""
    tp = sum(t and p for t, p in zip(y_true, y_pred))
    fn = sum(t and not p for t, p in zip(y_true, y_pred))
    fp = sum(p and not t for t, p in zip(y_true, y_pred))
    tn = sum(not t and not p for t, p in zip(y_true, y_pred))
    n = tp + fn + fp + tn
    div = lambda a, b: a / b if b else float("nan")
    recall, spec, prec = div(tp, tp + fn), div(tn, tn + fp), div(tp, tp + fp)
    f1 = div(2 * prec * recall, prec + recall) if tp else 0.0
    po = div(tp + tn, n)
    pe = div((tp + fp) * (tp + fn) + (fn + tn) * (fp + tn), n * n)
    kappa = div(po - pe, 1 - pe) if pe != 1 else float("nan")
    # Work saved over sampling at the achieved recall (Cohen et al. 2006).
    wss = div(tn + fn, n) - (1 - recall)
    return {"n": n, "TP": tp, "FN": fn, "FP": fp, "TN": tn, "recall": recall,
            "specificity": spec, "precision": prec, "F1": f1, "kappa": kappa, "WSS": wss}


def score(gold, decisions):
    y_true = [g["label"] == "Included" for g in gold]
    d = [decisions[g["key"]] for g in gold]
    counts = {"Included": d.count("I"), "Excluded": d.count("E"),
              "Uncertain": d.count("U"), "missing": d.count(None)}
    return {
        "counts": counts,
        "routed": metrics(y_true, [x != "E" for x in d]),
        "strict": metrics(y_true, [x == "I" for x in d]),
        "include_all": metrics(y_true, [True] * len(d)),
    }


def fmt(m):
    f = lambda x: "  nan" if x != x else f"{x:.3f}"
    return (f"n={m['n']:<4d} recall={f(m['recall'])} spec={f(m['specificity'])} "
            f"prec={f(m['precision'])} F1={f(m['F1'])} kappa={f(m['kappa'])} WSS={f(m['WSS'])}  "
            f"TP={m['TP']} FN={m['FN']} FP={m['FP']} TN={m['TN']}")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("predictions", type=Path)
    ap.add_argument("--gold", type=Path, default=GOLD)
    ap.add_argument("--split", choices=["test", "dev", "all"], default="test",
                    help="test (default) leaves out the papers used as prompt examples")
    ap.add_argument("--name", help="run name for --save (default: predictions file name)")
    ap.add_argument("--save", action="store_true", help=f"append the result to {SCORES.relative_to(ROOT)}")
    args = ap.parse_args(argv)

    if not args.gold.exists():
        sys.exit(f"{args.gold} not found; run `python -m biaswatch.labels` first")
    all_gold = read_csv(args.gold)
    gold = all_gold if args.split == "all" else [g for g in all_gold if g["split"] == args.split]
    # Match against every gold paper, so predictions for the other split are not "unmatched".
    decisions, unmatched = match_predictions(all_gold, read_csv(args.predictions))
    res = score(gold, decisions)

    n_pos = sum(g["label"] == "Included" for g in gold)
    print(f"gold: {len(gold)} papers ({args.split} split), {n_pos} Included, {len(gold) - n_pos} Excluded")
    print("model answers: " + ", ".join(f"{k} {v}" for k, v in res["counts"].items())
          + (f"  ({unmatched} prediction rows matched no gold paper)" if unmatched else ""))
    print("routed      " + fmt(res["routed"]) + "   (Uncertain/missing -> human, counted as Included)")
    print("strict      " + fmt(res["strict"]) + "   (Uncertain/missing counted as Excluded)")
    print("include-all " + fmt(res["include_all"]) + "   (baseline: include every paper)")

    if args.save:
        SCORES.parent.mkdir(parents=True, exist_ok=True)
        new = not SCORES.exists()
        with open(SCORES, "a", encoding="utf-8", newline="") as f:
            w = csv.writer(f)
            cols = ["n", "recall", "specificity", "precision", "F1", "kappa", "WSS", "TP", "FN", "FP", "TN"]
            if new:
                w.writerow(["time", "run", "split", "answers", "mode"] + cols)
            for mode in ("routed", "strict"):
                m = res[mode]
                w.writerow([datetime.now().isoformat(timespec="seconds"), args.name or args.predictions.stem,
                            args.split, json.dumps(res["counts"]), mode]
                           + [round(m[c], 4) if isinstance(m[c], float) else m[c] for c in cols])
        print(f"saved to {SCORES.relative_to(ROOT)}")
    return res


if __name__ == "__main__":
    main()
