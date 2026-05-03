const API_URL = "/analyze";
const MATCH_API_URL = "/match";

const samples = {
  data: `Data Analyst Intern

Responsibilities:
- Analyze customer datasets using SQL and Python to identify trends in user behavior.
- Build dashboards in Tableau and Excel to help product and marketing teams track business metrics.
- Collaborate with product managers and engineers to improve reporting workflows.
- Communicate findings through concise written summaries and presentations.

Required Qualifications:
- Experience with SQL, Python, data analysis, and data visualization.
- Strong analytical thinking and clear communication skills.
- Ability to clean data, document findings, and present recommendations.

Preferred Qualifications:
- Familiarity with Tableau, Excel, A/B testing, business metrics, and cross-functional teamwork.`,
  backend: `Backend Engineer Intern

Responsibilities:
- Build REST APIs using Python and FastAPI for internal business workflows.
- Work with SQL databases to model data, write queries, and improve reporting reliability.
- Collaborate with frontend engineers, product managers, and QA to ship maintainable services.

Required Qualifications:
- Experience with Python, APIs, SQL, Git, and debugging production-style applications.
- Ability to document technical decisions and communicate tradeoffs clearly.

Preferred Qualifications:
- Familiarity with cloud platforms, automated testing, and performance monitoring.`,
  marketing: `Marketing Associate

Responsibilities:
- Analyze campaign performance across email, social, and paid channels.
- Build reports in Excel and dashboards to summarize conversion trends and business metrics.
- Collaborate with sales and product teams to improve positioning and customer messaging.

Required Qualifications:
- Strong written communication, data analysis, Excel, and project management skills.
- Ability to present recommendations and manage multiple deadlines.

Preferred Qualifications:
- Familiarity with A/B testing, customer research, SEO, and marketing analytics tools.`,
};

const matchSample = {
  job: `Data Analyst Intern

Responsibilities:
- Analyze customer datasets using SQL and Python to identify trends.
- Build dashboards in Tableau and communicate insights to cross-functional teams.

Required Qualifications:
- Experience with SQL, Python, Tableau, data analysis, and communication.`,
  resume: `Projects
- Built SQL reports for a class analytics project using Python and Excel.
- Analyzed a customer dataset to identify retention trends and presented findings to a student team.
- Created dashboard summaries and documented recommendations for a student project.`,
};

const decodeModeButton = document.querySelector("#decodeModeButton");
const matchModeButton = document.querySelector("#matchModeButton");
const decodeInputPanel = document.querySelector("#decodeInputPanel");
const matchInputPanel = document.querySelector("#matchInputPanel");
const textarea = document.querySelector("#jobDescription");
const charCount = document.querySelector("#charCount");
const matchJobDescription = document.querySelector("#matchJobDescription");
const resumeText = document.querySelector("#resumeText");
const matchJobCharCount = document.querySelector("#matchJobCharCount");
const resumeCharCount = document.querySelector("#resumeCharCount");
const analyzeButton = document.querySelector("#analyzeButton");
const analyzeMatchButton = document.querySelector("#analyzeMatchButton");
const topAnalyzeButton = document.querySelector("#topAnalyzeButton");
const aiDebugBadge = document.querySelector("#aiDebugBadge");
const clearButton = document.querySelector("#clearButton");
const clearMatchButton = document.querySelector("#clearMatchButton");
const sampleButton = document.querySelector("#sampleButton");
const sampleBackendButton = document.querySelector("#sampleBackendButton");
const sampleMarketingButton = document.querySelector("#sampleMarketingButton");
const sampleMatchButton = document.querySelector("#sampleMatchButton");
const emptyState = document.querySelector("#emptyState");
const loadingState = document.querySelector("#loadingState");
const errorState = document.querySelector("#errorState");
const errorMessage = document.querySelector("#errorMessage");
const resultsState = document.querySelector("#resultsState");
const matchResultsState = document.querySelector("#matchResultsState");
const liveStatus = document.querySelector("#liveStatus");
const liveDot = document.querySelector("#liveDot");
const skillCards = document.querySelector("#skillCards");
const keywordList = document.querySelector("#keywordList");
const resumeBullets = document.querySelector("#resumeBullets");
const roleFitSummary = document.querySelector("#roleFitSummary");
const roleFitScore = document.querySelector("#roleFitScore");
const scoreRing = document.querySelector("#scoreRing");
const confidenceLabel = document.querySelector("#confidenceLabel");
const matchScore = document.querySelector("#matchScore");
const matchScoreRing = document.querySelector("#matchScoreRing");
const matchSummary = document.querySelector("#matchSummary");
const matchedSkillsList = document.querySelector("#matchedSkillsList");
const gapSkillsList = document.querySelector("#gapSkillsList");
const matchRewriteList = document.querySelector("#matchRewriteList");

let currentMode = "decode";

function updateCharacterCount() {
  const count = textarea.value.length;
  charCount.textContent = `${count.toLocaleString()} ${count === 1 ? "character" : "characters"}`;
}

function setLiveStatus(label, active = false) {
  liveStatus.textContent = label;
  liveDot.classList.toggle("animate-pulse", active);
}

function updateAiDebugBadge(data) {
  if (!data || !data.analysis_source) {
    aiDebugBadge.textContent = "AI: waiting";
    aiDebugBadge.className =
      "hidden sm:inline-flex items-center rounded-full border border-outline-variant bg-white px-2.5 py-1 text-[11px] font-semibold text-on-surface-variant";
    return;
  }

  const fromGemini = data.analysis_source === "gemini";
  aiDebugBadge.textContent = fromGemini
    ? `AI: Gemini (${data.model || "model"})`
    : `AI: fallback${data.fallback_reason ? ` (${data.fallback_reason})` : ""}`;
  aiDebugBadge.className = fromGemini
    ? "hidden sm:inline-flex items-center rounded-full border border-primary-fixed bg-primary-fixed px-2.5 py-1 text-[11px] font-semibold text-on-primary-fixed-variant"
    : "hidden sm:inline-flex items-center rounded-full border border-tertiary-fixed bg-tertiary-fixed px-2.5 py-1 text-[11px] font-semibold text-on-tertiary-fixed-variant";
}

function showState(state) {
  emptyState.classList.toggle("hidden", state !== "empty");
  loadingState.classList.toggle("hidden", state !== "loading");
  errorState.classList.toggle("hidden", state !== "error");
  resultsState.classList.toggle("hidden", state !== "results");
  matchResultsState.classList.toggle("hidden", state !== "matchResults");

  if (state === "empty") setLiveStatus("Ready");
  if (state === "loading") setLiveStatus(currentMode === "match" ? "Comparing" : "Live Insights", true);
  if (state === "error") setLiveStatus("Needs input");
  if (state === "results") setLiveStatus("Decoded");
  if (state === "matchResults") setLiveStatus("Matched");
}

function setMode(mode) {
  currentMode = mode;
  const isMatch = mode === "match";
  decodeInputPanel.classList.toggle("hidden", isMatch);
  matchInputPanel.classList.toggle("hidden", !isMatch);
  decodeModeButton.classList.toggle("active", !isMatch);
  matchModeButton.classList.toggle("active", isMatch);
  topAnalyzeButton.textContent = isMatch ? "Analyze Match" : "Magic Decode";
  updateAiDebugBadge(null);
  showState("empty");
}

function escapeHtml(value) {
  return String(value)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#039;");
}

function extractErrorMessage(data, fallbackMessage) {
  if (!data) return fallbackMessage;
  if (typeof data.detail === "string") return data.detail;
  if (Array.isArray(data.detail)) {
    return data.detail.map((item) => item.msg || "Invalid input.").join(" ");
  }
  return fallbackMessage;
}

function estimateScore(data) {
  const skillCount = data.top_skills?.length || 0;
  const keywordCount = data.keywords?.length || 0;
  return Math.min(94, 68 + skillCount * 5 + Math.min(keywordCount, 12));
}

function setScore(score) {
  const circumference = 251;
  const offset = circumference - (score / 100) * circumference;
  roleFitScore.textContent = `${score}%`;
  scoreRing.style.strokeDashoffset = String(offset);
}

function setMatchScore(score) {
  const circumference = 251;
  const offset = circumference - (score / 100) * circumference;
  matchScore.textContent = `${score}%`;
  matchScoreRing.style.strokeDashoffset = String(offset);
}

function skillBadge(index) {
  const badges = [
    ["Core Skill", "bg-primary-fixed text-on-primary-fixed"],
    ["Technical Signal", "bg-surface-container-highest text-secondary"],
    ["Role Signal", "bg-tertiary-fixed text-on-tertiary-fixed"],
  ];
  return badges[index] || badges[0];
}

function renderResults(data) {
  const score = estimateScore(data);
  setScore(score);
  updateAiDebugBadge(data);
  confidenceLabel.textContent = "AI Confidence: explainable local scoring";

  roleFitSummary.innerHTML = escapeHtml(data.role_fit_summary).replace(
    /(Python|SQL|Communication|Data visualization|Data analysis|Collaboration|React|APIs|Excel|Tableau)/g,
    '<strong class="text-on-background">$1</strong>'
  );

  skillCards.innerHTML = data.top_skills
    .map((item, index) => {
      const [badge, badgeClass] = skillBadge(index);
      return `
        <article class="bg-white border border-outline-variant rounded-xl shadow-sm p-md flex flex-col gap-3 group hover:border-primary-fixed transition-colors">
          <div class="flex justify-between items-start gap-3">
            <div class="${badgeClass} px-3 py-1 rounded-full font-label-sm text-[10px] uppercase">${badge}</div>
            <span class="material-symbols-outlined text-outline-variant group-hover:text-primary transition-colors">verified</span>
          </div>
          <h4 class="font-h3 text-h3 text-on-background">${escapeHtml(item.skill)}</h4>
          <p class="font-body-sm text-body-sm text-on-surface-variant">${escapeHtml(item.why_it_matters)}</p>
          <p class="font-body-sm text-body-sm text-on-surface-variant italic">"${escapeHtml(item.evidence)}"</p>
          <div class="bg-surface-container p-sm rounded-lg border border-surface-variant mt-2">
            <span class="font-label-sm text-label-sm text-secondary block mb-1">Resume Phrasing:</span>
            <p class="font-body-sm text-body-sm text-on-surface font-medium leading-tight">${escapeHtml(item.resume_suggestion)}</p>
          </div>
        </article>
      `;
    })
    .join("");

  keywordList.innerHTML = data.keywords
    .map((keyword, index) => {
      const classes =
        index % 5 === 0
          ? "bg-tertiary-fixed text-on-tertiary-fixed-variant"
          : index % 2 === 0
            ? "bg-surface-container-highest text-secondary"
            : "bg-primary-fixed text-on-primary-fixed-variant";
      return `<span class="px-3 py-1.5 ${classes} rounded-full font-label-sm">${escapeHtml(keyword)}</span>`;
    })
    .join("");

  resumeBullets.innerHTML = data.resume_bullets
    .map(
      (bullet) => `
        <li class="flex gap-3">
          <span class="material-symbols-outlined text-primary text-sm mt-1">check_circle</span>
          <p class="font-body-sm text-body-sm text-on-surface-variant">${escapeHtml(bullet)}</p>
        </li>
      `
    )
    .join("");

  showState("results");
}

function renderMatchResults(data) {
  setMatchScore(data.match_score);
  updateAiDebugBadge(data);
  matchSummary.textContent = data.match_summary;

  matchedSkillsList.innerHTML = data.matched_skills
    .map(
      (item) => `
        <article class="bg-white border border-outline-variant rounded-xl shadow-sm p-md flex flex-col gap-3">
          <div class="flex justify-between items-start gap-3">
            <div class="bg-primary-fixed text-on-primary-fixed px-3 py-1 rounded-full font-label-sm text-[10px] uppercase">Matched</div>
            <span class="material-symbols-outlined text-primary">verified</span>
          </div>
          <h4 class="font-h3 text-h3 text-on-background">${escapeHtml(item.skill)}</h4>
          <p class="font-body-sm text-body-sm text-on-surface-variant italic">Job: "${escapeHtml(item.job_evidence)}"</p>
          <div class="bg-surface-container p-sm rounded-lg border border-surface-variant">
            <span class="font-label-sm text-label-sm text-secondary block mb-1">Resume Evidence:</span>
            <p class="font-body-sm text-body-sm text-on-surface font-medium leading-tight">${escapeHtml(item.resume_evidence)}</p>
          </div>
        </article>
      `
    )
    .join("");

  const gaps = [
    ...data.weak_skills.map((item) => ({ ...item, type: "Weak" })),
    ...data.missing_skills.map((item) => ({ ...item, type: "Missing" })),
  ];
  gapSkillsList.innerHTML = gaps.length
    ? gaps
        .map(
          (item) => `
            <article class="rounded-lg border border-surface-variant bg-surface-container p-sm">
              <div class="flex items-center justify-between gap-3 mb-2">
                <h4 class="font-label-md text-label-md text-on-background">${escapeHtml(item.skill)}</h4>
                <span class="rounded-full bg-tertiary-fixed text-on-tertiary-fixed-variant px-2 py-1 text-[10px] font-label-sm uppercase">${item.type}</span>
              </div>
              <p class="font-body-sm text-body-sm text-on-surface-variant">${escapeHtml(item.issue || item.why_it_matters)}</p>
              <p class="font-body-sm text-body-sm text-on-surface font-medium mt-2">${escapeHtml(item.suggestion)}</p>
            </article>
          `
        )
        .join("")
    : `<p class="font-body-sm text-body-sm text-on-surface-variant">No major weak or missing top skills found in the local match.</p>`;

  matchRewriteList.innerHTML = data.resume_rewrites
    .map(
      (rewrite) => `
        <li class="flex gap-3">
          <span class="material-symbols-outlined text-primary text-sm mt-1">check_circle</span>
          <p class="font-body-sm text-body-sm text-on-surface-variant">${escapeHtml(rewrite)}</p>
        </li>
      `
    )
    .join("");

  showState("matchResults");
}

async function analyzeJob() {
  if (currentMode === "match") {
    analyzeMatch();
    return;
  }

  const jobDescription = textarea.value.trim();

  if (!jobDescription) {
    errorMessage.textContent = "Paste a job description before analyzing.";
    showState("error");
    return;
  }

  if (jobDescription.length < 40) {
    errorMessage.textContent = "Add a longer job description so the decoder has enough context.";
    showState("error");
    return;
  }

  analyzeButton.disabled = true;
  topAnalyzeButton.disabled = true;
  analyzeButton.innerHTML = '<span class="material-symbols-outlined filled">hourglass_top</span>Analyzing...';
  topAnalyzeButton.textContent = "Decoding...";
  showState("loading");

  try {
    const response = await fetch(API_URL, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ job_description: jobDescription }),
    });

    const data = await response.json();

    if (!response.ok) {
      throw new Error(extractErrorMessage(data, "The analyzer could not process this posting."));
    }

    renderResults(data);
  } catch (error) {
    errorMessage.textContent =
      error.message === "Failed to fetch"
        ? "Could not reach the backend. Start FastAPI on http://localhost:8000 and try again."
        : error.message;
    showState("error");
  } finally {
    analyzeButton.disabled = false;
    topAnalyzeButton.disabled = false;
    analyzeButton.innerHTML = '<span class="material-symbols-outlined filled">analytics</span>Analyze Job';
    topAnalyzeButton.textContent = "Magic Decode";
  }
}

async function analyzeMatch() {
  const jobDescription = matchJobDescription.value.trim();
  const resume = resumeText.value.trim();

  if (!jobDescription) {
    errorMessage.textContent = "Paste a job description before comparing your resume.";
    showState("error");
    return;
  }
  if (jobDescription.length < 40) {
    errorMessage.textContent = "Add a longer job description so the match analysis has enough context.";
    showState("error");
    return;
  }
  if (!resume) {
    errorMessage.textContent = "Paste resume text before analyzing a match.";
    showState("error");
    return;
  }
  if (resume.length < 80) {
    errorMessage.textContent = "Add more resume text so the match analysis has enough context.";
    showState("error");
    return;
  }

  analyzeMatchButton.disabled = true;
  topAnalyzeButton.disabled = true;
  analyzeMatchButton.innerHTML = '<span class="material-symbols-outlined filled">hourglass_top</span>Comparing...';
  topAnalyzeButton.textContent = "Comparing...";
  showState("loading");

  try {
    const response = await fetch(MATCH_API_URL, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ job_description: jobDescription, resume_text: resume }),
    });
    const data = await response.json();
    if (!response.ok) {
      throw new Error(extractErrorMessage(data, "The matcher could not compare this resume to the job."));
    }
    renderMatchResults(data);
  } catch (error) {
    errorMessage.textContent =
      error.message === "Failed to fetch"
        ? "Could not reach the backend. Start FastAPI on http://localhost:8000 and try again."
        : error.message;
    showState("error");
  } finally {
    analyzeMatchButton.disabled = false;
    topAnalyzeButton.disabled = false;
    analyzeMatchButton.innerHTML = '<span class="material-symbols-outlined filled">compare_arrows</span>Analyze Match';
    topAnalyzeButton.textContent = "Analyze Match";
  }
}

function loadSample(name) {
  textarea.value = samples[name];
  updateCharacterCount();
  showState("empty");
  textarea.focus();
}

function updateMatchCharacterCounts() {
  matchJobCharCount.textContent = `${matchJobDescription.value.length.toLocaleString()} characters`;
  resumeCharCount.textContent = `${resumeText.value.length.toLocaleString()} characters`;
}

decodeModeButton.addEventListener("click", () => setMode("decode"));
matchModeButton.addEventListener("click", () => setMode("match"));
textarea.addEventListener("input", updateCharacterCount);
matchJobDescription.addEventListener("input", updateMatchCharacterCounts);
resumeText.addEventListener("input", updateMatchCharacterCounts);
sampleButton.addEventListener("click", () => loadSample("data"));
sampleBackendButton.addEventListener("click", () => loadSample("backend"));
sampleMarketingButton.addEventListener("click", () => loadSample("marketing"));
sampleMatchButton.addEventListener("click", () => {
  matchJobDescription.value = matchSample.job;
  resumeText.value = matchSample.resume;
  updateMatchCharacterCounts();
  showState("empty");
});
clearButton.addEventListener("click", () => {
  textarea.value = "";
  updateCharacterCount();
  showState("empty");
  textarea.focus();
});
clearMatchButton.addEventListener("click", () => {
  matchJobDescription.value = "";
  resumeText.value = "";
  updateMatchCharacterCounts();
  showState("empty");
  matchJobDescription.focus();
});
analyzeButton.addEventListener("click", analyzeJob);
analyzeMatchButton.addEventListener("click", analyzeMatch);
topAnalyzeButton.addEventListener("click", analyzeJob);

updateCharacterCount();
updateMatchCharacterCounts();
setMode("decode");
