(function () {
  const apiBase = window.IDEA_ENHANCER_API_BASE_URL || "";

  async function request(path, options) {
    const config = options || {};
    const controller = new AbortController();
    const timeout = window.setTimeout(
      function () { controller.abort(); },
      config.timeoutMs || 15000
    );
    try {
      const response = await fetch(apiBase + path, {
        method: config.method || (config.body ? "POST" : "GET"),
        headers: config.body ? { "Content-Type": "application/json", "Accept": "application/json" } : { "Accept": "application/json" },
        body: config.body ? JSON.stringify(config.body) : undefined,
        signal: controller.signal
      });
      const text = await response.text();
      let payload;
      try {
        payload = text ? JSON.parse(text) : null;
      } catch (_) {
        throw new Error("The API returned an unreadable response.");
      }
      if (!response.ok) {
        const message = payload && typeof payload.message === "string"
          ? payload.message
          : "The request failed (HTTP " + response.status + ").";
        const apiError = new Error(message);
        apiError.payload = payload;
        apiError.status = response.status;
        throw apiError;
      }
      if (!payload || typeof payload !== "object") {
        throw new Error("The API returned an empty response.");
      }
      return payload;
    } catch (error) {
      if (error && error.name === "AbortError") {
        throw new Error("The request timed out. The local search may still be warming up; please try again.");
      }
      throw error;
    } finally {
      window.clearTimeout(timeout);
    }
  }

  function showNotice(container, message, kind) {
    container.hidden = false;
    container.className = "notice notice-" + (kind || "info");
    container.textContent = message;
  }

  function makeResultCard(record, sourceLabel, placeholderDescription) {
    const card = document.createElement("li");
    card.className = "result-card";
    const meta = document.createElement("p");
    meta.className = "result-meta";
    meta.textContent = sourceLabel;
    const title = document.createElement("h3");
    title.textContent = record.title || "Untitled source record";
    card.append(meta, title);

    const description = String(record.description_excerpt || record.description || "").trim();
    const excerpt = document.createElement("p");
    excerpt.className = "result-description";
    excerpt.textContent = placeholderDescription
      ? "No independently verified description is available for this local record."
      : description || "The source did not provide an abstract or description.";
    card.appendChild(excerpt);

    const url = record.source_url || record.url;
    if (typeof url === "string" && /^https:\/\//i.test(url)) {
      const link = document.createElement("a");
      link.className = "result-link";
      link.href = url;
      link.target = "_blank";
      link.rel = "noopener noreferrer";
      link.textContent = "Open source ↗";
      card.appendChild(link);
    }
    return card;
  }

  window.IdeaEnhancer = {
    request: request,
    showNotice: showNotice,
    makeResultCard: makeResultCard
  };
})();
