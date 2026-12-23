"""Generate sample PDF and DOCX resumes for testing SmartResume AI."""

from pathlib import Path
from docx import Document
from reportlab.lib.pagesizes import LETTER
from reportlab.pdfgen import canvas


SAMPLE_LINES = [
    "Alex Rivera",
    "alex.rivera@example.com | (555) 234-5678 | linkedin.com/in/alexrivera | github.com/alexrivera",
    "",
    "SUMMARY",
    "Full-Stack Software Engineer with 3 years of experience building Python APIs, React web applications, and cloud-native data pipelines. Passionate about clean architecture, automated testing, and practical AI integrations.",
    "",
    "EXPERIENCE",
    "Software Engineer | FinPulse Technologies | 2023 - Present",
    "- Designed and deployed 12+ REST API microservices in FastAPI and Python serving 45,000+ monthly active users.",
    "- Reduced PostgreSQL query latency by 38% through index optimization and Redis caching.",
    "- Collaborated with cross-functional product and QA teams in Agile sprints, increasing unit test coverage to 88% with pytest.",
    "",
    "Junior Developer | WebCraft Studio | 2021 - 2023",
    "- Built responsive customer dashboards using JavaScript, React, HTML, and CSS.",
    "- Automated CI/CD deployment workflows using GitHub Actions and Docker, cutting release time by 40%.",
    "",
    "PROJECTS",
    "SmartDoc Search Engine",
    "- Implemented semantic document search with Python, SQLite, and REST API endpoints.",
    "- Processed 5,000+ PDF documents with 95% retrieval accuracy in internal benchmarks.",
    "",
    "SKILLS",
    "Languages: Python, JavaScript, TypeScript, SQL, HTML, CSS",
    "Frameworks & Tools: FastAPI, React, Docker, Git, PostgreSQL, SQLite, Redis, pytest, CI/CD, AWS",
    "Soft Skills: Leadership, Communication, Cross-functional Collaboration, Problem Solving",
    "",
    "EDUCATION",
    "B.S. in Computer Science | State University | 2021",
]


def create_sample_docx(output_path: Path) -> None:
    doc = Document()
    for line in SAMPLE_LINES:
        if line:
            doc.add_paragraph(line)
    doc.save(str(output_path))


def create_sample_pdf(output_path: Path) -> None:
    c = canvas.Canvas(str(output_path), pagesize=LETTER)
    width, height = LETTER
    y = height - 50
    c.setFont("Helvetica", 10)
    for line in SAMPLE_LINES:
        if y < 50:
            c.showPage()
            c.setFont("Helvetica", 10)
            y = height - 50
        if line in {"Alex Rivera", "SUMMARY", "EXPERIENCE", "PROJECTS", "SKILLS", "EDUCATION"}:
            c.setFont("Helvetica-Bold", 11)
        else:
            c.setFont("Helvetica", 10)
        c.drawString(50, y, line[:105])
        y -= 16
    c.save()


if __name__ == "__main__":
    out_dir = Path(__file__).resolve().parent
    create_sample_docx(out_dir / "Alex_Rivera_Resume.docx")
    create_sample_pdf(out_dir / "Alex_Rivera_Resume.pdf")
    print("Generated sample DOCX and PDF resumes in", out_dir)
