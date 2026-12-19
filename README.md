# Kelvin Home Appliances inbox triage

An offline, dependency-free first pass for the supplied invented inbox. It creates a category, priority, exact ticket lookup, review reason, and reply draft for every message. It does not connect to email or send replies.

## Run

```powershell
python triage.py
```

This reads `client-inbox.json` and writes `output/results.json` and `output/results.md`. To use another input or output directory:

```powershell
python triage.py --input path/to/inbox.json --output-dir path/to/output
```

## Check

```powershell
python -m unittest
```

Tests cover exact ticket matching (including the incomplete `SR-4011`), repeated threads, and safe handling of the safety and identity-data messages.

## Limits

The rules are deliberately simple and may miss phrasing outside this sample. Ticket status comes from a one-time export and should be confirmed against a live system before a draft is sent. Every result is marked `human_review_required`.

See [CLIENT_NOTE.md](CLIENT_NOTE.md) for the client-facing recommendation.
