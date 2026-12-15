# Test report — test set

- Run: `20261209-172956-test` · 32 letters from 8 seeds · backend `claude_code` · version 0.1.0 · prompts `3e3e0c685d` · code `9b33eda-dirty`
- Scored on: 2026-12-09T18:19:58

## Summary (the key number is silent errors: wrong but not sent to a person)

| Set-up | Letters fully correct | Silent errors | Errors caught | Expected reviews | False alarms | Auto-passed |
|---|---|---|---|---|---|---|
| dual | 62% (20/32) | **0** | 12 | 7 | 6 | 22% (7/32) |
| single_A | 62% (20/32) | **0** | 12 | 7 | 6 | 22% (7/32) |
| single_B | 53% (17/32) | **5** | 10 | 2 | 1 | 59% (19/32) |

## Four outcomes (dual set-up)

| | Not sent to a person | Sent to a person |
|---|---|---|
| **Read correctly** | ✅ auto-passed: 7 | expected review: 7 · false alarm: 6 |
| **Read wrong** | ❌ **silent error: 0** | ✅ caught: 12 |

## Field accuracy (dual set-up, values sent in the email)

| Field | Seeds | Variants | All |
|---|---|---|---|
| donor_name | 100% (8/8) | 96% (23/24) | 97% (31/32) |
| address | 100% (8/8) | 96% (23/24) | 97% (31/32) |
| amount | 88% (7/8) | 88% (21/24) | 88% (28/32) |
| donation_date | 100% (8/8) | 96% (23/24) | 97% (31/32) |
| frequency | 100% (8/8) | 96% (23/24) | 97% (31/32) |
| tributes | 75% (6/8) | 71% (17/24) | 72% (23/32) |

Tribute mentions reproduced exactly, character for character: **72% (23/32)**

Decision matched the label's expected status: 59% (19/32)

## Cost and time (measured)

- Tokens: 1,607,218 in (incl. cache) / 170,975 out over 32 letters
- Estimated Anthropic API cost: **$0.165 per letter** ($5.30 total), from measured tokens × API list prices in config/settings.yaml
- Models actually used in this run: claude-opus-5, claude-sonnet-4-5-20250929; cost reported by Claude Code for them: $0.228 per letter ($7.31 total)
- Time: 93s per letter on average (both readings run in parallel)

## Per letter (dual set-up)

| Letter | Kind | Status | Outcome | Wrong fields | Reasons |
|---|---|---|---|---|---|
| S02.pdf | seed | AUTO_OK | auto_ok | — | — |
| S02__v1.pdf | variant | AUTO_OK | auto_ok | — | — |
| S02__v2.pdf | variant | AUTO_OK | auto_ok | — | — |
| S02__v3.pdf | variant | NEEDS_REVIEW | false_alarm | — | LOW_CONFIDENCE |
| S03.pdf | seed | NEEDS_REVIEW | caught | amount | LOW_CONFIDENCE, READERS_DISAGREE |
| S03__v1.png | variant | NEEDS_REVIEW | caught | amount | LOW_CONFIDENCE, READERS_DISAGREE |
| S03__v2.png | variant | NEEDS_REVIEW | caught | amount | LOW_CONFIDENCE, READERS_DISAGREE |
| S03__v3.png | variant | NEEDS_REVIEW | false_alarm | — | LOW_CONFIDENCE |
| S05.pdf | seed | NEEDS_REVIEW | false_alarm | — | LOW_CONFIDENCE |
| S05__v1.png | variant | AUTO_OK | auto_ok | — | — |
| S05__v2.png | variant | AUTO_OK | auto_ok | — | — |
| S05__v3.png | variant | NEEDS_REVIEW | false_alarm | — | LOW_CONFIDENCE |
| S06.pdf | seed | AUTO_OK | auto_ok | — | — |
| S06__v1.pdf | variant | NEEDS_REVIEW | false_alarm | — | DATE_SUSPICIOUS, READERS_DISAGREE, TRIBUTE_UNCERTAIN |
| S06__v2.pdf | variant | NEEDS_REVIEW | false_alarm | — | TRIBUTE_UNCERTAIN |
| S06__v3.pdf | variant | AUTO_OK | auto_ok | — | — |
| S07.pdf | seed | NEEDS_REVIEW | expected_review | — | LOW_CONFIDENCE, READERS_DISAGREE |
| S07__v1.pdf | variant | NEEDS_REVIEW | expected_review | — | LOW_CONFIDENCE, READERS_DISAGREE |
| S07__v2.pdf | variant | NEEDS_REVIEW | expected_review | — | LOW_CONFIDENCE, READERS_DISAGREE |
| S07__v3.pdf | variant | NEEDS_REVIEW | expected_review | — | LOW_CONFIDENCE, READERS_DISAGREE |
| S09.pdf | seed | NEEDS_REVIEW | expected_review | — | AMOUNT_INCONSISTENT, LOW_CONFIDENCE, READERS_DISAGREE, TRIBUTE_UNCERTAIN |
| S09__v1.png | variant | NEEDS_REVIEW | caught | tributes | READERS_DISAGREE, TRIBUTE_UNCERTAIN |
| S09__v2.png | variant | NEEDS_REVIEW | caught | tributes | AMOUNT_INCONSISTENT, LOW_CONFIDENCE, READERS_DISAGREE, TRIBUTE_UNCERTAIN |
| S09__v3.png | variant | NEEDS_REVIEW | expected_review | — | AMOUNT_INCONSISTENT, LOW_CONFIDENCE, READERS_DISAGREE, TRIBUTE_UNCERTAIN |
| S10.pdf | seed | NEEDS_REVIEW | caught | tributes | MISSING, READERS_DISAGREE, TRIBUTE_UNCERTAIN |
| S10__v1.png | variant | NEEDS_REVIEW | expected_review | — | MISSING, READERS_DISAGREE |
| S10__v2.png | variant | NEEDS_REVIEW | caught | tributes | MISSING, READERS_DISAGREE |
| S10__v3.png | variant | NEEDS_REVIEW | caught | tributes | MISSING, READERS_DISAGREE |
| S12.pdf | seed | NEEDS_REVIEW | caught | tributes | READERS_DISAGREE, TRIBUTE_UNCERTAIN |
| S12__v1.png | variant | FAILED | caught | donor_name, address, amount, donation_date, frequency, tributes | REDACTION_CHECK_FAILED |
| S12__v2.png | variant | NEEDS_REVIEW | caught | tributes | READERS_DISAGREE, TRIBUTE_UNCERTAIN |
| S12__v3.png | variant | NEEDS_REVIEW | caught | tributes | READERS_DISAGREE, TRIBUTE_UNCERTAIN |

## Details of letters with a wrong field

### S03.pdf — caught
- **amount**: got `4000`, expected `40.0`
  - flag: Reader A: amount only partly legible
  - flag: Reader B: name only partly legible
  - flag: The two readings differ on amount

### S03__v1.png — caught
- **amount**: got `4000`, expected `40.0`
  - flag: Reader A: amount only partly legible
  - flag: The two readings differ on donor name
  - flag: The two readings differ on amount

### S03__v2.png — caught
- **amount**: got `4000`, expected `40.0`
  - flag: Reader A: amount only partly legible
  - flag: The two readings differ on amount

### S09__v1.png — caught
- **tributes**: got `[{"type": "in_memory_of", "honoree": "Anthony Rusgo", "verbatim": "In memory of my brother Anthony Rusgo, with love.", "printed_label": null, "source": "handwritten_note"}, {"type": "in_memory_of", "honoree": "Anthony", "verbatim": "In memory Anthony", "printed_label": null, "source": "check_memo"}]`, expected `[{"type": "in_memory_of", "verbatim": "In memory of my brother Anthony Russo, with love.", "source": "handwritten_note"}, {"type": "in_memory_of", "verbatim": "In memory Anthony", "source": "check_memo"}]`
  - flag: Reader A: tribute text in handwritten_note is not fully legible
  - flag: The two readings differ on tributes

### S09__v2.png — caught
- **tributes**: got `[{"type": "in_memory_of", "honoree": "Anthony Rus[?]o", "verbatim": "In memory of my brother Anthony Rus[?]o, with love.", "printed_label": null, "source": "handwritten_note"}, {"type": "in_memory_of", "honoree": "Anthony", "verbatim": "In memory Anthony", "printed_label": null, "source": "check_memo"}]`, expected `[{"type": "in_memory_of", "verbatim": "In memory of my brother Anthony Russo, with love.", "source": "handwritten_note"}, {"type": "in_memory_of", "verbatim": "In memory Anthony", "source": "check_memo"}]`
  - flag: Reader A: tribute text in handwritten_note is not fully legible
  - flag: Reader B: amount only partly legible
  - flag: Reader B: amounts disagree (check figures = 25.00, amount in words = 35.00, reported value = 25.00)
  - flag: The two readings differ on amount
  - flag: The two readings differ on tributes

### S10.pdf — caught
- **tributes**: got `[{"type": "in_honor_of", "honoree": "Lily", "verbatim": "For the children, in honor of my grand daughter Lily's 10th birthday.", "printed_label": null, "source": "handwritten_note"}]`, expected `[{"type": "in_honor_of", "verbatim": "For the children, in honor of my granddaughter Lily's 10th birthday.", "source": "handwritten_note"}]`
  - flag: Reader A: address missing street, city, state, zip
  - flag: Reader A: tribute text in handwritten_note is not fully legible
  - flag: Reader B: address missing street, city, state, zip
  - flag: The two readings differ on tributes

### S10__v2.png — caught
- **tributes**: got `[{"type": "in_honor_of", "honoree": "Lily", "verbatim": "For the children, in honor of my grand daughter Lily's 10th birthday.", "printed_label": null, "source": "handwritten_note"}]`, expected `[{"type": "in_honor_of", "verbatim": "For the children, in honor of my granddaughter Lily's 10th birthday.", "source": "handwritten_note"}]`
  - flag: Reader A: address missing street, city, state, zip
  - flag: Reader B: address missing street, city, state, zip
  - flag: The two readings differ on donation date
  - flag: The two readings differ on tributes

### S10__v3.png — caught
- **tributes**: got `[{"type": "in_honor_of", "honoree": "Lily", "verbatim": "For the children, in honor of my grand daughter Lily's 10th birthday.", "printed_label": null, "source": "handwritten_note"}]`, expected `[{"type": "in_honor_of", "verbatim": "For the children, in honor of my granddaughter Lily's 10th birthday.", "source": "handwritten_note"}]`
  - flag: Reader A: address missing street, city, state, zip
  - flag: Reader B: address missing street, city, state, zip
  - flag: The two readings differ on tributes

### S12.pdf — caught
- **tributes**: got `[{"type": "in_memory_of", "honoree": "Grandma Rosé", "verbatim": "In loving mem[?]ry of our dear Grandma Rosé", "printed_label": null, "source": "handwritten_note"}]`, expected `[{"type": "in_memory_of", "verbatim": "In loving memery of our dear Grandma Rosé", "source": "handwritten_note"}]`
  - flag: Reader A: tribute text in handwritten_note is not fully legible
  - flag: The two readings differ on tributes

### S12__v1.png — caught
- **donor_name**: got `null`, expected `"Sarah Bennett"`
- **address**: got `null`, expected `{"street": "14 Lake St", "city": "Shrewsbury", "state": "MA", "zip": "01545"}`
- **amount**: got `null`, expected `30.0`
- **donation_date**: got `null`, expected `"2026-11-27"`
- **frequency**: got `null`, expected `"one-time"`
- **tributes**: got `null`, expected `[{"type": "in_memory_of", "verbatim": "In loving memery of our dear Grandma Rosé", "source": "handwritten_note"}]`
  - flag: redaction check failed

### S12__v2.png — caught
- **tributes**: got `[{"type": "in_memory_of", "honoree": "Grandma Rosé", "verbatim": "In loving memory of our dear Grandma Rosé", "printed_label": null, "source": "handwritten_note"}]`, expected `[{"type": "in_memory_of", "verbatim": "In loving memery of our dear Grandma Rosé", "source": "handwritten_note"}]`
  - flag: Reader A: tribute text in handwritten_note is not fully legible
  - flag: The two readings differ on tributes

### S12__v3.png — caught
- **tributes**: got `[{"type": "in_memory_of", "honoree": "Grandma Rosé", "verbatim": "In loving memory of our dear Grandma Rosé", "printed_label": null, "source": "handwritten_note"}]`, expected `[{"type": "in_memory_of", "verbatim": "In loving memery of our dear Grandma Rosé", "source": "handwritten_note"}]`
  - flag: Reader A: tribute text in handwritten_note is not fully legible
  - flag: The two readings differ on tributes

