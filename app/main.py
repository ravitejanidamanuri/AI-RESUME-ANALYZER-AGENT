"""FastAPI application entry point for SmartResume AI – Resume Analyzer Agent."""

from pathlib import Path
from typing import Any, Dict, Optional

from fastapi import FastAPI, File, HTTPException, Query, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, PlainTextResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles

from app import database as db
from app.config import settings
from app.models import ApiKeyRequest, ChatRequest, HealthResponse, JobMatchRequest
from app.services.ai_agent import (
    analyze_resume_with_ai,
    chat_about_resume,
    match_job_with_ai,
)
from app.services.ats_analyzer import evaluate_ats_compatibility
from app.services.parser import ResumeParseError, parse_resume_file

BASE_DIR = Path(__file__).resolve().parent.parent
STATIC_DIR = BASE_DIR / "static"

app = FastAPI(
    title="SmartResume AI – Resume Analyzer Agent",
    version=settings.APP_VERSION,
    description="AI-powered resume analyzer, estimated ATS compatibility checker, job matcher, and career chat assistant.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
def on_startup() -> None:
    db.init_db()


if STATIC_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


@app.get("/", include_in_schema=False)
def serve_index() -> FileResponse:
    index_path = STATIC_DIR / "index.html"
    if not index_path.exists():
        raise HTTPException(status_code=404, detail="Frontend index.html not found.")
    return FileResponse(str(index_path))


@app.get("/api/health", response_model=HealthResponse)
def health_check() -> HealthResponse:
    return HealthResponse(
        status="ok",
        app_name=settings.APP_NAME,
        version=settings.APP_VERSION,
        gemini_configured=settings.has_valid_gemini_key,
        gemini_model=settings.GEMINI_MODEL,
    )


@app.post("/api/settings/api-key")
def update_runtime_api_key(payload: ApiKeyRequest) -> Dict[str, Any]:
    """Update Gemini API key in memory for the running session."""
    settings.GEMINI_API_KEY = payload.api_key.strip()
    if payload.model:
        settings.GEMINI_MODEL = payload.model.strip()
    return {
        "status": "updated",
        "gemini_configured": settings.has_valid_gemini_key,
        "gemini_model": settings.GEMINI_MODEL,
    }


@app.post("/api/resumes/upload")
async def upload_and_analyze_resume(file: UploadFile = File(...)) -> Dict[str, Any]:
    """Upload a PDF or DOCX resume, extract text, and run ATS + AI analysis."""
    file_bytes = await file.read()
    if len(file_bytes) > settings.MAX_UPLOAD_BYTES:
        raise HTTPException(
            status_code=413,
            detail=f"File exceeds maximum allowed size of {settings.MAX_UPLOAD_MB} MB.",
        )

    try:
        parsed = parse_resume_file(file.filename or "resume", file_bytes)
    except ResumeParseError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    resume_id = db.save_resume(
        filename=file.filename or "resume",
        file_type=parsed["file_type"],
        file_size=parsed["file_size"],
        extracted_text=parsed["extracted_text"],
        word_count=parsed["word_count"],
        char_count=parsed["char_count"],
        page_count=parsed["page_count"],
        metadata=parsed["metadata"],
    )

    ats_result = evaluate_ats_compatibility(parsed["extracted_text"], parsed["metadata"])
    analysis, analysis_mode = analyze_resume_with_ai(
        parsed["extracted_text"], parsed["metadata"], ats_result
    )

    db.save_analysis(
        resume_id=resume_id,
        analysis=analysis,
        ats_score=ats_result["estimated_ats_score"],
        ats_details=ats_result,
        analysis_mode=analysis_mode,
    )

    resume_record = db.get_resume(resume_id)
    latest_analysis = db.get_latest_analysis(resume_id)
    return {
        "resume": resume_record,
        "analysis": latest_analysis,
    }


@app.get("/api/resumes")
def get_all_resumes() -> Dict[str, Any]:
    return {"resumes": db.list_resumes()}


@app.get("/api/resumes/{resume_id}")
def get_resume_detail(resume_id: int) -> Dict[str, Any]:
    resume = db.get_resume(resume_id)
    if not resume:
        raise HTTPException(status_code=404, detail="Resume not found.")
    return {
        "resume": resume,
        "analysis": db.get_latest_analysis(resume_id),
        "job_match": db.get_latest_job_match(resume_id),
        "chat_history": db.get_chat_history(resume_id),
    }


@app.delete("/api/resumes/{resume_id}")
def remove_resume(resume_id: int) -> Dict[str, str]:
    deleted = db.delete_resume(resume_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Resume not found.")
    return {"status": "deleted"}


@app.post("/api/resumes/{resume_id}/analyze")
def reanalyze_resume(resume_id: int) -> Dict[str, Any]:
    resume = db.get_resume(resume_id)
    if not resume:
        raise HTTPException(status_code=404, detail="Resume not found.")

    ats_result = evaluate_ats_compatibility(resume["extracted_text"], resume["metadata"])
    analysis, analysis_mode = analyze_resume_with_ai(
        resume["extracted_text"], resume["metadata"], ats_result
    )
    db.save_analysis(
        resume_id=resume_id,
        analysis=analysis,
        ats_score=ats_result["estimated_ats_score"],
        ats_details=ats_result,
        analysis_mode=analysis_mode,
    )
    return {"analysis": db.get_latest_analysis(resume_id)}


@app.post("/api/resumes/{resume_id}/match-job")
def match_resume_to_job(resume_id: int, payload: JobMatchRequest) -> Dict[str, Any]:
    resume = db.get_resume(resume_id)
    if not resume:
        raise HTTPException(status_code=404, detail="Resume not found.")

    match_result, mode = match_job_with_ai(
        resume_text=resume["extracted_text"],
        job_title=payload.job_title.strip(),
        company=payload.company.strip(),
        job_description=payload.job_description.strip(),
    )
    db.save_job_match(
        resume_id=resume_id,
        job_title=payload.job_title.strip(),
        company=payload.company.strip(),
        job_description=payload.job_description.strip(),
        match_score=match_result["match_percentage"],
        match_details=match_result,
        analysis_mode=mode,
    )
    return {"job_match": db.get_latest_job_match(resume_id)}


@app.get("/api/resumes/{resume_id}/chat")
def fetch_chat_history(resume_id: int) -> Dict[str, Any]:
    resume = db.get_resume(resume_id)
    if not resume:
        raise HTTPException(status_code=404, detail="Resume not found.")
    return {"messages": db.get_chat_history(resume_id)}


@app.post("/api/resumes/{resume_id}/chat")
def post_chat_message(resume_id: int, payload: ChatRequest) -> Dict[str, Any]:
    resume = db.get_resume(resume_id)
    if not resume:
        raise HTTPException(status_code=404, detail="Resume not found.")

    latest_analysis = db.get_latest_analysis(resume_id)
    latest_match = db.get_latest_job_match(resume_id)
    history = db.get_chat_history(resume_id)

    jd_text = payload.job_description or (latest_match["job_description"] if latest_match else None)

    db.save_chat_message(resume_id, "user", payload.message.strip())
    reply, mode = chat_about_resume(
        resume_text=resume["extracted_text"],
        analysis_data=latest_analysis["analysis"] if latest_analysis else None,
        ats_data=latest_analysis["ats"] if latest_analysis else None,
        chat_history=history,
        user_message=payload.message.strip(),
        job_description=jd_text,
    )
    db.save_chat_message(resume_id, "assistant", reply)

    return {
        "reply": reply,
        "analysis_mode": mode,
        "messages": db.get_chat_history(resume_id),
    }


@app.delete("/api/resumes/{resume_id}/chat")
def reset_chat_history(resume_id: int) -> Dict[str, str]:
    resume = db.get_resume(resume_id)
    if not resume:
        raise HTTPException(status_code=404, detail="Resume not found.")
    db.clear_chat_history(resume_id)
    return {"status": "cleared"}


def _build_markdown_report(
    resume: Dict[str, Any],
    analysis_rec: Optional[Dict[str, Any]],
    job_match_rec: Optional[Dict[str, Any]],
) -> str:
    meta = resume.get("metadata", {})
    name = meta.get("candidate_name", "Candidate")
    ats = (analysis_rec or {}).get("ats", {})
    ai = (analysis_rec or {}).get("analysis", {})

    lines = [
        f"# SmartResume AI – Resume Analysis Report",
        f"",
        f"**Candidate:** {name}  ",
        f"**File:** {resume['filename']} ({resume['file_type'].upper()}, {resume['word_count']} words, {resume['page_count']} page(s))  ",
        f"**Analysis Mode:** {(analysis_rec or {}).get('analysis_mode', 'N/A')}  ",
        f"**Generated:** {(analysis_rec or {}).get('created_at', resume['created_at'])}",
        f"",
        f"---",
        f"",
        f"## 1. Estimated ATS Compatibility Score: {ats.get('estimated_ats_score', 'N/A')}/100 ({ats.get('score_label', '')})",
        f"",
        f"> **Disclaimer:** {ats.get('disclaimer', 'Estimated compatibility score only; not an official employer ATS score.')}",
        f"",
        "### Score Breakdown",
    ]

    for item in ats.get("breakdown", []):
        lines.append(f"- **{item['category']}:** {item['score']}/{item['max_score']} — {item['summary']}")

    lines.extend([
        "",
        f"**Sections Detected:** {', '.join(ats.get('sections_present', [])) or 'None'}  ",
        f"**Missing Core Sections:** {', '.join(ats.get('missing_sections', [])) or 'None'}  ",
        f"**Suggested ATS Keywords:** {', '.join(ats.get('suggested_keywords', [])) or 'None'}",
        "",
        "---",
        "",
        "## 2. AI Resume Evaluation",
        "",
        ai.get("candidate_summary", "No summary available."),
        "",
        f"### Technical Skills",
        ", ".join(ai.get("technical_skills", [])) or "None detected",
        "",
        f"### Soft Skills",
        ", ".join(ai.get("soft_skills", [])) or "None detected",
        "",
        "### Strengths",
    ])
    for s in ai.get("strengths", []):
        lines.append(f"- {s}")

    lines.append("")
    lines.append("### Weaknesses & Gaps")
    for w in ai.get("weaknesses", []):
        lines.append(f"- {w}")

    improvements = ai.get("improvements", {})
    lines.extend(["", "### Bullet Point Rewrites"])
    for b in improvements.get("bullet_rewrites", []):
        lines.append(f"- **Original:** {b.get('original', '')}")
        lines.append(f"  - **Improved:** {b.get('improved', '')}")
        lines.append(f"  - **Why:** {b.get('reason', '')}")

    lines.extend(["", "### Recommended Skills to Learn"])
    for sk in improvements.get("recommended_skills_to_learn", []):
        lines.append(f"- {sk}")

    if job_match_rec:
        jm = job_match_rec.get("match", {})
        lines.extend([
            "",
            "---",
            "",
            f"## 3. Job Description Match: {job_match_rec.get('match_score', 0)}%",
            f"**Target Role:** {job_match_rec.get('job_title') or 'N/A'} | **Company:** {job_match_rec.get('company') or 'N/A'}",
            "",
            jm.get("alignment_summary", ""),
            "",
            f"- **Matched Skills:** {', '.join(jm.get('matched_skills', [])) or 'None'}",
            f"- **Missing Skills:** {', '.join(jm.get('missing_skills', [])) or 'None'}",
            "",
            "### Tailored Recommendations",
        ])
        for rec in jm.get("tailored_recommendations", []):
            lines.append(f"- {rec}")

    return "\n".join(lines)


@app.get("/api/resumes/{resume_id}/report")
def download_report(
    resume_id: int,
    format: str = Query(default="md", pattern="^(md|html)$"),
):
    resume = db.get_resume(resume_id)
    if not resume:
        raise HTTPException(status_code=404, detail="Resume not found.")

    analysis_rec = db.get_latest_analysis(resume_id)
    job_match_rec = db.get_latest_job_match(resume_id)
    md_content = _build_markdown_report(resume, analysis_rec, job_match_rec)
    safe_stem = Path(resume["filename"]).stem.replace(" ", "_")

    if format == "html":
        escaped = (
            md_content.replace("&", "&amp;")
            .replace("<", "&lt;")
            .replace(">", "&gt;")
        )
        html_doc = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<title>SmartResume AI Report - {safe_stem}</title>
<style>
  body {{ font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; max-width: 860px; margin: 40px auto; padding: 0 24px; color: #0f172a; line-height: 1.6; }}
  pre {{ white-space: pre-wrap; font-family: inherit; background: #f8fafc; padding: 24px; border-radius: 12px; border: 1px solid #e2e8f0; }}
  .banner {{ background: #eff6ff; border-left: 4px solid #2563eb; padding: 12px 16px; border-radius: 6px; margin-bottom: 20px; color: #1e3a8a; }}
</style>
</head>
<body>
  <div class="banner"><strong>SmartResume AI</strong> — Structured Analysis Report (Estimated ATS Compatibility)</div>
  <pre>{escaped}</pre>
</body>
</html>"""
        return HTMLResponse(
            content=html_doc,
            headers={"Content-Disposition": f'attachment; filename="{safe_stem}_report.html"'},
        )

    return PlainTextResponse(
        content=md_content,
        media_type="text/markdown",
        headers={"Content-Disposition": f'attachment; filename="{safe_stem}_report.md"'},
    )
