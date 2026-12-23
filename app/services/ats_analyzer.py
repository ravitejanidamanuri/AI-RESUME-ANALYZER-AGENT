"""Deterministic ATS compatibility checker and keyword analyzer."""

import re
from typing import Any, Dict, List


ACTION_VERBS = {
    "achieved", "architected", "automated", "built", "collaborated", "created",
    "decreased", "delivered", "deployed", "designed", "developed", "directed",
    "engineered", "enhanced", "established", "executed", "expanded", "generated",
    "implemented", "improved", "increased", "initiated", "integrated", "launched",
    "led", "managed", "mentored", "migrated", "optimized", "orchestrated",
    "reduced", "refactored", "researched", "resolved", "scaled", "spearheaded",
    "streamlined", "tested", "transformed",
}

COMMON_TECH_KEYWORDS = [
    "python", "javascript", "typescript", "java", "c++", "c#", "go", "rust", "sql",
    "react", "next.js", "vue", "angular", "html", "css", "tailwind",
    "fastapi", "django", "flask", "node.js", "express", "spring boot",
    "postgresql", "mysql", "mongodb", "redis", "sqlite",
    "aws", "gcp", "azure", "docker", "kubernetes", "ci/cd", "git", "github",
    "linux", "rest api", "graphql", "microservices",
    "machine learning", "deep learning", "nlp", "llm", "gemini", "pytorch", "tensorflow",
    "pandas", "numpy", "scikit-learn", "data analysis", "tableau", "power bi",
    "agile", "scrum", "unit testing", "pytest",
]

CORE_SECTIONS = ["Summary / Objective", "Experience", "Education", "Skills", "Projects"]

METRIC_RE = re.compile(r"\b\d+(?:\.\d+)?%|\$\d[\d,]*(?:\.\d+)?[kKmMbB]?|\b\d+\+?\s*(?:users|customers|clients|projects|engineers|requests|ms|seconds|hours|days|x)\b", re.I)


def evaluate_ats_compatibility(text: str, metadata: Dict[str, Any]) -> Dict[str, Any]:
    """
    Compute an estimated ATS compatibility score (0-100) with transparent breakdown.
    Note: This is an estimated compatibility check, not an actual employer ATS score.
    """
    lower_text = text.lower()
    words = text.split()
    word_count = len(words)
    sections_present: List[str] = metadata.get("sections_detected", [])
    missing_sections = [sec for sec in CORE_SECTIONS if sec not in sections_present]

    # 1. Contact & Header Completeness (20 pts)
    contact_score = 0
    has_email = bool(metadata.get("emails"))
    has_phone = bool(metadata.get("phones"))
    has_link = bool(metadata.get("links"))
    has_name = bool(metadata.get("candidate_name") and metadata.get("candidate_name") != "Candidate")

    if has_name:
        contact_score += 4
    if has_email:
        contact_score += 6
    if has_phone:
        contact_score += 5
    if has_link:
        contact_score += 5

    # 2. Core Section Structure (25 pts)
    section_score = 0
    if "Experience" in sections_present:
        section_score += 8
    if "Skills" in sections_present:
        section_score += 6
    if "Education" in sections_present:
        section_score += 5
    if "Summary / Objective" in sections_present:
        section_score += 3
    if "Projects" in sections_present:
        section_score += 3

    # 3. Formatting & Readability (20 pts)
    formatting_score = 0
    formatting_checks: List[Dict[str, str]] = []

    if 300 <= word_count <= 950:
        formatting_score += 8
        formatting_checks.append({
            "check": "Resume Length",
            "status": "pass",
            "detail": f"{word_count} words (ideal 300–950 words for 1–2 pages).",
        })
    elif 180 <= word_count < 300 or 950 < word_count <= 1300:
        formatting_score += 5
        formatting_checks.append({
            "check": "Resume Length",
            "status": "warn",
            "detail": f"{word_count} words. Aim for 300–950 words for optimal recruiter and ATS scan.",
        })
    else:
        formatting_score += 2
        formatting_checks.append({
            "check": "Resume Length",
            "status": "fail",
            "detail": f"{word_count} words is outside the typical 300–950 word target.",
        })

    bullet_count = metadata.get("bullet_count", 0)
    if bullet_count >= 6:
        formatting_score += 7
        formatting_checks.append({
            "check": "Bullet Point Usage",
            "status": "pass",
            "detail": f"Detected {bullet_count} structured bullet points.",
        })
    elif bullet_count >= 2:
        formatting_score += 4
        formatting_checks.append({
            "check": "Bullet Point Usage",
            "status": "warn",
            "detail": f"Only {bullet_count} bullet points detected; use concise bullets under each role/project.",
        })
    else:
        formatting_score += 1
        formatting_checks.append({
            "check": "Bullet Point Usage",
            "status": "fail",
            "detail": "Few or no standard bullet points detected; dense paragraphs hurt ATS readability.",
        })

    # Check for weird replacement characters or excessive non-ASCII symbols
    bad_chars = len(re.findall(r"[\ufffd□■◆◇]", text))
    if bad_chars == 0:
        formatting_score += 5
        formatting_checks.append({
            "check": "Text Extractability",
            "status": "pass",
            "detail": "Clean machine-readable text with no encoding artifacts.",
        })
    else:
        formatting_score += 2
        formatting_checks.append({
            "check": "Text Extractability",
            "status": "warn",
            "detail": f"Found {bad_chars} unusual symbol(s) that some legacy ATS parsers may misread.",
        })

    formatting_checks.append({
        "check": "Contact Information",
        "status": "pass" if (has_email and has_phone) else "warn",
        "detail": (
            "Email and phone detected."
            if (has_email and has_phone)
            else "Missing email or phone number in extracted header."
        ),
    })

    # 4. Impact & Action Verbs (20 pts)
    found_verbs = sorted({v for v in ACTION_VERBS if re.search(rf"\b{re.escape(v)}\b", lower_text)})
    metrics_found = METRIC_RE.findall(text)

    verb_pts = min(10, len(found_verbs) * 2)
    metric_pts = min(10, len(metrics_found) * 2)
    impact_score = verb_pts + metric_pts

    # 5. Keyword & Skill Density (15 pts)
    found_keywords = [kw for kw in COMMON_TECH_KEYWORDS if re.search(rf"\b{re.escape(kw)}\b", lower_text)]
    keyword_score = min(15, len(found_keywords) * 2)

    total_score = max(0, min(100, contact_score + section_score + formatting_score + impact_score + keyword_score))

    if total_score >= 82:
        score_label = "Strong"
    elif total_score >= 65:
        score_label = "Good"
    elif total_score >= 45:
        score_label = "Needs Improvement"
    else:
        score_label = "Weak"

    # Suggest relevant keywords not currently present (broadly useful engineering/tech/product keywords)
    priority_suggestions = [
        "python", "sql", "git", "rest api", "docker", "aws", "ci/cd",
        "unit testing", "agile", "typescript", "react", "fastapi", "postgresql",
    ]
    suggested_keywords = [kw for kw in priority_suggestions if kw not in found_keywords][:8]

    return {
        "estimated_ats_score": total_score,
        "score_label": score_label,
        "disclaimer": (
            "Estimated ATS Compatibility Score: This score evaluates general resume structure, "
            "extractability, section completeness, and keyword density. It is NOT an official "
            "score from any employer's specific ATS (e.g., Workday, Greenhouse, Lever) and varies by job."
        ),
        "breakdown": [
            {
                "category": "Contact & Header",
                "score": contact_score,
                "max_score": 20,
                "summary": f"Name: {'Yes' if has_name else 'Unclear'}, Email: {'Yes' if has_email else 'No'}, Phone: {'Yes' if has_phone else 'No'}, Links: {len(metadata.get('links', []))}",
            },
            {
                "category": "Section Structure",
                "score": section_score,
                "max_score": 25,
                "summary": f"{len(sections_present)} standard sections detected; {len(missing_sections)} core section(s) missing.",
            },
            {
                "category": "Formatting & Readability",
                "score": formatting_score,
                "max_score": 20,
                "summary": f"{word_count} words, {bullet_count} bullet points.",
            },
            {
                "category": "Impact & Action Verbs",
                "score": impact_score,
                "max_score": 20,
                "summary": f"{len(found_verbs)} strong action verbs and {len(metrics_found)} quantifiable metric(s) found.",
            },
            {
                "category": "Keyword Coverage",
                "score": keyword_score,
                "max_score": 15,
                "summary": f"{len(found_keywords)} recognizable technical/industry keywords detected.",
            },
        ],
        "sections_present": sections_present,
        "missing_sections": missing_sections,
        "formatting_checks": formatting_checks,
        "action_verbs_found": found_verbs[:15],
        "metrics_count": len(metrics_found),
        "detected_keywords": found_keywords,
        "suggested_keywords": suggested_keywords,
    }
