# Walkthrough

Three pairs traced from the original records to the proposed decision.

## 1. Accepted match: a supplier alias with a missing address

Both records are the same supplier in the truth file.

| Record | Supplier name | Address | Postcode | Vendor ID |
|---|---|---|---|---|
| `A00060` | Gupta Engineering Works Private Limited | Plot No. 364, MIDC Road, Chennai | 600049 | SYNMWSNX8501 |
| `B00280` | GUPTA ENGIENERING WORKS PRIVATE LIMITED | (empty) | 600049 | (empty) |

Normalised name core: `gupta engineering works` and `gupta engienering works`.

Blocking rules that surfaced the pair: name_pair, name_token, postcode_token.
Field scores: name 0.957, address None, plot None, postcode 1.0, vendor ID missing. Score 0.966.
Reason codes: NAME_SIMILAR ADDRESS_MISSING POSTCODE_MATCH ID_MISSING.
Proposed decision: **match** (SCORE_ABOVE_MATCH_CUT).

## 2. Near-identical name sent to manual review

These are different legal entities in the truth file. The names are close, so the pipeline does not decide on its own.

| Record | Supplier name | Address | Postcode | Vendor ID |
|---|---|---|---|---|
| `A00010` | Precision Forgings Enterprises Limited | Plot No. 100, Station Road, Ludhiana | 141059 | SYNGHLEV0422 |
| `B00174` | Precision Forgings Priavte Limited | Plot 98, Station Road, Ludhiana | 141059 | (empty) |

Normalised name core: `precision forgings enterprises` and `precision forgings priavte`.

Blocking rules that surfaced the pair: name_pair, postcode_token.
Field scores: name 0.821, address 1.0, plot 0.0, postcode 1.0, vendor ID missing. Score 0.752.
Reason codes: NAME_SIMILAR PLOT_DIFFERENT POSTCODE_MATCH ID_MISSING.
Proposed decision: **review** (NEAR_NAME_DIFFERENT_PLOT).

## 3. True link missed by blocking

Same supplier in the truth file, never compared. No blocking key is shared: one side has no vendor ID; one side has no postcode; name skeletons ['mlxm', 'pkgng'] and ['mlksm', 'pkgng'] share no rare word and no first-two-word pair. This pair is in the dev split, which has 1 such pair(s); see summary.md.

| Record | Supplier name | Address | Postcode | Vendor ID |
|---|---|---|---|---|
| `A00074` | Mahalaxmi Packaging Private Limited | Plot No. 235, GT Road, Bengaluru | 560034 | SYNXRSWL9696 |
| `B00320` | MAHALAKSHMI PACKAGING PVT LTD | 235, GT Road, Bengaluru | (empty) | (empty) |

Normalised name core: `mahalaxmi packaging` and `mahalakshmi packaging`.
