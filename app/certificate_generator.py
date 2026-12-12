from datetime import datetime
from io import BytesIO
from pathlib import Path
from reportlab.lib.pagesizes import A4, landscape, portrait
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas
from reportlab.lib.utils import ImageReader
from reportlab.lib.colors import HexColor
import qrcode

from .config import PUBLIC_VERIFICATION_BASE_URL


def safe_filename(value: str) -> str:
    cleaned = "".join(c if c.isalnum() or c in " -_" else "_" for c in value)
    return "_".join(cleaned.split())


def generate_certificate(
    output_path: Path,
    recipient_name: str,
    course_name: str,
    event_name: str,
    issuer_name: str,
    verification_id: str,
    template_name: str = "modern_professional",
    orientation: str = "landscape",
    organization_name: str | None = None,
    issue_date: str | None = None,
) -> Path:
    output_path.parent.mkdir(parents=True, exist_ok=True)

    pagesize = landscape(A4) if orientation == "landscape" else portrait(A4)
    width, height = pagesize
    pdf = canvas.Canvas(str(output_path), pagesize=pagesize)

    templates = {
        "modern_professional": ("#2F5BEA", "#EEF3FF", "#172033"),
        "elegant_gold": ("#9A7415", "#FFF9EA", "#342A18"),
        "minimal_academic": ("#1F2937", "#F8FAFC", "#111827"),
    }
    primary, background, text = templates.get(template_name, templates["modern_professional"])
    primary_color = HexColor(primary)
    background_color = HexColor(background)
    text_color = HexColor(text)
    pdf.setFillColor(background_color)
    pdf.rect(0, 0, width, height, fill=1, stroke=0)

    pdf.setStrokeColor(primary_color)
    pdf.setLineWidth(3)
    pdf.rect(12 * mm, 12 * mm, width - 24 * mm, height - 24 * mm)
    pdf.setLineWidth(1)
    pdf.rect(18 * mm, 18 * mm, width - 36 * mm, height - 36 * mm)

    pdf.setFillColor(text_color)
    pdf.setFont("Helvetica-Bold", 11)
    pdf.drawCentredString(width / 2, height - 34 * mm, (organization_name or issuer_name).upper())

    pdf.setFillColor(primary_color)
    pdf.setFont("Helvetica-Bold", 28)
    pdf.drawCentredString(width / 2, height - 56 * mm, "CERTIFICATE OF COMPLETION")

    pdf.setFillColor(text_color)
    pdf.setFont("Helvetica", 14)
    pdf.drawCentredString(width / 2, height - 76 * mm, "This certificate is proudly presented to")

    pdf.setFont("Helvetica-Bold", 26)
    name_y = height - 96 * mm
    if len(recipient_name) > 42:
        pdf.setFont("Helvetica-Bold", 20)
    pdf.drawCentredString(width / 2, name_y, recipient_name)

    pdf.setFont("Helvetica", 13)
    course_text = f"for successfully completing {course_name}"
    pdf.drawCentredString(width / 2, height - 115 * mm, course_text)
    pdf.drawCentredString(width / 2, height - 128 * mm, f"Event: {event_name}")

    pdf.setLineWidth(1)
    pdf.setStrokeColor(primary_color)
    pdf.line(52 * mm, 42 * mm, 118 * mm, 42 * mm)
    pdf.line(width - 118 * mm, 42 * mm, width - 52 * mm, 42 * mm)

    pdf.setFillColor(text_color)
    pdf.setFont("Helvetica-Bold", 11)
    pdf.drawCentredString(85 * mm, 34 * mm, issuer_name)
    pdf.setFont("Helvetica", 9)
    pdf.drawCentredString(85 * mm, 29 * mm, "Authorized Issuer")

    formatted_date = issue_date or datetime.utcnow().strftime("%Y-%m-%d")
    pdf.drawRightString(width - 28 * mm, 34 * mm, f"Issued: {formatted_date}")
    pdf.drawRightString(width - 28 * mm, 29 * mm, f"ID: {verification_id}")

    verification_url = f"{PUBLIC_VERIFICATION_BASE_URL.rstrip('/')}/{verification_id}"
    qr = qrcode.QRCode(box_size=4, border=1)
    qr.add_data(verification_url)
    qr.make(fit=True)
    qr_buffer = BytesIO()
    qr.make_image(fill_color="black", back_color="white").save(qr_buffer, format="PNG")
    qr_buffer.seek(0)
    qr_size = 26 * mm
    pdf.drawImage(ImageReader(qr_buffer), width - 28 * mm - qr_size, 42 * mm, qr_size, qr_size, mask="auto")

    pdf.showPage()
    pdf.save()

    return output_path
