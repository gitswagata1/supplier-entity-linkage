"""Unit and end-to-end checks. Run with: python -m unittest discover -s tests"""
import csv
import hashlib
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from linkage import blocking, normalize as nz, scoring  # noqa: E402
from linkage.generate import generate  # noqa: E402
from linkage.io import SchemaError, read_export  # noqa: E402


def write(path, rows):
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


class Normalise(unittest.TestCase):
    def test_legal_forms_and_abbreviations(self):
        self.assertEqual(nz.name_core("M/s Sharma Engg. Pvt. Ltd."), ["sharma", "engineering"])
        self.assertEqual(nz.name_core("SHARMA ENGINEERING PRIVATE LIMITED"), ["sharma", "engineering"])

    def test_skeleton_tolerates_vowel_typos(self):
        self.assertEqual(nz.skel("forgings"), nz.skel("forgngs"))

    def test_fields(self):
        self.assertEqual(nz.house_number("Plot No. 045, GT Road"), "45")
        self.assertEqual(nz.postcode("122 050"), "122050")
        self.assertEqual(nz.postcode("1220"), "")


class Schema(unittest.TestCase):
    def test_duplicate_ids_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "a.csv"
            write(p, [{"record_id": "1", "supplier_name": "X"}, {"record_id": "1", "supplier_name": "Y"}])
            with self.assertRaises(SchemaError):
                read_export(p)

    def test_missing_required_column(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "a.csv"
            write(p, [{"record_id": "1", "name": "X"}])
            with self.assertRaises(SchemaError):
                read_export(p)

    def test_optional_columns_default_to_missing(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "a.csv"
            write(p, [{"record_id": "1", "supplier_name": "Sharma Bearings"}])
            r = read_export(p)[0]
            self.assertEqual((r["address"], r["postcode"], r["vendor_id"]), ("", "", ""))


class Matching(unittest.TestCase):
    def rows(self, d, name_a, name_b, **b):
        write(Path(d) / "a.csv", [{"record_id": "A1", "supplier_name": name_a, "address": "Plot 12, GT Road",
                                   "postcode": "122001", "vendor_id": "SYN1"}])
        write(Path(d) / "b.csv", [{"record_id": "B1", "supplier_name": name_b, "address": b.get("address", ""),
                                   "postcode": b.get("postcode", ""), "vendor_id": b.get("vendor_id", "")}])
        return read_export(Path(d) / "a.csv"), read_export(Path(d) / "b.csv")

    def test_alias_with_missing_address_is_found_and_matched(self):
        with tempfile.TemporaryDirectory() as d:
            a, b = self.rows(d, "Sharma Bearings Pvt Ltd", "SHARMA BEARINGS", postcode="122001")
            cand, _ = blocking.candidates(a, b)
            self.assertIn(("A1", "B1"), cand)
            f, reasons = scoring.compare(a[0], b[0])
            self.assertIn("ADDRESS_MISSING", reasons)
            self.assertEqual(scoring.decide(f, 0.85, 0.73)[0], "match")

    def test_conflicting_ids_go_to_review(self):
        with tempfile.TemporaryDirectory() as d:
            a, b = self.rows(d, "Sharma Bearings", "Sharma Bearings", postcode="122001", vendor_id="SYN2")
            f, _ = scoring.compare(a[0], b[0])
            self.assertEqual(scoring.decide(f, 0.85, 0.73), ("review", "ID_CONFLICT"))

    def test_lookalike_next_door_goes_to_review(self):
        with tempfile.TemporaryDirectory() as d:
            a, b = self.rows(d, "Sharma Bearings", "Sharma Bearings Works", address="Plot 14, GT Road",
                             postcode="122001")
            f, _ = scoring.compare(a[0], b[0])
            self.assertEqual(scoring.decide(f, 0.85, 0.73)[0], "review")


class Reproducible(unittest.TestCase):
    def test_same_seed_same_fixture(self):
        self.assertEqual(generate(seed=7, n_families=50), generate(seed=7, n_families=50))

    def test_committed_fixture_matches_generator(self):
        with tempfile.TemporaryDirectory() as d:
            subprocess.run([sys.executable, "-m", "linkage.generate", "--seed", "42", "--out", d],
                           cwd=ROOT, check=True, capture_output=True)
            for name in ("supplier_a.csv", "supplier_b.csv", "truth.csv"):
                fresh = hashlib.sha256((Path(d) / name).read_bytes()).hexdigest()
                committed = hashlib.sha256((ROOT / "data" / "fixture" / name).read_bytes()).hexdigest()
                self.assertEqual(fresh, committed, name)

    def test_held_out_split_has_enough_true_pairs(self):
        from linkage.evaluate import true_pairs
        from linkage.io import read_truth
        fx = ROOT / "data" / "fixture"
        a, b = read_export(fx / "supplier_a.csv"), read_export(fx / "supplier_b.csv")
        truth = read_truth(fx / "truth.csv")
        held_out = [p for p in true_pairs(a, b, truth) if truth[p[0]]["split"] == "test"]
        self.assertGreaterEqual(len(held_out), 50)


if __name__ == "__main__":
    unittest.main()
