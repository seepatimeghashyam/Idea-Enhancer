(function () {
  const idea = sessionStorage.getItem("ie_idea");
  const queryText = document.getElementById("query-text");
  const status = document.getElementById("search-status");
  const error = document.getElementById("search-error");
  const routingNote = document.getElementById("routing-note");
  const localList = document.getElementById("local-results");
  const localEmpty = document.getElementById("local-empty");
  const localSection = document.getElementById("local-section");
  const onlineSection = document.getElementById("online-section");
  const onlineList = document.getElementById("online-results");
  const onlineEmpty = document.getElementById("online-empty");
  const onlineWarnings = document.getElementById("online-warnings");
  const providerStatus = document.getElementById("provider-status");
  const enhanceLink = document.getElementById("enhance-link");
  const searchMode = window.IdeaEnhancerSettings.getSearchMode();
  let routing = null;
  let localMatches = [];
  let onlineMatches = [];
  let onlineRequestActive = false;

  if (!idea) {
    window.location.replace("./index.html");
    return;
  }

  queryText.textContent = "Idea: " + idea;
  localSection.hidden = searchMode === "online";
  onlineSection.hidden = searchMode !== "online";

  function toEvidence(record, local) {
    const rawUrl = record.source_url || record.url;
    let safeUrl = null;
    if (typeof rawUrl === "string") {
      try {
        const parsed = new URL(rawUrl);
        if (parsed.protocol === "https:" && parsed.hostname && !parsed.username && !parsed.password) {
          safeUrl = parsed.href;
        }
      } catch (_) {
        safeUrl = null;
      }
    }
    return {
      id: local ? "local:" + record.project_id : "online:" + record.candidate_id,
      title: record.title || "Untitled source record",
      description: local
        ? record.description_excerpt || ""
        : record.description || "",
      url: safeUrl,
      source: local
        ? "Local collection"
        : String(record.source_provider || record.candidate_type || "Online source"),
      rank: Number.isInteger(record.rank) && record.rank > 0 ? record.rank : 1
    };
  }

  function renderLocal(matches) {
    localList.replaceChildren();
    localEmpty.classList.toggle("hidden", matches.length > 0);
    for (const match of matches) {
      const description = String(match.description_excerpt || "").trim();
      const placeholder = /^description not independently verified\.?$/i.test(description);
      const card = window.IdeaEnhancer.makeResultCard(
        match,
        "Local collection · " + (match.source_type || "project"),
        placeholder
      );
      const rank = document.createElement("p");
      rank.className = "search-signals";
      rank.textContent = [
        "Keyword " + (Number.isInteger(match.bm25_rank) ? "#" + match.bm25_rank : "—"),
        "Semantic " + (Number.isInteger(match.vector_rank) ? "#" + match.vector_rank : "—"),
        "Combined " + (Number.isInteger(match.rank) ? "#" + match.rank : "—")
      ].join(" · ");
      card.appendChild(rank);
      localList.appendChild(card);
    }
  }

  function renderOnline(matches) {
    onlineList.replaceChildren();
    onlineEmpty.classList.toggle("hidden", matches.length > 0);
    if (!matches.length) {
      onlineEmpty.textContent = "The providers returned no matching records for this idea.";
    }
    for (const match of matches) {
      const provider = String(match.source_provider || "Online source");
      const kind = match.candidate_type === "repository" ? "Repository" : "Research paper";
      onlineList.appendChild(window.IdeaEnhancer.makeResultCard(match, provider + " · " + kind, false));
    }
  }

  function saveEvidence() {
    const evidence = [
      ...localMatches.map(function (match) { return toEvidence(match, true); }),
      ...onlineMatches.map(function (match) { return toEvidence(match, false); })
    ].slice(0, 20);
    try {
      sessionStorage.setItem("ie_evidence", JSON.stringify(evidence));
    } catch (_) {
      window.IdeaEnhancer.showNotice(error, "Search results could not be saved for the next step. You can still review them here.", "error");
      enhanceLink.setAttribute("aria-disabled", "true");
      enhanceLink.href = "#";
    }
  }

  function showProviderStates(providers) {
    if (!providers || typeof providers !== "object") return;
    const labels = {
      success: "results returned",
      empty: "no matches",
      timeout: "timed out",
      rate_limited: "rate limited",
      authentication_error: "authentication issue",
      configuration_error: "configuration issue",
      invalid_response: "invalid response",
      network_error: "unreachable",
      upstream_error: "temporarily unavailable"
    };
    providerStatus.textContent = Object.entries(providers).map(function (entry) {
      const state = entry[1] && entry[1].state;
      const count = entry[1] && Number.isInteger(entry[1].count) ? " (" + entry[1].count + ")" : "";
      return entry[0] + ": " + (labels[state] || "status unknown") + count;
    }).join(" · ");
  }

  async function searchOnline() {
    if (onlineRequestActive) return;
    onlineSection.hidden = false;
    error.hidden = true;
    onlineRequestActive = true;
    providerStatus.textContent = "Contacting OpenAlex, GitHub, Crossref, and arXiv in parallel.";
    try {
      const result = await window.IdeaEnhancer.request("/live-search", {
        body: { idea: idea, top_k: Number(sessionStorage.getItem("ie_top_k")) || 8 },
        timeoutMs: 18000
      });
      if (result.status !== "success" || !Array.isArray(result.matches)) {
        throw new Error("The live search returned an unexpected response.");
      }
      onlineMatches = result.matches;
      renderOnline(onlineMatches);
      saveEvidence();
      showProviderStates(result.providers);
      const warnings = Array.isArray(result.warnings) ? result.warnings : [];
      onlineWarnings.hidden = warnings.length === 0;
      onlineWarnings.textContent = warnings.join(" ");
      if (result.search_state === "partial") {
        status.textContent = "Some live sources were unavailable; results may be incomplete.";
      } else if (result.search_state === "degraded") {
        status.textContent = "Live results used keyword-only ranking; check the source details and warnings.";
      } else if (onlineMatches.length) {
        status.textContent = "Live research results are ready.";
      } else {
        status.textContent = "The live sources returned no matching records.";
      }
    } catch (requestError) {
      const providers = requestError.payload && requestError.payload.details && requestError.payload.details.providers;
      if (providers) {
        showProviderStates(providers);
      } else {
        providerStatus.textContent = "";
      }
      const fallback = searchMode === "online"
        ? "Live search failed."
        : "Live search failed; your local results are still available.";
      window.IdeaEnhancer.showNotice(error, requestError.message || fallback, "error");
      status.textContent = searchMode === "online"
        ? "Live search could not be completed."
        : "Live search could not be completed; local results are still available.";
    } finally {
      onlineRequestActive = false;
    }
  }

  async function loadLocal() {
    status.textContent = "Searching local keyword and vector indexes…";
    try {
      const result = await window.IdeaEnhancer.request("/search", {
        body: { idea: idea, top_k: Number(sessionStorage.getItem("ie_top_k")) || 8 },
        timeoutMs: 120000
      });
      if (result.status !== "success" || !Array.isArray(result.matches)) {
        throw new Error("The local search returned an unexpected response.");
      }
      localMatches = result.matches;
      routing = result.routing || { search_online: false, reason: "uncertain", local_confidence: "unknown" };
      renderLocal(localMatches);
      saveEvidence();
      status.textContent = localMatches.length
        ? localMatches.length + " local record" + (localMatches.length === 1 ? "" : "s") + " found."
        : "Local search completed; no records matched strongly.";

      if (searchMode === "offline") {
        window.IdeaEnhancer.showNotice(
          routingNote,
          "Offline-only mode is active. No idea or query was sent to live research providers.",
          "info"
        );
      } else if (result.idea_assessment && result.idea_assessment.specificity === "needs_detail") {
        window.IdeaEnhancer.showNotice(
          routingNote,
          result.idea_assessment.suggestion + " Hybrid mode keeps vague ideas local; add detail or choose Online in the header.",
          "warning"
        );
      } else if (routing.reason === "strong_local_match") {
        window.IdeaEnhancer.showNotice(routingNote, "Keyword and semantic search agree on a strong local match, so Hybrid mode skipped the live search.", "info");
      } else if (routing.search_online) {
        window.IdeaEnhancer.showNotice(routingNote, "Local evidence is uncertain. Hybrid mode is checking live research sources now.", "info");
        void searchOnline();
      } else {
        window.IdeaEnhancer.showNotice(routingNote, "Hybrid mode found no reason to expand this search to live sources. Choose Online in the header to search them.", "info");
      }
    } catch (requestError) {
      status.textContent = "Local search could not be completed.";
      window.IdeaEnhancer.showNotice(error, requestError.message || "Check that the backend is running, then try again.", "error");
      localEmpty.classList.remove("hidden");
      localEmpty.textContent = "The search service did not return results.";
    }
  }

  if (searchMode === "online") {
    status.textContent = "Searching online research providers only…";
    void searchOnline();
  } else {
    void loadLocal();
  }
})();
