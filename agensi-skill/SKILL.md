---
name: certiflow-certificate-generator
description: Generate, validate, and package professional PDF certificates from CSV or XLSX recipient data.
---

# CertiFlow Certificate Generator

Use this skill when a user provides recipient data and requests bulk PDF certificates.

## Workflow

1. Ask for missing event name, issuer name, template, and orientation.
2. Read the attached CSV or XLSX file.
3. Recognize `name`, `email`, `course_name`, `recipient_name`, and `course` columns.
4. Validate names, emails, duplicate emails, and missing fields.
5. Generate only valid recipients without formulas or macros.
6. Create a cryptographically random verification ID for every PDF.
7. Generate a ZIP and an error report.
8. Report valid, successful, failed, duplicate, and invalid counts.

## Templates

- `modern_professional`
- `elegant_gold`
- `minimal_academic`

## Security

- Read spreadsheets in data-only mode.
- Never execute formulas or macros.
- Never transmit recipient data to an external service.
- Sanitize output filenames.
- Keep private email addresses out of public verification output.

## Scripts

Run scripts from the skill directory:

```bash
python scripts/validate_recipients.py --input recipients.xlsx --output validation.json
python scripts/generate_certificates.py --input recipients.xlsx --event "AI Workshop" --issuer "Organization" --template elegant_gold --output ./output
python scripts/create_zip.py --input ./output/pdfs --output certificates.zip
```
