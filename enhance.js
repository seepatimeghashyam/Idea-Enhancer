(function () {
  const idea = sessionStorage.getItem("ie_idea");
  const evidenceText = sessionStorage.getItem("ie_evidence") || "[]";
  const ideaLabel = document.getElementById("enhance-idea");
  const modelSelect = document.getElementById("model-select");
  const button = document.getElementById("enhance-button");
  const status = document.getElementById("usage-status");
  const usageGrid = document.getElementById("usage-grid");
  const error = document.getElementById("enhance-error");
  const analysis = document.getElementById("analysis");
  let evidence = [];

  if (!idea) {
    window.location.replace("./index.html");
    return;
  }
  ideaLabel.textContent = "Idea: " + idea;

  try {
    const parsed = JSON.parse(evidenceText);
    if (!Array.isArray(parsed)) throw new Error("Invalid evidence list.");
    evidence = parsed;
  } catch (_) {
    window.IdeaEnhancer.showNotice(error, "The research evidence could not be loaded. Return to results and try again.", "error");
  }

  function renderUsage(counts) {
    usageGrid.replaceChildren();
    for (const model of Object.keys(counts || {})) {
      const item = counts[model];
      const card = document.createElement("div");
      card.className = "usage-card";
      const name = document.createElement("strong");
      name.textContent = model;
      const count = document.createElement("span");
      count.textContent = "Requests: " + item.requests + " · Answers: " + item.answers + " · Failures: " + item.failures;
      card.append(name, count);
      usageGrid.appendChild(card);
    }
  }

  async function loadModels() {
    try {
      const payload = await window.IdeaEnhancer.request("/enhance/models");
      if (!Array.isArray(payload.models) || payload.models.length === 0) {
        throw new Error("No Gemini models are configured on the server.");
      }
      modelSelect.replaceChildren();
      for (const model of payload.models) {
        const option = document.createElement("option");
        option.value = model;
        option.textContent = model;
        modelSelect.appendChild(option);
      }
      renderUsage(payload.usage_counts);
      status.textContent = "Gemini models are ready. The preferred model will fall back in configured order if unavailable.";
    } catch (requestError) {
      status.textContent = "Gemini model status could not be loaded.";
      window.IdeaEnhancer.showNotice(error, requestError.message || "Check the backend configuration.", "error");
      button.disabled = true;
    }
  }

  function appendCitations(container, ids) {
    if (!Array.isArray(ids) || !ids.length) return;
    const list = document.createElement("div");
    list.className = "citation-list";
    for (const id of ids) {
      const tag = document.createElement("span");
      tag.className = "citation";
      tag.textContent = id;
      list.appendChild(tag);
    }
    container.appendChild(list);
  }

  function renderAnalysis(result) {
    document.getElementById("overlap-summary").textContent = result.overlap_summary || "No summary was returned.";
    document.getElementById("model-used").textContent = result.model_used
      ? "Answered by " + result.model_used
      : "Gemini returned an answer.";

    const facetGrid = document.getElementById("facet-grid");
    facetGrid.replaceChildren();
    for (const [name, facet] of Object.entries(result.facets || {})) {
      const card = document.createElement("article");
      card.className = "facet-card";
      const title = document.createElement("h3");
      title.textContent = name.replaceAll("_", " ");
      const detail = document.createElement("p");
      detail.textContent = (facet.overlap || "none") + " overlap · " + (facet.details || "No supporting details.");
      card.append(title, detail);
      appendCitations(card, facet.evidence_ids);
      facetGrid.appendChild(card);
    }

    const recommendations = document.getElementById("recommendation-list");
    recommendations.replaceChildren();
    for (const item of result.recommendations || []) {
      const card = document.createElement("li");
      card.className = "recommendation";
      const title = document.createElement("h3");
      title.textContent = item.title || "Suggestion";
      const description = document.createElement("p");
      description.textContent = item.description || "";
      const implementation = document.createElement("p");
      implementation.textContent = item.implementation ? "Possible implementation: " + item.implementation : "";
      const tradeoff = document.createElement("p");
      tradeoff.textContent = item.tradeoff ? "Trade-off: " + item.tradeoff : "";
      card.append(title, description, implementation, tradeoff);
      appendCitations(card, item.evidence_ids);
      recommendations.appendChild(card);
    }

    const evidenceList = document.getElementById("evidence-list");
    evidenceList.replaceChildren();
    for (const item of result.evidence || []) {
      const card = document.createElement("li");
      card.className = "result-card";
      const title = document.createElement("h3");
      title.textContent = item.title || item.id;
      const source = document.createElement("p");
      source.className = "result-meta";
      source.textContent = item.source || "Source not specified";
      card.append(title, source);
      if (item.url && /^https:\/\//i.test(item.url)) {
        const link = document.createElement("a");
        link.className = "result-link";
        link.href = item.url;
        link.target = "_blank";
        link.rel = "noopener noreferrer";
        link.textContent = "Open source ↗";
        card.appendChild(link);
      }
      evidenceList.appendChild(card);
    }
    analysis.classList.remove("hidden");
  }

  button.addEventListener("click", async function () {
    error.hidden = true;
    button.disabled = true;
    button.textContent = "Gemini is analyzing…";
    status.textContent = "Sending the selected idea and retrieved evidence to Gemini.";
    try {
      const result = await window.IdeaEnhancer.request("/enhance", {
        body: {
          idea: idea,
          evidence: evidence,
          model: modelSelect.value || null
        },
        timeoutMs: 145000
      });
      renderAnalysis(result);
      if (result.usage_counts) renderUsage(result.usage_counts);
      status.textContent = "Analysis complete. Verify evidence and follow the source links.";
    } catch (requestError) {
      status.textContent = "Gemini could not complete the analysis.";
      window.IdeaEnhancer.showNotice(error, requestError.message || "Check your Gemini key and model configuration.", "error");
      try {
        const latest = await window.IdeaEnhancer.request("/enhance/models");
        renderUsage(latest.usage_counts);
      } catch (_) {
        status.textContent = "Gemini failed and current usage counts could not be refreshed.";
      }
    } finally {
      button.disabled = false;
      button.textContent = "Analyze this idea";
    }
  });

  void loadModels();
})();
