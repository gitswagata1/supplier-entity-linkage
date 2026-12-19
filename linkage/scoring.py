"""Field comparison, an interpretable score and the match / review / non-match decision.

Score = weighted average of the field scores that are available on both sides. An empty field is missing
evidence: it is left out of the average rather than counted as a disagreement.

    name      0.55   best of character similarity and word-order-free similarity of the name core
    address   0.15   overlap of place words in the address
    house     0.15   plot / house number agrees (1) or differs (0)
    postcode  0.15   postcode agrees (1) or differs (0)

Decision, in order:
    vendor_id conflict and score >= review cut     -> review   (ID_CONFLICT)
    vendor_id match and name >= 0.6                -> match    (ID_MATCH)
    name >= 0.8 but house number differs           -> review   (NEAR_NAME_DIFFERENT_PLOT)
    score >= match cut                             -> match
    score >= review cut                            -> review
    otherwise                                      -> non_match
"""
from difflib import SequenceMatcher

WEIGHTS = {"name": 0.55, "address": 0.15, "house": 0.15, "postcode": 0.15}


def name_similarity(a, b):
    ca, cb = a["core_str"], b["core_str"]
    if not ca or not cb:
        return 0.0
    direct = SequenceMatcher(None, ca, cb).ratio()
    sorted_ = SequenceMatcher(None, " ".join(sorted(a["core"])), " ".join(sorted(b["core"]))).ratio()
    return max(direct, sorted_)


def compare(a, b):
    """Field scores (None = missing on at least one side) and reason codes for one pair."""
    na, nb = a["n"], b["n"]
    f = {"name": round(name_similarity(na, nb), 3), "address": None, "house": None, "postcode": None}
    reasons = []
    if na["core_str"] == nb["core_str"]:
        reasons.append("NAME_EXACT")
    elif f["name"] >= 0.8:
        reasons.append("NAME_SIMILAR")
    else:
        reasons.append("NAME_WEAK")

    if na["addr"] and nb["addr"]:
        f["address"] = round(len(na["addr"] & nb["addr"]) / len(na["addr"] | nb["addr"]), 3)
    else:
        reasons.append("ADDRESS_MISSING")
    if na["house"] and nb["house"]:
        f["house"] = 1.0 if na["house"] == nb["house"] else 0.0
        reasons.append("PLOT_MATCH" if f["house"] else "PLOT_DIFFERENT")
    if na["postcode"] and nb["postcode"]:
        f["postcode"] = 1.0 if na["postcode"] == nb["postcode"] else 0.0
        reasons.append("POSTCODE_MATCH" if f["postcode"] else "POSTCODE_DIFFERENT")
    else:
        reasons.append("POSTCODE_MISSING")
    if na["vid"] and nb["vid"]:
        f["vendor_id"] = "match" if na["vid"] == nb["vid"] else "conflict"
        reasons.append("ID_MATCH" if na["vid"] == nb["vid"] else "ID_CONFLICT")
    else:
        f["vendor_id"] = "missing"
        reasons.append("ID_MISSING")

    # integer arithmetic (thousandths, weights in hundredths) so the score is identical on every Python version
    used = {k: round(w * 100) for k, w in WEIGHTS.items() if f[k] is not None}
    total = sum(round(f[k] * 1000) * w for k, w in used.items())
    f["score"] = ((2 * total + sum(used.values())) // (2 * sum(used.values()))) / 1000
    return f, reasons


def decide(f, match_cut, review_cut):
    if f["vendor_id"] == "conflict":
        return ("review", "ID_CONFLICT") if f["score"] >= review_cut else ("non_match", "ID_CONFLICT")
    if f["vendor_id"] == "match" and f["name"] >= 0.6:
        return "match", "ID_MATCH"
    if f["name"] >= 0.8 and f["house"] == 0.0:
        return ("review", "NEAR_NAME_DIFFERENT_PLOT") if f["score"] >= review_cut - 0.15 else ("non_match", "")
    if f["score"] >= match_cut:
        return "match", "SCORE_ABOVE_MATCH_CUT"
    if f["score"] >= review_cut:
        return "review", "SCORE_IN_REVIEW_BAND"
    return "non_match", ""


def baseline_exact(a, b):
    """Reference baseline: exact normalised name core and the same postcode, both present."""
    na, nb = a["n"], b["n"]
    return na["core_str"] == nb["core_str"] and na["postcode"] and na["postcode"] == nb["postcode"]
