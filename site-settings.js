(function () {
  const searchModes = {
    smart: {
      description: "Local first; online sources are checked only if local matches are uncertain."
    },
    online: {
      description: "Search OpenAlex, GitHub, Crossref, and arXiv. Your idea is sent to these providers."
    },
    offline: {
      description: "Search local keyword and semantic indexes only. Your idea stays local."
    }
  };
  const searchModeInputs = Array.from(document.querySelectorAll('input[name="search-mode"]'));
  const modeDescription = document.getElementById("search-mode-description");
  const preferenceStatus = document.getElementById("preferences-status");
  const themeToggle = document.getElementById("theme-toggle");
  const systemThemeQuery = window.matchMedia("(prefers-color-scheme: dark)");
  let searchMode = "smart";
  let theme = "space";
  let followSystemTheme = false;
  let sweepTimer = 0;

  function readPreference(key, allowed, fallback) {
    try {
      const value = window.localStorage.getItem(key);
      return allowed.includes(value) ? value : fallback;
    } catch (_) {
      return fallback;
    }
  }

  function savePreference(key, value) {
    try {
      window.localStorage.setItem(key, value);
      preferenceStatus.textContent = "";
    } catch (_) {
      preferenceStatus.textContent = "This browser session cannot save preferences; they will reset when you close it.";
    }
  }

  function updateTheme() {
    document.documentElement.dataset.theme = theme;
    const switchingTo = theme === "space" ? "sunlit day" : "moonlit space";
    themeToggle.setAttribute("aria-label", "Switch to " + switchingTo + " theme");
    themeToggle.title = "Switch to " + switchingTo + " theme";
  }

  function sweepLightAcrossHero() {
    window.clearTimeout(sweepTimer);
    document.documentElement.classList.remove("light-sweep-active");
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    window.requestAnimationFrame(function () {
      document.documentElement.classList.add("light-sweep-active");
      sweepTimer = window.setTimeout(function () {
        document.documentElement.classList.remove("light-sweep-active");
      }, 1100);
    });
  }

  function updateSearchMode() {
    for (const input of searchModeInputs) {
      input.checked = input.value === searchMode;
    }
    modeDescription.textContent = searchModes[searchMode].description;
  }

  searchMode = readPreference("ie_search_mode", Object.keys(searchModes), "smart");
  const savedTheme = readPreference("ie_theme", ["space", "day"], null);
  followSystemTheme = savedTheme === null;
  theme = savedTheme || (systemThemeQuery.matches ? "space" : "day");
  updateTheme();
  updateSearchMode();
  searchModeInputs.forEach(function (input) {
    input.addEventListener("change", function () {
      if (!input.checked || !Object.prototype.hasOwnProperty.call(searchModes, input.value)) return;
      searchMode = input.value;
      savePreference("ie_search_mode", searchMode);
      updateSearchMode();
      window.dispatchEvent(new CustomEvent("ideaenhancer:search-mode-changed", {
        detail: { mode: searchMode }
      }));
      if (window.location.pathname.toLowerCase().endsWith("/results.html")) {
        window.location.reload();
      }
    });
  });

  themeToggle.addEventListener("click", function () {
    theme = theme === "space" ? "day" : "space";
    followSystemTheme = false;
    savePreference("ie_theme", theme);
    updateTheme();
    sweepLightAcrossHero();
  });

  if (followSystemTheme) {
    const updateSystemTheme = function (event) {
      if (!followSystemTheme) return;
      theme = event.matches ? "space" : "day";
      updateTheme();
    };
    if (systemThemeQuery.addEventListener) {
      systemThemeQuery.addEventListener("change", updateSystemTheme);
    } else if (systemThemeQuery.addListener) {
      systemThemeQuery.addListener(updateSystemTheme);
    }
  }

  if (window.matchMedia("(pointer: fine)").matches && !window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
    let updatePending = false;
    window.addEventListener("pointermove", function (event) {
      if (event.pointerType !== "mouse" || updatePending) return;
      updatePending = true;
      const pointerX = event.clientX;
      const pointerY = event.clientY;
      const orbitX = ((pointerX / window.innerWidth) - .5) * 6;
      const orbitY = ((pointerY / window.innerHeight) - .5) * 4;
      window.requestAnimationFrame(function () {
        document.documentElement.style.setProperty("--pointer-x", pointerX + "px");
        document.documentElement.style.setProperty("--pointer-y", pointerY + "px");
        document.documentElement.style.setProperty("--orbit-x", orbitX.toFixed(2) + "px");
        document.documentElement.style.setProperty("--orbit-y", orbitY.toFixed(2) + "px");
        updatePending = false;
      });
    }, { passive: true });
  }

  window.IdeaEnhancerSettings = {
    getSearchMode: function () { return searchMode; }
  };
})();
