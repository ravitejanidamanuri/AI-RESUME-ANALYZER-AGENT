"""Gemini AI Agent for resume analysis, job matching, improvements, and chat."""

import json
import re
from typing import Any, Dict, List, Optional, Tuple

from google import genai
from google.genai import types

from app.config import settings
from app.services.ats_analyzer import COMMON_TECH_KEYWORDS


SOFT_SKILLS_LEXICON = [
    "communication", "leadership", "teamwork", "collaboration", "problem solving",
    "problem-solving", "critical thinking", "time management", "adaptability",
    "mentoring", "ownership", "stakeholder management", "presentation", "analytical",
    "project management", "cross-functional",
]

STRICT_GROUNDING_INSTRUCTION = (
    "CRITICAL RULES:\n"
    "1. Analyze ONLY what is actually present in the provided resume.\n"
    "2. NEVER fabricate, invent, or assume fake work experience, employers, degrees, "
    "certifications, metrics, or skills the candidate does not have.\n"
    "3. When suggesting stronger bullet points or project descriptions, base them strictly on "
    "the candidate's real work in the resume; if a quantifiable metric is missing, use a clear "
    "placeholder such as '[X%]' or '[N users]' instead of inventing a number.\n"
    "4. Distinguish estimated ATS compatibility from an actual employer ATS score."
)


def _get_client(api_key: Optional[str] = None) -> Optional[genai.Client]:
    key = (api_key or settings.GEMINI_API_KEY or "").strip()
    if not key or key == "your_gemini_api_key_here":
        return None
    return genai.Client(api_key=key)


def _parse_json_response(raw_text: str) -> Dict[str, Any]:
    cleaned = raw_text.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
        cleaned = re.sub(r"\s*```$", "", cleaned)
    return json.loads(cleaned)


def _heuristic_resume_analysis(
    resume_text: str,
    metadata: Dict[str, Any],
    ats_result: Dict[str, Any],
    reason: Optional[str] = None,
) -> Dict[str, Any]:
    """Deterministic local fallback when Gemini API key is not configured."""
    lower_text = resume_text.lower()
    tech_skills = [
        kw.title() if kw not in {"sql", "aws", "gcp", "ci/cd", "nlp", "llm", "html", "css", "rest api"} else kw.upper()
        for kw in COMMON_TECH_KEYWORDS
        if re.search(rf"\b{re.escape(kw)}\b", lower_text)
    ]
    soft_skills = [
        sk.title()
        for sk in SOFT_SKILLS_LEXICON
        if re.search(rf"\b{re.escape(sk)}\b", lower_text)
    ]

    sections = metadata.get("sections_detected", [])
    missing_sections = ats_result.get("missing_sections", [])
    metrics_count = ats_result.get("metrics_count", 0)

    strengths = []
    if tech_skills:
        strengths.append(f"Demonstrates {len(tech_skills)} recognizable technical skills including {', '.join(tech_skills[:5])}.")
    if "Experience" in sections:
        strengths.append("Includes a dedicated Experience section detailing past roles.")
    if "Projects" in sections:
        strengths.append("Highlights hands-on Projects that reinforce practical capability.")
    if metrics_count >= 3:
        strengths.append(f"Uses {metrics_count} quantifiable metrics to demonstrate measurable impact.")
    if not strengths:
        strengths.append("Resume text is clean and machine-readable for automated parsing.")

    weaknesses = []
    if missing_sections:
        weaknesses.append(f"Missing core section(s): {', '.join(missing_sections)}.")
    if metrics_count < 2:
        weaknesses.append("Limited quantifiable results (%, $, time saved, scale) in experience/project bullets.")
    if not soft_skills:
        weaknesses.append("Few explicit soft skills or cross-functional collaboration indicators detected.")
    if metadata.get("bullet_count", 0) < 4:
        weaknesses.append("Could benefit from clearer bulleted accomplishment statements.")
    if not weaknesses:
        weaknesses.append("Consider tailoring keywords more tightly to each target job description.")

    # Extract sample lines that look like bullets for rewrite suggestions
    bullet_candidates = [
        line.lstrip("-•*▪◦‣ ").strip()
        for line in resume_text.splitlines()
        if re.match(r"^\s*[-•*▪◦‣]\s+\S+", line)
    ][:3]

    improved_bullets = []
    for b in bullet_candidates:
        improved_bullets.append({
            "original": b,
            "improved": f"Spearheaded {b[0].lower() + b[1:] if len(b) > 1 else b}, resulting in [X%] improvement in efficiency or [N] measurable outcomes.",
            "reason": "Starts with a stronger action verb and leaves a placeholder for measurable impact without inventing metrics.",
        })

    if not improved_bullets:
        improved_bullets.append({
            "original": "General responsibility statement",
            "improved": "Developed and maintained [system/feature] using [actual tools from resume], improving [process/metric] by [X%].",
            "reason": "Use Action Verb + Context + Measurable Outcome structure.",
        })

    recommended_to_learn = [
        kw.upper() if kw in {"sql", "aws", "ci/cd"} else kw.title()
        for kw in ats_result.get("suggested_keywords", [])[:5]
    ]

    return {
        "candidate_summary": (
            f"Resume for {metadata.get('candidate_name', 'Candidate')} "
            f"({metadata.get('word_count', 0)} words, {len(sections)} sections detected). "
            + (f"Note: Running in local heuristic mode ({reason})." if reason else "Running in local heuristic mode (configure GEMINI_API_KEY for deep AI reasoning).")
        ),
        "technical_skills": tech_skills[:20],
        "soft_skills": soft_skills[:12],
        "evaluation": {
            "education": {
                "status": "Detected" if "Education" in sections else "Not Clearly Detected",
                "feedback": (
                    "Education section is present. Ensure degree, institution, and graduation year/relevant coursework are clearly formatted."
                    if "Education" in sections
                    else "Add a clearly labeled Education section with degree, institution, and dates."
                ),
            },
            "projects": {
                "status": "Detected" if "Projects" in sections else "Not Clearly Detected",
                "feedback": (
                    "Projects section found. Emphasize problem solved, tech stack used, and measurable outcome."
                    if "Projects" in sections
                    else "Consider adding 2–3 relevant technical or domain projects with tech stack and impact."
                ),
            },
            "work_experience": {
                "status": "Detected" if "Experience" in sections else "Not Clearly Detected",
                "feedback": (
                    f"Experience section detected with {metrics_count} quantifiable metric(s). Lead each bullet with a strong action verb."
                    if "Experience" in sections
                    else "Add a clear Work Experience (or Internships) section with reverse-chronological roles."
                ),
            },
        },
        "strengths": strengths,
        "weaknesses": weaknesses,
        "improvements": {
            "bullet_rewrites": improved_bullets,
            "project_suggestions": [
                "Structure each project as: Problem/Goal -> Tech Stack -> Your Contribution -> Measurable Result ([X%] or [N users]).",
                "Include live demo or GitHub repository links where applicable.",
            ],
            "grammar_and_clarity": [
                "Use consistent past tense for previous roles and present tense for current roles.",
                "Keep bullet points concise (1–2 lines) and remove first-person pronouns ('I', 'my').",
            ],
            "recommended_skills_to_learn": recommended_to_learn,
        },
        "ats_keywords_to_consider": ats_result.get("suggested_keywords", []),
    }


def analyze_resume_with_ai(
    resume_text: str,
    metadata: Dict[str, Any],
    ats_result: Dict[str, Any],
    api_key: Optional[str] = None,
    model_name: Optional[str] = None,
) -> Tuple[Dict[str, Any], str]:
    """Analyze resume with Gemini API; falls back cleanly if unavailable."""
    client = _get_client(api_key)
    if not client:
        return (
            _heuristic_resume_analysis(resume_text, metadata, ats_result, "No Gemini API key configured"),
            "heuristic_fallback",
        )

    prompt = f"""
You are SmartResume AI, an expert technical recruiter, career coach, and ATS specialist.
{STRICT_GROUNDING_INSTRUCTION}

Analyze the following resume and return ONLY valid JSON matching this exact schema:
{{
  "candidate_summary": "2-3 sentence objective summary of the candidate's actual background",
  "technical_skills": ["skill1", "skill2"],
  "soft_skills": ["skill1", "skill2"],
  "evaluation": {{
    "education": {{"status": "Strong | Good | Needs Improvement | Missing", "feedback": "..."}},
    "projects": {{"status": "Strong | Good | Needs Improvement | Missing", "feedback": "..."}},
    "work_experience": {{"status": "Strong | Good | Needs Improvement | Missing", "feedback": "..."}}
  }},
  "strengths": ["...", "..."],
  "weaknesses": ["...", "..."],
  "improvements": {{
    "bullet_rewrites": [
      {{
        "original": "exact or closely quoted weak bullet from resume",
        "improved": "stronger rewrite using ONLY real facts + [X%] placeholders if metrics missing",
        "reason": "why this is stronger"
      }}
    ],
    "project_suggestions": ["specific suggestion based on their projects"],
    "grammar_and_clarity": ["specific grammar or phrasing improvement"],
    "recommended_skills_to_learn": ["skill to learn next based on their career trajectory"]
  }},
  "ats_keywords_to_consider": ["relevant keyword missing from resume"]
}}

Pre-computed Estimated ATS Score: {ats_result.get('estimated_ats_score')}/100
Detected Sections: {ats_result.get('sections_present')}
Missing Sections: {ats_result.get('missing_sections')}

RESUME TEXT:
\"\"\"
{resume_text[:16000]}
\"\"\"
"""
    try:
        response = client.models.generate_content(
            model=model_name or settings.GEMINI_MODEL,
            contents=prompt,
            config=types.GenerateContentConfig(
                temperature=0.2,
                response_mime_type="application/json",
            ),
        )
        data = _parse_json_response(response.text)
        return data, "gemini_ai"
    except Exception as exc:
        return (
            _heuristic_resume_analysis(resume_text, metadata, ats_result, f"Gemini fallback: {str(exc)[:120]}"),
            "heuristic_fallback",
        )


def _heuristic_job_match(
    resume_text: str,
    job_title: str,
    company: str,
    job_description: str,
    reason: Optional[str] = None,
) -> Dict[str, Any]:
    """Deterministic keyword & skill overlap matcher when Gemini is unavailable."""
    res_lower = resume_text.lower()
    jd_lower = job_description.lower()

    jd_keywords = [
        kw for kw in COMMON_TECH_KEYWORDS
        if re.search(rf"\b{re.escape(kw)}\b", jd_lower)
    ]

    # Also extract significant capitalized/domain terms from JD if few tech keywords
    extra_terms = sorted({
        w.lower() for w in re.findall(r"\b[A-Za-z][A-Za-z0-9+#.\-]{2,}\b", job_description)
        if w.lower() not in {
            "the", "and", "for", "with", "that", "this", "you", "are", "will", "have",
            "from", "our", "your", "work", "team", "role", "experience", "skills",
            "ability", "strong", "years", "required", "preferred", "including",
        }
    })

    target_terms = jd_keywords if len(jd_keywords) >= 4 else (jd_keywords + extra_terms[:18])
    target_terms = list(dict.fromkeys(target_terms))

    matched = [t for t in target_terms if re.search(rf"\b{re.escape(t)}\b", res_lower)]
    missing = [t for t in target_terms if t not in matched]

    if target_terms:
        ratio = len(matched) / len(target_terms)
        score = int(round(min(96, max(18, ratio * 100))))
    else:
        score = 50

    role_label = f"{job_title} at {company}".strip(" at") or "the target role"
    return {
        "match_percentage": score,
        "matched_skills": matched[:20],
        "missing_skills": missing[:15],
        "matched_keywords": matched[:20],
        "missing_keywords": missing[:15],
        "alignment_summary": (
            f"Estimated {score}% keyword/skill alignment with {role_label}. "
            f"Matched {len(matched)} of {len(target_terms)} identified job requirements."
            + (f" ({reason})" if reason else "")
        ),
        "tailored_recommendations": [
            f"Incorporate missing relevant terms naturally where you have real experience: {', '.join(missing[:6]) or 'None'}.",
            "Mirror the exact terminology used in the job description for skills you already possess.",
            "Reorder your top bullet points in Experience/Projects to highlight the most relevant achievements first.",
        ],
    }


def match_job_with_ai(
    resume_text: str,
    job_title: str,
    company: str,
    job_description: str,
    api_key: Optional[str] = None,
    model_name: Optional[str] = None,
) -> Tuple[Dict[str, Any], str]:
    """Compare resume against a job description using Gemini API with fallback."""
    client = _get_client(api_key)
    if not client:
        return (
            _heuristic_job_match(resume_text, job_title, company, job_description, "Local heuristic mode"),
            "heuristic_fallback",
        )

    prompt = f"""
You are SmartResume AI, an expert recruiter and ATS matching specialist.
{STRICT_GROUNDING_INSTRUCTION}

Compare the candidate's resume against the job description below.
Return ONLY valid JSON matching this exact schema:
{{
  "match_percentage": 0,
  "matched_skills": ["skill1", "skill2"],
  "missing_skills": ["skill1", "skill2"],
  "matched_keywords": ["kw1", "kw2"],
  "missing_keywords": ["kw1", "kw2"],
  "alignment_summary": "2-3 sentence honest assessment of fit, strengths, and gaps",
  "tailored_recommendations": [
    "actionable recommendation 1 without fabricating experience",
    "actionable recommendation 2"
  ]
}}

Target Role: {job_title or "Not specified"}
Company: {company or "Not specified"}

JOB DESCRIPTION:
\"\"\"
{job_description[:12000]}
\"\"\"

RESUME:
\"\"\"
{resume_text[:14000]}
\"\"\"
"""
    try:
        response = client.models.generate_content(
            model=model_name or settings.GEMINI_MODEL,
            contents=prompt,
            config=types.GenerateContentConfig(
                temperature=0.2,
                response_mime_type="application/json",
            ),
        )
        data = _parse_json_response(response.text)
        score = int(max(0, min(100, int(data.get("match_percentage", 0)))))
        data["match_percentage"] = score
        return data, "gemini_ai"
    except Exception as exc:
        return (
            _heuristic_job_match(resume_text, job_title, company, job_description, f"Gemini fallback: {str(exc)[:100]}"),
            "heuristic_fallback",
        )


def chat_about_resume(
    resume_text: str,
    analysis_data: Optional[Dict[str, Any]],
    ats_data: Optional[Dict[str, Any]],
    chat_history: List[Dict[str, Any]],
    user_message: str,
    job_description: Optional[str] = None,
    api_key: Optional[str] = None,
    model_name: Optional[str] = None,
) -> Tuple[str, str]:
    """Answer user questions about their resume, career path, and ATS optimization."""
    client = _get_client(api_key)
    if not client:
        # Provide helpful grounded response in fallback mode
        lower_msg = user_message.lower()
        ats_score = (ats_data or {}).get("estimated_ats_score", "N/A")
        missing_secs = (ats_data or {}).get("missing_sections", [])
        suggested_kws = (ats_data or {}).get("suggested_keywords", [])
        tech_skills = (analysis_data or {}).get("technical_skills", [])

        if "ats" in lower_msg or "score" in lower_msg:
            reply = (
                f"Your current **Estimated ATS Compatibility Score** is **{ats_score}/100** "
                f"(note: this is an estimate of structure and keyword readiness, not an actual employer ATS score).\n\n"
                f"- **Missing sections:** {', '.join(missing_secs) if missing_secs else 'None detected'}\n"
                f"- **Suggested keywords to consider (only if you have the experience):** {', '.join(suggested_kws[:6]) if suggested_kws else 'Good coverage'}\n\n"
                "Tip: Configure a `GEMINI_API_KEY` for deeper conversational career coaching."
            )
        elif "skill" in lower_msg:
            reply = (
                f"Based on your resume, I detected these technical skills: {', '.join(tech_skills[:12]) or 'None clearly parsed'}.\n\n"
                "To strengthen your profile, group skills by category (Languages, Frameworks, Tools/Cloud) and ensure every key skill appears in at least one Experience or Project bullet."
            )
        else:
            reply = (
                f"I have your resume loaded ({len(resume_text.split())} words, Estimated ATS Score: {ats_score}/100). "
                "I'm currently running in local fallback mode because no `GEMINI_API_KEY` is active. "
                "Add your Gemini API key in the top-right Settings modal (or `.env`) to unlock full conversational AI coaching, "
                "custom bullet rewrites, and personalized career Q&A!"
            )
        return reply, "heuristic_fallback"

    history_snippet = "\n".join(
        f"{msg['role'].upper()}: {msg['content']}" for msg in chat_history[-10:]
    )
    jd_block = f"\nTARGET JOB DESCRIPTION:\n{job_description[:6000]}\n" if job_description else ""

    prompt = f"""
You are SmartResume AI Assistant — a helpful, honest, and concise career coach and ATS advisor.
{STRICT_GROUNDING_INSTRUCTION}

Context:
- Estimated ATS Score: {(ats_data or {}).get('estimated_ats_score', 'N/A')}/100
- Missing Sections: {(ats_data or {}).get('missing_sections', [])}
- Detected Technical Skills: {(analysis_data or {}).get('technical_skills', [])}
{jd_block}
CANDIDATE RESUME:
\"\"\"
{resume_text[:12000]}
\"\"\"

RECENT CONVERSATION:
{history_snippet}

USER QUESTION:
{user_message}

Respond clearly using markdown bullet points where helpful. Be specific to the candidate's actual resume.
"""
    try:
        response = client.models.generate_content(
            model=model_name or settings.GEMINI_MODEL,
            contents=prompt,
            config=types.GenerateContentConfig(temperature=0.4),
        )
        return response.text.strip(), "gemini_ai"
    except Exception as exc:
        return (
            f"I encountered an issue reaching Gemini AI ({str(exc)[:120]}). "
            "Please verify your API key in Settings or try again shortly.",
            "heuristic_fallback",
        )
