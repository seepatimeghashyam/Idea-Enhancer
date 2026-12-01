(function () {
  let savedTheme = null;
  try {
    const storedTheme = window.localStorage.getItem("ie_theme");
    if (storedTheme === "space" || storedTheme === "day") savedTheme = storedTheme;
  } catch (error) {
    savedTheme = null;
  }

  const prefersDark = window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches;
  document.documentElement.dataset.theme = savedTheme || (prefersDark ? "space" : "day");
})();
