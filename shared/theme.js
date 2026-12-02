// Shared day/night toggle for every page that includes the app header.
const toggle = document.getElementById('theme-toggle');
const initial = document.documentElement.dataset.theme === 'dark' ? 'dark' : 'light';
document.documentElement.dataset.theme = initial;
if (toggle) {
  const sync = () => {
    const dark = document.documentElement.dataset.theme === 'dark';
    toggle.setAttribute('aria-pressed', String(dark));
    toggle.setAttribute('aria-label', dark ? 'Switch to light theme' : 'Switch to dark theme');
  };
  sync();
  toggle.addEventListener('click', () => {
    const next = document.documentElement.dataset.theme === 'dark' ? 'light' : 'dark';
    document.documentElement.dataset.theme = next;
    try { localStorage.setItem('idea-enhancer-theme', next); } catch (_) {}
    sync();
  });
}
