"""Read and validate supplier exports against the documented schema (docs/schema.md)."""
import csv

from . import normalize as nz

REQUIRED = ["record_id", "supplier_name"]
OPTIONAL = ["address", "postcode", "vendor_id"]


class SchemaError(ValueError):
    pass


def read_export(path):
    """Return a list of records. Original values are kept; normalised fields sit under 'n'."""
    with open(path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        cols = reader.fieldnames or []
        missing = [c for c in REQUIRED if c not in cols]
        if missing:
            raise SchemaError(f"{path}: missing required column(s) {missing}")
        rows = list(reader)
    seen = set()
    for i, r in enumerate(rows, 2):
        rid = (r.get("record_id") or "").strip()
        if not rid:
            raise SchemaError(f"{path}: empty record_id on line {i}")
        if rid in seen:
            raise SchemaError(f"{path}: duplicate record_id {rid!r} on line {i}")
        seen.add(rid)
        if not (r.get("supplier_name") or "").strip():
            raise SchemaError(f"{path}: empty supplier_name for {rid}")
        for c in OPTIONAL:
            r.setdefault(c, "")
            r[c] = (r[c] or "").strip()
        core = nz.name_core(r["supplier_name"])
        r["n"] = {"core": core, "core_str": " ".join(core), "skel": [nz.skel(t) for t in core],
                  "house": nz.house_number(r["address"]), "addr": nz.address_tokens(r["address"]),
                  "postcode": nz.postcode(r["postcode"]), "vid": nz.identifier(r["vendor_id"])}
    return rows


def read_truth(path):
    """record_id -> {source, entity_id, family_id, entity_kind, split}."""
    with open(path, newline="", encoding="utf-8") as f:
        return {r["record_id"]: r for r in csv.DictReader(f)}
