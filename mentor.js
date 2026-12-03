const $ = (id) => document.getElementById(id);
const state = { uploadId: null, headers: [], rows: [], students: [], selectedStudent: null, lastMatches: [] };
const uploadBtn = $('upload-btn');
const clearBtn = $('clear-upload-btn');
const uploadStatus = $('upload-status');
const preview = $('upload-preview');
const searchStatus = $('mentor-search-status');
const results = $('mentor-results');
const exportActions = $('mentor-export-actions');
const importSummary = $('import-summary');
const importConfirmBtn = $('import-confirm-btn');
let currentReportData = null;

function apiBase() {
  const raw = String(window.IDEA_ENHANCER_API_BASE_URL || '').replace(/\/+$/, '');
  return raw;
}

function fileToBase64(file) {
  return file.arrayBuffer().then((buffer) => {
    const bytes = new Uint8Array(buffer);
    const chunkSize = 0x8000;
    let binary = '';
    for (let start = 0; start < bytes.length; start += chunkSize) {
      binary += String.fromCharCode(...bytes.subarray(start, start + chunkSize));
    }
    return btoa(binary);
  });
}

async function readResponse(response) {
  let data;
  try { data = await response.json(); } catch (_) { data = null; }
  if (!response.ok) throw new Error(data?.message || data?.detail || `Request failed (${response.status}).`);
  return data;
}

function setUploadState(upload) {
  state.uploadId = upload?.upload_id || null;
  state.headers = upload?.headers || [];
  state.rows = upload?.preview || [];
  try {
    if (state.uploadId) sessionStorage.setItem('idea-enhancer-mentor-upload', state.uploadId);
    else sessionStorage.removeItem('idea-enhancer-mentor-upload');
  } catch (_) {}
  clearBtn.classList.toggle('hidden', !state.uploadId);
  if (upload) {
    const mapped = Object.entries(upload.mapped_fields || {}).map(([field, header]) => `${field}: ${header}`).join(' · ');
    const people = upload.team_and_mentor_available?.length ? ` · detected ${upload.team_and_mentor_available.join(' and ')} details` : ' · no team or mentor columns detected';
    const skipped = upload.skipped_missing_title_count ? ` · skipped ${upload.skipped_missing_title_count} rows without a project title` : '';
    uploadStatus.textContent = `${upload.filename}: ${upload.row_count} projects loaded${skipped}${people}${mapped ? ` · ${mapped}` : ''}`;
    renderPreview(upload.preview || [], upload.headers || []);
  } else {
    uploadStatus.textContent = 'No file uploaded yet.';
    preview.classList.add('hidden');
    preview.replaceChildren();
  }
}

function renderPreview(rows, headers) {
  preview.replaceChildren();
  if (!rows.length || !headers.length) { preview.classList.add('hidden'); return; }
  const table = document.createElement('table');
  table.className = 'min-w-full divide-y divide-slate-200 text-left text-xs';
  const thead = document.createElement('thead');
  thead.className = 'bg-slate-50 text-slate-600';
  const headRow = document.createElement('tr');
  headers.forEach((header) => { const th = document.createElement('th'); th.className = 'px-3 py-2 font-semibold'; th.textContent = header; headRow.append(th); });
  thead.append(headRow);
  const tbody = document.createElement('tbody');
  rows.forEach((row) => {
    const tr = document.createElement('tr');
    tr.className = 'border-t border-slate-100';
    headers.forEach((header) => { const td = document.createElement('td'); td.className = 'max-w-64 px-3 py-2 text-slate-700'; td.textContent = row[header] || '—'; tr.append(td); });
    tbody.append(tr);
  });
  table.append(thead, tbody);
  preview.append(table);
  preview.classList.remove('hidden');
}

uploadBtn.addEventListener('click', async () => {
  const file = $('csv-file').files?.[0];
  if (!file) { uploadStatus.textContent = 'Choose a CSV or Excel file first.'; return; }
  if (!/\.(csv|xlsx|xls)$/i.test(file.name)) { uploadStatus.textContent = 'Choose a .csv, .xlsx, or .xls file.'; return; }
  if (file.size > 5 * 1024 * 1024) { uploadStatus.textContent = 'The file must be 5 MB or smaller.'; return; }
  uploadBtn.disabled = true;
  uploadStatus.textContent = 'Reading and validating the file…';
  try {
    const contentBase64 = await fileToBase64(file);
    const data = await readResponse(await fetch(`${apiBase()}/mentor/uploads`, {
      method: 'POST', headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
      body: JSON.stringify({ filename: file.name, content_base64: contentBase64 })
    }));
    setUploadState(data);
    importConfirmBtn.classList.add('hidden');
    importSummary.textContent = 'Checking this spreadsheet against the shared library…';
    const duplicateCheck = await readResponse(await fetch(`${apiBase()}/mentor/imports/preview`, {
      method: 'POST', headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
      body: JSON.stringify({ upload_id: data.upload_id })
    }));
    const similar = duplicateCheck.possible_duplicates || [];
    importSummary.textContent = `${duplicateCheck.row_count} rows checked · ${duplicateCheck.exact_duplicates} exact title duplicate(s) will be skipped · ${similar.length} possible similar title(s)${similar.length ? `: ${similar.slice(0, 3).map(item => `${item.title} ↔ ${item.similar_to}`).join('; ')}` : ''}.`;
    importConfirmBtn.classList.remove('hidden');
    results.replaceChildren();
    currentReportData = null;
    exportActions.classList.add('hidden');
    searchStatus.textContent = '';
  } catch (error) {
    uploadStatus.textContent = error.message || 'Could not upload this CSV.';
  } finally { uploadBtn.disabled = false; }
});

importConfirmBtn.addEventListener('click', async () => {
  if (!state.uploadId) return;
  importConfirmBtn.disabled = true;
  try {
    const data = await readResponse(await fetch(`${apiBase()}/mentor/imports/commit`, {
      method: 'POST', headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
      body: JSON.stringify({ upload_id: state.uploadId, filename: $('csv-file').files?.[0]?.name || 'Spreadsheet' })
    }));
    importSummary.textContent = `Added ${data.imported_count} new project(s); skipped ${data.skipped_exact_duplicates} exact duplicate(s). Shared library now has ${data.total_projects} projects.`;
    setUploadState(null);
    importConfirmBtn.classList.add('hidden');
    await loadWorkspace();
  } catch (error) {
    importSummary.textContent = error.message || 'Could not add the projects.';
  } finally { importConfirmBtn.disabled = false; }
});

clearBtn.addEventListener('click', async () => {
  if (state.uploadId) {
    try { await fetch(`${apiBase()}/mentor/uploads/${encodeURIComponent(state.uploadId)}`, { method: 'DELETE' }); } catch (_) {}
  }
  setUploadState(null);
  $('csv-file').value = '';
  results.replaceChildren();
  currentReportData = null;
  exportActions.classList.add('hidden');
  searchStatus.textContent = 'Upload removed.';
});

function addDetail(container, label, value, emphasis = false) {
  if (typeof value !== 'string' || !value.trim()) return;
  const line = document.createElement('p');
  line.className = `mt-2 text-sm ${emphasis ? 'font-semibold text-slate-900' : 'text-slate-700'}`;
  const name = document.createElement('span');
  name.className = 'text-slate-500';
  name.textContent = `${label}: `;
  line.append(name, document.createTextNode(value));
  container.append(line);
}

function renderResults(data) {
  results.replaceChildren();
  const rankingLabels = {
    hybrid_rrf: 'Hybrid ranking: BM25 + semantic vectors fused with RRF',
    bm25_only: 'Keyword ranking: BM25 only',
    source_specific: 'Each dataset ranked independently before results were combined',
    core_search: 'Core Search ranking',
    not_run: ''
  };
  const rankingLabel = rankingLabels[data.ranking_mode] || '';
  if (rankingLabel || data.warnings?.length) {
    const note = document.createElement('p');
    note.className = 'rounded-xl border border-indigo-100 bg-indigo-50 p-3 text-sm text-slate-700';
    note.textContent = [rankingLabel, ...(data.warnings || [])].filter(Boolean).join(' · ');
    results.append(note);
  }
  if (!data.matches?.length) {
    currentReportData = null;
    exportActions.classList.add('hidden');
    const empty = document.createElement('p');
    empty.className = 'rounded-xl border border-slate-200 bg-slate-50 p-4 text-sm text-slate-700';
    empty.textContent = data.message || 'No matching projects found.';
    results.append(empty);
    return;
  }
  currentReportData = data;
  exportActions.classList.remove('hidden');
  const summary = document.createElement('p');
  summary.className = 'text-sm font-semibold text-slate-700';
  summary.textContent = `${data.matches.length} result${data.matches.length === 1 ? '' : 's'} · ${data.scope.replaceAll('_', ' ')}`;
  results.append(summary);
  data.matches.forEach((match) => {
    const card = document.createElement('article');
    card.className = 'rounded-2xl border border-slate-200 bg-white p-5 shadow-sm';
    const title = document.createElement('h3');
    title.className = 'text-base font-bold text-slate-900';
    title.textContent = `${match.rank}. ${match.title || 'Untitled project'}`;
    const source = document.createElement('p');
    source.className = 'mt-1 text-xs font-semibold uppercase tracking-wide text-indigo-700';
    source.textContent = match.dataset || 'project record';
    card.append(title, source);
    if (Number.isInteger(match.source_rank)) addDetail(card, 'Rank within source', String(match.source_rank));
    const rankingSignals = [];
    if (Number.isInteger(match.bm25_rank)) rankingSignals.push(`BM25 #${match.bm25_rank}`);
    if (Number.isInteger(match.vector_rank) && match.vector_rank > 0) rankingSignals.push(`Semantic #${match.vector_rank}`);
    if (Number.isFinite(match.rrf_score) && (match.ranking_mode === 'hybrid_rrf' || (Number.isInteger(match.vector_rank) && match.vector_rank > 0))) rankingSignals.push(`RRF ${match.rrf_score.toFixed(4)}`);
    if (Number.isFinite(match.semantic_similarity)) rankingSignals.push(`Similarity ${match.semantic_similarity.toFixed(3)}`);
    if (rankingSignals.length) addDetail(card, 'Ranking signals', rankingSignals.join(' · '));
    addDetail(card, 'Match basis', String(match.match_basis || ''));

    const details = match.project_details && typeof match.project_details === 'object' ? match.project_details : null;
    if (details) {
      addDetail(card, 'Team members', Array.isArray(match.team_members) ? match.team_members.join(', ') : '', true);
      addDetail(card, 'Mentor', Array.isArray(match.mentors) ? match.mentors.join(', ') : '', true);
      const normalized = (text) => text.toLowerCase().replace(/[^a-z0-9]/g, '');
      Object.entries(details).forEach(([key, value]) => {
        const k = normalized(key);
        const emph = ['team', 'teammembers', 'members', 'studentnames', 'students', 'mentor', 'mentorname', 'guide', 'guidename', 'faculty', 'facultymentor'].includes(k);
        addDetail(card, key, String(value || ''), emph);
      });
    } else {
      addDetail(card, 'Project ID', String(match.project_id || ''));
      addDetail(card, 'Description', String(match.description_excerpt || ''));
      addDetail(card, 'Domain', String(match.domain || ''));
      addDetail(card, 'Team', Array.isArray(match.team_members) ? match.team_members.join(', ') : String(match.team_members || ''));
      addDetail(card, 'Mentor', Array.isArray(match.mentors) ? match.mentors.join(', ') : String(match.mentor || ''));
      addDetail(card, 'Year', match.year == null ? '' : String(match.year));
    }
    if (Array.isArray(match.shared_elements) && match.shared_elements.length) addDetail(card, 'Shared search terms', match.shared_elements.join(', '));
    results.append(card);
  });
  renderReviewSuggestions(data.matches || []);
  const note = document.createElement('p');
  note.className = 'text-xs leading-relaxed text-slate-500';
  note.textContent = 'These results are ranked leads for mentor review. A match does not establish that projects are duplicates or that an idea is original.';
  results.append(note);
}

function renderReviewSuggestions(matches) {
  const container = $('review-suggestions');
  if (!container || !state.selectedStudent) return;
  container.replaceChildren();
  if (!matches.length) return;
  const label = document.createElement('p'); label.className = 'text-xs font-bold uppercase tracking-wide text-slate-600'; label.textContent = 'Evidence-based discussion starters'; container.append(label);
  matches.slice(0, 3).forEach((match) => {
    const button = document.createElement('button'); button.type = 'button';
    button.className = 'block w-full rounded-lg border border-indigo-100 bg-white p-3 text-left text-sm text-slate-700 hover:border-indigo-300';
    button.textContent = `Discuss “${match.title || 'a related project'}”: ask the student to clarify how their target users, method, data, or evaluation will differ.`;
    button.addEventListener('click', () => {
      const notes = $('review-notes');
      const sentence = `Compared with “${match.title || 'the related project'}”, clarify differences in target users, method, data, and evaluation.`;
      notes.value = `${notes.value.trim()}${notes.value.trim() ? '\n' : ''}${sentence}`;
      notes.focus();
    });
    container.append(button);
  });
}

function reportFields(match) {
  const fields = [];
  if (Number.isInteger(match.source_rank)) fields.push(['Rank within source', String(match.source_rank)]);
  if (Number.isInteger(match.bm25_rank)) fields.push(['BM25 rank', String(match.bm25_rank)]);
  if (Number.isInteger(match.vector_rank) && match.vector_rank > 0) fields.push(['Semantic rank', String(match.vector_rank)]);
  if (Number.isFinite(match.rrf_score) && (match.ranking_mode === 'hybrid_rrf' || (Number.isInteger(match.vector_rank) && match.vector_rank > 0))) fields.push(['RRF score', match.rrf_score.toFixed(6)]);
  if (Number.isFinite(match.semantic_similarity)) fields.push(['Semantic similarity', match.semantic_similarity.toFixed(4)]);
  if (match.match_basis) fields.push(['Match basis', String(match.match_basis)]);
  if (match.project_details && typeof match.project_details === 'object') {
    Object.entries(match.project_details).forEach(([label, value]) => {
      const text = Array.isArray(value) ? value.join(', ') : String(value ?? '').trim();
      if (text) fields.push([label, text]);
    });
  } else {
    [
      ['Project ID', match.project_id],
      ['Description', match.description_excerpt],
      ['Domain', match.domain],
      ['Technologies', Array.isArray(match.technologies) ? match.technologies.join(', ') : ''],
      ['Team members', Array.isArray(match.team_members) ? match.team_members.join(', ') : match.team_members],
      ['Mentor', Array.isArray(match.mentors) ? match.mentors.join(', ') : (match.mentor || match.mentors)],
      ['Year', match.year]
    ].forEach(([label, value]) => {
      const text = Array.isArray(value) ? value.join(', ') : String(value ?? '').trim();
      if (text) fields.push([label, text]);
    });
  }
  if (Array.isArray(match.shared_elements) && match.shared_elements.length) {
    fields.push(['Shared search terms', match.shared_elements.join(', ')]);
  }
  return fields;
}

function reportDate() {
  return new Intl.DateTimeFormat(undefined, { dateStyle: 'long', timeStyle: 'short' }).format(new Date());
}

function reportScope(scope) {
  return ({ cohort: 'Shared college library', historical: 'Historical archive', both: 'Shared college library and historical archive', online: 'Online research', all: 'All sources' })[scope] || scope || 'Project records';
}

function escapeHtml(value) {
  return String(value ?? '').replace(/[&<>"']/g, (char) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[char]);
}

function createPrintableReport(data) {
  const cards = data.matches.map((match) => {
    const rows = reportFields(match).map(([label, value]) => `<p><strong>${escapeHtml(label)}:</strong> ${escapeHtml(value)}</p>`).join('');
    return `<article class="project"><h2>${escapeHtml(match.rank)}. ${escapeHtml(match.title || 'Untitled project')}</h2><p class="source">${escapeHtml(match.dataset || 'Project record')}</p>${rows}</article>`;
  }).join('');
  const safeQuery = escapeHtml(data.query);
  const safeScope = escapeHtml(reportScope(data.scope));
  const generated = escapeHtml(reportDate());
  return `<!doctype html><html lang="en"><head><meta charset="utf-8"><title>Mentor Project Review</title><style>
    @page{size:auto;margin:18mm}*{box-sizing:border-box}body{font:11pt/1.5 Arial,sans-serif;color:#172033;max-width:850px;margin:0 auto;padding:24px}h1{font-size:24pt;margin:0 0 8px}h2{font-size:15pt;margin:0 0 4px}.meta{color:#475569;margin:4px 0}.intro{border-bottom:2px solid #dbe4f0;padding-bottom:14px;margin-bottom:18px}.project{border:1px solid #d7deea;border-radius:8px;padding:14px 16px;margin:0 0 12px;break-inside:avoid}.project p{margin:5px 0;overflow-wrap:anywhere}.source{font-size:9pt;color:#4f46e5;text-transform:uppercase;letter-spacing:.04em;margin:0 0 8px!important}.note{font-size:9pt;color:#475569;margin-top:18px}@media print{body{max-width:none;padding:0}.project{box-shadow:none}}
    </style></head><body><header class="intro"><h1>Mentor Project Review</h1><p class="meta"><strong>Search:</strong> ${safeQuery}</p><p class="meta"><strong>Records:</strong> ${safeScope} · ${data.matches.length} result${data.matches.length === 1 ? '' : 's'}</p><p class="meta"><strong>Generated:</strong> ${generated}</p></header>${cards}<p class="note">Ranked results are leads for mentor review. They do not establish that projects are duplicates or that an idea is original.</p></body></html>`;
}

function rtfEscape(value) {
  let out = '';
  for (const character of String(value ?? '')) {
    const codePoint = character.codePointAt(0);
    if (character === '\\' || character === '{' || character === '}') out += `\\${character}`;
    else if (character === '\n') out += '\\line ';
    else if (character === '\r') continue;
    else if (character === '\t') out += '\\tab ';
    else if (codePoint >= 32 && codePoint <= 126) out += character;
    else {
      const units = codePoint > 0xffff
        ? [0xd800 + ((codePoint - 0x10000) >> 10), 0xdc00 + ((codePoint - 0x10000) & 0x3ff)]
        : [codePoint];
      units.forEach((unit) => out += `\\u${unit > 32767 ? unit - 65536 : unit}?`);
    }
  }
  return out;
}

function createWordReport(data) {
  const parts = [
    '{\\rtf1\\ansi\\ansicpg1252\\deff0\\uc1',
    '{\\fonttbl{\\f0\\fnil Arial;}}',
    '{\\colortbl;\\red23\\green32\\blue51;\\red79\\green70\\blue229;\\red71\\green85\\blue105;}',
    '\\viewkind4\\f0\\fs22',
    '\\pard\\sa180\\cf1\\fs38\\b Mentor Project Review\\b0\\fs22\\par',
    `\\pard\\sa80\\b Search:\\b0 ${rtfEscape(data.query)}\\par`,
    `\\pard\\sa80\\b Records:\\b0 ${rtfEscape(reportScope(data.scope))} - ${data.matches.length} result${data.matches.length === 1 ? '' : 's'}\\par`,
    `\\pard\\sa240\\b Generated:\\b0 ${rtfEscape(reportDate())}\\par`
  ];
  data.matches.forEach((match) => {
    parts.push(`\\pard\\sb220\\sa100\\keepn\\cf1\\fs28\\b ${rtfEscape(match.rank)}. ${rtfEscape(match.title || 'Untitled project')}\\b0\\fs22\\par`);
    parts.push(`\\pard\\sa120\\cf2\\fs18\\b ${rtfEscape(match.dataset || 'Project record')}\\b0\\cf1\\fs22\\par`);
    reportFields(match).forEach(([label, value]) => {
      parts.push(`\\pard\\sa70\\b ${rtfEscape(label)}:\\b0 ${rtfEscape(value)}\\par`);
    });
  });
  parts.push('\\pard\\sb260\\sa100\\cf3\\fs18 Ranked results are leads for mentor review. They do not establish that projects are duplicates or that an idea is original.\\par}');
  return parts.join('\n');
}

$('mentor-export-word').addEventListener('click', () => {
  if (!currentReportData?.matches?.length) return;
  const blob = new Blob([createWordReport(currentReportData)], { type: 'application/rtf;charset=utf-8' });
  const url = URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.href = url;
  link.download = 'mentor-project-review.rtf';
  document.body.append(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
});

$('mentor-export-pdf').addEventListener('click', () => {
  if (!currentReportData?.matches?.length) return;
  const printWindow = window.open('', '_blank');
  if (!printWindow) {
    searchStatus.textContent = 'Allow pop-ups for this site, then choose Print / Save as PDF again.';
    return;
  }
  printWindow.document.open();
  printWindow.document.write(createPrintableReport(currentReportData));
  printWindow.document.close();
  printWindow.focus();
  setTimeout(() => printWindow.print(), 350);
});

$('mentor-search-btn').addEventListener('click', async () => {
  const idea = $('mentor-query').value.trim();
  const scope = $('mentor-scope').value;
  if (idea.length < 10) { searchStatus.textContent = 'Enter at least 10 characters to search.'; return; }
  const button = $('mentor-search-btn');
  button.disabled = true;
  searchStatus.textContent = 'Searching selected project records…';
  results.replaceChildren();
  currentReportData = null;
  exportActions.classList.add('hidden');
  try {
    const data = await readResponse(await fetch(`${apiBase()}/mentor/search`, {
      method: 'POST', headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
      body: JSON.stringify({ idea, top_k: Number($('mentor-top-k').value), scope })
    }));
    state.lastMatches = data.matches || [];
    renderResults(data);
    searchStatus.textContent = '';
  } catch (error) {
    searchStatus.textContent = error.message || 'Search failed. Try again.';
  } finally { button.disabled = false; }
});

async function loadWorkspace() {
  try {
    const [data, library] = await Promise.all([
      fetch(`${apiBase()}/mentor/workspace`).then(readResponse),
      fetch(`${apiBase()}/mentor/projects`).then(readResponse)
    ]);
    state.students = data.students || [];
    $('student-count').textContent = String(data.student_count || 0);
    $('project-count').textContent = String(data.project_count || 0);
    const projectList = $('project-list'); projectList.replaceChildren();
    (library.projects || []).slice(0, 6).forEach((project) => {
      const card = document.createElement('article'); card.className = 'rounded-lg border border-slate-200 bg-slate-50 px-3 py-2';
      const title = document.createElement('p'); title.className = 'text-sm font-semibold text-slate-800'; title.textContent = project.title;
      const source = document.createElement('p'); source.className = 'text-xs text-slate-500'; source.textContent = `Imported from ${project.source_file}`;
      card.append(title, source); projectList.append(card);
    });
    const list = $('student-list');
    list.replaceChildren();
    if (!state.students.length) {
      const empty = document.createElement('p'); empty.className = 'py-4 text-sm text-slate-500';
      empty.textContent = 'No students yet. Add a student to begin tracking supervision.'; list.append(empty); return;
    }
    state.students.forEach((student) => {
      const row = document.createElement('div'); row.className = 'flex flex-wrap items-center justify-between gap-3 py-3';
      const details = document.createElement('div');
      const name = document.createElement('p'); name.className = 'font-semibold text-slate-900'; name.textContent = student.name;
      const meta = document.createElement('p'); meta.className = 'text-xs text-slate-500'; meta.textContent = [student.department, student.email, `${student.review_count || 0} review(s)`].filter(Boolean).join(' · ');
      details.append(name, meta);
      const controls = document.createElement('div'); controls.className = 'flex items-center gap-3';
      const status = document.createElement('span'); status.className = 'rounded-full bg-indigo-50 px-3 py-1 text-xs font-semibold text-indigo-700'; status.textContent = student.status;
      const review = document.createElement('button'); review.type = 'button'; review.className = 'rounded-lg border border-slate-300 px-3 py-2 text-xs font-semibold text-slate-700'; review.textContent = 'Review idea'; review.dataset.studentId = student.id;
      controls.append(status, review); row.append(details, controls); list.append(row);
    });
  } catch (error) { $('roster-status').textContent = error.message || 'Could not load the mentor workspace.'; }
}

$('student-form').addEventListener('submit', async (event) => {
  event.preventDefault();
  const status = $('roster-status'); status.textContent = 'Adding student…';
  try {
    await readResponse(await fetch(`${apiBase()}/mentor/students`, {
      method: 'POST', headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
      body: JSON.stringify({ name: $('student-name').value, email: $('student-email').value, department: $('student-department').value })
    }));
    event.currentTarget.reset(); status.textContent = 'Student added to your demo roster.'; await loadWorkspace();
  } catch (error) { status.textContent = error.message || 'Could not add student.'; }
});

$('roster-import-btn').addEventListener('click', async () => {
  const file = $('roster-file').files?.[0];
  if (!file) { $('roster-status').textContent = 'Choose a roster CSV first.'; return; }
  if (!/\.csv$/i.test(file.name) || file.size > 1_000_000) { $('roster-status').textContent = 'Choose a CSV file no larger than 1 MB.'; return; }
  try {
    const contentBase64 = await fileToBase64(file);
    const data = await readResponse(await fetch(`${apiBase()}/mentor/students/import`, {
      method: 'POST', headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
      body: JSON.stringify({ filename: file.name, content_base64: contentBase64 })
    }));
    $('roster-status').textContent = `Added ${data.added_count} student(s); skipped ${data.skipped_count} blank or duplicate row(s).`;
    $('roster-file').value = ''; await loadWorkspace();
  } catch (error) { $('roster-status').textContent = error.message || 'Could not import this roster.'; }
});

$('student-list').addEventListener('click', (event) => {
  const button = event.target.closest('button[data-student-id]');
  if (!button) return;
  state.selectedStudent = state.students.find((student) => student.id === button.dataset.studentId) || null;
  if (!state.selectedStudent) return;
  $('review-editor').classList.remove('hidden');
  $('review-heading').textContent = `Save mentor review for ${state.selectedStudent.name}`;
  $('mentor-query').value = state.selectedStudent.idea || '';
  $('review-status').value = state.selectedStudent.status || 'Needs review';
  $('review-notes').value = state.selectedStudent.notes || '';
  renderReviewSuggestions(state.lastMatches);
  loadReviewHistory(state.selectedStudent.id);
  $('mentor-query').focus();
});

async function loadReviewHistory(studentId) {
  const history = $('review-history'); history.replaceChildren();
  try {
    const data = await readResponse(await fetch(`${apiBase()}/mentor/students/${encodeURIComponent(studentId)}/reviews`));
    if (!data.reviews?.length) return;
    const heading = document.createElement('h3'); heading.className = 'text-sm font-bold text-slate-800'; heading.textContent = 'Previous review notes'; history.append(heading);
    data.reviews.forEach((review) => {
      const card = document.createElement('article'); card.className = 'rounded-lg border border-slate-200 bg-white p-3 text-sm';
      const title = document.createElement('p'); title.className = 'font-semibold text-slate-800'; title.textContent = `${review.status} · ${new Date(review.updated_at).toLocaleDateString()}`;
      const idea = document.createElement('p'); idea.className = 'mt-1 text-slate-600'; idea.textContent = `Idea: ${review.idea}`;
      const notes = document.createElement('p'); notes.className = 'mt-1 whitespace-pre-wrap text-slate-700'; notes.textContent = review.notes || 'No notes saved.';
      card.append(title, idea, notes); history.append(card);
    });
  } catch (error) { history.textContent = error.message || 'Could not load saved reviews.'; }
}

$('save-review-btn').addEventListener('click', async () => {
  if (!state.selectedStudent) { $('roster-status').textContent = 'Choose a student with Review idea first.'; return; }
  try {
    const idea = $('mentor-query').value.trim();
    if (idea.length < 10) throw new Error('Enter the student idea (at least 10 characters) before saving.');
    const data = await readResponse(await fetch(`${apiBase()}/mentor/reviews`, {
      method: 'POST', headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
      body: JSON.stringify({ student_id: state.selectedStudent.id, idea, status: $('review-status').value, notes: $('review-notes').value, evidence: state.lastMatches })
    }));
    $('roster-status').textContent = `Review saved for ${state.selectedStudent.name}.`;
    await loadWorkspace();
  } catch (error) { $('roster-status').textContent = error.message || 'Could not save the review.'; }
});

loadWorkspace();

// Spreadsheet uploads are temporary and must be selected again after page reload.
try { sessionStorage.removeItem('idea-enhancer-mentor-upload'); } catch (_) {}
