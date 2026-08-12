# Support Ticket Analyzer

Automatically triages raw customer support transcripts using the Claude API — classifying each ticket by **category** and **severity**, generating a one-line **summary**, and recommending a **suggested action**. Outputs a clean Markdown report and a machine-readable JSON file.

## Problem

Support teams (and solo founders wearing the support hat) often end up with a folder of raw chat/email transcripts and no fast way to know what's urgent. This script turns that folder into a prioritized report in seconds, so nothing critical — like a production outage — sits buried under low-priority feature requests.

## How it works

1. Reads a `.txt` file containing one or more support transcripts (separated by `---` or a `Ticket #` header).
2. Sends each ticket to Claude with a structured classification prompt.
3. Claude returns a category, severity, summary, and suggested next action for each ticket.
4. The script aggregates everything into:
   - `bug_report.md` — human-readable, sorted by severity (Critical first)
   - `bug_report.json` — structured data for feeding into a dashboard, Slack bot, or ticketing system

**Categories:** Bug · Feature Request · How-To Question · Billing · Account Access · Other
**Severities:** Critical · High · Medium · Low

## Installation

```bash
git clone https://github.com/linekerphilogene-afk/support-ticket-analyzer.git
cd support-ticket-analyzer
pip install -r requirements.txt
cp .env.example .env   # then add your Anthropic API key
export ANTHROPIC_API_KEY=sk-ant-...   # or load from .env
```

## Usage

```bash
python analyzer.py --input sample_data/sample_transcripts.txt --output sample_output
```

This reads the sample transcripts, classifies each one, and writes `bug_report.md` and `bug_report.json` to `sample_output/`.

To run it on your own data, point `--input` at any `.txt` file of transcripts formatted the same way (see `sample_data/sample_transcripts.txt` for the expected format).

## Example output

Given 5 sample tickets (login lockout, a dark-mode request, a duplicate charge, a how-to question, and a production API outage), the report sorts by severity so the most urgent issue surfaces first:

```markdown
### 1. [Critical] Bug
- Summary: API returning 500 errors on /v1/reports, causing production outage.
- Suggested action: Page on-call engineer immediately; check recent deploys to /v1/reports.

### 2. [High] Account Access
- Summary: Customer locked out of account despite recent password reset.
- Suggested action: Escalate to auth team to check for session/cache invalidation bug.

### 3. [Medium] Billing
- Summary: Customer was double-charged for their monthly subscription.
- Suggested action: Verify billing logs and issue refund for duplicate charge.
```

Full example: [`sample_output/bug_report_example.md`](sample_output/bug_report_example.md) · [`sample_output/bug_report_example.json`](sample_output/bug_report_example.json)

> Note: the example output above was generated once and checked into the repo so you can see the shape of a report without needing an API key. Running `analyzer.py` yourself will call the live Claude API and produce fresh results.

## Design notes

- **Fails safe per-ticket:** if the API call or JSON parsing fails for one ticket, that ticket is flagged with an error note instead of crashing the whole batch — one bad ticket shouldn't block the rest of the report.
- **Bounded input:** each ticket is truncated to 4000 characters before being sent to the model, to keep costs predictable on very long transcripts.
- **No fabricated data:** severities and categories are constrained to a fixed list and validated after the API call, so a malformed model response can't silently corrupt the report.

## Stack

Python 3 · [Anthropic API](https://docs.claude.com) (Claude) · stdlib only besides the `anthropic` SDK (no heavyweight dependencies)

## License

MIT
