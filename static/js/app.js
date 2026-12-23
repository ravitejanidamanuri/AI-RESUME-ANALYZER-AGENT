/* SmartResume AI – Frontend Application */

const state = {
  activeView: "landing",
  resume: null,
  analysis: null,
  jobMatch: null,
  chatHistory: [],
  health: null,
};

const WORKSPACE_VIEWS = new Set(["dashboard", "ats", "job-match", "improvements", "chat"]);

const SAMPLE_JD = `Senior Backend Python Engineer
We are looking for a Backend Engineer to build scalable APIs and AI-powered microservices.
Requirements:
- 3+ years of experience with Python and modern web frameworks (FastAPI, Django, or Flask)
- Strong proficiency in SQL, PostgreSQL, and database schema design
- Experience building and documenting REST APIs
- Familiarity with Docker, CI/CD pipelines, Git, and cloud platforms (AWS or GCP)
- Experience writing automated unit and integration tests (pytest)
- Bonus: Experience with LLM / Gemini APIs, Redis, and Agile/Scrum teams`;

function escapeHtml(str) {
  return String(str ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

async function apiFetch(url, options = {}) {
  const res = await fetch(url, options);
  const contentType = res.headers.get("content-type") || "";
  const data = contentType.includes("application/json") ? await res.json() : await res.text();
  if (!res.ok) {
    const msg = (data && data.detail) || (typeof data === "string" ? data : "Request failed");
    throw new Error(msg);
  }
  return data;
}

function setGauge(circleId, score) {
  const circle = document.getElementById(circleId);
  if (!circle) return;
  const clamped = Math.max(0, Math.min(100, Number(score) || 0));
  const circumference = 2 * Math.PI * 50; // 314.16
  circle.style.strokeDashoffset = circumference * (1 - clamped / 100);
  if (clamped >= 75) circle.style.stroke = "#16a34a";
  else if (clamped >= 50) circle.style.stroke = "#2563eb";
  else circle.style.stroke = "#d97706";
}

function renderPills(containerId, items, pillClass = "pill-blue", emptyText = "None detected") {
  const el = document.getElementById(containerId);
  if (!el) return;
  if (!items || !items.length) {
    el.innerHTML = `<span class="pill pill-gray">${escapeHtml(emptyText)}</span>`;
    return;
  }
  el.innerHTML = items.map((item) => `<span class="pill ${pillClass}">${escapeHtml(item)}</span>`).join("");
}

function renderList(containerId, items, emptyText = "No items available.") {
  const el = document.getElementById(containerId);
  if (!el) return;
  if (!items || !items.length) {
    el.innerHTML = `<li class="muted">${escapeHtml(emptyText)}</li>`;
    return;
  }
  el.innerHTML = items.map((item) => `<li>${escapeHtml(item)}</li>`).join("");
}

function switchView(viewName) {
  state.activeView = viewName;
  document.querySelectorAll(".view").forEach((v) => v.classList.remove("active"));
  const target = document.getElementById(`view-${viewName}`);
  if (target) target.classList.add("active");

  document.querySelectorAll(".nav-btn").forEach((btn) => {
    btn.classList.toggle("active", btn.dataset.view === viewName);
  });

  document.getElementById("navLinks").classList.remove("open");

  const wsBar = document.getElementById("workspaceBar");
  const noResume = document.getElementById("noResumeNotice");
  const isWorkspace = WORKSPACE_VIEWS.has(viewName);

  if (isWorkspace && state.resume) {
    wsBar.classList.remove("hidden");
    noResume.classList.add("hidden");
  } else if (isWorkspace && !state.resume) {
    wsBar.classList.add("hidden");
    noResume.classList.remove("hidden");
  } else {
    wsBar.classList.add("hidden");
    noResume.classList.add("hidden");
  }

  if (viewName === "history") {
    loadHistory();
  }
}

async function checkHealth() {
  try {
    const data = await apiFetch("/api/health");
    state.health = data;
    const badge = document.getElementById("aiStatusBadge");
    if (data.gemini_configured) {
      badge.textContent = `Gemini AI Active`;
      badge.className = "status-pill status-ok";
    } else {
      badge.textContent = `Local Heuristic Mode`;
      badge.className = "status-pill status-warn";
    }
    document.getElementById("geminiModelInput").value = data.gemini_model || "gemini-2.5-flash";
  } catch (err) {
    console.error("Health check failed:", err);
  }
}

function renderWorkspace() {
  if (!state.resume || !state.analysis) return;

  const r = state.resume;
  const meta = r.metadata || {};
  const aRec = state.analysis;
  const ai = aRec.analysis || {};
  const ats = aRec.ats || {};

  // Workspace Context Bar
  document.getElementById("wsFileType").textContent = (r.file_type || "FILE").toUpperCase();
  document.getElementById("wsCandidateName").textContent = meta.candidate_name || "Candidate";
  document.getElementById("wsFileMeta").textContent = `${r.filename} • ${r.word_count} words • ${r.page_count} page(s)`;

  const modeBadge = document.getElementById("wsModeBadge");
  if (aRec.analysis_mode === "gemini_ai") {
    modeBadge.textContent = "Analyzed by Gemini AI";
    modeBadge.className = "pill pill-green";
  } else {
    modeBadge.textContent = "Local Heuristic Analysis";
    modeBadge.className = "pill pill-amber";
  }

  // Dashboard KPIs
  const atsScore = ats.estimated_ats_score ?? aRec.ats_score ?? 0;
  document.getElementById("dashAtsScore").textContent = atsScore;
  document.getElementById("dashAtsLabel").textContent = ats.score_label || "Evaluated";
  document.getElementById("dashAtsDisclaimer").textContent =
    ats.disclaimer || "Estimated ATS compatibility score — not an official employer ATS score.";
  setGauge("dashAtsCircle", atsScore);

  const techSkills = ai.technical_skills || [];
  const softSkills = ai.soft_skills || [];
  document.getElementById("statTechCount").textContent = techSkills.length;
  document.getElementById("statSoftCount").textContent = softSkills.length;
  document.getElementById("statMetricsCount").textContent = ats.metrics_count ?? 0;
  document.getElementById("statVerbsCount").textContent = (ats.action_verbs_found || []).length;

  // Summary & Evaluations
  document.getElementById("dashSummary").textContent = ai.candidate_summary || "No summary generated.";
  const evalObj = ai.evaluation || {};
  const evalKeys = [
    ["education", "Education"],
    ["projects", "Projects"],
    ["work_experience", "Work Experience"],
  ];
  document.getElementById("dashEvaluations").innerHTML = evalKeys
    .map(([key, label]) => {
      const item = evalObj[key] || { status: "N/A", feedback: "Not evaluated." };
      return `
        <div class="eval-item">
          <div class="eval-item-head">
            <span>${label}</span>
            <span class="pill pill-blue">${escapeHtml(item.status)}</span>
          </div>
          <p>${escapeHtml(item.feedback)}</p>
        </div>
      `;
    })
    .join("");

  renderPills("dashTechSkills", techSkills, "pill-blue", "No technical skills detected");
  renderPills("dashSoftSkills", softSkills, "pill-green", "No soft skills detected");
  renderList("dashStrengths", ai.strengths, "No strengths listed.");
  renderList("dashWeaknesses", ai.weaknesses, "No weaknesses listed.");

  // Extracted text & contact info
  const contactParts = [];
  if (meta.emails?.length) contactParts.push(`Email: ${meta.emails.join(", ")}`);
  if (meta.phones?.length) contactParts.push(`Phone: ${meta.phones.join(", ")}`);
  if (meta.links?.length) contactParts.push(`Links: ${meta.links.length}`);
  document.getElementById("extractedContactMeta").textContent = contactParts.join(" | ") || "No contact details extracted";
  document.getElementById("extractedTextPreview").textContent = r.extracted_text || "";

  // ATS Checker View
  document.getElementById("atsFullDisclaimer").textContent =
    ats.disclaimer || "Estimated ATS compatibility score only.";
  document.getElementById("atsBreakdownList").innerHTML = (ats.breakdown || [])
    .map((b) => {
      const pct = b.max_score ? Math.round((b.score / b.max_score) * 100) : 0;
      return `
        <div class="breakdown-item">
          <div class="row-top">
            <span>${escapeHtml(b.category)}</span>
            <span>${b.score}/${b.max_score}</span>
          </div>
          <div class="progress-track">
            <div class="progress-fill" style="width:${pct}%"></div>
          </div>
          <div class="muted">${escapeHtml(b.summary)}</div>
        </div>
      `;
    })
    .join("");

  document.getElementById("atsFormattingChecks").innerHTML = (ats.formatting_checks || [])
    .map((chk) => {
      const badgeCls = chk.status === "pass" ? "pill-green" : chk.status === "warn" ? "pill-amber" : "pill-red";
      return `
        <div class="check-row">
          <div>
            <strong>${escapeHtml(chk.check)}</strong>
            <div class="muted">${escapeHtml(chk.detail)}</div>
          </div>
          <span class="pill ${badgeCls}">${escapeHtml(chk.status.toUpperCase())}</span>
        </div>
      `;
    })
    .join("");

  renderPills("atsPresentSections", ats.sections_present, "pill-green", "None");
  renderPills("atsMissingSections", ats.missing_sections, "pill-red", "None missing");
  renderPills("atsSuggestedKeywords", ats.suggested_keywords, "pill-amber", "Strong keyword coverage");

  // Improvements View
  const imp = ai.improvements || {};
  const rewrites = imp.bullet_rewrites || [];
  document.getElementById("bulletRewritesList").innerHTML = rewrites.length
    ? rewrites
        .map(
          (rw) => `
          <div class="rewrite-card">
            <div class="rewrite-orig"><strong>Original:</strong> ${escapeHtml(rw.original)}</div>
            <div class="rewrite-new"><strong>Suggested:</strong> ${escapeHtml(rw.improved)}</div>
            <div class="rewrite-reason"><strong>Why:</strong> ${escapeHtml(rw.reason)}</div>
          </div>
        `
        )
        .join("")
    : `<p class="muted">No bullet rewrite suggestions available.</p>`;

  renderList("projectSuggestionsList", imp.project_suggestions, "No project suggestions.");
  renderList("grammarTipsList", imp.grammar_and_clarity, "No grammar tips.");
  renderPills("recommendedSkillsList", imp.recommended_skills_to_learn, "pill-blue", "No additional skills suggested");

  // Job Match View
  renderJobMatch();

  // Chat View
  renderChatMessages();
}

function renderJobMatch() {
  const empty = document.getElementById("jobMatchEmpty");
  const results = document.getElementById("jobMatchResults");
  if (!state.jobMatch) {
    empty.classList.remove("hidden");
    results.classList.add("hidden");
    return;
  }
  empty.classList.add("hidden");
  results.classList.remove("hidden");

  const jm = state.jobMatch;
  const details = jm.match || {};
  const score = jm.match_score ?? details.match_percentage ?? 0;

  document.getElementById("jdMatchScore").textContent = score;
  setGauge("jdMatchCircle", score);

  const titleParts = [jm.job_title, jm.company].filter(Boolean).join(" @ ");
  document.getElementById("jdRoleHeading").textContent = titleParts || "Target Job Description";
  document.getElementById("jdAlignmentSummary").textContent = details.alignment_summary || "";

  renderPills("jdMatchedSkills", details.matched_skills || details.matched_keywords, "pill-green", "None");
  renderPills("jdMissingSkills", details.missing_skills || details.missing_keywords, "pill-red", "None missing");
  renderList("jdRecommendations", details.tailored_recommendations, "No recommendations.");
}

function renderChatMessages() {
  const container = document.getElementById("chatMessages");
  if (!state.chatHistory || !state.chatHistory.length) {
    container.innerHTML = `
      <div class="chat-msg assistant">
        Hi! I've read your resume. Ask me anything about improving your estimated ATS score, tailoring bullets for a role, or planning your next career step.
      </div>
    `;
    return;
  }
  container.innerHTML = state.chatHistory
    .map((m) => `<div class="chat-msg ${escapeHtml(m.role)}">${escapeHtml(m.content)}</div>`)
    .join("");
  container.scrollTop = container.scrollHeight;
}

async function handleFileUpload(file) {
  if (!file) return;
  const errEl = document.getElementById("uploadError");
  const progEl = document.getElementById("uploadProgress");
  errEl.classList.add("hidden");
  progEl.classList.remove("hidden");

  try {
    const formData = new FormData();
    formData.append("file", file);
    const data = await apiFetch("/api/resumes/upload", {
      method: "POST",
      body: formData,
    });
    state.resume = data.resume;
    state.analysis = data.analysis;
    state.jobMatch = null;
    state.chatHistory = [];
    renderWorkspace();
    switchView("dashboard");
  } catch (err) {
    errEl.textContent = err.message;
    errEl.classList.remove("hidden");
  } finally {
    progEl.classList.add("hidden");
    document.getElementById("resumeFileInput").value = "";
  }
}

async function loadResumeById(resumeId) {
  try {
    const data = await apiFetch(`/api/resumes/${resumeId}`);
    state.resume = data.resume;
    state.analysis = data.analysis;
    state.jobMatch = data.job_match || null;
    state.chatHistory = data.chat_history || [];
    if (state.jobMatch) {
      document.getElementById("jdTitle").value = state.jobMatch.job_title || "";
      document.getElementById("jdCompany").value = state.jobMatch.company || "";
      document.getElementById("jdText").value = state.jobMatch.job_description || "";
    }
    renderWorkspace();
    switchView("dashboard");
  } catch (err) {
    alert(`Could not load resume: ${err.message}`);
  }
}

async function loadHistory() {
  const listEl = document.getElementById("historyList");
  listEl.innerHTML = `<p class="muted">Loading saved resumes...</p>`;
  try {
    const data = await apiFetch("/api/resumes");
    const items = data.resumes || [];
    if (!items.length) {
      listEl.innerHTML = `<p class="muted">No resumes uploaded yet. Upload a PDF or DOCX resume to get started.</p>`;
      return;
    }
    listEl.innerHTML = items
      .map(
        (r) => `
        <div class="history-item">
          <div>
            <strong>${escapeHtml(r.metadata?.candidate_name || "Candidate")}</strong> — ${escapeHtml(r.filename)}
            <div class="muted">${r.file_type.toUpperCase()} • ${r.word_count} words • Est. ATS: ${r.latest_ats_score ?? "N/A"}/100</div>
          </div>
          <div style="display:flex;gap:8px;">
            <button class="btn btn-primary btn-sm" onclick="loadResumeById(${r.id})">Open</button>
            <button class="btn btn-danger btn-sm" onclick="deleteResumeById(${r.id})">Delete</button>
          </div>
        </div>
      `
      )
      .join("");
  } catch (err) {
    listEl.innerHTML = `<div class="alert alert-error">${escapeHtml(err.message)}</div>`;
  }
}

async function deleteResumeById(resumeId) {
  if (!confirm("Delete this resume and all its analysis history?")) return;
  try {
    await apiFetch(`/api/resumes/${resumeId}`, { method: "DELETE" });
    if (state.resume && state.resume.id === resumeId) {
      state.resume = null;
      state.analysis = null;
      state.jobMatch = null;
      state.chatHistory = [];
    }
    loadHistory();
  } catch (err) {
    alert(`Delete failed: ${err.message}`);
  }
}

// Expose for inline onclick handlers in History list
window.loadResumeById = loadResumeById;
window.deleteResumeById = deleteResumeById;

document.addEventListener("DOMContentLoaded", () => {
  checkHealth();

  // Navigation
  document.querySelectorAll(".nav-btn").forEach((btn) => {
    btn.addEventListener("click", () => switchView(btn.dataset.view));
  });
  document.querySelectorAll("[data-view-jump]").forEach((btn) => {
    btn.addEventListener("click", () => switchView(btn.dataset.viewJump));
  });
  document.querySelector(".brand").addEventListener("click", (e) => {
    e.preventDefault();
    switchView("landing");
  });
  document.getElementById("mobileMenuBtn").addEventListener("click", () => {
    document.getElementById("navLinks").classList.toggle("open");
  });

  // Upload handlers
  const fileInput = document.getElementById("resumeFileInput");
  const dropZone = document.getElementById("dropZone");

  document.getElementById("browseFileBtn").addEventListener("click", () => fileInput.click());
  document.getElementById("heroUploadTrigger").addEventListener("click", () => fileInput.click());
  document.getElementById("newUploadBtn").addEventListener("click", () => {
    switchView("landing");
    fileInput.click();
  });

  fileInput.addEventListener("change", (e) => {
    if (e.target.files?.[0]) handleFileUpload(e.target.files[0]);
  });

  dropZone.addEventListener("dragover", (e) => {
    e.preventDefault();
    dropZone.classList.add("dragover");
  });
  dropZone.addEventListener("dragleave", () => dropZone.classList.remove("dragover"));
  dropZone.addEventListener("drop", (e) => {
    e.preventDefault();
    dropZone.classList.remove("dragover");
    if (e.dataTransfer.files?.[0]) handleFileUpload(e.dataTransfer.files[0]);
  });

  // Re-analyze & Reports
  document.getElementById("reanalyzeBtn").addEventListener("click", async () => {
    if (!state.resume) return;
    const btn = document.getElementById("reanalyzeBtn");
    btn.disabled = true;
    btn.textContent = "Analyzing...";
    try {
      const data = await apiFetch(`/api/resumes/${state.resume.id}/analyze`, { method: "POST" });
      state.analysis = data.analysis;
      renderWorkspace();
    } catch (err) {
      alert(err.message);
    } finally {
      btn.disabled = false;
      btn.textContent = "Re-analyze";
    }
  });

  document.getElementById("downloadMdBtn").addEventListener("click", () => {
    if (!state.resume) return;
    window.location.href = `/api/resumes/${state.resume.id}/report?format=md`;
  });
  document.getElementById("downloadHtmlBtn").addEventListener("click", () => {
    if (!state.resume) return;
    window.location.href = `/api/resumes/${state.resume.id}/report?format=html`;
  });

  // Job Match
  document.getElementById("loadSampleJdBtn").addEventListener("click", () => {
    document.getElementById("jdTitle").value = "Senior Backend Python Engineer";
    document.getElementById("jdCompany").value = "CloudScale AI";
    document.getElementById("jdText").value = SAMPLE_JD;
  });

  document.getElementById("jobMatchForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    if (!state.resume) return;
    const errEl = document.getElementById("jobMatchError");
    const btn = document.getElementById("runJobMatchBtn");
    errEl.classList.add("hidden");
    btn.disabled = true;
    btn.textContent = "Matching...";

    try {
      const data = await apiFetch(`/api/resumes/${state.resume.id}/match-job`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          job_title: document.getElementById("jdTitle").value,
          company: document.getElementById("jdCompany").value,
          job_description: document.getElementById("jdText").value,
        }),
      });
      state.jobMatch = data.job_match;
      renderJobMatch();
    } catch (err) {
      errEl.textContent = err.message;
      errEl.classList.remove("hidden");
    } finally {
      btn.disabled = false;
      btn.textContent = "Compare Resume to Job";
    }
  });

  // Chat
  async function sendChat(messageText) {
    if (!state.resume || !messageText.trim()) return;
    const input = document.getElementById("chatInput");
    const btn = document.getElementById("chatSendBtn");
    input.value = "";
    btn.disabled = true;

    state.chatHistory.push({ role: "user", content: messageText.trim() });
    renderChatMessages();

    try {
      const data = await apiFetch(`/api/resumes/${state.resume.id}/chat`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          message: messageText.trim(),
          job_description: document.getElementById("jdText").value || null,
        }),
      });
      state.chatHistory = data.messages || state.chatHistory;
      renderChatMessages();
    } catch (err) {
      state.chatHistory.push({ role: "assistant", content: `Error: ${err.message}` });
      renderChatMessages();
    } finally {
      btn.disabled = false;
      input.focus();
    }
  }

  document.getElementById("chatForm").addEventListener("submit", (e) => {
    e.preventDefault();
    sendChat(document.getElementById("chatInput").value);
  });

  document.querySelectorAll(".chip-btn").forEach((chip) => {
    chip.addEventListener("click", () => sendChat(chip.dataset.prompt));
  });

  document.getElementById("clearChatBtn").addEventListener("click", async () => {
    if (!state.resume) return;
    await apiFetch(`/api/resumes/${state.resume.id}/chat`, { method: "DELETE" });
    state.chatHistory = [];
    renderChatMessages();
  });

  // Settings Modal
  const modal = document.getElementById("settingsModal");
  document.getElementById("openSettingsBtn").addEventListener("click", () => modal.classList.remove("hidden"));
  document.getElementById("closeSettingsBtn").addEventListener("click", () => modal.classList.add("hidden"));
  document.getElementById("closeSettingsBackdrop").addEventListener("click", () => modal.classList.add("hidden"));

  document.getElementById("settingsForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    const fb = document.getElementById("settingsFeedback");
    fb.textContent = "Saving...";
    try {
      await apiFetch("/api/settings/api-key", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          api_key: document.getElementById("geminiApiKeyInput").value,
          model: document.getElementById("geminiModelInput").value,
        }),
      });
      await checkHealth();
      fb.textContent = "Gemini API key activated for this session!";
      setTimeout(() => modal.classList.add("hidden"), 900);
    } catch (err) {
      fb.textContent = `Error: ${err.message}`;
    }
  });
});
