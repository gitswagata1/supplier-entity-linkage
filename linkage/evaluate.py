"""Counts and metrics against the truth file, reported per split (dev = tuning, test = held-out).

A pair belongs to a split only when both records do. Pairs that cross splits are still scored and exported
for review, but are left out of every metric.
"""
from collections import defaultdict


def true_pairs(a_rows, b_rows, truth):
    by_entity = defaultdict(list)
    for r in b_rows:
        by_entity[truth[r["record_id"]]["entity_id"]].append(r["record_id"])
    return {(r["record_id"], b) for r in a_rows for b in by_entity.get(truth[r["record_id"]]["entity_id"], [])}


def baseline_pairs(a_rows, b_rows):
    index = defaultdict(list)
    for r in b_rows:
        if r["n"]["postcode"]:
            index[(r["n"]["core_str"], r["n"]["postcode"])].append(r["record_id"])
    return {(r["record_id"], b) for r in a_rows if r["n"]["postcode"]
            for b in index.get((r["n"]["core_str"], r["n"]["postcode"]), [])}


def prf(tp, fp, fn):
    p = tp / (tp + fp) if tp + fp else 0.0
    r = tp / (tp + fn) if tp + fn else 0.0
    return p, r, (2 * p * r / (p + r) if p + r else 0.0)


def split_metrics(split, a_rows, b_rows, truth, cand, decisions, truth_set, base_set):
    a_ids = {r["record_id"] for r in a_rows if truth[r["record_id"]]["split"] == split}
    b_ids = {r["record_id"] for r in b_rows if truth[r["record_id"]]["split"] == split}
    inside = lambda p: p[0] in a_ids and p[1] in b_ids
    tru = {p for p in truth_set if inside(p)}
    cands = {p for p in cand if inside(p)}
    surfaced = tru & cands
    match = {p for p in cands if decisions[p] == "match"}
    review = {p for p in cands if decisions[p] == "review"}
    tp, fp = len(match & tru), len(match - tru)
    p, r, f1 = prf(tp, fp, len(tru) - tp)
    base = {p for p in base_set if inside(p)}
    btp, bfp = len(base & tru), len(base - tru)
    bp, br, bf1 = prf(btp, bfp, len(tru) - btp)
    all_pairs = len(a_ids) * len(b_ids)
    return {
        "split": split, "records_a": len(a_ids), "records_b": len(b_ids),
        "all_possible_pairs": all_pairs, "candidate_pairs": len(cands),
        "pair_reduction": 1 - len(cands) / all_pairs if all_pairs else 0.0,
        "true_pairs": len(tru), "true_pairs_surfaced": len(surfaced),
        "blocking_recall": len(surfaced) / len(tru) if tru else 0.0,
        "missed_by_blocking": len(tru - cands),
        "auto_match": {"tp": tp, "fp": fp, "fn": len(tru) - tp, "precision": p, "recall": r, "f1": f1},
        "fn_breakdown": {"missed_by_blocking": len(tru - cands), "sent_to_review": len(review & tru),
                         "scored_non_match": len(surfaced - match - review)},
        "review_volume": len(review), "true_pairs_in_review": len(review & tru),
        "share_of_true_pairs_in_review": len(review & tru) / len(tru) if tru else 0.0,
        "baseline_exact_name_postcode": {"tp": btp, "fp": bfp, "fn": len(tru) - btp,
                                         "precision": bp, "recall": br, "f1": bf1},
    }
