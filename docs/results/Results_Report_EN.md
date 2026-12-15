# Donation letter intake: evaluation results

Development set and test set, run on 2026-12-09.
Figures for slides are in [figures/](figures/). Each one comes as a 16:9 PNG (2048 x 1152) and an SVG.

---

## 1. Summary

The pipeline reads a scanned donation letter and emails six fields to the gift-processing list. The fields are donor name, address, amount, date, frequency, and the exact "in memory of / in honor of" text.

The test set was run once, after development was frozen: 32 letters (8 hand-written letters, each as the original plus 3 degraded copies).

| | Test set (32 letters) |
|---|---|
| **Silent errors** (wrong value, auto-passed, nobody checks) | **0** |
| Wrong readings sent to a person before entry | **12 of 12** |
| Letters where every field was right | 20 of 32 (62%) |
| Letters auto-passed with no review needed | 7 of 32 (22%) |
| Cost per letter (measured tokens x Claude API list price) | $0.165 (about $83/month at 500 letters) |
| Time per letter, end to end | 93 s |

**What this means.** The system never put a wrong value into an email without marking it for review. Accuracy is high on the simple fields, from 88% (amount) to 97% (name, address, date, frequency). The weak spot is the verbatim tribute text (72%), because it must match character for character. Each of those misses was flagged.

Automation is modest: about 1 letter in 5 needs no human touch. That is deliberate, since the rules lean toward asking. The next round of work should cut false alarms.

**An honest finding about the two-reader design.** On the test set, Reader A (Opus) alone produced *exactly* the same outcomes as the dual set-up. The safety came from the stronger reader plus the rule checks, not from the second reader. Reader B (Sonnet) alone let 5 wrong letters through silently. See section 5.2.

![Headline](figures/01_headline_tiles.png)

---

## 2. What was tested

| | Dev set | Test set |
|---|---|---|
| Letters | 24 | 32 |
| Hand-written originals ("seeds") | 6: the 2 scans provided with the task + S01, S04, S08, S11 | 8: S02, S03, S05, S06, S07, S09, S10, S12 |
| Degraded copies per seed | 3 | 3 |
| Use | prompts and rules were tuned here | run once after freezing; nothing changed afterwards |
| Run ID | `20261209-173000-dev-combined` | `20261209-172956-test` |

- **Letters.** 12 hand-made test letters were written by hand by 3 people on the real reply form and sample checks, then photographed. All names, addresses and numbers are made up. The photos were cleaned to look like scans: even lighting, and show-through from the back of the page removed.
- **Degraded copies.** Each copy applies a random, reproducible mix of blur, rotation, low resolution, JPEG compression, noise, faint ink and phone-photo perspective. Copies of multi-page letters keep all pages.
- **Labels.** Expected values are hand-checked against the paper letters. A few labels still need a second person to confirm them (section 6).
- **Split.** Seeds were split into dev and test by letter, so a test letter never appeared in development in any form.
- **Models.** Reader A was `claude-opus-5` and Reader B was `claude-sonnet-4-5`, both run through Claude Code. Both readers see the same redacted page.

### The four outcomes

Every letter falls in one cell. The cell that matters is the bottom-left one.

| | Not sent to a person | Sent to a person |
|---|---|---|
| **Read correctly** | Auto-passed | Expected review (the letter needs a person anyway) · False alarm (flagged without need) |
| **Read wrong** | **Silent error** | Error caught |

![Four outcomes](figures/02_outcome_matrix.png)

---

## 3. Results: test set (the honest numbers)

### 3.1 Outcomes by set-up

The single-reader rows re-apply the same rules to one reading from the same run, so the comparison is like-for-like.

| Set-up | Fully correct | Silent errors | Errors caught | Expected review | False alarms | Auto-passed (correct) |
|---|---|---|---|---|---|---|
| **Dual (A + B)** | 20/32 | **0** | 12 | 7 | 6 | 7 |
| Reader A only | 20/32 | **0** | 12 | 7 | 6 | 7 |
| Reader B only | 17/32 | **5** | 10 | 2 | 1 | 14 |

![Outcome mix](figures/04_outcome_mix.png)

### 3.2 Field accuracy (dual set-up, values in the email)

| Field | Test | Dev |
|---|---|---|
| Donor name | 31/32 (97%) | 24/24 |
| Address | 31/32 (97%) | 24/24 |
| Amount | 28/32 (88%) | 24/24 |
| Date | 31/32 (97%) | 24/24 |
| Frequency | 31/32 (97%) | 24/24 |
| Tribute text (exact) | 23/32 (72%) | 23/24 (96%) |

Tribute mentions reproduced character for character were 23 of 32 on test and 27 of 28 on dev.

![Field accuracy](figures/05_field_accuracy.png)

### 3.3 What the 12 caught errors were

| Letters | Field | What happened | How it was caught |
|---|---|---|---|
| S03, S03 v1, S03 v2 | amount | "40.00" on the reply form read as 4000 by Reader A | readers disagree + A marked it partly legible |
| S09 v1, S09 v2 | tribute | "Anthony Russo" read as "Rusgo" / "Rus[?]o" | tribute not fully legible + readers disagree |
| S12, S12 v2, S12 v3 | tribute | donor wrote "memery"; readers "corrected" it to "memory" (or marked "mem[?]ry") | readers disagree (on the accent in "Rosé") / not fully legible |
| S10, S10 v2, S10 v3 | tribute | "granddaughter" read as "grand daughter" | readers disagree; label still to be confirmed (section 6) |
| S12 v1 | all | redaction re-check found a number-like string left (a date read by OCR as one long number) | pipeline stopped before any model call: FAILED, sent to a person |

![Example catches](figures/08_example_catches.png)

### 3.4 Silent errors that Reader B alone would have made

| Letter | Field | Reader B's mistake |
|---|---|---|
| S03 v1 | donor name | name misread, not marked uncertain |
| S07 v2 | address | address misread, not marked uncertain |
| S12, S12 v2, S12 v3 | tribute | "memery" silently corrected to "memory", and "Rosé" written as "Rose" |

![Silent errors by set-up](figures/03_silent_errors_by_setup.png)

### 3.5 Every letter at a glance

![Per-letter grid, test](figures/06_letter_grid_test.png)

---

## 4. Results: dev set (optimistic, because it was tuned on)

What was changed on the dev set, round by round, and what was left alone on purpose: [Dev_Set_Work_EN.md](Dev_Set_Work_EN.md).

| Set-up | Fully correct | Silent errors | Errors caught | Expected review | False alarms | Auto-passed (correct) |
|---|---|---|---|---|---|---|
| **Dual (A + B)** | 23/24 | **0** | 1 | 11 | 8 | 4 |
| Reader A only | 23/24 | **0** | 1 | 11 | 4 | 8 |
| Reader B only | 19/24 | **1** | 4 | 9 | 6 | 4 |

- The dev set has more "expected review" letters by design. S08 has amounts that disagree, S11 has special instructions, and Sample 2 has an address that cannot be checked. All of these went to a person, which is correct.
- The one caught error (Sample 2 v2) and Reader B's one silent error (S04 v3, "IMo Carlos") are both tribute-text cases.
- Two bugs found here were fixed before the test run. A date misread as an account number blocked a clean letter. "100/100" was parsed as part of the amount.

![Per-letter grid, dev](figures/06_letter_grid_dev.png)

### Dev vs test

Test is harder than dev. Field accuracy dropped on amount (100% to 88%) and tribute text (96% to 72%), and caught errors rose from 1 to 12. That drop is the reason a frozen, run-once test set exists. Even so, the dual and Reader-A set-ups produced **0 silent errors on both sets**.

---

## 5. Discussion

### 5.1 Why letters were sent to a person

![Review reasons](figures/07_review_reasons.png)

| Rule (dual set-up) | Dev | Test |
|---|---|---|
| A reader marked a field hard to read | 11 | 14 |
| The two readers disagree | 5 | 19 |
| Tribute text not fully legible | 8 | 10 |
| Amounts on the page disagree | 6 | 3 |
| A required field is missing | 0 | 4 |
| Address could not be checked | 4 | 0 |
| Letter has special instructions | 4 | 0 |
| Date looks wrong | 0 | 1 |
| Amount not cross-checked | 1 | 0 |
| Redaction check failed | 0 | 1 |

Every rule is a plain, deterministic check in code (`config/rules.yaml`). The model only reads the letter. It never decides whether a letter is safe to auto-send.

### 5.2 Is the second reader worth it?

On this data, **not clearly**.

- On test, Reader A alone gave identical outcomes to the dual set-up. On dev it matched on safety and had *fewer* false alarms (4 vs 8). The disagreement rule fires often, but in these 56 letters Reader A's own uncertainty flags already caught every error that a disagreement caught.
- The second reader is insurance against Reader A failure modes we have not seen yet. With 56 letters we cannot measure that insurance.
- **Options**, each a configuration change:
  1. Keep both readers (current; safest by design).
  2. Run Reader A only. It is cheaper and faster, and had fewer false alarms on dev.
  3. Run Reader B only on letters where Reader A is uncertain.

  The recommendation is to keep both readers during a pilot and decide with more real letters. Reader B should not be used on its own.

### 5.3 False alarms

There were 6 false alarms on test and 8 on dev. Most come from a reader marking a correct field "partly legible" on a degraded copy. These cost reviewer time, not accuracy. The flags could be tightened, for example by ignoring low-legibility marks when both readers agree exactly. That change must be measured on a fresh test set, not on this one.

### 5.4 Privacy

Bank and card numbers are masked on the local machine before any page goes to a model. OCR then re-checks the masked page. Across all 80 pages, every fake account line and card field was masked. There were two false blocks, both on clean letters. One (S04) was fixed during development. The other (S12 v1, test set) was deliberately left as it is and counted honestly. Both failed safe: the letter stopped and went to a person.

![Redaction](figures/09_redaction_before_after.png)

### 5.5 Time and cost

| | Dev | Test |
|---|---|---|
| Mean time per letter | 99 s | 93 s |
| Estimated API cost per letter (list price) | $0.174 | $0.165 |
| Cost reported by Claude Code for the models used | $0.241 | $0.228 |
| Tokens in (incl. cache) / out | 1,128,206 / 157,251 | 1,607,218 / 170,975 |

The estimate uses measured tokens times Claude API list prices. Claude Code reports a higher figure for the models actually used, so read the cost as about $0.17–0.23 per letter. At 500 letters a month that is roughly $80–115 in model cost.

![Time and cost](figures/10_time_cost_per_letter.png)
![Monthly cost](figures/11_monthly_cost.png)

---

## 6. Limits and open items

- **Small sample.** 56 letters from 14 hand-written originals by 3 writers. "0 silent errors" means none were seen in 32 test letters, not that the rate is zero. Real mail will contain layouts and handwriting not seen here.
- **Degraded copies are not independent letters.** Three copies of a seed share the same handwriting and content, which is why the same mistake often repeats across a row.
- **Labels still to be confirmed by a person.** These are S10 "granddaughter" vs "grand daughter" (affects 3 caught errors), S04 "IMo", S12 "memery"/"Rosé", and S09 "Russo". If S10's label changes, those 3 letters move from "caught" to "expected review" or "false alarm". Any label change after seeing results is logged.
- **Models.** These runs used Opus 5 and Sonnet 4.5. The 5.5 models were measured later, on the same 56 letters, through the Claude API reader: Opus 5.5 + Sonnet 5.5 vs Sonnet 5.5 + Haiku 5.5. See [Model_Comparison_EN.md](Model_Comparison_EN.md).
- **Cost** is an estimate from list prices. A real bill was not used.
- **Email** was tested in dry-run mode only. The organisation uses Microsoft 365, so live sending goes through Microsoft Graph. That path has unit tests with a mocked Microsoft service but has not yet sent a real message; the next step is a send to ourselves from a Microsoft 365 account.

---

## 7. Figure index (slide material)

| File | Use it for |
|---|---|
| `01_headline_tiles` | opening / results slide: 0 silent errors, 12/12 caught, $0.165, 93 s |
| `12_pipeline` | how it works: model reads, code decides |
| `02_outcome_matrix` | defining success: the four outcomes, dev and test |
| `04_outcome_mix` | all set-ups side by side; Reader B auto-passes more but includes 5 wrong |
| `03_silent_errors_by_setup` | why reader choice matters |
| `05_field_accuracy` | per-field accuracy, dev vs test |
| `06_letter_grid_test`, `06_letter_grid_dev` | every letter, every set-up |
| `07_review_reasons` | what triggers human review |
| `08_example_catches` | concrete examples of caught errors |
| `09_redaction_before_after` | privacy: numbers masked before the model sees the page |
| `10_time_cost_per_letter` | distribution of time and cost per letter |
| `11_monthly_cost` | budget at 100–1000 letters/month |
| `compare/cmp_01_scorecard` | Opus 5.5 + Sonnet 5.5 vs Sonnet 5.5 + Haiku 5.5 at a glance |
| `compare/cmp_02_outcome_mix` (`_test`) | each pair and each reader alone, all 56 (or the 32 test) letters |
| `compare/cmp_03_silent_and_false_alarms` | safety vs workload, dev and test |
| `compare/cmp_04_field_accuracy` | per-field accuracy for the two pairs |
| `compare/cmp_05_cost_time`, `compare/cmp_06_monthly_cost` | what the cheaper pair saves |

**Regenerate:** `.venv/Scripts/python docs/results/make_figures.py` (comparison figures: `docs/results/compare_models.py`) (needs `pip install matplotlib`). It reads only the two scored runs and the seed letters, and makes no model calls. Colours come from a palette checked for colour-blind separation. Every chart also carries text labels, so no information relies on colour alone.
