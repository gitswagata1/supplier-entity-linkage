# Checkpoint summary

Inputs: 399 supplier A records, 379 supplier B records. All possible cross-file pairs: 151,221. Candidate pairs after blocking: 2,203 (98.5% fewer comparisons).

Match cut-off 0.87 (review band 0.75 to 0.87), tuned on the dev split only (dev auto-match F1 0.991), then frozen for the test split.

## Comparison universe and blocking

| | dev | test (held-out) |
|---|---:|---:|
| Supplier A records | 194 | 205 |
| Supplier B records | 186 | 193 |
| All possible cross-file pairs | 36,084 | 39,565 |
| Candidate pairs after blocking | 553 | 770 |
| Pair reduction | 98.5% | 98.1% |
| Known true pairs | 166 | 177 |
| True pairs surfaced by blocking | 165 | 177 |
| Blocking recall | 99.4% | 100.0% |
| True pairs missed by blocking | 1 | 0 |

880 candidate pairs cross the dev/test boundary. They are in review.csv but in no metric.

## Decisions on the held-out split

| | Blocked score + review | Baseline: exact name and postcode |
|---|---:|---:|
| True positives | 172 | 109 |
| False positives | 0 | 0 |
| False negatives | 5 | 68 |
| Precision | 1.000 | 1.000 |
| Recall | 0.972 | 0.616 |
| F1 | 0.986 | 0.762 |

Of the 5 held-out true pairs not auto-matched: 0 were never surfaced by blocking, 5 went to manual review and 0 were scored as non-matches.

Review volume on the held-out split: 46 pairs, of which 5 are true links (2.8% of all held-out true pairs).

## Blocking rules (all records)

| Rule | Pairs surfaced | Largest block | Key of largest block |
|---|---:|---:|---|
| name_token | 1,731 | 14 | plmrs |
| name_pair | 654 | 6 | mtl stl |
| postcode_token | 384 | 3 | 560037|drlks |
| vendor_id | 167 | 2 | SYNMYGJM7861 |

Name words too common in file B to block on alone: alloys, arora, auto, bearings, castings, components, eagle, electricals, engineering, fasteners, forgings, hydraulics, kumar, logistics, machine, packaging, parts, pipes, precision, products, rubber, springs, steel, tools.
