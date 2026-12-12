import csv
import io
import secrets
import zipfile
from pathlib import Path

from fastapi import BackgroundTasks, Depends, FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, StreamingResponse
from openpyxl import load_workbook
from sqlalchemy import desc
from sqlalchemy.orm import Session

from .config import ALLOWED_ORIGINS, GENERATED_DIR, MAX_BATCH_SIZE, MAX_UPLOAD_SIZE
from .database import Base, engine, get_db
from .models import Certificate, CertificateStatus, GenerationJob, JobStatus
from .schemas import GenerationRequest, JobCreatedResponse, JobStatusResponse
from .services import process_job

Base.metadata.create_all(bind=engine)

# Additive SQLite upgrades preserve existing databases without destructive migrations.
if str(engine.url).startswith("sqlite"):
    with engine.begin() as connection:
        from sqlalchemy import text
        job_columns = {row[1] for row in connection.execute(text("PRAGMA table_info(generation_jobs)")).all()}
        certificate_columns = {row[1] for row in connection.execute(text("PRAGMA table_info(certificates)")).all()}
        upgrades = []
        if "organization_name" in {"organization_name"} and "organization_name" not in job_columns:
            upgrades.append("ALTER TABLE generation_jobs ADD COLUMN organization_name VARCHAR(200)")
        if "template_name" not in job_columns:
            upgrades.append("ALTER TABLE generation_jobs ADD COLUMN template_name VARCHAR(50) DEFAULT 'modern_professional'")
        if "orientation" not in job_columns:
            upgrades.append("ALTER TABLE generation_jobs ADD COLUMN orientation VARCHAR(20) DEFAULT 'landscape'")
        if "verification_id" not in certificate_columns:
            upgrades.append("ALTER TABLE certificates ADD COLUMN verification_id VARCHAR(64)")
        if "issue_date" not in certificate_columns:
            upgrades.append("ALTER TABLE certificates ADD COLUMN issue_date VARCHAR(30)")
        if "revoked" not in certificate_columns:
            upgrades.append("ALTER TABLE certificates ADD COLUMN revoked BOOLEAN DEFAULT 0 NOT NULL")
        for statement in upgrades:
            connection.execute(text(statement))
        existing_verification_rows = connection.execute(
            text("SELECT id FROM certificates WHERE verification_id IS NULL OR verification_id = ''")
        ).all()
        for row in existing_verification_rows:
            connection.execute(
                text("UPDATE certificates SET verification_id = :token WHERE id = :id"),
                {"token": secrets.token_urlsafe(16), "id": row[0]},
            )

app = FastAPI(
    title="CertiFlow API",
    version="2.0.0",
    description="Professional bulk certificate generation and verification API.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/")
def root():
    return {"message": "CertiFlow API is running", "docs": "/docs", "health": "/health"}


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/api/v1/jobs", status_code=202, response_model=JobCreatedResponse)
def create_job(
    request: GenerationRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
):
    if len(request.recipients) > MAX_BATCH_SIZE:
        raise HTTPException(status_code=422, detail=f"Maximum batch size is {MAX_BATCH_SIZE}")

    names = [recipient.email.lower() for recipient in request.recipients]
    duplicates = len(names) - len(set(names))

    job = GenerationJob(
        event_name=request.event_name,
        issuer_name=request.issuer_name,
        organization_name=request.organization_name,
        template_name=request.template_name,
        orientation=request.orientation,
        total_count=len(request.recipients),
        status=JobStatus.PENDING,
        success_count=0,
        failure_count=0,
        error_message=f"{duplicates} duplicate recipient email(s) ignored" if duplicates else None,
    )
    db.add(job)
    db.commit()
    db.refresh(job)

    seen = set()
    for recipient in request.recipients:
        email = recipient.email.lower()
        if email in seen:
            continue
        seen.add(email)
        db.add(Certificate(
            job_id=job.id,
            recipient_name=recipient.name,
            recipient_email=email,
            course_name=recipient.course_name,
            certificate_status=CertificateStatus.PENDING,
            verification_id=secrets.token_urlsafe(16),
            issue_date=request.issue_date or __import__("datetime").datetime.utcnow().strftime("%Y-%m-%d"),
        ))
    db.commit()
    job.total_count = len(seen)
    db.commit()

    background_tasks.add_task(process_job, job.id)
    return {"job_id": job.id, "status": job.status, "total_count": job.total_count}


def serialize_job(job: GenerationJob, db: Session):
    certificates = db.query(Certificate).filter(Certificate.job_id == job.id).all()
    processed = job.success_count + job.failure_count
    progress = round((processed / job.total_count) * 100, 2) if job.total_count else 0
    return {
        "job_id": job.id,
        "event_name": job.event_name,
        "issuer_name": job.issuer_name,
        "status": job.status.value if hasattr(job.status, "value") else job.status,
        "total_count": job.total_count,
        "success_count": job.success_count,
        "failure_count": job.failure_count,
        "progress_percent": progress,
        "created_at": job.created_at,
        "updated_at": job.updated_at,
        "certificates": certificates,
        "error_message": job.error_message,
    }


@app.get("/api/v1/jobs", response_model=list[JobStatusResponse])
def list_jobs(db: Session = Depends(get_db)):
    jobs = db.query(GenerationJob).order_by(desc(GenerationJob.created_at)).limit(100).all()
    return [serialize_job(job, db) for job in jobs]


@app.get("/api/v1/jobs/{job_id}", response_model=JobStatusResponse)
def get_job_status(job_id: int, db: Session = Depends(get_db)):
    job = db.get(GenerationJob, job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    return serialize_job(job, db)


@app.delete("/api/v1/jobs/{job_id}", status_code=204)
def delete_job(job_id: int, db: Session = Depends(get_db)):
    job = db.get(GenerationJob, job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    for certificate in db.query(Certificate).filter(Certificate.job_id == job_id).all():
        if certificate.file_path:
            Path(certificate.file_path).unlink(missing_ok=True)
    db.delete(job)
    db.commit()
    return None


@app.get("/api/v1/certificates/{certificate_id}/download")
def download_certificate(certificate_id: int, db: Session = Depends(get_db)):
    certificate = db.get(Certificate, certificate_id)
    if not certificate or certificate.certificate_status != CertificateStatus.COMPLETED:
        raise HTTPException(status_code=404, detail="Generated certificate not found")
    file_path = Path(certificate.file_path or "")
    if not file_path.is_file():
        raise HTTPException(status_code=404, detail="Certificate file not found")
    filename = f"{certificate.recipient_name.replace('/', '_').replace('\\\\', '_')}.pdf"
    return FileResponse(file_path, media_type="application/pdf", filename=filename)


@app.get("/api/v1/jobs/{job_id}/download")
def download_job_zip(job_id: int, db: Session = Depends(get_db)):
    job = db.get(GenerationJob, job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    certificates = db.query(Certificate).filter(
        Certificate.job_id == job_id,
        Certificate.certificate_status == CertificateStatus.COMPLETED,
    ).all()
    if not certificates:
        raise HTTPException(status_code=404, detail="No generated certificates available")
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for certificate in certificates:
            file_path = Path(certificate.file_path or "")
            if file_path.is_file():
                archive.write(file_path, arcname=f"{certificate.recipient_name}_certificate.pdf")
    buffer.seek(0)
    return StreamingResponse(
        buffer,
        media_type="application/zip",
        headers={"Content-Disposition": f"attachment; filename=job_{job_id}_certificates.zip"},
    )


@app.get("/api/v1/verify/{verification_id}")
def verify_certificate(verification_id: str, db: Session = Depends(get_db)):
    certificate = db.query(Certificate).filter(Certificate.verification_id == verification_id).first()
    if not certificate:
        return {"valid": False, "status": "invalid"}
    job = db.get(GenerationJob, certificate.job_id)
    return {
        "valid": certificate.certificate_status == CertificateStatus.COMPLETED and not certificate.revoked,
        "status": "revoked" if certificate.revoked else "valid",
        "recipient_name": certificate.recipient_name,
        "course_name": certificate.course_name,
        "event_name": job.event_name if job else None,
        "issuer_name": job.issuer_name if job else None,
        "issue_date": certificate.issue_date,
        "verification_id": certificate.verification_id,
    }


@app.post("/api/v1/validate-import")
async def validate_import(file: UploadFile = File(...)):
    if not file.filename:
        raise HTTPException(status_code=400, detail="A file is required")
    if len(file.filename.rsplit(".", 1)) != 2:
        raise HTTPException(status_code=400, detail="Unsupported file")
    extension = file.filename.rsplit(".", 1)[1].lower()
    if extension not in {"csv", "xlsx"}:
        raise HTTPException(status_code=400, detail="Only CSV and XLSX files are supported")
    content = await file.read(MAX_UPLOAD_SIZE + 1)
    if len(content) > MAX_UPLOAD_SIZE:
        raise HTTPException(status_code=413, detail="Upload exceeds the size limit")

    rows = []
    if extension == "csv":
        text = content.decode("utf-8-sig")
        rows = list(csv.DictReader(io.StringIO(text)))
    else:
        workbook = load_workbook(io.BytesIO(content), read_only=True, data_only=True)
        sheet = workbook.active
        values = list(sheet.iter_rows(values_only=True))
        if not values:
            return {"valid": [], "invalid": [], "duplicates": [], "total": 0}
        headers = [str(value).strip().lower() if value is not None else "" for value in values[0]]
        rows = [dict(zip(headers, row)) for row in values[1:] if any(row)]

    valid, invalid, seen, duplicates = [], [], set(), []
    for index, row in enumerate(rows, start=2):
        normalized = {str(key).strip().lower().replace(" ", "_"): value for key, value in row.items()}
        name = str(normalized.get("name") or normalized.get("recipient_name") or "").strip()
        email = str(normalized.get("email") or "").strip()
        course = str(normalized.get("course_name") or normalized.get("course") or "").strip()
        errors = []
        if len(name) < 2:
            errors.append("Missing or invalid name")
        if "@" not in email or "." not in email:
            errors.append("Invalid email")
        if len(course) < 2:
            errors.append("Missing course name")
        item = {"row": index, "name": name, "email": email, "course_name": course}
        if errors:
            invalid.append({**item, "errors": errors})
        elif email.lower() in seen:
            duplicates.append(item)
        else:
            seen.add(email.lower())
            valid.append(item)
    return {
        "valid": valid,
        "invalid": invalid,
        "duplicates": duplicates,
        "total": len(rows),
    }


# Vercel invokes the ASGI function below /api/index. These aliases keep
# server-side routes reachable without relying on rewrite path rewriting.
app.add_api_route("/api/index/health", health, methods=["GET"])
app.add_api_route("/api/index", root, methods=["GET"])
app.add_api_route("/api/index/api/v1/jobs", list_jobs, methods=["GET"])
app.add_api_route("/api/index/api/v1/jobs", create_job, methods=["POST"], status_code=202)
app.add_api_route("/api/index/api/v1/jobs/{job_id}", get_job_status, methods=["GET"])
app.add_api_route("/api/index/api/v1/jobs/{job_id}", delete_job, methods=["DELETE"], status_code=204)
app.add_api_route("/api/index/api/v1/jobs/{job_id}/download", download_job_zip, methods=["GET"])
app.add_api_route("/api/index/api/v1/certificates/{certificate_id}/download", download_certificate, methods=["GET"])
app.add_api_route("/api/index/api/v1/verify/{verification_id}", verify_certificate, methods=["GET"])
app.add_api_route("/api/index/api/v1/validate-import", validate_import, methods=["POST"])
