"""Normalisation of supplier names, addresses, postcodes and identifiers.

Adapted from the Amazon ML Challenge 2026 pipeline (amazon-ml-challenge-2026-clover, src/prep.py and
examples/toy_entity_resolution.py): abbreviation expansion, legal-suffix stripping, consonant skeletons
and house-number keys. Trimmed to the standard library and to Indian supplier records.
"""
import re

ABBR = {
    "pvt": "private", "pte": "private", "ltd": "limited", "co": "company", "corp": "corporation",
    "inc": "incorporated", "mfg": "manufacturing", "engg": "engineering", "eng": "engineering",
    "inds": "industries", "ind": "industries", "intl": "international", "comp": "components",
    "comps": "components", "ent": "enterprises", "ents": "enterprises", "bros": "brothers",
    "st": "street", "rd": "road", "indl": "industrial", "sec": "sector", "ph": "phase", "nr": "near",
    "opp": "opposite", "est": "estate", "ngr": "nagar", "no": "number",
}
LEGAL = {"private", "limited", "llp", "company", "corporation", "incorporated", "and", "the", "of"}
# words that describe where a house number sits, not which street it is
STREET_SKIP = {"plot", "number", "shed", "unit", "gala", "survey", "khasra", "phase", "sector", "road",
               "street", "industrial", "area", "estate", "near", "opposite"}

_SK = str.maketrans("wbcqz", "vvkkj")
_VOWEL = re.compile(r"[aeiouyh]")
_REPEAT = re.compile(r"(.)\1+")


def clean(text):
    """Lower case, drop punctuation and the 'M/s' prefix, expand abbreviations."""
    s = (text or "").lower().replace("&", " and ")
    s = re.sub(r"^\s*m\s*/\s*s\b\.?", " ", s)
    s = re.sub(r"[^a-z0-9]+", " ", s)
    return " ".join(ABBR.get(t, t) for t in s.split())


def skel(token):
    """Consonant skeleton, tolerant to vowel typos: 'forgings' and 'forgngs' both give 'frgngs'."""
    return _REPEAT.sub(r"\1", _VOWEL.sub("", token.translate(_SK)))


def name_core(name):
    """Name tokens without legal-form words. Falls back to all tokens if nothing is left."""
    toks = clean(name).split()
    return [t for t in toks if t not in LEGAL] or toks


def house_number(address):
    """First number in the address, without leading zeros ('Plot No. 045' gives '45')."""
    m = re.search(r"\d+", clean(address))
    return m.group().lstrip("0") if m else ""


def address_tokens(address):
    """Address words that name a place, used for a word-overlap score."""
    return {t for t in clean(address).split() if not t.isdigit() and t not in STREET_SKIP}


def postcode(value):
    digits = re.sub(r"\D", "", value or "")
    return digits if len(digits) == 6 else ""


def identifier(value):
    return re.sub(r"[^A-Z0-9]", "", (value or "").upper())
