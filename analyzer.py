#!/usr/bin/env python3
"""
Support Ticket Analyzer
------------------------
Reads a plain-text file of customer support transcripts, uses the Claude API
to classify each ticket (category, severity, one-line summary), and writes
out a structured bug/issue report in both Markdown and JSON.

Usage:
    python analyzer.py --input sample_data/sample_transcripts.txt --output sample_output

Requires:
    ANTHROPIC_API_KEY set as an environment variable (see .env.example).
"""

import argparse
import json
import os
import re
import sys
from datetime import datetime
from pathlib import Path

try:
    import anthropic
except ImportError:
    print("Missing dependency. Run: pip install -r requirements.txt")
    sys.exit(1)


MODEL = "claude-sonnet-5"

CATEGORIES = ["Bug", "Feature Request", "How-To Question", "Billing", "Account Access", "Other"]
SEVERITIES = ["Critical", "High", "Medium", "Low"]

CLASSIFICATION_PROMPT = """You are triaging a customer support ticket for an engineering team.

Read the transcript below and respond with ONLY a JSON object (no markdown fences, no extra text) with these exact keys:
- "category": one of {categories}
- "severity": one of {severities}
- "summary": a single sentence (max 20 words) summarizing the customer's issue
- "suggested_action": a single sentence recommending what the support/eng team should do next

Transcript:
---
{transcript}
---
"""


def split_tickets(raw_text: str) -> list[str]:
    """Split a transcript file into individual tickets.

    Tickets are expected to be separated by a line of three or more dashes
    (---) or by a line starting with 'Ticket #'. Falls back to treating the
    whole file as one ticket if no separators are found.
    """
    # Split on lines that are ticket headers or dash separators
    chunks = re.split(r"\n\s*(?:-{3,}|Ticket\s*#\d+.*)\s*\n", raw_text.strip())
    chunks = [c.strip() for c in chunks if c.strip()]
    return chunks if chunks else [raw_text.strip()]


def classify_ticket(client: "anthropic.Anthropic", transcript: str) -> dict:
    """Call Claude to classify a single ticket. Returns a dict; falls back to
    an 'Other/Low' stub with an error note if the API call or parsing fails.
    """
    prompt = CLASSIFICATION_PROMPT.format(
        categories=", ".join(CATEGORIES),
        severities=", ".join(SEVERITIES),
        transcript=transcript[:4000],  # guard against oversized tickets
    )

    try:
        response = client.messages.create(
            model=MODEL,
            max_tokens=300,
            messages=[{"role": "user", "content": prompt}],
        )
        raw = response.content[0].text.strip()
        # Strip accidental code fences if the model adds them anyway
        raw = re.sub(r"^```(json)?|```$", "", raw.strip(), flags=re.MULTILINE).strip()
        data = json.loads(raw)

        # Validate/normalize fields so a malformed model response can't
        # corrupt the report
        data["category"] = data.get("category") if data.get("category") in CATEGORIES else "Other"
        data["severity"] = data.get("severity") if data.get("severity") in SEVERITIES else "Low"
        data.setdefault("summary", "(no summary returned)")
        data.setdefault("suggested_action", "(no action returned)")
        return data

    except Exception as exc:  # noqa: BLE001 - report the failure, don't crash the batch
        return {
            "category": "Other",
            "severity": "Low",
            "summary": "Could not classify this ticket automatically.",
            "suggested_action": "Review manually.",
            "error": str(exc),
        }


def build_markdown_report(results: list[dict]) -> str:
    lines = [f"# Support Ticket Report", "", f"_Generated: {datetime.now().isoformat(timespec='seconds')}_", ""]

    # Summary counts by category and severity
    lines.append("## Summary")
    lines.append("")
    lines.append("| Category | Count |")
    lines.append("|---|---|")
    for cat in CATEGORIES:
        count = sum(1 for r in results if r["category"] == cat)
        if count:
            lines.append(f"| {cat} | {count} |")
    lines.append("")

    lines.append("## Tickets (sorted by severity)")
    lines.append("")
    severity_order = {s: i for i, s in enumerate(SEVERITIES)}
    for i, r in enumerate(sorted(results, key=lambda r: severity_order.get(r["severity"], 99)), start=1):
        lines.append(f"### {i}. [{r['severity']}] {r['category']}")
        lines.append(f"- **Summary:** {r['summary']}")
        lines.append(f"- **Suggested action:** {r['suggested_action']}")
        if r.get("error"):
            lines.append(f"- ⚠️ **Classification error:** {r['error']}")
        lines.append("")

    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description="Classify support transcripts with Claude.")
    parser.add_argument("--input", required=True, help="Path to a .txt file of support transcripts.")
    parser.add_argument("--output", default="output", help="Directory to write the report into.")
    args = parser.parse_args()

    api_key = os.environ.get("ANTHROPIC_API_KEY")
    if not api_key:
        print("ERROR: Set the ANTHROPIC_API_KEY environment variable first (see .env.example).")
        sys.exit(1)

    input_path = Path(args.input)
    if not input_path.exists():
        print(f"ERROR: Input file not found: {input_path}")
        sys.exit(1)

    output_dir = Path(args.output)
    output_dir.mkdir(parents=True, exist_ok=True)

    raw_text = input_path.read_text(encoding="utf-8")
    tickets = split_tickets(raw_text)
    print(f"Found {len(tickets)} ticket(s) in {input_path.name}. Classifying...")

    client = anthropic.Anthropic(api_key=api_key)
    results = []
    for idx, ticket in enumerate(tickets, start=1):
        print(f"  [{idx}/{len(tickets)}] classifying...")
        result = classify_ticket(client, ticket)
        result["ticket_id"] = idx
        result["raw_excerpt"] = ticket[:200]
        results.append(result)

    # Write JSON
    json_path = output_dir / "bug_report.json"
    json_path.write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")

    # Write Markdown
    md_path = output_dir / "bug_report.md"
    md_path.write_text(build_markdown_report(results), encoding="utf-8")

    print(f"\nDone. Wrote:\n  {json_path}\n  {md_path}")


if __name__ == "__main__":
    main()
