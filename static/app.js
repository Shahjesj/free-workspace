let currentPage = null, pages = [];

async function api(path, opts = {}) {
  const r = await fetch(path, {headers: {'Content-Type': 'application/json'}, ...opts});
  if (!r.ok) throw new Error(await r.text());
  return r.json();
}

async function loadPages() {
  pages = await api('/api/pages');
  const tree = document.getElementById('pageTree');
  tree.innerHTML = pages.map(p =>
    `<li class="${currentPage && p.id === currentPage.id ? 'active' : ''}" onclick="openPage(${p.id})">${p.icon} ${p.title}</li>`).join('')
    || '<li style="color:#a5b4fc">No pages yet — create one!</li>';
}

async function loadTemplates() {
  const t = await api('/api/templates');
  document.getElementById('templateList').innerHTML = t.map(x =>
    `<button onclick="useTemplate('${x.key}')">${x.icon} ${x.title}</button>`).join('');
}

async function newPage() {
  const p = await api('/api/pages', {method: 'POST', body: JSON.stringify({title: 'Untitled'})});
  await loadPages(); openPage(p.id);
}

async function openPage(id) {
  currentPage = await api('/api/pages/' + id);
  document.getElementById('editorView').classList.remove('hidden');
  document.getElementById('kanbanView').classList.add('hidden');
  document.getElementById('tablesView').classList.add('hidden');
  document.getElementById('pageIcon').textContent = currentPage.icon;
  document.getElementById('pageTitle').value = currentPage.title;
  document.getElementById('pageTags').value = currentPage.tags || '';
  renderBlocks();
  loadPages();
}

function renderBlocks() {
  const el = document.getElementById('blocks');
  el.innerHTML = (currentPage.blocks || []).map(b => {
    const esc = s => (s || '').replace(/</g, '&lt;');
    if (b.type === 'todo')
      return `<div class="block"><input type="checkbox" ${b.checked ? 'checked' : ''} onchange="toggleTodo(${b.id}, this.checked)">
        <input type="text" value="${esc(b.content)}" onchange="editBlock(${b.id}, this.value)"><button class="del-btn" onclick="delBlock(${b.id})">✕</button></div>`;
    if (b.type === 'divider') return `<div class="block"><hr style="flex:1"><button class="del-btn" onclick="delBlock(${b.id})">✕</button></div>`;
    if (b.type === 'code')
      return `<div class="block"><textarea class="code-block" rows="3" onchange="editBlock(${b.id}, this.value)">${esc(b.content)}</textarea><button class="del-btn" onclick="delBlock(${b.id})">✕</button></div>`;
    if (b.type === 'quote')
      return `<div class="block"><div class="quote" style="flex:1"><input type="text" value="${esc(b.content)}" onchange="editBlock(${b.id}, this.value)"></div><button class="del-btn" onclick="delBlock(${b.id})">✕</button></div>`;
    const tag = b.type === 'h1' ? 'h1' : b.type === 'h2' ? 'h2' : null;
    const prefix = b.type === 'bullet' ? '• ' : b.type === 'numbered' ? '1. ' : '';
    const inner = tag ? `<${tag}>${esc(b.content) || '&nbsp;'}</${tag}>` : esc(b.content);
    return `<div class="block"><span>${prefix}</span><input type="text" value="${esc(b.content)}" onchange="editBlock(${b.id}, this.value)"><button class="del-btn" onclick="delBlock(${b.id})">✕</button></div>`;
  }).join('') || '<p class="hint">Empty page — add a block above.</p>';
}

async function addBlock(type) {
  if (!currentPage) return alert('Create or open a page first.');
  await api(`/api/pages/${currentPage.id}/blocks`, {method: 'POST', body: JSON.stringify({type, content: type === 'h1' ? 'Heading' : ''})});
  openPage(currentPage.id);
}
async function editBlock(id, content) { await api('/api/blocks/' + id, {method: 'PUT', body: JSON.stringify({content})}); }
async function toggleTodo(id, checked) { await api('/api/blocks/' + id, {method: 'PUT', body: JSON.stringify({checked})}); }
async function delBlock(id) { await api('/api/blocks/' + id, {method: 'DELETE'}); openPage(currentPage.id); }
async function renamePage() {
  const t = document.getElementById('pageTitle').value;
  await api('/api/pages/' + currentPage.id, {method: 'PUT', body: JSON.stringify({title: t})});
  loadPages();
}
async function saveTags() {
  const t = document.getElementById('pageTags').value;
  await api('/api/pages/' + currentPage.id, {method: 'PUT', body: JSON.stringify({tags: t})});
}
async function useTemplate(key) {
  const p = await api(`/api/templates/${key}/create`, {method: 'POST'});
  await loadPages(); openPage(p.id);
}
function exportPage(fmt) {
  if (!currentPage) return alert('Open a page first.');
  window.open(`/api/pages/${currentPage.id}/export?format=${fmt}`, '_blank');
}
async function doSearch(q) {
  const box = document.getElementById('searchResults');
  if (!q.trim()) { box.innerHTML = ''; return; }
  const r = await api('/api/search?q=' + encodeURIComponent(q));
  box.innerHTML = [...r.pages.map(p => `<div onclick="openPage(${p.id})">📄 ${p.title}</div>`),
    ...r.tasks.map(t => `<div>✅ ${t.title}</div>`)].join('') || '<div>No results</div>';
}
async function showKanban() {
  document.getElementById('editorView').classList.add('hidden');
  document.getElementById('tablesView').classList.add('hidden');
  document.getElementById('kanbanView').classList.remove('hidden');
  const k = await api('/api/kanban');
  const cols = {todo: 'To do', in_progress: 'In progress', done: 'Done'};
  document.getElementById('kanbanBoard').innerHTML = Object.entries(cols).map(([key, label]) =>
    `<div class="kanban-col"><h3>${label} (${k[key].length})</h3>${k[key].map(t =>
      `<div class="kanban-card"><b>${t.title}</b><div class="meta">${t.priority} · ${t.due_date || 'no due date'}</div>
      ${key !== 'todo' ? `<button onclick="moveTask(${t.id},'todo')">← To do</button>` : ''}
      ${key !== 'in_progress' ? `<button onclick="moveTask(${t.id},'in_progress')">→ Doing</button>` : ''}
      ${key !== 'done' ? `<button onclick="moveTask(${t.id},'done')">✓ Done</button>` : ''}
      <button onclick="delTask(${t.id})">✕</button></div>`).join('') || '<p class="hint">Nothing here yet.</p>'}</div>`).join('');
}
async function addTask() {
  const title = document.getElementById('taskTitle').value.trim();
  if (!title) return;
  await api('/api/tasks', {method: 'POST', body: JSON.stringify({title, priority: document.getElementById('taskPriority').value, due_date: document.getElementById('taskDue').value})});
  document.getElementById('taskTitle').value = '';
  showKanban();
}
async function moveTask(id, status) { await api('/api/tasks/' + id, {method: 'PUT', body: JSON.stringify({status})}); showKanban(); }
async function delTask(id) { await api('/api/tasks/' + id, {method: 'DELETE'}); showKanban(); }
async function showTables() {
  document.getElementById('editorView').classList.add('hidden');
  document.getElementById('kanbanView').classList.add('hidden');
  document.getElementById('tablesView').classList.remove('hidden');
  const tables = await api('/api/tables');
  document.getElementById('tablesList').innerHTML = tables.map(t =>
    `<h3>${t.name}</h3><table class="data-table"><tr>${t.columns.map(c => `<th>${c}</th>`).join('')}</tr>
    ${t.rows.map(r => `<tr>${t.columns.map(c => `<td>${r.data[c] || ''}</td>`).join('')}</tr>`).join('')}</table>`).join('')
    || '<p class="hint">No databases yet — create one from the API or a sample workspace.</p>';
}
loadPages(); loadTemplates();
