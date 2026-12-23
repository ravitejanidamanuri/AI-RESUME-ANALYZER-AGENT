"""End-to-end API tests for SmartResume AI."""

import io
from pathlib import Path
import pytest
from docx import Document
from fastapi.testclient import TestClient
from reportlab.lib.pagesizes import LETTER
from reportlab.pdfgen import canvas

from app import database as db
from app.config import settings
from app.main import app


@pytest.fixture(autouse=True)
def isolated_db(tmp_path: Path):
    """Use a fresh temporary SQLite database for every test."""
    test_db = tmp_path / "test_smartresume.db"
    settings.DATABASE_PATH = str(test_db)
    settings.GEMINI_API_KEY = ""
    db.init_db(str(test_db))
    yield


def _make_docx_bytes() -> bytes:
    doc = Document()
    lines = [
        "Jordan Lee",
        "jordan.lee@example.com | (555) 987-6543 | github.com/jordanlee",
        "SUMMARY",
        "Backend engineer with Python, FastAPI, SQL, and Docker experience.",
        "EXPERIENCE",
        "- Built 10+ REST API endpoints in FastAPI, reducing response latency by 30%.",
        "- Automated CI/CD pipelines and unit testing using pytest.",
        "PROJECTS",
        "- Developed an analytics service processing 1000+ daily requests.",
        "SKILLS",
        "Python, FastAPI, SQL, PostgreSQL, Docker, Git, Communication, Leadership",
        "EDUCATION",
        "B.S. in Computer Science, 2022",
    ]
    for line in lines:
        doc.add_paragraph(line)
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def _make_pdf_bytes() -> bytes:
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=LETTER)
    y = 750
    for line in [
        "Jordan Lee",
        "jordan.lee@example.com | (555) 987-6543",
        "EXPERIENCE",
        "- Developed Python and SQL services improving throughput by 25%.",
        "SKILLS",
        "Python, SQL, Git, Docker, Teamwork",
        "EDUCATION",
        "B.S. Computer Science",
    ]:
        c.drawString(50, y, line)
        y -= 20
    c.save()
    return buf.getvalue()


def test_health_and_frontend():
    client = TestClient(app)
    res = client.get("/api/health")
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "ok"
    assert data["app_name"] == "SmartResume AI"

    home = client.get("/")
    assert home.status_code == 200
    assert "SmartResume" in home.text


def test_full_resume_lifecycle_docx():
    client = TestClient(app)

    # 1. Upload DOCX
    upload_res = client.post(
        "/api/resumes/upload",
        files={"file": ("jordan_resume.docx", _make_docx_bytes(), "application/vnd.openxmlformats-officedocument.wordprocessingml.document")},
    )
    assert upload_res.status_code == 200
    payload = upload_res.json()
    resume_id = payload["resume"]["id"]
    assert payload["resume"]["file_type"] == "docx"
    assert "Jordan Lee" in payload["resume"]["extracted_text"]
    assert 0 <= payload["analysis"]["ats_score"] <= 100
    assert "Estimated ATS Compatibility" in payload["analysis"]["ats"]["disclaimer"]

    # 2. List & Get
    list_res = client.get("/api/resumes")
    assert list_res.status_code == 200
    assert len(list_res.json()["resumes"]) == 1

    detail_res = client.get(f"/api/resumes/{resume_id}")
    assert detail_res.status_code == 200

    # 3. Re-analyze
    re_res = client.post(f"/api/resumes/{resume_id}/analyze")
    assert re_res.status_code == 200

    # 4. Job Match
    match_res = client.post(
        f"/api/resumes/{resume_id}/match-job",
        json={
            "job_title": "Backend Engineer",
            "company": "Acme",
            "job_description": "Looking for Python, FastAPI, SQL, Docker, Kubernetes, AWS, and pytest experience.",
        },
    )
    assert match_res.status_code == 200
    jm = match_res.json()["job_match"]
    assert 0 <= jm["match_score"] <= 100
    assert "kubernetes" in [s.lower() for s in jm["match"]["missing_skills"]]

    # 5. Chat
    chat_res = client.post(
        f"/api/resumes/{resume_id}/chat",
        json={"message": "How can I improve my ATS score?"},
    )
    assert chat_res.status_code == 200
    assert len(chat_res.json()["messages"]) == 2

    clear_res = client.delete(f"/api/resumes/{resume_id}/chat")
    assert clear_res.status_code == 200

    # 6. Download Reports
    md_report = client.get(f"/api/resumes/{resume_id}/report?format=md")
    assert md_report.status_code == 200
    assert "SmartResume AI" in md_report.text

    html_report = client.get(f"/api/resumes/{resume_id}/report?format=html")
    assert html_report.status_code == 200
    assert "<html" in html_report.text

    # 7. Delete
    del_res = client.delete(f"/api/resumes/{resume_id}")
    assert del_res.status_code == 200
    assert client.get(f"/api/resumes/{resume_id}").status_code == 404


def test_pdf_upload_and_invalid_files():
    client = TestClient(app)

    pdf_res = client.post(
        "/api/resumes/upload",
        files={"file": ("jordan_resume.pdf", _make_pdf_bytes(), "application/pdf")},
    )
    assert pdf_res.status_code == 200
    assert pdf_res.json()["resume"]["file_type"] == "pdf"

    bad_ext = client.post(
        "/api/resumes/upload",
        files={"file": ("notes.txt", b"hello world", "text/plain")},
    )
    assert bad_ext.status_code == 400

    empty_file = client.post(
        "/api/resumes/upload",
        files={"file": ("empty.pdf", b"", "application/pdf")},
    )
    assert empty_file.status_code == 400
