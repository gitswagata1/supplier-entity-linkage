"""Candidate generation: a union of simple blocking rules, with the rule(s) that surfaced each pair recorded.

Rules (see docs/schema.md for the fields they read):
    name_token      the two records share a name word (consonant skeleton, 4+ letters) that is rare in file B
    name_pair       the first two name words match as a pair (catches common words such as 'Bearings')
    postcode_token  same postcode and at least one shared name word
    vendor_id       identical vendor identifier

Each rule is cheap and explainable. The union is what the scorer sees; anything the union misses is lost.
"""
from collections import Counter, defaultdict


def _keys(rec, max_df_tokens):
    n = rec["n"]
    keys = []
    for s in sorted(set(n["skel"])):
        if len(s) >= 4 and s not in max_df_tokens:
            keys.append(("name_token", s))
    if len(n["skel"]) >= 2:
        keys.append(("name_pair", " ".join(sorted(n["skel"][:2]))))
    if n["postcode"]:
        keys += [("postcode_token", f"{n['postcode']}|{s}") for s in sorted(set(n["skel"])) if s]
    if n["vid"]:
        keys.append(("vendor_id", n["vid"]))
    return keys


def candidates(a_rows, b_rows, max_df=15):
    """Return ({(a_id, b_id): sorted rule names}, per-rule stats)."""
    df, words = defaultdict(int), defaultdict(Counter)
    for r in b_rows:
        for word, s in zip(r["n"]["core"], r["n"]["skel"]):
            words[s][word] += 1
        for s in set(r["n"]["skel"]):
            df[s] += 1
    too_common = {s for s, c in df.items() if c > max_df}

    index = defaultdict(list)
    for r in b_rows:
        for k in _keys(r, too_common):
            index[k].append(r["record_id"])

    pairs = defaultdict(set)
    stats = defaultdict(lambda: {"pairs": 0, "largest_block": 0, "largest_block_key": ""})
    for r in a_rows:
        for k in _keys(r, too_common):
            hits = index.get(k, [])
            if not hits:
                continue
            rule = k[0]
            st = stats[rule]
            if len(hits) > st["largest_block"]:
                st["largest_block"], st["largest_block_key"] = len(hits), k[1]
            for b_id in hits:
                if rule not in pairs[(r["record_id"], b_id)]:
                    pairs[(r["record_id"], b_id)].add(rule)
                    st["pairs"] += 1
    stats = dict(stats)
    stats["_too_common_words"] = sorted(too_common)
    stats["_too_common_examples"] = sorted(words[s].most_common(1)[0][0] for s in too_common)
    return {k: sorted(v) for k, v in pairs.items()}, stats
