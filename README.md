# SmartResume AI – Resume Analyzer Agent

**SmartResume AI** is a full-stack, AI-powered SaaS web application that parses PDF and DOCX resumes, evaluates candidate skills and sections using Google's Gemini API, estimates ATS compatibility, matches resumes against job descriptions, suggests truthful improvements, and provides an interactive career chat assistant.

---

## Key Features

1. **Resume Upload & Document Parsing**
   - Drag-and-drop or browse **PDF** (`pypdf`) and **DOCX** (`python-docx`) resumes.
   - Extracts full text, contact details (email, phone, links), section headers, and word/page counts.
   - Persists uploaded resumes and analyses in **SQLite**.

2. **AI Resume Analysis (Gemini API + Safe Fallback)**
   - Identifies **technical skills** and **soft skills**.
   - Evaluates **Education**, **Projects**, and **Work Experience**.
   - Summarizes key **strengths** and **weaknesses/gaps**.
   - Strictly grounded in the uploaded resume—never fabricates experience, employers, or metrics.

3. **Estimated ATS Compatibility Checker (0–100)**
   - Transparent 5-category breakdown: Contact & Header, Section Structure, Formatting & Readability, Impact & Action Verbs, and Keyword Coverage.
   - Identifies missing core sections and suggests relevant keywords.
   - Explicitly distinguishes **Estimated ATS Compatibility** from an actual employer ATS score.

4. **Job Description Matching**
   - Paste any target job description to calculate a **Job Match Percentage**.
   - Highlights **matched skills/keywords**, **missing skills/keywords**, and **tailored recommendations**.

5. **AI Improvement Suggestions**
   - Rewrites weak bullet points using strong action verbs and `[X%]` metric placeholders (without inventing fake numbers).
   - Provides project description, grammar/clarity, and next-skill learning recommendations.

6. **Interactive AI Chat Assistant & Downloadable Reports**
   - Persistent per-resume chat assistant for resume feedback, career advice, and ATS questions.
   - Export structured reports in **Markdown (`.md`)** or **HTML (`.html`)**.

---

## Project Structure

```text
ai agent project/
├── app/
│   ├── __init__.py
│   ├── config.py                # Environment & Gemini configuration
│   ├── database.py              # SQLite schema & CRUD helpers
│   ├── main.py                  # FastAPI routes & static file serving
│   ├── models.py                # Pydantic request/response models
│   └── services/
│       ├── __init__.py
│       ├── ai_agent.py          # Gemini API integration + local heuristic fallback
│       ├── ats_analyzer.py      # Deterministic estimated ATS checker
│       └── parser.py            # PDF & DOCX text and metadata extraction
├── static/
│   ├── index.html               # SaaS landing page & interactive dashboard
│   ├── css/
│   │   └── styles.css           # Clean white & blue responsive UI
│   └── js/
│       └── app.js               # Frontend state, charts/gauges, chat, exports
├── sample_resumes/
│   ├── generate_samples.py      # Script to generate sample PDF & DOCX resumes
│   ├── Alex_Rivera_Resume.docx  # Sample DOCX resume for testing
│   ├── Alex_Rivera_Resume.pdf   # Sample PDF resume for testing
│   └── sample_job_description.txt
├── tests/
│   └── test_api.py              # Automated pytest suite
├── .env.example
├── .gitignore
├── requirements.txt
└── README.md
```

---

## Setup Instructions

### 1. Prerequisites
- Python **3.10+**
- A Google Gemini API key from [Google AI Studio](https://aistudio.google.com/) (optional—without a key, the app runs in Local Heuristic Mode; you can also add the key anytime in the UI **API Settings** modal).

### 2. Create Virtual Environment & Install Dependencies

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### 3. Configure Environment Variables

```powershell
Copy-Item .env.example .env
# Edit .env and set GEMINI_API_KEY=your_actual_key
```

### 4. Generate Sample Resumes (Optional if already present)

```powershell
python sample_resumes/generate_samples.py
```

### 5. Run the Application

```powershell
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Open your browser at **http://127.0.0.1:8000**.

---

## Running Tests

```powershell
pytest -v
```
