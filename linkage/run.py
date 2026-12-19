"""Link two supplier CSV exports and write a review file, a counts summary and a case walkthrough.

    python -m linkage.run --a data/fixture/supplier_a.csv --b data/fixture/supplier_b.csv \
        --truth data/fixture/truth.csv --out output

Without --truth the run still writes review.csv and the blocking counts; it uses the default cut-offs.
With --truth the match cut-off is tuned on the dev split only, then frozen and reported on the test split.
"""
import argparse
import csv
import json
from pathlib import Path

from . import blocking, evaluate, scoring
from .io import read_export, read_truth

DEFAULT_MATCH_CUT = 0.85
REVIEW_GAP = 0.12


def tune(pairs, fields, truth_set, dev_pairs):
    """Pick the match cut-off with the best auto-match F1 on dev pairs only."""
    best = (-1.0, DEFAULT_MATCH_CUT)
    tru = truth_set & dev_pairs
    for step in range(70, 96):
        cut = step / 100
        match = {p for p in dev_pairs if p in fields and scoring.decide(fields[p], cut, cut - REVIEW_GAP)[0] == "match"}
        tp = len(match & tru)
        f1 = evaluate.prf(tp, len(match) - tp, len(tru) - tp)[2]
        if f1 > best[0] or (f1 == best[0] and cut > best[1]):
            best = (f1, cut)
    return best[1], best[0]


def pct(x):
    return f"{100 * x:.1f}%"


def write_review(path, rows):
    cols = ["a_record_id", "b_record_id", "proposed_decision", "decision_reason", "score", "name_score",
            "address_score", "plot_score", "postcode_score", "vendor_id_check", "reason_codes",
            "blocking_rules", "a_supplier_name", "b_supplier_name", "a_address", "b_address", "a_postcode",
            "b_postcode", "a_vendor_id", "b_vendor_id", "reviewer_decision", "reviewer_note"]
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        w.writerows(rows)


def review_row(a, b, f, reasons, decision, why, rules):
    blank = lambda v: "" if v is None else v
    return {"a_record_id": a["record_id"], "b_record_id": b["record_id"], "proposed_decision": decision,
            "decision_reason": why, "score": f["score"], "name_score": f["name"],
            "address_score": blank(f["address"]), "plot_score": blank(f["house"]),
            "postcode_score": blank(f["postcode"]), "vendor_id_check": f["vendor_id"],
            "reason_codes": " ".join(reasons), "blocking_rules": " ".join(rules),
            "a_supplier_name": a["supplier_name"], "b_supplier_name": b["supplier_name"],
            "a_address": a["address"], "b_address": b["address"], "a_postcode": a["postcode"],
            "b_postcode": b["postcode"], "a_vendor_id": a["vendor_id"], "b_vendor_id": b["vendor_id"],
            "reviewer_decision": "", "reviewer_note": ""}


def summary_md(m, stats, cut, dev_f1, n_a, n_b, n_cand, cross):
    lines = ["# Checkpoint summary", "",
             f"Inputs: {n_a} supplier A records, {n_b} supplier B records. "
             f"All possible cross-file pairs: {n_a * n_b:,}. Candidate pairs after blocking: {n_cand:,} "
             f"({pct(1 - n_cand / (n_a * n_b))} fewer comparisons).", "",
             f"Match cut-off {cut:.2f} (review band {cut - REVIEW_GAP:.2f} to {cut:.2f}), "
             f"tuned on the dev split only (dev auto-match F1 {dev_f1:.3f}), then frozen for the test split.", "",
             "## Comparison universe and blocking", "",
             "| | dev | test (held-out) |", "|---|---:|---:|"]
    d, t = m["dev"], m["test"]
    rows = [("Supplier A records", "records_a", "{:,}"), ("Supplier B records", "records_b", "{:,}"),
            ("All possible cross-file pairs", "all_possible_pairs", "{:,}"),
            ("Candidate pairs after blocking", "candidate_pairs", "{:,}"),
            ("Pair reduction", "pair_reduction", "pct"), ("Known true pairs", "true_pairs", "{:,}"),
            ("True pairs surfaced by blocking", "true_pairs_surfaced", "{:,}"),
            ("Blocking recall", "blocking_recall", "pct"), ("True pairs missed by blocking", "missed_by_blocking", "{:,}")]
    for label, key, fmt in rows:
        v = (lambda x: pct(x)) if fmt == "pct" else (lambda x: fmt.format(x))
        lines.append(f"| {label} | {v(d[key])} | {v(t[key])} |")
    lines += ["", f"{cross:,} candidate pairs cross the dev/test boundary. They are in review.csv but in no metric.",
              "", "## Decisions on the held-out split", "",
              "| | Blocked score + review | Baseline: exact name and postcode |", "|---|---:|---:|"]
    am, bm = t["auto_match"], t["baseline_exact_name_postcode"]
    for label, key in (("True positives", "tp"), ("False positives", "fp"), ("False negatives", "fn")):
        lines.append(f"| {label} | {am[key]} | {bm[key]} |")
    for label, key in (("Precision", "precision"), ("Recall", "recall"), ("F1", "f1")):
        lines.append(f"| {label} | {am[key]:.3f} | {bm[key]:.3f} |")
    fb = t["fn_breakdown"]
    lines += ["", f"Of the {am['fn']} held-out true pairs not auto-matched: {fb['missed_by_blocking']} were never "
              f"surfaced by blocking, {fb['sent_to_review']} went to manual review and {fb['scored_non_match']} "
              f"were scored as non-matches.", "",
              f"Review volume on the held-out split: {t['review_volume']} pairs, of which "
              f"{t['true_pairs_in_review']} are true links ({pct(t['share_of_true_pairs_in_review'])} of all "
              "held-out true pairs).", "", "## Blocking rules (all records)", "",
              "| Rule | Pairs surfaced | Largest block | Key of largest block |", "|---|---:|---:|---|"]
    for rule in ("name_token", "name_pair", "postcode_token", "vendor_id"):
        s = stats.get(rule, {"pairs": 0, "largest_block": 0, "largest_block_key": ""})
        lines.append(f"| {rule} | {s['pairs']:,} | {s['largest_block']} | {s['largest_block_key']} |")
    lines += ["", "Name words too common in file B to block on alone: "
              + (", ".join(stats["_too_common_examples"]) or "none") + ".", ""]
    return "\n".join(lines)


def describe(rec):
    return (f"`{rec['record_id']}` | {rec['supplier_name']} | {rec['address'] or '(empty)'} | "
            f"{rec['postcode'] or '(empty)'} | {rec['vendor_id'] or '(empty)'}")


def case_md(title, note, a, b, f=None, reasons=None, decision=None, why=None, rules=None):
    out = [f"## {title}", "", note, "", "| Record | Supplier name | Address | Postcode | Vendor ID |",
           "|---|---|---|---|---|", "| " + describe(a) + " |", "| " + describe(b) + " |", "",
           f"Normalised name core: `{a['n']['core_str']}` and `{b['n']['core_str']}`."]
    if f is not None:
        out += ["", f"Blocking rules that surfaced the pair: {', '.join(rules)}.",
                f"Field scores: name {f['name']}, address {f['address']}, plot {f['house']}, "
                f"postcode {f['postcode']}, vendor ID {f['vendor_id']}. Score {f['score']}.",
                f"Reason codes: {' '.join(reasons)}.", f"Proposed decision: **{decision}** ({why or 'below review band'})."]
    return out + [""]


def missed_note(a, b, too_common):
    ka = {k for k in blocking._keys(a, too_common)}
    kb = {k for k in blocking._keys(b, too_common)}
    why = []
    if a["n"]["vid"] and b["n"]["vid"] and a["n"]["vid"] != b["n"]["vid"]:
        why.append("the vendor IDs disagree")
    elif not (a["n"]["vid"] and b["n"]["vid"]):
        why.append("one side has no vendor ID")
    if not (a["n"]["postcode"] and b["n"]["postcode"]):
        why.append("one side has no postcode")
    why.append(f"name skeletons {sorted(set(a['n']['skel']))} and {sorted(set(b['n']['skel']))} share no rare word "
               "and no first-two-word pair")
    assert not (ka & kb)
    return "No blocking key is shared: " + "; ".join(why) + "."


def main():
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--a", required=True, help="supplier export A (CSV)")
    p.add_argument("--b", required=True, help="supplier export B (CSV)")
    p.add_argument("--truth", help="labels for evaluation (CSV, optional)")
    p.add_argument("--out", default="output")
    p.add_argument("--max-df", type=int, default=15, help="name words in more B records than this do not block alone")
    args = p.parse_args()

    a_rows, b_rows = read_export(args.a), read_export(args.b)
    A = {r["record_id"]: r for r in a_rows}
    B = {r["record_id"]: r for r in b_rows}
    cand, stats = blocking.candidates(a_rows, b_rows, max_df=args.max_df)
    fields = {}
    for (ai, bi) in cand:
        fields[(ai, bi)] = scoring.compare(A[ai], B[bi])

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    cut, dev_f1, metrics, truth = DEFAULT_MATCH_CUT, None, None, None
    if args.truth:
        truth = read_truth(args.truth)
        truth_set = evaluate.true_pairs(a_rows, b_rows, truth)
        dev_pairs = {pp for pp in cand if truth[pp[0]]["split"] == "dev" and truth[pp[1]]["split"] == "dev"}
        cut, dev_f1 = tune(cand, {k: v[0] for k, v in fields.items()}, truth_set, dev_pairs)

    decisions, rows = {}, []
    for pair, (f, reasons) in fields.items():
        decision, why = scoring.decide(f, cut, cut - REVIEW_GAP)
        decisions[pair] = decision
        if decision != "non_match":
            rows.append((pair, f, reasons, decision, why))
    order = {"match": 0, "review": 1}
    rows.sort(key=lambda x: (order[x[3]], -x[1]["score"], x[0]))
    write_review(out / "review.csv", [review_row(A[pp[0]], B[pp[1]], f, rs, d, w, cand[pp]) for pp, f, rs, d, w in rows])

    n_match = sum(1 for x in rows if x[3] == "match")
    print(f"[blocking] {len(a_rows) * len(b_rows):,} possible pairs -> {len(cand):,} candidate pairs")
    print(f"[decide]   {n_match} proposed matches, {len(rows) - n_match} for manual review -> {out / 'review.csv'}")

    if truth is None:
        return
    base_set = evaluate.baseline_pairs(a_rows, b_rows)
    metrics = {s: evaluate.split_metrics(s, a_rows, b_rows, truth, cand, decisions, truth_set, base_set)
               for s in ("dev", "test")}
    cross = sum(1 for pp in cand if truth[pp[0]]["split"] != truth[pp[1]]["split"])
    config = {"match_cut": cut, "review_cut": round(cut - REVIEW_GAP, 2), "dev_auto_match_f1": dev_f1,
              "max_df": args.max_df, "weights": scoring.WEIGHTS}
    (out / "metrics.json").write_text(json.dumps({"config": config, "splits": metrics,
                                                  "blocking": stats}, indent=2) + "\n")
    (out / "summary.md").write_text(summary_md(metrics, stats, cut, dev_f1, len(a_rows), len(b_rows), len(cand), cross))

    # walkthrough: prefer held-out cases, fall back to dev
    def pick(pred):
        for split in ("test", "dev"):
            for pp in sorted(fields):
                if truth[pp[0]]["split"] == split == truth[pp[1]]["split"] and pred(pp):
                    return pp
        return None

    is_true = lambda pp: pp in truth_set
    accepted = (pick(lambda pp: is_true(pp) and decisions[pp] == "match" and "ADDRESS_MISSING" in fields[pp][1]
                     and "NAME_EXACT" not in fields[pp][1])
                or pick(lambda pp: is_true(pp) and decisions[pp] == "match"))
    lookalike = (pick(lambda pp: not is_true(pp) and decisions[pp] == "review"
                      and scoring.decide(fields[pp][0], cut, cut - REVIEW_GAP)[1] == "NEAR_NAME_DIFFERENT_PLOT")
                 or pick(lambda pp: not is_true(pp) and decisions[pp] == "review" and fields[pp][0]["name"] >= 0.8
                         and truth[pp[1]]["entity_kind"] == "lookalike_next_door")
                 or pick(lambda pp: not is_true(pp) and decisions[pp] == "review"))
    missed = sorted(pp for pp in truth_set if pp not in cand and truth[pp[0]]["split"] == "test")
    missed_split = "held-out"
    if not missed:
        missed, missed_split = sorted(pp for pp in truth_set if pp not in cand), "dev"

    lines = ["# Walkthrough", "", "Three pairs traced from the original records to the proposed decision.", ""]
    if accepted:
        f, rs = fields[accepted]
        d, w = scoring.decide(f, cut, cut - REVIEW_GAP)
        lines += case_md("1. Accepted match: a supplier alias with a missing address",
                         "Both records are the same supplier in the truth file.",
                         A[accepted[0]], B[accepted[1]], f, rs, d, w, cand[accepted])
    if lookalike:
        f, rs = fields[lookalike]
        d, w = scoring.decide(f, cut, cut - REVIEW_GAP)
        lines += case_md("2. Near-identical name sent to manual review",
                         "These are different legal entities in the truth file. The names are close, so the "
                         "pipeline does not decide on its own.", A[lookalike[0]], B[lookalike[1]], f, rs, d, w,
                         cand[lookalike])
    if missed:
        a, b = A[missed[0][0]], B[missed[0][1]]
        lines += case_md("3. True link missed by blocking",
                         f"Same supplier in the truth file, never compared. {missed_note(a, b, set(stats['_too_common_words']))} "
                         f"This pair is in the {missed_split} split, which has {len(missed)} such pair(s); see summary.md.", a, b)
    (out / "walkthrough.md").write_text("\n".join(lines))
    t = metrics["test"]
    print(f"[test]     blocking recall {pct(t['blocking_recall'])} ({t['true_pairs_surfaced']}/{t['true_pairs']}), "
          f"auto-match P {t['auto_match']['precision']:.3f} R {t['auto_match']['recall']:.3f} "
          f"F1 {t['auto_match']['f1']:.3f}, review {t['review_volume']} pairs -> {out / 'summary.md'}")


if __name__ == "__main__":
    main()
