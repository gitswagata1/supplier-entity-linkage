# Supplier Entity Linkage

A small, local and reproducible pipeline that links supplier records across two CSV exports and hands every
proposed link to a reviewer with the evidence behind it. Built for the Superbuilt AI Fellowship, Cohort 6,
Essential Track, as the feedback checkpoint baseline.

The question it answers: which rows in supplier export A and supplier export B describe the same legal entity,
when names are spelt differently, addresses are missing and the two systems share no reliable ID?

## Run it

Python 3.10 or later. No packages to install.

```bash
python -m linkage.generate --seed 42 --out data/fixture        # labeled synthetic fixture (already committed)
python -m linkage.run --a data/fixture/supplier_a.csv --b data/fixture/supplier_b.csv \
    --truth data/fixture/truth.csv --out output                # link, decide, evaluate, write reports
python -m unittest discover -s tests                           # 12 checks, including fixture reproducibility
```

The run takes under a second on a laptop. To link your own exports, drop `--truth`; the run then writes
`review.csv` and the blocking counts with the default cut-offs.

## Checkpoint results (seed 42)

| | Held-out split |
|---|---:|
| All possible cross-file pairs | 39,565 |
| Candidate pairs after blocking | 770 (98.1% fewer) |
| Known true pairs | 177 |
| True pairs surfaced by blocking | 177 (100.0%) |
| Auto-match TP / FP / FN | 172 / 0 / 5 |
| Auto-match precision / recall / F1 | 1.000 / 0.972 / 0.986 |
| Pairs sent to manual review | 46, of which 5 are true links |
| Baseline (exact name and PIN code) TP / FP / FN | 109 / 0 / 68 |

On the dev split blocking recovers 165 of 166 true pairs. The one it misses is traced in
[output/walkthrough.md](output/walkthrough.md). Full counts, per-rule block sizes and the baseline comparison are
in [output/summary.md](output/summary.md).

These numbers are on a synthetic fixture with known noise. They show the pipeline behaves as designed. They
are not an accuracy estimate for real supplier data (see [docs/fixture.md](docs/fixture.md)).

## How it works

1. **Read and normalise** ([linkage/io.py](linkage/io.py), [linkage/normalize.py](linkage/normalize.py)).
   Validate the [schema](docs/schema.md), keep original values, and build normalised fields: name core without
   legal forms, consonant skeletons that tolerate vowel typos, plot number, place words, PIN code, vendor ID.
2. **Generate candidates** ([linkage/blocking.py](linkage/blocking.py)). A union of four rules: a shared rare
   name word, the same first-two-word pair, same PIN code plus a shared name word, and the same vendor ID. Each
   pair keeps the list of rules that surfaced it. Words too common in file B to block on alone are listed in
   the summary.
3. **Compare and decide** ([linkage/scoring.py](linkage/scoring.py)). Field scores for name, address, plot and
   PIN code, combined as a weighted average over the fields present on both sides. A conflicting vendor ID or a
   near-identical name at a different plot goes to review instead of being auto-matched. The match cut-off is
   tuned on the dev split and frozen before the held-out split is scored.
4. **Export for review** ([linkage/run.py](linkage/run.py)). `output/review.csv` lists both IDs, original
   values, field scores, reason codes and blocking rules, with empty `reviewer_decision` and `reviewer_note`
   columns. Nothing is merged and no input file is changed.

## Repository layout

```
linkage/            pipeline code (standard library only)
data/fixture/       supplier_a.csv, supplier_b.csv, truth.csv, fixture_config.json
output/             review.csv, summary.md, walkthrough.md, metrics.json from the run above
docs/               schema.md, fixture.md
tests/              unit and end-to-end checks
```

## Planned after checkpoint feedback

- Add an address rule (plot number plus street word) so that spelling variants with no PIN code and no vendor
  ID, like the missed dev pair, are still compared.
- Normalise typos inside legal-form words (`Priavte`), which currently stay in the name core.
- Try a lightweight classifier on the same field scores and keep it only if held-out errors justify it.
- Log an error table with representative cases and what changed in response.

## Builds on

The normalisation and noise model are adapted from my Amazon ML Challenge 2026 entity resolution work with Team
Amizon ([amazon-ml-challenge-2026-clover](https://github.com/gitswagata1/amazon-ml-challenge-2026-clover)), cut
down to a two-file supplier setting that runs with no dependencies. MIT licensed; see [LICENSE](LICENSE).
