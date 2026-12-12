# CertiFlow Certificate Agent Skill

A self-contained local skill for validating recipient spreadsheets and generating bulk PDF certificates.

## Requirements

```bash
pip install reportlab qrcode openpyxl
```

## Usage

Place a CSV or XLSX file in the skill directory, then run:

```bash
python scripts/generate_certificates.py --input examples/sample_recipients.csv --event "AI Workshop 2026" --issuer "Tech Academy" --template elegant_gold --output ./output
```

This skill does not use or require the CertiFlow web service. It stores generated PDFs locally.
