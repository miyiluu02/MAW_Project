# Automated Donation Letter Intake: Solution Comparison

> Version: v1.0 (2026-12-08)
> Purpose: compare the possible approaches and pick the one best suited to "a prototype in a few hours, maintained long-term by a small team", with a plan for growing it later.

---

## 1. Evaluation Criteria

The criteria come straight from the brief and the interview questions:

| Criterion | Source |
|-----------|--------|
| **Accuracy**: especially handwriting, and reproducing tribute text word for word | "Every detail matters… especially the exact wording" |
| **Flagging low-confidence results** | "How would the process flag a letter it can't read confidently" |
| **Privacy** | "Donor privacy" |
| **Cost** | "What would it cost to run?" |
| **Maintainability by a small team** | "How easy would it be for a small team to maintain?" |
| **Version control & change history** | "version control and change history" |
| **Staff training effort** | "How would you train our staff" |
| **Time to build** | "We expect this to take a few hours" |

**Hard requirements from the two samples:**
- Sample 2 is a **free-form handwritten note** with no fixed layout.
- Information is spread across several places: the full address is only on the check, and the tribute appears twice, worded differently.
- The amount can be checked three ways: check figures, amount in words, and the amount ticked on the form.

---

## 2. Options at a Glance

| ID | Option | One-line summary |
|----|--------|------------------|
| **A** | Traditional template OCR | Azure Document Intelligence / Textract with fixed field templates |
| **B** | No-code automation + LLM | Power Automate / Zapier / Make chaining "receive → call Claude → send email" |
| **C** | Single-call LLM script | A Python script that pulls every field out in one Claude call, then sends the email |
| **D** | **Fixed-step script + two independent extractions + rule checks** | Two independent readings are compared, code checks the rules, and the result decides whether a person reviews it |
| **E** | D + one MCP server | D, wrapped as a single MCP server so staff can run it by chatting in Claude Desktop |
| **F** | Full MCP + multi-subagent architecture | A main agent directing 6 subagents across 7 MCP servers (the original project plan) |
| **G** | Hosted agent platform | Claude Managed Agents, where Anthropic hosts the agent loop and sandbox |

---

## 3. Option Details

### A. Traditional template OCR
- **How:** train one extraction template for the reply form and one for the check, then read each field by its position on the page.
- **Pros:** mature technology; a confidence score for every word; cheap (~$0.01–0.05 per page); the same input always gives the same output.
- **Cons:** **essentially useless on free-form handwritten notes** (Sample 2); can't understand meaning, such as where a tribute appears; every new form needs a new template.
- **Fit:** fixed printed forms only. **Not enough on its own**, but useful as an **extra signal** for other options.

### B. No-code automation + LLM
- **How:** Power Automate (or Zapier / Make) watches OneDrive or an inbox → calls the Claude API or AI Builder → sends a templated email.
- **Pros:** fastest to build (2–3 hours); non-technical staff can follow the flowchart; a natural fit if the organization already uses M365 (Microsoft nonprofit discounts may apply, to be confirmed).
- **Cons:** complex checks (amount in figures vs words, comparing two readings) are awkward to build; **weak version control**, so changes can't be reviewed or rolled back the way code can; tied to one platform; automated regression testing is hard.
- **Monthly cost:** about $15–70 for the platform, plus API usage.
- **Fit:** no one at the organization can maintain code, and limited accuracy is acceptable.

### C. Single-call LLM script
- **How:** convert the PDF to images, make one Opus 5.5 call that returns the six fields as JSON, then send the email.
- **Pros:** simplest (~100 lines, 1–2 hours); reads most letters correctly.
- **Cons:** **the only confidence signal is the model rating itself**, which isn't reliable; there is no cross-check, so a wrong reading raises no alarm, which is exactly what the brief worries about most.
- **Cost:** ~$0.05 per letter.
- **Fit:** quick proof of concept, not for real use.

### D. Fixed-step script + two independent extractions + rule checks ⭐ Recommended
- **How:**
  ```
  PDF → ① Local prep (convert to images, black out check account numbers)
      → ② Extraction A (Opus 5.5)  ∥  ③ Extraction B (separate prompt or another model)
      → ④ Python rules: compare A/B, figures vs words, ZIP, date, [?] in tribute text
      → ⑤ OK / NEEDS_REVIEW → code fills the email template, reads recipients from recipients.yaml, sends
  ```
- **Pros:**
  - Two independent readings, and any disagreement goes to a person. That gives **a strong answer to "how do you flag letters you can't read confidently?"**
  - Code fixes the order of steps, so results are repeatable and easy to test.
  - Only 300–400 lines, so one person can maintain it; kept in Git, with tests running automatically on every change.
  - Recipients are read by code and the model never touches them, so it can't send email to the wrong people.
- **Cons:** needs someone with basic Python skills; chatting with the tool would need an add-on later.
- **Cost:** ~$0.10–0.15 per letter.
- **Time to build:** 3–5 hours.

### E. D + one MCP server
- **How:** keep D's steps as they are, and wrap a few functions (`process_letter`, `list_review_queue`, `correct_field`) as **one** MCP server.
- **Pros:** staff can say "process today's scans" or "change the tribute on John Smith's letter to…" in Claude Desktop, while the fixed steps underneath stay just as reliable.
- **Cons:** one more component; staff need Claude Desktop installed and set up the same way.
- **Added cost:** about 1 day of development; running cost is essentially unchanged.
- **Fit:** phase 2, once D is running smoothly.

### F. Full MCP + multi-subagent architecture
- **How:** a main agent directs 6 subagents (prep, extraction A, extraction B, tribute, checks, email) across 7 MCP servers.
- **Pros:** the most modular; easiest to connect to a CRM or add new letter types later; technically the most advanced.
- **Cons:**
  - **The steps never change**, so letting a model decide them adds uncertainty: it might skip a step, and results are harder to repeat.
  - Many moving parts are a heavy load for a small team, which is exactly the maintainability question the interviewers are asking.
  - Several parts (email, configuration, audit) are plain code jobs.
- **Cost:** ~$0.35–0.40 per letter; 2+ weeks to build.
- **Fit:** high volume and many letter types, or tasks that need back-and-forth lookups and judgment once a CRM is connected (finding duplicate donors, merging records).

### G. Hosted agent platform (Claude Managed Agents)
- **How:** Anthropic hosts the agent loop and the environment it runs in; the organization only configures it.
- **Pros:** nothing for the organization to deploy or run; versioning is built in.
- **Cons:** in beta; keeps session history; **not covered by Zero Data Retention (ZDR)**; it is an agent design like F, which is more than this fixed-step task needs.
- **Fit:** the organization clearly doesn't want to run anything itself and accepts the data-retention terms.

---

## 4. Scoring Matrix (5 = best)

| Criterion | A Template OCR | B No-code | C Single call | **D Fixed steps** | E D+MCP | F Multi-agent | G Hosted |
|-----------|:---:|:---:|:---:|:---:|:---:|:---:|:---:|
| Handwriting accuracy | 1 | 3 | 4 | **5** | 5 | 5 | 5 |
| Word-for-word tribute text | 1 | 3 | 3 | **5** | 5 | 5 | 5 |
| Flagging low confidence | 3 | 2 | 2 | **5** | 5 | 5 | 4 |
| Repeatable results | 5 | 3 | 3 | **5** | 5 | 3 | 3 |
| Control over privacy | 4 | 3 | 4 | **5** | 5 | 4 | 2 |
| Running cost | 5 | 3 | 5 | **4** | 4 | 3 | 3 |
| Small-team maintainability | 3 | 4 | 5 | **4** | 3 | 2 | 3 |
| Version control | 3 | 1 | 4 | **5** | 5 | 4 | 4 |
| Ease for staff | 4 | 4 | 4 | **4** | 5 | 4 | 4 |
| Time to build (few-hour prototype) | 2 | 5 | 5 | **4** | 3 | 1 | 2 |
| Room to grow (CRM, new letter types) | 2 | 2 | 2 | **3** | 4 | 5 | 4 |
| **Total (out of 55)** | 33 | 33 | 41 | **49** | 49 | 41 | 39 |

> D and E tie. D is faster and simpler, so it **fits the demo prototype**; E is easier for staff to use, so it **fits phase 2**.

---

## 5. Cost Comparison (500 letters per month)

| Option | Per letter | Monthly total (incl. hosting) | Development effort |
|--------|-----------|-------------------------------|--------------------|
| A Template OCR | $0.01–0.05 | ≈ $30–50 | 1–2 days (template training) |
| B No-code | $0.05–0.10 | ≈ $60–120 | 2–3 hours |
| C Single call | ≈ $0.05 | ≈ $50–80 | 1–2 hours |
| **D Fixed steps** | **$0.10–0.15** | **≈ $80–120** | **3–5 hours** |
| E D+MCP | $0.10–0.15 | ≈ $80–120 | D + 1 day |
| F Multi-agent | $0.35–0.40 | ≈ $200–240 | 2+ weeks |
| G Hosted | $0.30–0.50 | ≈ $150–300 | 1 week |

> For comparison: typing in a letter by hand takes about 5–10 minutes, so 500 letters a month is 40–80 staff hours. **Every option costs far less to run than the staff time it saves**, so **accuracy and maintainability matter more than running cost** when choosing.
> Prices are estimates based on Anthropic's current published API rates and each platform's public pricing; actual cost depends on volume and contracts.

---

## 6. Conclusion & Recommendation

### Recommendation: start with D and grow in phases

```
 Interview demo / Phase 1       Phase 2                  Phase 3 (if needed)
 ┌──────────────────┐      ┌──────────────┐        ┌────────────────────────┐
 │ D Fixed steps     │ ───▶ │ E Add one     │  ───▶  │ Add agents only where   │
 │ 2 extractions +   │      │ MCP server    │        │ needed (finding         │
 │ rules + email     │      │ + review app  │        │ duplicate donors,       │
 │                   │      │               │        │ merging CRM records)    │
 └──────────────────┘      └──────────────┘        └────────────────────────┘
```

### Why
1. **Accuracy:** two independent readings plus rule checks are the most reliable way among these options to catch letters the system can't read confidently.
2. **Maintainability:** one person can understand and change it; settings live outside the code, so changing recipients needs no code change.
3. **Version control:** all code and prompts are in Git, with tests running automatically on every change.
4. **Privacy:** code controls every step; the model only reads letters and never touches recipients or account numbers.
5. **Room to grow:** MCP and agents aren't rejected; **they come in when a task actually needs them.**

### The one-liner for the interview
> "I compared everything from template OCR to a multi-agent design and chose the simplest one that solves the problem reliably. Two independent readings plus rule checks keep it accurate, and I know when and why I'd move up to MCP or agents."

---

## 7. Main Risks by Option

| Option | Main risk | Mitigation |
|--------|-----------|------------|
| A | Can't read handwritten notes | Use only as an extra signal |
| B | Changes aren't recorded and are hard to undo | Export the flows regularly; keep the key logic in code |
| C | Wrong readings raise no alarm | Upgrade to D |
| D | The person maintaining it leaves | README, one-page procedure and automated tests make handover easy |
| E | Claude Desktop set up differently on each machine | Send everyone the same configuration file |
| F | Complexity gets out of hand; results hard to repeat | Use agents only in the specific places that need them |
| G | Data retention and compliance | Confirm the organization's compliance requirements first |
