"""Generate a labeled synthetic fixture: two supplier exports and the truth file.

    python -m linkage.generate --seed 42 --out data/fixture

Every value is invented. Entities are grouped into families: a base supplier plus, sometimes, a look-alike
supplier that is a different legal entity (a hard negative). The development / held-out split is drawn per
family, so no entity or look-alike pair is split across the two sides.

The noise model follows the toy generator of the Amazon ML Challenge repository (abbreviations, dropped legal
forms, letter swaps, missing fields), extended with postcodes, a vendor identifier and identifier conflicts.
"""
import argparse
import csv
import json
import random
from pathlib import Path

FIRST = ["Sharma", "Patel", "Lakshmi", "Ganesh", "Sai", "Shree", "Balaji", "Krishna", "Bharat", "Vijay",
         "Annapurna", "Mahalaxmi", "Sunrise", "Royal", "Global", "Prime", "Apex", "Metro", "Star", "Silver",
         "Eagle", "Unique", "Precision", "Super", "National", "Kumar", "Gupta", "Agarwal", "Mehta", "Reddy",
         "Iyer", "Bansal", "Goyal", "Jindal", "Mittal", "Arora", "Sethi", "Kapoor", "Venkatesh", "Durga"]
TRADE = ["Bearings", "Forgings", "Castings", "Auto Components", "Tubes", "Pipes", "Fasteners", "Engineering",
         "Steel", "Rubber Products", "Polymers", "Packaging", "Machine Tools", "Hydraulics", "Electricals",
         "Precision Parts", "Springs", "Alloys", "Lubricants", "Logistics"]
EXTRA = ["Industries", "Enterprises", "Works", "Trading"]
LEGAL = ["Private Limited", "Limited", "LLP", ""]
CITIES = [("Gurugram", "1220"), ("Faridabad", "1210"), ("Manesar", "1220"), ("Pune", "4110"),
          ("Chennai", "6000"), ("Bengaluru", "5600"), ("Ludhiana", "1410"), ("Rajkot", "3600"),
          ("Aurangabad", "4310"), ("Jamshedpur", "8310")]
STREETS = ["Industrial Area Phase 2", "Sector 37", "MIDC Road", "GT Road", "Station Road", "Ring Road",
           "Udyog Vihar", "Peenya Industrial Estate", "Ambattur Industrial Estate", "Focal Point"]
SHORT = {"Private": "Pvt", "Limited": "Ltd", "Engineering": "Engg", "Industries": "Inds",
         "Components": "Comp", "Enterprises": "Ent", "Road": "Rd", "Industrial": "Indl", "Sector": "Sec",
         "Phase": "Ph", "Estate": "Est"}
LETTERS = "ABCDEFGHJKLMNPQRSTUVWXYZ"
# common alternative spellings of the same word, as they show up across Indian vendor masters
SPELLING = {"Lakshmi": "Laxmi", "Shree": "Shri", "Mahalaxmi": "Mahalakshmi", "Venkatesh": "Venkatesa",
            "Agarwal": "Aggarwal", "Goyal": "Goel", "Iyer": "Iyyer", "Reddy": "Reddi", "Kapoor": "Kapur",
            "Jindal": "Jhindal", "Durga": "Dhurga", "Sethi": "Sethy"}


def letter_swap(rng, word):
    if len(word) < 5:
        return word
    k = rng.randrange(1, len(word) - 2)
    return word[:k] + word[k + 1] + word[k] + word[k + 2:]


def vendor_id(rng):
    """Synthetic vendor identifier. The SYN prefix marks it as invented; it is not a real tax number."""
    return "SYN" + "".join(rng.choice(LETTERS) for _ in range(5)) + "".join(rng.choice("0123456789") for _ in range(4))


def new_entity(rng, name_core, city, street, house):
    return {"core": name_core, "legal": rng.choice(LEGAL), "city": city[0],
            "postcode": city[1] + f"{rng.randrange(1, 99):02d}", "street": street, "house": house,
            "vendor_id": vendor_id(rng)}


def make_entities(rng, n_families, twin_rate):
    entities = []
    for fam in range(n_families):
        core = f"{rng.choice(FIRST)} {rng.choice(TRADE)}"
        city, street, house = rng.choice(CITIES), rng.choice(STREETS), rng.randrange(1, 400)
        base = new_entity(rng, core, city, street, house)
        family = [dict(base, kind="base")]
        if rng.random() < twin_rate:
            if rng.random() < 0.6:   # look-alike next door: one extra word, same street, nearby plot
                twin = new_entity(rng, f"{core} {rng.choice(EXTRA)}", city, street, house + rng.choice([2, 4, 6]))
                twin["postcode"] = base["postcode"]
                family.append(dict(twin, kind="lookalike_next_door"))
            else:                    # same trade name, separate legal entity in another city
                other = rng.choice([c for c in CITIES if c != city])
                twin = new_entity(rng, core, other, rng.choice(STREETS), rng.randrange(1, 400))
                family.append(dict(twin, kind="same_name_other_city"))
        for e in family:
            e["family_id"] = f"F{fam:04d}"
            entities.append(e)
    for i, e in enumerate(entities):
        e["entity_id"] = f"E{i:04d}"
    return entities


def full_name(e):
    return " ".join(x for x in (e["core"], e["legal"]) if x)


def full_address(e):
    return f"Plot No. {e['house']}, {e['street']}, {e['city']}"


def record_a(rng, e):
    return {"supplier_name": full_name(e),
            "address": "" if rng.random() < 0.05 else full_address(e),
            "postcode": e["postcode"],
            "vendor_id": e["vendor_id"] if rng.random() < 0.85 else ""}


def record_b(rng, e, noise):
    words = full_name(e).split()
    if rng.random() < 0.5:
        words = [SHORT.get(w, w) for w in words]
    if rng.random() < 0.2 and e["legal"]:
        words = e["core"].split()
    if words[0] in SPELLING and rng.random() < noise["spelling"]:
        words[0] = SPELLING[words[0]]
    if rng.random() < noise["typo"]:
        k = rng.randrange(len(words))
        words[k] = letter_swap(rng, words[k])
    name = " ".join(words)
    if rng.random() < 0.3:
        name = name.upper()
    if rng.random() < 0.1:
        name = "M/s " + name

    if rng.random() < noise["missing_address"]:
        address = ""
    else:
        parts = [f"{rng.choice(['Plot No. ', 'Plot ', ''])}{e['house']}", e["street"], e["city"]]
        if rng.random() < 0.2:
            parts = parts[:2]
        address = ", ".join(parts)
        if rng.random() < 0.4:
            address = " ".join(SHORT.get(w.strip(","), w.strip(",")) + ("," if w.endswith(",") else "")
                               for w in address.split())

    code = ""
    if rng.random() < 0.6:
        code = e["vendor_id"]
        if rng.random() < noise["id_conflict"]:
            k = rng.randrange(3, len(code))
            code = code[:k] + rng.choice([c for c in LETTERS + "0123456789" if c != code[k]]) + code[k + 1:]
    return {"supplier_name": name, "address": address,
            "postcode": "" if rng.random() < noise["missing_postcode"] else e["postcode"],
            "vendor_id": code}


def generate(seed=42, n_families=360, twin_rate=0.25, dev_share=0.5, noise=None):
    noise = noise or {"typo": 0.25, "spelling": 0.5, "missing_address": 0.15, "missing_postcode": 0.12, "id_conflict": 0.05}
    rng = random.Random(seed)
    entities = make_entities(rng, n_families, twin_rate)
    families = sorted({e["family_id"] for e in entities})
    rng.shuffle(families)
    dev = set(families[:int(len(families) * dev_share)])

    a_rows, b_rows = [], []
    for e in entities:
        if rng.random() < 0.9:
            a_rows.append((e, record_a(rng, e)))
        n_b = rng.choices([0, 1, 2], weights=[0.2, 0.7, 0.1])[0]
        for _ in range(n_b):
            b_rows.append((e, record_b(rng, e, noise)))
    rng.shuffle(a_rows)
    rng.shuffle(b_rows)

    supplier_a, supplier_b, truth = [], [], []
    for prefix, rows, out in (("A", a_rows, supplier_a), ("B", b_rows, supplier_b)):
        for i, (e, rec) in enumerate(rows, 1):
            rid = f"{prefix}{i:05d}"
            out.append({"record_id": rid, **rec})
            truth.append({"source": prefix, "record_id": rid, "entity_id": e["entity_id"],
                          "family_id": e["family_id"], "entity_kind": e["kind"],
                          "split": "dev" if e["family_id"] in dev else "test"})
    config = {"seed": seed, "n_families": n_families, "twin_rate": twin_rate, "dev_share": dev_share,
              "noise": noise, "n_entities": len(entities), "n_supplier_a": len(supplier_a),
              "n_supplier_b": len(supplier_b)}
    return supplier_a, supplier_b, truth, config


def write_csv(path, rows):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def main():
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--families", type=int, default=360)
    p.add_argument("--out", default="data/fixture")
    args = p.parse_args()
    a, b, truth, config = generate(seed=args.seed, n_families=args.families)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    write_csv(out / "supplier_a.csv", a)
    write_csv(out / "supplier_b.csv", b)
    write_csv(out / "truth.csv", truth)
    (out / "fixture_config.json").write_text(json.dumps(config, indent=2) + "\n")
    print(f"[fixture] {len(a)} supplier A records, {len(b)} supplier B records, "
          f"{config['n_entities']} entities in {args.families} families -> {out}")


if __name__ == "__main__":
    main()
