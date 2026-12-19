# Input schema

Each supplier export is a UTF-8 CSV with a header row. One row is one supplier record as it sits in that
system. The pipeline never edits these files.

| Column | Required | Meaning | Normalisation used for matching |
|---|---|---|---|
| `record_id` | yes | ID of the record in its source system. Must be non-empty and unique within the file. | none |
| `supplier_name` | yes | Supplier name as entered. | lower case, punctuation and the `M/s` prefix removed, abbreviations expanded (`Pvt` to `private`, `Engg` to `engineering`), legal-form words dropped |
| `address` | no | Free-text address. | first number taken as the plot or house number; remaining place words compared as a set |
| `postcode` | no | Indian PIN code. | digits only; anything that is not six digits counts as missing |
| `vendor_id` | no | An identifier both systems may carry (for example a tax registration number). | upper case, letters and digits only |

An empty optional field is treated as missing evidence, never as a disagreement.

The run stops with a clear message if a required column is absent, a `record_id` is empty or repeated, or a
`supplier_name` is empty.

## Truth file (evaluation only)

`truth.csv` has one row per record of either file: `source` (A or B), `record_id`, `entity_id`, `family_id`,
`entity_kind` and `split`. Truth columns are read only to measure results. They are never used as features or
for blocking.

## Matching unit

The unit is the legal entity. Two records match when they describe the same legal entity. A supplier with the
same trade name but a separate registration in another city is a different entity, and so is a look-alike
business next door. Branches and subsidiaries are not modelled in this fixture.

## Outputs

| File | Contents |
|---|---|
| `output/review.csv` | every pair proposed as `match` or `review`: both record IDs, original field values, field scores, total score, reason codes, the blocking rules that surfaced the pair, and empty `reviewer_decision` (approve, reject or unsure) and `reviewer_note` columns |
| `output/summary.md` | comparison universe, blocking counts and recall, auto-match precision, recall and F1 with TP, FP and FN, review volume, and the exact-match baseline on the same pairs |
| `output/walkthrough.md` | one accepted match, one near-identical name sent to review and one true link missed by blocking, each traced from the original records |
| `output/metrics.json` | the same numbers plus the frozen configuration, for diffing between runs |
