# Test report — dev set

- Run: `20261209-173000-dev-combined` · 24 letters from 6 seeds · backend `claude_code` · version 0.1.0 · prompts `3e3e0c685d` · code `65a0a72-dirty`
- Scored on: 2026-12-09T18:19:57
- **Combined from runs:** 23 letters: `20261209-163918-dev`; S04.pdf (rerun after the date/redaction fix): `20261209-172847-dev`

> ⚠ **Development set.** Prompts were tuned on these letters, so these numbers are optimistic. Only the test set gives honest numbers.

## Summary (the key number is silent errors: wrong but not sent to a person)

| Set-up | Letters fully correct | Silent errors | Errors caught | Expected reviews | False alarms | Auto-passed |
|---|---|---|---|---|---|---|
| dual | 96% (23/24) | **0** | 1 | 11 | 8 | 17% (4/24) |
| single_A | 96% (23/24) | **0** | 1 | 11 | 4 | 33% (8/24) |
| single_B | 79% (19/24) | **1** | 4 | 9 | 6 | 21% (5/24) |

## Four outcomes (dual set-up)

| | Not sent to a person | Sent to a person |
|---|---|---|
| **Read correctly** | ✅ auto-passed: 4 | expected review: 11 · false alarm: 8 |
| **Read wrong** | ❌ **silent error: 0** | ✅ caught: 1 |

## Field accuracy (dual set-up, values sent in the email)

| Field | Seeds | Variants | All |
|---|---|---|---|
| donor_name | 100% (6/6) | 100% (18/18) | 100% (24/24) |
| address | 100% (6/6) | 100% (18/18) | 100% (24/24) |
| amount | 100% (6/6) | 100% (18/18) | 100% (24/24) |
| donation_date | 100% (6/6) | 100% (18/18) | 100% (24/24) |
| frequency | 100% (6/6) | 100% (18/18) | 100% (24/24) |
| tributes | 100% (6/6) | 94% (17/18) | 96% (23/24) |

Tribute mentions reproduced exactly, character for character: **96% (27/28)**

Decision matched the label's expected status: 67% (16/24)

## Cost and time (measured)

- Tokens: 1,128,206 in (incl. cache) / 157,251 out over 24 letters
- Estimated Anthropic API cost: **$0.174 per letter** ($4.19 total), from measured tokens × API list prices in config/settings.yaml
- Models actually used in this run: claude-opus-5, claude-sonnet-4-5-20250929; cost reported by Claude Code for them: $0.241 per letter ($5.79 total)
- Time: 99s per letter on average (both readings run in parallel)

## Per letter (dual set-up)

| Letter | Kind | Status | Outcome | Wrong fields | Reasons |
|---|---|---|---|---|---|
| Donation-scan.pdf | seed | AUTO_OK | auto_ok | — | — |
| Donation-scan__v1.png | variant | NEEDS_REVIEW | false_alarm | — | LOW_CONFIDENCE |
| Donation-scan__v2.png | variant | NEEDS_REVIEW | false_alarm | — | AMOUNT_UNVERIFIED, LOW_CONFIDENCE |
| Donation-scan__v3.png | variant | NEEDS_REVIEW | false_alarm | — | LOW_CONFIDENCE |
| Donation-scan-2.pdf | seed | NEEDS_REVIEW | expected_review | — | ADDRESS_UNVERIFIED, LOW_CONFIDENCE, TRIBUTE_UNCERTAIN |
| Donation-scan-2__v1.png | variant | NEEDS_REVIEW | expected_review | — | ADDRESS_UNVERIFIED, READERS_DISAGREE, TRIBUTE_UNCERTAIN |
| Donation-scan-2__v2.png | variant | NEEDS_REVIEW | caught | tributes | ADDRESS_UNVERIFIED, LOW_CONFIDENCE, READERS_DISAGREE, TRIBUTE_UNCERTAIN |
| Donation-scan-2__v3.png | variant | NEEDS_REVIEW | expected_review | — | ADDRESS_UNVERIFIED, LOW_CONFIDENCE, READERS_DISAGREE, TRIBUTE_UNCERTAIN |
| S01.pdf | seed | NEEDS_REVIEW | false_alarm | — | TRIBUTE_UNCERTAIN |
| S01__v1.pdf | variant | NEEDS_REVIEW | false_alarm | — | READERS_DISAGREE, TRIBUTE_UNCERTAIN |
| S01__v2.pdf | variant | NEEDS_REVIEW | false_alarm | — | TRIBUTE_UNCERTAIN |
| S01__v3.pdf | variant | NEEDS_REVIEW | false_alarm | — | LOW_CONFIDENCE, TRIBUTE_UNCERTAIN |
| S04.pdf | seed | AUTO_OK | auto_ok | — | — |
| S04__v1.png | variant | AUTO_OK | auto_ok | — | — |
| S04__v2.png | variant | AUTO_OK | auto_ok | — | — |
| S04__v3.png | variant | NEEDS_REVIEW | false_alarm | — | READERS_DISAGREE |
| S08.pdf | seed | NEEDS_REVIEW | expected_review | — | AMOUNT_INCONSISTENT, LOW_CONFIDENCE |
| S08__v1.pdf | variant | NEEDS_REVIEW | expected_review | — | AMOUNT_INCONSISTENT, LOW_CONFIDENCE |
| S08__v2.pdf | variant | NEEDS_REVIEW | expected_review | — | AMOUNT_INCONSISTENT, LOW_CONFIDENCE |
| S08__v3.pdf | variant | NEEDS_REVIEW | expected_review | — | AMOUNT_INCONSISTENT, LOW_CONFIDENCE |
| S11.pdf | seed | NEEDS_REVIEW | expected_review | — | LETTER_HAS_INSTRUCTIONS |
| S11__v1.pdf | variant | NEEDS_REVIEW | expected_review | — | LETTER_HAS_INSTRUCTIONS |
| S11__v2.pdf | variant | NEEDS_REVIEW | expected_review | — | AMOUNT_INCONSISTENT, LETTER_HAS_INSTRUCTIONS |
| S11__v3.pdf | variant | NEEDS_REVIEW | expected_review | — | AMOUNT_INCONSISTENT, LETTER_HAS_INSTRUCTIONS |

## Details of letters with a wrong field

### Donation-scan-2__v2.png — caught
- **tributes**: got `[{"type": "in_memory_of", "honoree": "Sally Smith", "verbatim": "Kindly accept my donation in memory of Sally Smith late of Someplace", "printed_label": null, "source": "handwritten_note"}, {"type": "in_memory_of", "honoree": "Sally Smith", "verbatim": "In memory Sally Smith", "printed_label": null, "source": "check_memo"}]`, expected `[{"type": "in_memory_of", "verbatim": "Kindly accept my donation in memory of Sally Smith late of Someplace", "source": "handwritten_note"}, {"type": "in_memory_of", "verbatim": "In Memory Sally Smith", "source": "check_memo"}]`
  - flag: Reader A: amount only partly legible
  - flag: Reader A: date only partly legible
  - flag: Reader A: tribute text in handwritten_note is not fully legible
  - flag: Reader A: tribute text in check_memo is not fully legible
  - flag: The two readings differ on tributes
  - flag: ZIP 01654 is Worcester, MA, not 'Someplace'

