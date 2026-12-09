const MATCH_API_URL =
  window.location.hostname === "127.0.0.1" && window.location.port === "3000"
    ? "http://127.0.0.1:8000/match"
    : "/match";
const MAX_RESUME_BYTES = 4 * 1024 * 1024;

const matchForm = document.querySelector("#matchForm");
const jobDescription = document.querySelector("#matchJobDescription");
const jobDescriptionError = document.querySelector("#jobDescriptionError");
const jobCharCount = document.querySelector("#matchJobCharCount");
const resumeFile = document.querySelector("#resumeFile");
const resumeFileError = document.querySelector("#resumeFileError");
const resumeDropZone = document.querySelector("#resumeDropZone");
const resumeSelection = document.querySelector("#resumeSelection");
const resumeFileName = document.querySelector("#resumeFileName");
const resumeFileSize = document.querySelector("#resumeFileSize");
const removeResumeButton = document.querySelector("#removeResumeButton");
const clearButton = document.querySelector("#clearMatchButton");
const submitButton = document.querySelector("#analyzeMatchButton");
const formError = document.querySelector("#formError");
const emptyState = document.querySelector("#emptyState");
const loadingState = document.querySelector("#loadingState");
const errorState = document.querySelector("#errorState");
const errorMessage = document.querySelector("#errorMessage");
const matchResultsState = document.querySelector("#matchResultsState");
const matchScore = document.querySelector("#matchScore");
const matchSummary = document.querySelector("#matchSummary");
const truncationNotice = document.querySelector("#truncationNotice");
const matchedSkillsList = document.querySelector("#matchedSkillsList");
const gapSkillsList = document.querySelector("#gapSkillsList");
const matchRewriteList = document.querySelector("#matchRewriteList");

function escapeHtml(value) {
  return String(value)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#039;");
}

function showState(state) {
  emptyState.classList.toggle("hidden", state !== "empty");
  loadingState.classList.toggle("hidden", state !== "loading");
  errorState.classList.toggle("hidden", state !== "error");
  matchResultsState.classList.toggle("hidden", state !== "results");
}

function formatBytes(bytes) {
  if (bytes < 1024) return `${bytes} bytes`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

function setJobError(message) {
  jobDescriptionError.textContent = message;
  jobDescriptionError.hidden = !message;
  jobDescription.classList.toggle("field-invalid", Boolean(message));
  jobDescription.setAttribute("aria-invalid", message ? "true" : "false");
}

function setResumeError(message) {
  resumeFileError.textContent = message;
  resumeFileError.hidden = !message;
  resumeFile.setAttribute("aria-invalid", message ? "true" : "false");
}

function setFormError(message) {
  formError.textContent = message;
  formError.classList.toggle("hidden", !message);
}

function clearResume() {
  resumeFile.value = "";
  resumeSelection.classList.add("hidden");
  resumeSelection.classList.remove("flex");
  setResumeError("");
}

function selectResume(file) {
  setResumeError("");
  if (!file) {
    clearResume();
    return;
  }

  const name = file.name.toLowerCase();
  if (!name.endsWith(".pdf") && !name.endsWith(".docx")) {
    clearResume();
    setResumeError("Choose a PDF or DOCX resume.");
    showState("empty");
    return;
  }
  if (file.size > MAX_RESUME_BYTES) {
    clearResume();
    setResumeError("The resume must be 4 MB or smaller.");
    showState("empty");
    return;
  }

  resumeFileName.textContent = file.name;
  resumeFileSize.textContent = formatBytes(file.size);
  resumeSelection.classList.remove("hidden");
  resumeSelection.classList.add("flex");
}

function extractServerError(response, data) {
  const detail = typeof data?.detail === "string"
    ? data.detail
    : "Please check the form and try again.";

  if (response.status === 400) {
    return `The resume or job description could not be processed. ${detail}`;
  }
  if (response.status === 413) {
    return "The upload is too large. Choose a resume smaller than 4 MB.";
  }
  if (response.status === 422) {
    return `The input is invalid. ${detail}`;
  }
  if (response.status === 429) {
    return "Too many requests. Wait a minute and try again.";
  }
  if (response.status === 500) {
    return "The server encountered an error. Please try again.";
  }
  return detail;
}

function renderMatchResults(data) {
  matchScore.textContent = `${data.match_score}%`;
  matchSummary.textContent = data.match_summary;
  const truncatedFields = Array.isArray(data.truncated_fields)
    ? data.truncated_fields
    : [];
  if (data.input_truncated) {
    const fieldNames = truncatedFields.map((field) =>
      field === "resume_text" ? "resume" : "job description"
    );
    truncationNotice.textContent =
      `Notice: the ${fieldNames.join(" and ")} text was shortened to 12,000 characters for the Groq analysis.`;
    truncationNotice.classList.remove("hidden");
  } else {
    truncationNotice.textContent = "";
    truncationNotice.classList.add("hidden");
  }

  matchedSkillsList.innerHTML = data.matched_skills.map((item) => `
    <article class="rounded-xl border border-slate-200 bg-surface p-5">
      <p class="font-bold">${escapeHtml(item.skill)}</p>
      <p class="mt-2 text-sm text-slate-600">Job: ${escapeHtml(item.job_evidence)}</p>
      <p class="mt-2 text-sm text-slate-800">Resume: ${escapeHtml(item.resume_evidence)}</p>
    </article>
  `).join("");

  const gaps = [
    ...data.weak_skills.map((item) => ({ ...item, type: "Weak" })),
    ...data.missing_skills.map((item) => ({ ...item, type: "Missing" })),
  ];
  gapSkillsList.innerHTML = gaps.length
    ? gaps.map((item) => `
      <article class="rounded-lg border border-slate-200 p-3">
        <div class="flex items-center justify-between gap-3">
          <p class="font-semibold">${escapeHtml(item.skill)}</p>
          <span class="text-xs font-bold text-amber-700">${item.type}</span>
        </div>
        <p class="mt-2 text-sm text-slate-600">${escapeHtml(item.issue || item.why_it_matters)}</p>
        <p class="mt-2 text-sm">${escapeHtml(item.suggestion)}</p>
      </article>
    `).join("")
    : "<p class=\"text-sm text-slate-600\">No major weak or missing top skills found.</p>";

  matchRewriteList.innerHTML = data.resume_rewrites.map((rewrite) => `
    <li class="text-sm text-slate-700">${escapeHtml(rewrite)}</li>
  `).join("");
  showState("results");
}

async function submitMatch(event) {
  event.preventDefault();
  setFormError("");
  setJobError("");
  setResumeError("");

  const job = jobDescription.value.trim();
  if (!job) {
    setJobError("Paste a job description.");
    jobDescription.focus();
    showState("error");
    errorMessage.textContent = "Paste a job description before comparing your resume.";
    return;
  }
  if (job.length < 40) {
    setJobError("Add a longer job description (at least 40 characters).");
    jobDescription.focus();
    showState("error");
    errorMessage.textContent = "Add a longer job description so the match analysis has enough context.";
    return;
  }
  if (!resumeFile.files.length) {
    setResumeError("Choose a PDF or DOCX resume.");
    resumeFile.focus();
    showState("error");
    errorMessage.textContent = "Attach a resume before comparing.";
    return;
  }

  const file = resumeFile.files[0];
  if (!file.name.toLowerCase().endsWith(".pdf") && !file.name.toLowerCase().endsWith(".docx")) {
    setResumeError("Choose a PDF or DOCX resume.");
    showState("error");
    errorMessage.textContent = "The resume must be a PDF or DOCX file.";
    return;
  }
  if (file.size > MAX_RESUME_BYTES) {
    setResumeError("The resume must be 4 MB or smaller.");
    showState("error");
    errorMessage.textContent = "The resume is too large. Choose a file smaller than 4 MB.";
    return;
  }

  submitButton.disabled = true;
  submitButton.textContent = "Comparing...";
  showState("loading");

  try {
    const formData = new FormData();
    formData.append("job_description", job);
    formData.append("resume", file);
    const response = await fetch(MATCH_API_URL, {
      method: "POST",
      body: formData,
    });
    const data = await response.json();
    if (!response.ok) {
      throw new Error(extractServerError(response, data));
    }
    renderMatchResults(data);
  } catch (error) {
    showState("error");
    errorMessage.textContent = error.message === "Failed to fetch"
      ? "Could not reach the server. Please try again."
      : error.message;
  } finally {
    submitButton.disabled = false;
    submitButton.textContent = "Compare resume";
  }
}

jobDescription.addEventListener("input", () => {
  jobCharCount.textContent = `${jobDescription.value.length.toLocaleString()} characters`;
  if (jobDescription.value.trim()) setJobError("");
});

resumeFile.addEventListener("change", () => selectResume(resumeFile.files[0]));
removeResumeButton.addEventListener("click", clearResume);

resumeDropZone.addEventListener("dragover", (event) => {
  event.preventDefault();
  resumeDropZone.classList.add("drag-over");
});
resumeDropZone.addEventListener("dragleave", () => resumeDropZone.classList.remove("drag-over"));
resumeDropZone.addEventListener("drop", (event) => {
  event.preventDefault();
  resumeDropZone.classList.remove("drag-over");
  if (!event.dataTransfer.files.length) return;
  const transfer = new DataTransfer();
  transfer.items.add(event.dataTransfer.files[0]);
  resumeFile.files = transfer.files;
  selectResume(resumeFile.files[0]);
});

clearButton.addEventListener("click", () => {
  jobDescription.value = "";
  jobCharCount.textContent = "0 characters";
  clearResume();
  setJobError("");
  setFormError("");
  showState("empty");
  jobDescription.focus();
});

matchForm.addEventListener("submit", submitMatch);
