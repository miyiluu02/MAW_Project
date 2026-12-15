# What was done on the dev set

How the prompts and rules were tuned before the test set was run. All letters are made up.

## Ground rules

- **Split by seed letter, not by file.** Dev = 6 seeds: the two organization samples, plus S01, S04, S08 and S11. Each seed has 3 degraded variants (blur, rotation, low resolution, noise…), giving 24 letters. Test = 8 other seeds, 32 letters. A variant of a test letter is never seen during tuning.
- **Tune only on dev.** Every change below came from reading dev results.
- **Freeze, then run the test set once.** Prompt version v3 (hash `3e3e0c685d`) was frozen before the test run. The test report carries the same hash, and nothing was changed after looking at test results.
- **A fix must not hide a real doubt.** False alarms that come from genuine uncertainty were left in place on purpose (see the last section).

## Rounds

| Round | Letters | Prompt version | Result (dual reader) | What we saw | What we changed |
|---|---|---|---|---|---|
| 1 (Dec 8) | 8: both samples + their variants | v1 `040050a0ee` | 8/8 fully correct, 0 silent errors, 1 false alarm | Reader B treated the check memo "Donation", written in cursive, as a tribute and read it as "Jonalina", so the readers disagreed. A model note saying "no instructions in the letter" set off a keyword rule. The Claude Code tool rejected the schema's version tag | **Prompt (v2):** a check memo counts as a tribute only with tribute wording ("in memory", "IMO", "in honor"…); `alternatives` only lists other readings of the same handwriting; one naming scheme for where a value was found. **Schema:** new yes/no field `letter_contains_instructions`, which replaces the keyword search. **Rules:** two readings of a tribute are compared by type and exact wording, not by which paper they named; "Sixty -of- no/100" is accepted. **Report:** letters that are meant to need a person ("expected review") are counted apart from false alarms |
| 2 (Dec 8) | 8, then sample 2 rerun (4) | v2 `f51370614b` | 7/8 fully correct, 0 silent errors | Reader B failed on sample 2: the two readers' processes fought over the same debugging port (a setup problem, not the model). The false alarms left on sample 1 were real handwriting doubts ("1 Snow Lane" or "Show"? the cents on the check) | **Setup:** each reader starts clean, so the two can run at the same time. The doubts were left alone: flagging them is what a person should see |
| between | — | v2 → **v3** `3e3e0c685d` | — | A closer look at the samples: only "IND" / "IMO" in the check's corner is staff handwriting; the digits after them are the printed check number | **Prompt (v3):** record only the letters staff added. A staff "IMO" is never a tribute; only the donor's own words count |
| 3 (Dec 9) | all 24 dev letters | v3 | 22/24 fully correct, 0 silent errors, 2 caught, 8 false alarms | S04 was stopped before reaching any model: OCR read the handwritten date 11/15/2026 as "1/1512026", which the privacy check took for an account number (failed safe). Separately, when a reader copied the cents as "100/100", the amount parser turned "Seventy-five 100/100" into 76 | **Rules only, no prompt change:** text shaped like a date is not an account number; "100/100" is no longer read as 76; it is marked as unreadable, so a person checks it. S04 rerun: **23/24 fully correct, 0 silent errors** (final dev result) |
| **Test** (Dec 9) | 32, run once | v3 (frozen) | 0 silent errors, 12 errors caught, 7 auto-passed | — | nothing (see the results report) |

In total: 5 dev runs (45 letter readings, about $7.65 at API list prices), 3 prompt versions, 1 new schema field, 4 rule fixes and 1 setup fix. Each rule fix and the new field has a unit test.

## What was deliberately not tuned

The final dev run still has 8 false alarms (correct letters sent to a person). They were left as they are:

- **Sample 1 variants (3):** after blurring, the readers say part of the amount or street is hard to read. That doubt is real.
- **S01 and its variants (4):** the writer put the word "ticked" on the "In memory of" line. The label records what is on the paper, and flagging this odd entry is correct.
- **S04 v3 (1):** the two readers disagreed on a blurred copy. Disagreement is exactly what should go to a person.

Removing these would mean relaxing the rules on legibility, alternatives or disagreement. Those are the same rules that caught the 12 test errors, so a lower false-alarm count would cost silent errors.

## Not tuning, but worth knowing

- **Labels** were corrected to what is actually written on the paper (e.g. S01 "ticked", S06's check date and lower-case memo, S12 "Rosé"). The corrections came from reading the photos, not from model output. Labels are still a first draft and need a second person to check them (open item in the results report).
- Tuning was done with **Opus 5 + Sonnet 4.5**, the models this computer's setup could use. The production setup (Opus 5.5 + Sonnet 5.5) and the cheaper pair (Sonnet 5.5 + Haiku 5.5) use the same frozen v3 prompts with no retuning. See `Model_Comparison_EN.md`.

## After the test run: the date received (prompt v4)

The interviewers asked for the donation date to be the **date received**, not the check date. This is a change in what the field means, not tuning. The date received now comes from the system: the charity's "Received" stamp if the letter has one, otherwise the processing date. The model still reads the check / letter date, and the rules use it to catch post-dated and stale checks. The prompt and schema gained two fields for a received stamp (v4, `4ae60f80b7`).

The dev set was rerun once with Opus 5.5 + Sonnet 5.5 to check that the change broke nothing (`20261214-004334-dev-received-date`):

| | Before (v3, same models) | After (v4) |
|---|---|---|
| Fully correct | 23/24 | 22/24 |
| Silent errors | 0 | 0 |
| Errors caught | 1 | 2 |
| False alarms | 5 | 3 |
| Date field correct (date on the check / letter) | 24/24 | 24/24 |
| Readings that put something in the received-stamp field (no letter has a stamp) | — | 0 of 48 |

The four letters that ended differently all differ on tribute text or amount, not on dates. That is within the run-to-run variation seen in the model comparison. The test-set numbers in the results report are from v3 and were not rerun.
