(function () {
  const form = document.getElementById("idea-form");
  const input = document.getElementById("idea-input");
  const count = document.getElementById("char-count");
  const guidance = document.getElementById("idea-guidance");
  const consent = document.getElementById("online-consent");
  const error = document.getElementById("form-error");

  function updateGuidance() {
    const text = input.value.trim();
    const words = text ? text.split(/\s+/).filter(Boolean) : [];
    count.textContent = input.value.length + " / 2000";
    guidance.textContent = text.length < 10
      ? "Add a little more detail. Use at least 10 characters."
      : words.length < 5
        ? "This may be too brief for a useful live search. Consider adding the problem, users, and a method or technology."
        : "Good start. The search will check the local collection before deciding whether live sources may help.";
  }

  input.addEventListener("input", updateGuidance);
  form.addEventListener("submit", function (event) {
    event.preventDefault();
    error.hidden = true;
    const idea = input.value.trim();
    if (idea.length < 10 || idea.length > 2000) {
      window.IdeaEnhancer.showNotice(error, "Enter an idea between 10 and 2000 characters.", "error");
      return;
    }
    try {
      sessionStorage.setItem("ie_idea", idea);
      sessionStorage.setItem("ie_online_consent", consent.checked ? "yes" : "no");
      sessionStorage.setItem("ie_top_k", "8");
      window.location.assign("./results.html");
    } catch (_) {
      window.IdeaEnhancer.showNotice(error, "This browser could not save the idea for the next page. Enable session storage and try again.", "error");
    }
  });

  updateGuidance();
})();
