const pdfInput = document.querySelector("#pdfInput");
const dropzone = document.querySelector("#dropzone");
const uploadState = document.querySelector("#uploadState");
const documentList = document.querySelector("#documentList");
const docCount = document.querySelector("#docCount");
const questionForm = document.querySelector("#questionForm");
const question = document.querySelector("#question");
const timeline = document.querySelector("#timeline");
const answerText = document.querySelector("#answerText");
const citations = document.querySelector("#citations");
const confidence = document.querySelector("#confidence");
const traceId = document.querySelector("#traceId");
const healthText = document.querySelector("#healthText");
const mongoDot = document.querySelector("#mongoDot");

async function getJson(url, options) {
  const response = await fetch(url, options);
  const payload = await response.json();
  if (!response.ok) {
    throw new Error(payload.detail || "Request failed");
  }
  return payload;
}

async function refreshHealth() {
  try {
    const health = await getJson("/api/health");
    healthText.textContent = health.mongo ? "MongoDB trace store active" : "Local trace store active";
    mongoDot.classList.add("ok");
  } catch {
    healthText.textContent = "Service unavailable";
    mongoDot.classList.remove("ok");
  }
}

async function refreshDocuments() {
  const payload = await getJson("/api/documents");
  const docs = payload.documents || [];
  docCount.textContent = `${docs.length} ${docs.length === 1 ? "file" : "files"}`;
  documentList.innerHTML = docs
    .map(
      (doc) => `
        <article class="doc">
          <strong>${escapeHtml(doc.filename)}</strong>
          <small>${doc.pages} pages · ${doc.chunks} indexed chunks</small>
        </article>
      `,
    )
    .join("");
}

async function uploadFile(file) {
  if (!file) return;
  uploadState.textContent = "Indexing PDF into structural chunks...";
  const form = new FormData();
  form.append("file", file);
  try {
    const payload = await getJson("/api/upload", { method: "POST", body: form });
    uploadState.textContent = `${payload.document.filename} indexed with ${payload.document.chunks} chunks.`;
    await refreshDocuments();
  } catch (error) {
    uploadState.textContent = error.message;
  }
}

function renderEvents(events) {
  if (!events.length) return;
  timeline.innerHTML = events
    .map(
      (event) => `
      <div class="event ${escapeHtml(event.status)}">
        <span></span>
        <div>
          <strong>${escapeHtml(event.step)} · ${escapeHtml(event.status)}</strong>
          <p>${escapeHtml(event.detail)}</p>
        </div>
      </div>
    `,
    )
    .join("");
}

function renderAnswer(payload) {
  answerText.textContent = payload.answer;
  confidence.textContent = `${payload.confidence} confidence`;
  citations.innerHTML = payload.citations.length
    ? payload.citations
        .map(
          (item) => `
          <article class="citation">
            <strong>${escapeHtml(item.filename)} · page ${item.page} · ${Math.round(item.relevance_score * 100)}%</strong>
            <p>${escapeHtml(item.quote)}</p>
          </article>
        `,
        )
        .join("")
    : `<article class="citation"><p>No citations passed validation.</p></article>`;
}

questionForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const text = question.value.trim();
  if (!text) return;
  const button = questionForm.querySelector("button");
  button.disabled = true;
  timeline.innerHTML = "";
  answerText.textContent = "Evaluating retrieved evidence...";
  citations.innerHTML = "";
  confidence.textContent = "Checking";
  try {
    const form = new FormData();
    form.append("question", text);
    const payload = await getJson("/api/ask", { method: "POST", body: form });
    traceId.textContent = payload.trace_id;
    renderEvents(payload.events || []);
    renderAnswer(payload);
  } catch (error) {
    answerText.textContent = error.message;
    confidence.textContent = "Error";
  } finally {
    button.disabled = false;
  }
});

pdfInput.addEventListener("change", () => uploadFile(pdfInput.files[0]));

["dragenter", "dragover"].forEach((name) => {
  dropzone.addEventListener(name, (event) => {
    event.preventDefault();
    dropzone.classList.add("dragging");
  });
});

["dragleave", "drop"].forEach((name) => {
  dropzone.addEventListener(name, (event) => {
    event.preventDefault();
    dropzone.classList.remove("dragging");
  });
});

dropzone.addEventListener("drop", (event) => uploadFile(event.dataTransfer.files[0]));

function escapeHtml(value) {
  return String(value)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#039;");
}

refreshHealth();
refreshDocuments().catch(() => {});
