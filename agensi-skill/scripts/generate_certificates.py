import argparse
import csv
import secrets
from datetime import datetime
from pathlib import Path
from openpyxl import load_workbook
from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas


def read_rows(path: Path):
    if path.suffix.lower() == ".csv":
        with path.open("r", encoding="utf-8-sig", newline="") as handle:
            return list(csv.DictReader(handle))
    workbook = load_workbook(path, read_only=True, data_only=True)
    sheet = workbook.active
    values = list(sheet.iter_rows(values_only=True))
    headers = [str(value).strip().lower() if value is not None else "" for value in values[0]]
    return [dict(zip(headers, row)) for row in values[1:] if any(row)]


def safe_filename(value: str):
    return "".join(character if character.isalnum() or character in " -_" else "_" for character in value).strip().replace(" ", "_")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True)
    parser.add_argument("--event", required=True)
    parser.add_argument("--issuer", required=True)
    parser.add_argument("--template", default="modern_professional")
    parser.add_argument("--output", default="./output")
    args = parser.parse_args()

    templates = {
        "modern_professional": ("#2F5BEA", "#EEF3FF"),
        "elegant_gold": ("#9A7415", "#FFF9EA"),
        "minimal_academic": ("#1F2937", "#F8FAFC"),
    }
    primary, background = templates.get(args.template, templates["modern_professional"])
    output = Path(args.output)
    pdf_dir = output / "pdfs"
    pdf_dir.mkdir(parents=True, exist_ok=True)
    successful = 0
    seen = set()
    for row in read_rows(Path(args.input)):
        name = str(row.get("name") or row.get("recipient_name") or "").strip()
        email = str(row.get("email") or "").strip()
        course = str(row.get("course_name") or row.get("course") or "").strip()
        if len(name) < 2 or "@" not in email or len(course) < 2 or email.lower() in seen:
            continue
        seen.add(email.lower())
        verification_id = secrets.token_urlsafe(16)
        width, height = landscape(A4)
        pdf_path = pdf_dir / f"{safe_filename(name)}_{verification_id}.pdf"
        pdf = canvas.Canvas(str(pdf_path), pagesize=landscape(A4))
        pdf.setFillColor(HexColor(background))
        pdf.rect(0, 0, width, height, fill=1, stroke=0)
        pdf.setStrokeColor(HexColor(primary))
        pdf.setLineWidth(3)
        pdf.rect(12 * mm, 12 * mm, width - 24 * mm, height - 24 * mm)
        pdf.setFillColor(HexColor("#172033"))
        pdf.setFont("Helvetica-Bold", 28)
        pdf.drawCentredString(width / 2, height - 55 * mm, "CERTIFICATE OF COMPLETION")
        pdf.setFont("Helvetica-Bold", 24)
        pdf.drawCentredString(width / 2, height - 92 * mm, name)
        pdf.setFont("Helvetica", 13)
        pdf.drawCentredString(width / 2, height - 112 * mm, f"For completing {course}")
        pdf.drawCentredString(width / 2, height - 125 * mm, f"Event: {args.event}")
        pdf.setFont("Helvetica", 10)
        pdf.drawCentredString(width / 2, 38 * mm, f"Issued by {args.issuer} · {datetime.utcnow().strftime('%Y-%m-%d')} · ID {verification_id}")
        pdf.showPage()
        pdf.save()
        successful += 1
    print(f"Successfully generated {successful} certificates")


if __name__ == "__main__":
    main()
