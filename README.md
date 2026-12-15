# Donation letter intake (prototype)

Reads a scanned donation letter and emails six details — donor name, address, amount, date (the date received),
frequency, and any "in memory of" text word for word — to a configurable recipient list.

Design: a fixed-step script. Two independent readings (Claude Opus + Claude Sonnet + Claude Haiku) are compared
field by field and checked with plain-code rules; anything uncertain is sent to a person.
See [Project_Plan_EN.md](Project_Plan_EN.md).

```
PDF → ① local render + redaction (offline OCR, re-check) → ② reader A ∥ ③ reader B
    → ④ comparison + rule checks → ⑤ AUTO_OK / NEEDS_REVIEW → ⑥ email (fixed template) → ⑦ audit log
```

## Setup

Use Python 3.14 (the versions in `requirements.txt` were tested with it).

```bash

# macOS
python3.14 -m venv .venv
source .venv/bin/activate          # do this in every new Terminal window, then just use `python`
pip install -r requirements.txt
```

Then `python demo.py --check` tells you what is still missing (it calls no model and sends nothing).

### Model backend (config/settings.yaml → `backend`)

- `anthropic_api` (used for development, testing and the demo): Anthropic's Claude API via the
  Python SDK, with Claude Opus 5.5 (`claude-opus-5-5`), Claude Sonnet 5.5 (`claude-sonnet-5-5`), and Claude Haiku 5.5 (`claude-haiku-5-5`).
  Create an API key in the Anthropic Console and put it in `~/.zshrc` (never in Git):
  ```bash
  echo 'export ANTHROPIC_API_KEY="<your key>"' >> ~/.zshrc
  source ~/.zshrc
  ```
  then set `backend: anthropic_api`. A personal key is for **made-up data only**. For real donor letters
  the organization opens its own API account (zero data retention is available).
- `claude_code` (optional, not used): runs the Claude Code command line (`claude -p`) with whatever
  Claude Code set-up is on the machine. With this backend the tool refuses files outside `samples/`
  and `evals/`.

### Email (config/settings.yaml → `email`)

- Default `dry_run`: each email is written to `outbox/<id>.eml` and `.html`.
- Real sending: `--send`. The organisation uses **Microsoft 365**, so this goes through
  **Microsoft Graph** (`email.send_via: graph`). The message sent is exactly the `.eml` that dry run
  writes, and a copy stays in the sending mailbox's Sent Items. Settings hold only the *names* of
  environment variables (`email.graph`), never the values.

  **Production (`email.graph.auth: app`, runs unattended).** An IT admin, once:
  1. Microsoft Entra admin center → App registrations → New registration (single tenant).
     Certificates & secrets → upload a certificate (preferred) or create a client secret.
  2. **Do not** grant the Graph *application* permission Mail.Send in Entra ID: that grant is
     tenant-wide (send as anyone) and Exchange scoping cannot narrow it.
  3. Grant Mail.Send for the one sending mailbox only, with Exchange Online **RBAC for Applications**
     (Exchange Online PowerShell; the object ID is the one on the *Enterprise applications* page):
     ```powershell
     New-ServicePrincipal -AppId <app id> -ObjectId <enterprise app object id> -DisplayName "Donation intake"
     New-ManagementScope -Name "Donation intake sender" -RecipientRestrictionFilter "PrimarySmtpAddress -eq 'donations@<org domain>'"
     New-ManagementRoleAssignment -App <app id> -Role "Application Mail.Send" -CustomResourceScope "Donation intake sender"
     Test-ServicePrincipalAuthorization -Identity <app id> -Resource donations@<org domain>   # InScope = True
     ```
     Changes can take 30 minutes to 2 hours to apply.
  ```bash
  export M365_TENANT_ID=<tenant id> M365_CLIENT_ID=<app id> M365_SENDER=donations@<org domain>
  export M365_CERT_PFX=/path/intake.pfx M365_CERT_PASSPHRASE=...   # or: export M365_CLIENT_SECRET=...
  ```

  **Demo / pilot (`email.graph.auth: device_code`, sends as you).** A person signs in once in a
  browser and the emails come from their own mailbox. Step by step: see [Demo](#demo) below.

  SMTP is still available (`email.send_via: smtp`, server `smtp.office365.com`, variables
  `SMTP_USER` / `SMTP_PASSWORD` / `SMTP_FROM`), but Exchange Online turns SMTP AUTH off by default
  and is retiring password sign-in for it, so Graph is the supported path.
- Scans in: point the scanner at a SharePoint / OneDrive folder ("scan to SharePoint"), sync it to
  this computer, and run `python run.py "<synced folder>"`.
- Recipients come **only** from `config/recipients.yaml` (`dev` for testing, `demo` for the interview).

## Run

```bash
python run.py samples/                          # every letter in samples/, dry run
python run.py samples/ --profile dev --send     # send to the dev list
python run.py samples/ --profile demo --send    # interview demo
python run.py scans/ --received 2026-12-10      # letters that arrived on Dec 10 but are processed later
```

The donation date in the email is the **date received**: the charity's "Received" date stamp if the
letter has one, otherwise the processing date (or `--received`). The date written on the check / letter
is shown next to it; a check dated after the date received (post-dated) or more than 180 days before it
(stale) goes to review.

## Demo

`demo.py` runs the pipeline on test letters you name and emails the results through Microsoft 365.
It accepts **only** the made-up test letters in `samples/`, `evals/data/seeds/` and
`evals/data/variants/`, signs in as you (device code), shows the recipients and asks before sending.

### 1. One-time setup (about 10 minutes)

**a) Python and the API key.** Set up the venv and `ANTHROPIC_API_KEY` as in [Setup](#setup).
`python demo.py --check` (below) shows whether anything is missing.

**b) An app registration for signing in.** You (if your account may register apps) or IT, at <https://entra.microsoft.com>:
1. *Identity → Applications → App registrations → New registration.* Name: `Donation intake demo`;
   supported account types: *Accounts in this organizational directory only*; no redirect URI.
   Register.
2. On the app's *Overview* page copy the **Application (client) ID** and the **Directory (tenant) ID**.
3. *Authentication* → *Allow public client flows* → **Yes** → Save. (Needed for the device-code sign-in.)
4. *API permissions → Add a permission → Microsoft Graph → Delegated permissions →* **Mail.Send** →
   Add. If your organisation does not let users consent to apps, ask an admin to press
   *Grant admin consent*. Delegated Mail.Send can only send as the person who signs in.

No secret or certificate is needed for this sign-in.

**c) Tell the tool the two IDs** (they are identifiers, not passwords) Put them in `~/.zshrc` so every Terminal window has them:
```bash

echo 'export M365_TENANT_ID="<directory (tenant) id>"' >> ~/.zshrc
echo 'export M365_CLIENT_ID="<application (client) id>"' >> ~/.zshrc
source ~/.zshrc
```

**d) Sign in once:**
```bash
python demo.py --signin
```
It prints something like *"To sign in, use a web browser to open the page
https://microsoft.com/devicelogin and enter the code ABCD-EFGH"*. Open the page, enter the code,
sign in with your Microsoft 365 account and accept "Send mail as you". The terminal then shows
`Signed in to Microsoft 365 as you@...`. The sign-in is cached in
`~/.donation-intake/msal_cache.json` (your user folder, not the repository) and renews itself; you
usually won't be asked again for weeks (your organisation's sign-in policy decides). To sign out, delete that file.

**e) Recipients** are in `config/recipients.yaml`: put your own address under `dev:` for testing.
The `demo:` list holds the two interview addresses.

###
### 2. Run it

(Use `python` from the venv: `source .venv/bin/activate` on a Mac; on Windows activate it or call
`.venv/Scripts/python demo.py ...`.)

```bash
python demo.py --check                                    # ready? (no model call, nothing sent)
```

```bash
python demo.py --list                                     # which letters you can use (dev set / test set)

# Dry run: nothing is sent; each email is written to outbox/ and --open shows it in the browser
python demo.py samples/Demo-pass-1.pdf samples/Demo-pass-2.pdf samples/Donation-scan-2.pdf --open

# Real send to yourself (the 'dev' list) — do this first
python demo.py samples/Demo-pass-1.pdf --send --to-me

# Real send to the interview list ('demo'); it shows the recipients and asks "Send? [y/N]"
python demo.py samples/Demo-pass-1.pdf samples/Demo-pass-2.pdf samples/Donation-scan-2.pdf evals/data/seeds/S12.pdf --send
```

Options: `--send` (also `-send`) really sends; `--to-me` uses the `dev` list; `--received YYYY-MM-DD` sets the date the
letters arrived (default: today; a "Received" stamp on the letter wins); `--profile <name>`
uses any list in `recipients.yaml`; `--yes` skips the confirmation; `--open` opens dry-run emails in
the browser.

Each letter takes about 1–2 minutes (two readings in parallel). The terminal shows each step, and at
the end a summary with the status (AUTO_OK / NEEDS_REVIEW / FAILED), the subject line (always
containing "Sami Luu") and where the email file is. Sent emails also appear in your Sent Items.

Good letters to show (a live run can differ slightly):

| Letter | Expected | What it shows |
|---|---|---|
| `samples/Demo-pass-1.pdf` | AUTO_OK | Reply form + check: one-time $150, "In memory of Robert Chen"; the check's account-number line is blacked out locally |
| `samples/Demo-pass-2.pdf` | AUTO_OK | Typed letter + check: $50 "every month" (recurring), "in honor of" quoted word for word |
| `samples/Donation-scan-2.pdf` | NEEDS_REVIEW | ZIP 01654 is Worcester, not the city written; tribute on the memo hard to read |
| `evals/data/seeds/S12.pdf` | NEEDS_REVIEW | The two readers disagree on the tribute text |
| `evals/data/seeds/S03.pdf` | NEEDS_REVIEW | Amount 40.00 vs 4000 |

`Demo-pass-1` and `Demo-pass-2` are drawn by `evals/make_demo_letters.py` (made-up people, fictional
bank, "SAMPLE" checks, slight tilt/blur/noise like a scan). Before adding them they came out AUTO_OK
with every field correct in 6 of 6 runs (Opus 5.5 + Sonnet 5.5 through the API, and Opus 5 +
Sonnet 4.5 through Claude Code). `samples/Donation-scan.pdf` usually passes too, but the cents on its
check ("00/100") are sometimes read as "100/100", which sends it to review.

### 3. If something goes wrong

| Message | Fix |
|---|---|
| `Set the environment variable(s) M365_TENANT_ID, M365_CLIENT_ID` | Step 1c (open a new window after `setx`) |
| `AADSTS7000218 ... client_assertion or client_secret` | *Allow public client flows* is off (step 1b-3) |
| `AADSTS65001 ... consent` | An admin needs to *Grant admin consent* for Mail.Send (step 1b-4) |
| `ErrorAccessDenied` (403) | Mail.Send is missing, or the mailbox is not licensed for Exchange Online |
| `... is not in config/recipients.yaml` / empty list | Add the address to the right list (step 1e) |
| `is not one of the test letters` | The demo only takes files from `samples/` and `evals/data/` |
| Reader errors | Check that `ANTHROPIC_API_KEY` is set in this Terminal window and that the key is still active in the Anthropic Console |
| Mac: `command not found: python` or missing packages | `source .venv/bin/activate` in this Terminal window first |

If sending is not possible on the day, run without `--send` and open the emails with `--open`:
they are exactly what would have been sent.

## Tests and evaluation

```bash
python -m pytest -q                             # unit tests, no model calls
python evals/degrade.py samples/*.pdf evals/data/seeds/   # make lower-quality variants
python evals/run_eval.py --set dev              # run + score → evals/report.md
python evals/run_eval.py --rescore evals/runs/<id>        # re-score after a rule change, no calls
python evals/run_eval.py --set all --models claude-opus-5-5 claude-sonnet-5-5 --jobs 2 --tag opus-sonnet
                                                          # model comparison, pair 1: Opus + Sonnet (Claude API)
python evals/run_eval.py --set all --models claude-sonnet-5-5 claude-haiku-5-5 --jobs 2 --tag sonnet-haiku
                                                          # model comparison, pair 2: Sonnet + Haiku
                                                          # (Opus + Haiku: not run yet)
```

Hand-made seed letters: `evals/seed_specs/S01–S12.yaml` say what to write;
`python evals/print_kit.py` makes printable forms and SAMPLE checks; scan to
`evals/data/seeds/<id>.pdf`; `python evals/make_labels.py` drafts labels, which two people then check
against the paper.

## Layout

| Path | What |
|---|---|
| `run.py` / `demo.py` | process letters (any folder) / interview demo (test letters only, sends via Microsoft 365) |
| `src/donation_intake/` | pipeline: `preprocess`, `redact`, `extract`, `backends/`, `validate`, `notify`, `m365` (Microsoft Graph sending), `audit` |
| `prompts/` | reader A / reader B instructions + shared `field_rules.md` |
| `schemas/donation.schema.json` | the JSON each reader must return |
| `config/` | settings, rule thresholds, recipient lists (edit these, not the code) |
| `samples/` | the two organization samples + two clean demo letters (`Demo-pass-*`, made by `evals/make_demo_letters.py`) |
| `evals/` | labels, seed specs, variant generator, demo-letter generator, eval runner, report |
| `tests/` | unit tests (rules, amounts, email, Microsoft 365, demo, privacy) |

