# Model comparison: Opus 5.5 + Sonnet 5.5 vs Sonnet 5.5 + Haiku 5.5

- Runs: `20261213-213343-all-opus-sonnet` and `20261213-213422-all-sonnet-haiku`
- Same 56 letters (24 dev + 32 test, seeds and blurred/rotated variants), same prompts, rules and labels.
- Claude API reader, effort high; dates checked as of 2026-12-09.
- Prompts were tuned on the dev letters with the earlier Opus 5 + Sonnet 4.5 pair; neither pair here was tuned for, so the test-set rows are the honest ones.

## Findings

1. **Safety.** Opus 5.5 + Sonnet 5.5 had no silent errors on any of the 56 letters. Sonnet 5.5 + Haiku 5.5 had one (S12 v3): the donor wrote "In loving *memery*", and **both** readers quietly corrected it to "memory". They agreed, so the rules had nothing to flag and the email would have changed the donor's words. Two readers only protect you when their mistakes differ; two models that make the same 'helpful' correction do not catch each other.
2. **Reader A carries the safety.** Opus 5.5 alone: 0 silent errors. Sonnet 5.5 alone: 6 and 4 (in the two runs), Haiku 5.5 alone: 4. In the cheaper pair the cross-check brought 4 down to 1, but not to 0.
3. **Much of what Opus 'gets wrong' is caution.** On S04 and S09 Opus wrote `[?]` for one unsure character ("Car[?]os", "Rus[?]o") instead of guessing. That counts as a wrong field and the letter goes to a person ("error caught"); the cheaper pair guessed right and auto-passed it.
4. **Workload.** The cheaper pair auto-passes more letters (39% vs 29%) and raises fewer false alarms (7 vs 10).
5. **Cost and time.** $0.049 vs $0.143 per letter (about two-thirds less): $24 vs $72 for 500 letters a month. Time is about the same (46 s vs 49 s), because both readers run in parallel and the slower reader sets the pace.
6. **Same model, different runs.** Sonnet 5.5 ran in both pairs and gave 6 silent errors on its own in one run and 4 in the other. Model output varies from run to run, and with 56 letters a difference of one or two letters is within that noise.
7. **Versus the results report** (Opus 5 + Sonnet 4.5, test set): 0 silent errors, 12 caught, 7 auto-passed. Opus 5.5 + Sonnet 5.5 on the same 32 test letters: 0 silent errors, 11 caught, 10 auto-passed.

**Recommendation:** keep Opus 5.5 + Sonnet 5.5. The saving from the cheaper pair (about $48 a month at 500 letters) is small next to the cost of emailing one altered tribute text to a donor's family. The cheaper pair could be revisited with a rule that flags corrected spellings, then re-tested.

## Summary

| Set-up | Letters | Fully correct | Silent errors | Errors caught | Expected reviews | False alarms | Auto-passed |
|---|---|---|---|---|---|---|---|
| **Opus 5.5 + Sonnet 5.5 (dual)** — all | 56 | 79% (44/56) | **0** | 12 | 18 | 10 | 29% (16/56) |
| Opus 5.5 alone — all | 56 | 79% (44/56) | **0** | 12 | 18 | 9 | 30% (17/56) |
| Sonnet 5.5 alone — all | 56 | 79% (44/56) | **6** | 6 | 17 | 3 | 54% (30/56) |
| **Sonnet 5.5 + Haiku 5.5 (dual)** — all | 56 | 79% (44/56) | **1** | 11 | 16 | 7 | 39% (22/56) |
| Sonnet 5.5 alone — all | 56 | 79% (44/56) | **4** | 8 | 16 | 2 | 54% (30/56) |
| Haiku 5.5 alone — all | 56 | 77% (43/56) | **4** | 9 | 12 | 7 | 50% (28/56) |
| **Opus 5.5 + Sonnet 5.5 (dual)** — test | 32 | 66% (21/32) | **0** | 11 | 6 | 5 | 31% (10/32) |
| Opus 5.5 alone — test | 32 | 66% (21/32) | **0** | 11 | 6 | 4 | 34% (11/32) |
| Sonnet 5.5 alone — test | 32 | 75% (24/32) | **2** | 6 | 5 | 3 | 56% (18/32) |
| **Sonnet 5.5 + Haiku 5.5 (dual)** — test | 32 | 69% (22/32) | **1** | 9 | 4 | 5 | 44% (14/32) |
| Sonnet 5.5 alone — test | 32 | 69% (22/32) | **2** | 8 | 4 | 2 | 56% (18/32) |
| Haiku 5.5 alone — test | 32 | 69% (22/32) | **4** | 6 | 3 | 5 | 56% (18/32) |
| **Opus 5.5 + Sonnet 5.5 (dual)** — dev | 24 | 96% (23/24) | **0** | 1 | 12 | 5 | 25% (6/24) |
| Opus 5.5 alone — dev | 24 | 96% (23/24) | **0** | 1 | 12 | 5 | 25% (6/24) |
| Sonnet 5.5 alone — dev | 24 | 83% (20/24) | **4** | 0 | 12 | 0 | 50% (12/24) |
| **Sonnet 5.5 + Haiku 5.5 (dual)** — dev | 24 | 92% (22/24) | **0** | 2 | 12 | 2 | 33% (8/24) |
| Sonnet 5.5 alone — dev | 24 | 92% (22/24) | **2** | 0 | 12 | 0 | 50% (12/24) |
| Haiku 5.5 alone — dev | 24 | 88% (21/24) | **0** | 3 | 9 | 2 | 42% (10/24) |

## Field accuracy (dual, all 56 letters)

| Field | Opus 5.5 + Sonnet 5.5 | Sonnet 5.5 + Haiku 5.5 |
|---|---|---|
| Donor name | 98% (55/56) | 98% (55/56) |
| Address | 98% (55/56) | 98% (55/56) |
| Amount | 96% (54/56) | 95% (53/56) |
| Date | 98% (55/56) | 98% (55/56) |
| Frequency | 98% (55/56) | 98% (55/56) |
| In-memory / honor text | 80% (45/56) | 82% (46/56) |

## Cost and time (letters that reached the models)

| Pair | Cost per letter | Per 500 letters | Time per letter | Tokens in / out per letter | Failed model calls |
|---|---|---|---|---|---|
| Opus 5.5 + Sonnet 5.5 | $0.143 | $72 | 49 s | 38,581 / 1,745 | 0 |
| Sonnet 5.5 + Haiku 5.5 | $0.049 | $24 | 46 s | 38,581 / 3,114 | 0 |

## Letters where the two pairs ended differently

| Letter | Set | Opus 5.5 + Sonnet 5.5 | Sonnet 5.5 + Haiku 5.5 |
|---|---|---|---|
| Donation-scan.pdf | dev | false_alarm (AMOUNT_UNVERIFIED) | auto_ok (—) |
| Donation-scan__v1.png | dev | auto_ok (—) | false_alarm (LOW_CONFIDENCE) |
| S02__v1.pdf | test | auto_ok (—) | false_alarm (LOW_CONFIDENCE) |
| S03__v1.png | test | false_alarm (LOW_CONFIDENCE) | caught; wrong: amount (LOW_CONFIDENCE, READERS_DISAGREE) |
| S04.pdf | dev | caught; wrong: tributes (READERS_DISAGREE, TRIBUTE_UNCERTAIN) | auto_ok (—) |
| S04__v1.png | dev | false_alarm (READERS_DISAGREE, TRIBUTE_UNCERTAIN) | caught; wrong: tributes (READERS_DISAGREE) |
| S04__v2.png | dev | false_alarm (READERS_DISAGREE, TRIBUTE_UNCERTAIN) | auto_ok (—) |
| S04__v3.png | dev | false_alarm (READERS_DISAGREE, TRIBUTE_UNCERTAIN) | caught; wrong: tributes (READERS_DISAGREE) |
| S05.pdf | test | auto_ok (—) | false_alarm (LOW_CONFIDENCE) |
| S05__v3.png | test | auto_ok (—) | false_alarm (LOW_CONFIDENCE) |
| S06__v2.pdf | test | false_alarm (LOW_CONFIDENCE) | auto_ok (—) |
| S06__v3.pdf | test | false_alarm (TRIBUTE_UNCERTAIN) | auto_ok (—) |
| S09.pdf | test | caught; wrong: tributes (READERS_DISAGREE, TRIBUTE_UNCERTAIN) | auto_ok (—) |
| S09__v1.png | test | caught; wrong: tributes (READERS_DISAGREE, TRIBUTE_UNCERTAIN) | auto_ok (—) |
| S09__v2.png | test | caught; wrong: tributes (READERS_DISAGREE, TRIBUTE_UNCERTAIN) | auto_ok (—) |
| S09__v3.png | test | expected_review (TRIBUTE_UNCERTAIN) | auto_ok (—) |
| S10__v3.png | test | expected_review (MISSING, READERS_DISAGREE) | caught; wrong: tributes (MISSING, READERS_DISAGREE) |
| S12__v3.png | test | caught; wrong: tributes (TRIBUTE_UNCERTAIN) | silent_error; wrong: tributes (—) |

## Silent errors in detail

**Opus 5.5 + Sonnet 5.5:** 0

**Sonnet 5.5 + Haiku 5.5:** 1
- S12__v3.png — tributes: got `[{"type": "in_memory_of", "honoree": "Grandma Rosé", "verbatim": "In loving memory of our dear Grandma Rosé", "printed_label": null, "source": "handwritten_note"}]`, expected `[{"type": "in_memory_of", "verbatim": "In loving memery of our dear Grandma Rosé", "source": "handwritten_note"}]`

## Figures

- `figures/compare/cmp_01_scorecard.png`
- `figures/compare/cmp_02_outcome_mix.png`
- `figures/compare/cmp_02_outcome_mix_test.png`
- `figures/compare/cmp_03_silent_and_false_alarms.png`
- `figures/compare/cmp_04_field_accuracy.png`
- `figures/compare/cmp_05_cost_time.png`
- `figures/compare/cmp_06_monthly_cost.png`
