document.querySelectorAll('[data-role]').forEach((link) => {
  link.addEventListener('click', () => {
    try { sessionStorage.setItem('idea-enhancer-demo-role', link.dataset.role); } catch (_) {}
  });
});
