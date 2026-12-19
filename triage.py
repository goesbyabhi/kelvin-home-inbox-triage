#!/usr/bin/env python3
"""Conservative, offline support inbox triage using the supplied ticket export."""

import argparse
import json
import re
from pathlib import Path


TICKET_RE = re.compile(r"\bSR[- ]\d{5}\b", re.IGNORECASE)


def classify(subject, body):
    text = f"{subject} {body}".lower()
    if any(word in text for word in ("burning", "smoke", "spark", "electric shock", "fire")):
        return "safety", "urgent"
    if any(word in text for word in ("aadhaar", "aadhar", "passport", "social security")):
        return "sensitive_data", "high"
    if any(word in text for word in ("consumer forum", "third visit", "rude", "extra in cash", "disappointed")):
        return "complaint", "high"
    if "cancel" in text:
        return "cancellation", "high"
    if "refund" in text or "returned" in text or "courier picked" in text:
        return "refund", "normal"
    if "invoice" in text and "payment reminder" in text:
        return "non_support_vendor", "low"
    if "partnership" in text or "platform used by" in text:
        return "sales_or_partnership", "low"
    if "install" in text or "book" in text and "amazon" in text:
        return "installation", "normal"
    if TICKET_RE.search(f"{subject} {body}") or any(x in text for x in ("technician", "service request", "service date", "status")):
        return "service_status", "normal"
    return "other", "normal"


def draft_reply(category, ticket_id, ticket, msg):
    if category == "safety":
        return ("Please keep the microwave unplugged and do not use it. We’re escalating this to our service team for urgent follow-up. "
                "If you see smoke or fire, move away and contact local emergency services. A team member will confirm the next step.")
    if category == "sensitive_data":
        return ("We’ve flagged this message for a team member to handle securely. For your privacy, please don’t send identity numbers by email; "
                "we’ll share a secure way to provide any required documents.")
    if category == "complaint":
        return "I’m sorry this has happened. I’ve flagged your case for a senior support team member to review and contact you."
    if category == "cancellation":
        return "I’ve sent your cancellation request to the service team to confirm before any visit is changed. We’ll let you know once it’s processed."
    if category == "refund":
        return "I’m checking this with our returns team. A team member will verify the return and refund status and follow up with you."
    if category == "service_status" and ticket:
        status = ticket["status"]
        if status == "scheduled":
            date = ticket.get("visit_date") or ""
            slot = ticket.get("slot") or ""
            return f"Our service export lists {ticket_id} as scheduled for {date} ({slot}). Please treat this as the latest recorded schedule; our team can confirm any changes."
        if status == "awaiting_part":
            return f"Our service export lists {ticket_id} as awaiting a part, with no visit date recorded. A team member will check the expected timing and update you."
        if status == "awaiting_documents":
            return f"Our service export lists {ticket_id} as awaiting documents, with no visit date recorded. A team member will confirm what is needed and how to provide it securely."
        if status == "unassigned":
            return f"Our service export lists {ticket_id} as unassigned, so there is no visit date recorded yet. I’ve flagged this for the service team to arrange and update you."
        if status == "closed":
            return f"Our service export lists {ticket_id} as closed. I’ve asked a team member to verify the current status and follow up."
    if category == "service_status":
        return "I couldn’t match a complete ticket number in the service export. A team member will check your request and confirm the status."
    if category == "installation":
        return "Thanks for asking. A team member will confirm the installation booking process for your product and get back to you."
    return "Thanks for contacting us. I’ve routed your message to the appropriate team for review."


def process(data):
    tickets = {t["ticket"].upper(): t for t in data["open_tickets_export"]["tickets"]}
    results = []
    for msg in data["inbox"]:
        category, priority = classify(msg["subject"], msg["body"])
        # Require an exact, complete ID. Short IDs (e.g. SR-4011) never match.
        ids = TICKET_RE.findall(f"{msg['subject']} {msg['body']}")
        ticket_id = next((re.sub(r"\s+", "-", i.upper()) for i in ids if re.sub(r"\s+", "-", i.upper()) in tickets), None)
        ticket = tickets.get(ticket_id) if ticket_id else None
        results.append({
            "message_id": msg["id"],
            "category": category,
            "priority": priority,
            "ticket_id": ticket_id,
            "ticket_match": ticket,
            "reply_draft": draft_reply(category, ticket_id, ticket, msg),
            "send_status": "human_review_required",
            "review_reason": review_reason(category, msg, ticket_id),
        })
    # Surface repeated threads using exact ticket IDs without suppressing any message.
    counts = {}
    for row in results:
        if row["ticket_id"]:
            counts[row["ticket_id"]] = counts.get(row["ticket_id"], 0) + 1
    for row in results:
        if row["ticket_id"] and counts[row["ticket_id"]] > 1:
            row["duplicate_thread"] = True
            row["review_reason"] += " Repeated message for this ticket; review thread before replying."
        else:
            row["duplicate_thread"] = False
    return results


def review_reason(category, msg, ticket_id):
    if category == "safety":
        return "Safety concern; urgent human follow-up."
    if category == "sensitive_data":
        return "Contains sensitive identity data; handle through a secure channel."
    if category in ("complaint", "cancellation", "refund"):
        return "Requires a human to investigate or authorize the next step."
    if category == "non_support_vendor":
        return "Vendor payment message; route to Accounts, not customer support."
    if category == "sales_or_partnership":
        return "Business solicitation; route or close according to policy."
    if category == "service_status" and not ticket_id:
        return "No exact ticket match; do not infer from a partial or missing ID."
    if category == "service_status":
        return "Verify live schedule before sending; export may be stale."
    return "Confirm the right team and response before sending."


def render_markdown(data, results):
    messages = {m["id"]: m for m in data["inbox"]}
    lines = ["# Inbox triage and reply drafts", "", "All drafts require human review; nothing is sent.", ""]
    for r in results:
        m = messages[r["message_id"]]
        lines.extend([f"## {r['message_id']} · {m['subject']}", "", f"**Category:** {r['category']} · **Priority:** {r['priority']} · **Ticket:** {r['ticket_id'] or 'no exact match'} · **Review:** {r['review_reason']}", "", f"> {r['reply_draft']}", ""])
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", default="client-inbox.json")
    parser.add_argument("--output-dir", default="output")
    args = parser.parse_args()
    data = json.loads(Path(args.input).read_text(encoding="utf-8"))
    results = process(data)
    out = Path(args.output_dir)
    out.mkdir(parents=True, exist_ok=True)
    (out / "results.json").write_text(json.dumps(results, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (out / "results.md").write_text(render_markdown(data, results), encoding="utf-8")
    print(f"Processed {len(results)} messages; wrote {out / 'results.json'} and {out / 'results.md'}")


if __name__ == "__main__":
    main()
