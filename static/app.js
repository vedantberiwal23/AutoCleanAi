/* ═══════════════════════════════════════════════════
   AutoClean AI — Frontend Application Logic
   ═══════════════════════════════════════════════════ */

const API = '';
let currentView = 'dashboard';

// ─── NAVIGATION ───────────────────────────────────

document.querySelectorAll('.nav-link').forEach(link => {
    link.addEventListener('click', e => {
        e.preventDefault();
        const view = link.dataset.view;
        switchView(view);
    });
});

// ─── SCROLL ANIMATIONS ──────────────────────────────
const observerOptions = {
    root: null,
    rootMargin: '0px',
    threshold: 0.1
};

const scrollObserver = new IntersectionObserver((entries, observer) => {
    entries.forEach(entry => {
        if (entry.isIntersecting) {
            entry.target.classList.add('is-visible');
        }
    });
}, observerOptions);

function observeNewElements() {
    document.querySelectorAll('.scroll-animate').forEach(el => {
        scrollObserver.observe(el);
    });
}

function switchView(view) {
    currentView = view;
    document.querySelectorAll('.nav-link').forEach(l => l.classList.remove('active'));
    document.querySelector(`[data-view="${view}"]`).classList.add('active');

    document.querySelectorAll('.view').forEach(v => v.classList.remove('active'));
    const activeView = document.getElementById(`view-${view}`);
    activeView.classList.add('active');

    const titles = { dashboard: 'Overview', duplicates: 'Storage Analysis', agent: 'Assistant', quarantine: 'Vault', logs: 'Activity' };
    document.getElementById('page-title').textContent = titles[view] || 'Overview';

    if (view === 'quarantine') loadQuarantine();
    if (view === 'logs') loadLogs();
    
    // Trigger scroll animations for new view
    setTimeout(observeNewElements, 50);
}

// ─── SIDEBAR TOGGLE ───────────────────────────────

document.getElementById('sidebar-toggle').addEventListener('click', () => {
    document.getElementById('sidebar').classList.toggle('open');
});

// ─── SCAN ─────────────────────────────────────────

document.getElementById('scan-btn').addEventListener('click', performScan);
document.getElementById('folder-input').addEventListener('keydown', e => {
    if (e.key === 'Enter') performScan();
});

async function performScan() {
    const folder = document.getElementById('folder-input').value.trim();
    if (!folder) { showToast('Please enter a folder path', 'error'); return; }

    const btn = document.getElementById('scan-btn');
    btn.disabled = true;
    btn.innerHTML = '<i class="fas fa-spinner fa-spin"></i> <span>Scanning...</span>';
    setStatus('Scanning...', 'working');

    try {
        const resp = await fetch(`${API}/api/scan`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ folder })
        });

        const data = await resp.json();
        if (data.error) { showToast(data.error, 'error'); return; }

        // Update stats
        document.getElementById('stat-files-count').textContent = data.total_files.toLocaleString();
        document.getElementById('stat-size-value').textContent = data.total_size_formatted;

        // Category breakdown
        renderCategories(data.categories, data.total_size);

        // Largest files via storage-stats
        const statsResp = await fetch(`${API}/api/storage-stats`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ folder })
        });
        const statsData = await statsResp.json();
        if (statsData.largest_files) renderLargestFiles(statsData.largest_files);

        showToast(`Scanned ${data.total_files.toLocaleString()} files (${data.total_size_formatted})`, 'success');
        loadQuarantineCount();
    } catch (err) {
        showToast('Scan failed: ' + err.message, 'error');
    } finally {
        btn.disabled = false;
        btn.innerHTML = '<i class="fas fa-magnifying-glass"></i> <span>Scan</span>';
        setStatus('System Ready', 'ready');
    }
}

// ─── RENDER CATEGORIES ────────────────────────────

const CATEGORY_CONFIG = {
    image:    { icon: 'fas fa-image', label: 'Images' },
    document: { icon: 'fas fa-file-alt', label: 'Documents' },
    audio:    { icon: 'fas fa-music', label: 'Audio' },
    video:    { icon: 'fas fa-film', label: 'Video' },
    archive:  { icon: 'fas fa-file-zipper', label: 'Archives' },
    code:     { icon: 'fas fa-code', label: 'Code' },
    other:    { icon: 'fas fa-file', label: 'Other' },
};

function formatSize(bytes) {
    if (!bytes || bytes === 0) return '0 B';
    const units = ['B', 'KB', 'MB', 'GB', 'TB'];
    let i = 0;
    while (bytes >= 1024 && i < units.length - 1) { bytes /= 1024; i++; }
    return `${bytes.toFixed(1)} ${units[i]}`;
}

function renderCategories(categories, totalSize) {
    const container = document.getElementById('category-chart');
    if (!categories || Object.keys(categories).length === 0) {
        container.innerHTML = '<div class="empty-state"><i class="fas fa-folder-open"></i><p>No files found</p></div>';
        return;
    }

    const sorted = Object.entries(categories).sort((a, b) => b[1].size - a[1].size);
    const maxSize = sorted[0][1].size;

    container.innerHTML = sorted.map(([cat, info]) => {
        const cfg = CATEGORY_CONFIG[cat] || CATEGORY_CONFIG.other;
        const pct = maxSize > 0 ? (info.size / maxSize * 100) : 0;
        return `
            <div class="category-row">
                <div class="category-icon cat-${cat}"><i class="${cfg.icon}"></i></div>
                <div class="category-info">
                    <div class="cat-name">${cfg.label}</div>
                    <div class="cat-detail">${info.count} files • ${formatSize(info.size)}</div>
                </div>
                <div class="category-bar-wrapper">
                    <div class="category-bar bar-${cat}" style="width: ${pct}%"></div>
                </div>
            </div>
        `;
    }).join('');
}

function renderLargestFiles(files) {
    const container = document.getElementById('largest-files');
    if (!files || files.length === 0) {
        container.innerHTML = '<div class="empty-state"><i class="fas fa-file-arrow-up"></i><p>No files found</p></div>';
        return;
    }

    container.innerHTML = files.slice(0, 10).map(f => {
        const cat = f.category || 'other';
        const cfg = CATEGORY_CONFIG[cat] || CATEGORY_CONFIG.other;
        return `
            <div class="file-row">
                <div class="file-icon cat-${cat}"><i class="${cfg.icon}"></i></div>
                <span class="file-name" title="${f.path}">${f.name}</span>
                <span class="file-size">${f.size_formatted || formatSize(f.size)}</span>
            </div>
        `;
    }).join('');
}

// ─── DUPLICATES ───────────────────────────────────

document.getElementById('find-duplicates-btn').addEventListener('click', findDuplicates);

async function findDuplicates() {
    const btn = document.getElementById('find-duplicates-btn');
    const resultsEl = document.getElementById('duplicates-results');
    const loadingEl = document.getElementById('duplicates-loading');

    btn.disabled = true;
    loadingEl.style.display = 'block';
    resultsEl.innerHTML = '';
    setStatus('Detecting duplicates...', 'working');

    try {
        const resp = await fetch(`${API}/api/duplicates`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' }
        });
        const data = await resp.json();

        if (data.error) { showToast(data.error, 'error'); resultsEl.innerHTML = `<div class="empty-state"><i class="fas fa-exclamation-triangle"></i><p>${data.error}</p></div>`; return; }

        document.getElementById('stat-dup-count').textContent = data.total_groups;
        updateBadge('duplicates', data.total_groups);

        let html = '';

        if (data.total_groups === 0) {
            html = '<div class="empty-state"><i class="fas fa-check-circle" style="color:var(--accent-green)"></i><p>No duplicates found! Your files are clean.</p></div>';
        } else {
            // Show delete all button
            if (data.exact_count > 0) {
                document.getElementById('delete-all-exact-btn').style.display = 'inline-flex';
            }

            // Exact duplicates
            if (data.exact && data.exact.length > 0) {
                html += `<div class="dup-section-title"><i class="fas fa-copy" style="color:var(--accent-red)"></i> Exact Duplicates <span class="dup-count">${data.exact.length} groups</span></div>`;
                html += data.exact.map((g, idx) => renderDupCard(g, 'exact', idx)).join('');
            }

            // Near-duplicate images
            if (data.near_images && data.near_images.length > 0) {
                html += `<div class="dup-section-title" style="margin-top:20px"><i class="fas fa-images" style="color:var(--accent-purple)"></i> Similar Images <span class="dup-count">${data.near_images.length} groups</span></div>`;
                html += data.near_images.map((g, idx) => renderDupCard(g, 'near', idx)).join('');
            }

            // Near-duplicate documents
            if (data.near_documents && data.near_documents.length > 0) {
                html += `<div class="dup-section-title" style="margin-top:20px"><i class="fas fa-file-lines" style="color:var(--accent-cyan)"></i> Similar Documents <span class="dup-count">${data.near_documents.length} groups</span></div>`;
                html += data.near_documents.map((g, idx) => renderDupCard(g, 'near', idx)).join('');
            }
        }

        resultsEl.innerHTML = html;
        showToast(`Found ${data.total_groups} duplicate group(s)`, data.total_groups > 0 ? 'info' : 'success');
    } catch (err) {
        showToast('Duplicate detection failed: ' + err.message, 'error');
        resultsEl.innerHTML = '<div class="empty-state"><i class="fas fa-exclamation-triangle"></i><p>Detection failed</p></div>';
    } finally {
        btn.disabled = false;
        loadingEl.style.display = 'none';
        setStatus('System Ready', 'ready');
    }
}

function renderDupCard(group, type, idx) {
    const simClass = type === 'exact' ? 'exact' : 'near';
    const simLabel = type === 'exact' ? '100% Match' : `${group.similarity}% Similar`;

    const filesHtml = group.files.map(f => {
        const isBest = f.path === group.best;
        return `
            <div class="dup-file">
                ${isBest ? '<span class="best-badge">Keep</span>' : '<span style="width:35px"></span>'}
                <span class="dup-file-name" title="${f.path}">${f.name}</span>
                <span class="dup-file-size">${f.size_formatted || formatSize(f.size)}</span>
            </div>
        `;
    }).join('');

    const dupeFiles = group.files.filter(f => f.path !== group.best).map(f => f.path);

    return `
        <div class="dup-card">
            <div class="dup-card-header">
                <span class="dup-similarity ${simClass}">${simLabel}</span>
                <span class="dup-savings">Save ${group.potential_savings}</span>
            </div>
            <div class="dup-card-body">${filesHtml}</div>
            <div class="dup-card-footer">
                <button class="btn-danger btn-sm" onclick='deleteDuplicates(${JSON.stringify(dupeFiles)})'>
                    <i class="fas fa-trash"></i> Delete Copies
                </button>
            </div>
        </div>
    `;
}

// Delete all exact duplicates
document.getElementById('delete-all-exact-btn').addEventListener('click', () => {
    showConfirmModal(
        'Delete All Exact Duplicates',
        'This will move all exact duplicate copies to quarantine. The best file from each group will be kept. You can restore any file later.',
        async () => {
            try {
                const resp = await fetch(`${API}/api/duplicates`, { method: 'POST', headers: { 'Content-Type': 'application/json' } });
                const data = await resp.json();

                if (data.exact) {
                    const allDupes = [];
                    for (const g of data.exact) {
                        for (const f of g.files) {
                            if (f.path !== g.best) allDupes.push(f.path);
                        }
                    }
                    if (allDupes.length > 0) await deleteDuplicates(allDupes);
                }
            } catch (err) {
                showToast('Failed: ' + err.message, 'error');
            }
        }
    );
});

async function deleteDuplicates(filePaths) {
    try {
        setStatus('Deleting files...', 'working');
        const resp = await fetch(`${API}/api/delete`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ files: filePaths })
        });
        const data = await resp.json();

        const successes = data.results.filter(r => r.success).length;
        showToast(`Moved ${successes} file(s) to quarantine`, 'success');
        loadQuarantineCount();

        // Re-run duplicate detection to refresh UI
        setTimeout(() => findDuplicates(), 500);
    } catch (err) {
        showToast('Delete failed: ' + err.message, 'error');
    } finally {
        setStatus('System Ready', 'ready');
    }
}

// ─── AI CHAT ──────────────────────────────────────

const chatInput = document.getElementById('chat-input');
const chatMessages = document.getElementById('chat-messages');
let chatStarted = false;

document.getElementById('chat-send-btn').addEventListener('click', sendChat);
chatInput.addEventListener('keydown', e => {
    if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); sendChat(); }
});

// Auto-resize textarea
chatInput.addEventListener('input', () => {
    chatInput.style.height = 'auto';
    chatInput.style.height = Math.min(chatInput.scrollHeight, 120) + 'px';
});

function sendSuggestion(text) {
    chatInput.value = text;
    sendChat();
}

async function sendChat() {
    const message = chatInput.value.trim();
    if (!message) return;

    if (!chatStarted) {
        chatMessages.innerHTML = '';
        chatStarted = true;
    }

    // Add user bubble
    appendChatBubble(message, 'user');
    chatInput.value = '';
    chatInput.style.height = 'auto';

    // Show typing indicator
    const typingEl = document.createElement('div');
    typingEl.className = 'typing-indicator';
    typingEl.innerHTML = '<span></span><span></span><span></span>';
    chatMessages.appendChild(typingEl);
    chatMessages.scrollTop = chatMessages.scrollHeight;

    try {
        const resp = await fetch(`${API}/api/chat`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ message })
        });
        const data = await resp.json();

        typingEl.remove();

        let responseHtml = data.message;
        if (data.action) {
            responseHtml += `<div class="action-tag"><i class="fas fa-bolt"></i> Action: ${data.action.type}</div>`;
        }

        appendChatBubble(responseHtml, 'assistant');

        // If there was an action result, refresh relevant views
        if (data.action_result) {
            if (data.action_result.type === 'scan') {
                showToast(`Scanned ${data.action_result.total_files} files`, 'success');
                performScan();
            } else if (data.action_result.type === 'delete') {
                const s = data.action_result.results.filter(r => r.success).length;
                showToast(`Moved ${s} file(s) to quarantine`, 'success');
                loadQuarantineCount();
            } else if (data.action_result.type === 'restore') {
                const s = data.action_result.results.filter(r => r.success).length;
                showToast(`Restored ${s} file(s)`, 'success');
                loadQuarantineCount();
            } else if (data.action_result.type === 'find_duplicates') {
                switchView('duplicates');
                findDuplicates();
            }
        }
    } catch (err) {
        typingEl.remove();
        appendChatBubble('Sorry, there was an error connecting to the server.', 'assistant');
    }
}

function appendChatBubble(content, role) {
    const bubble = document.createElement('div');
    bubble.className = `chat-bubble ${role}`;
    bubble.innerHTML = content;
    chatMessages.appendChild(bubble);
    chatMessages.scrollTop = chatMessages.scrollHeight;
}

// ─── QUARANTINE ───────────────────────────────────

document.getElementById('refresh-quarantine-btn').addEventListener('click', loadQuarantine);

async function loadQuarantine() {
    try {
        const resp = await fetch(`${API}/api/quarantine`);
        const data = await resp.json();

        document.getElementById('quarantine-total').textContent = `${data.total_count} files`;
        document.getElementById('quarantine-size').textContent = data.total_size_formatted;
        document.getElementById('stat-quarantine-count').textContent = data.total_count;
        updateBadge('quarantine', data.total_count);

        const container = document.getElementById('quarantine-list');

        if (!data.items || data.items.length === 0) {
            container.innerHTML = '<div class="empty-state"><i class="fas fa-shield-halved"></i><p>No files in quarantine</p></div>';
            return;
        }

        container.innerHTML = `
            <table class="quarantine-table">
                <thead><tr>
                    <th>File</th>
                    <th>Original Location</th>
                    <th>Size</th>
                    <th>Category</th>
                    <th>Moved At</th>
                    <th>Action</th>
                </tr></thead>
                <tbody>
                    ${data.items.map(q => `
                        <tr>
                            <td title="${q.filename}">${q.filename}</td>
                            <td title="${q.original_path}">${q.original_path}</td>
                            <td>${formatSize(q.size)}</td>
                            <td><span class="category-icon cat-${q.category || 'other'}" style="width:24px;height:24px;border-radius:4px;font-size:0.7rem;display:inline-flex"><i class="${(CATEGORY_CONFIG[q.category] || CATEGORY_CONFIG.other).icon}"></i></span></td>
                            <td>${formatDate(q.moved_at)}</td>
                            <td><button class="btn-secondary btn-sm" onclick="restoreFile('${q.id}')"><i class="fas fa-undo"></i> Restore</button></td>
                        </tr>
                    `).join('')}
                </tbody>
            </table>
        `;
    } catch (err) {
        showToast('Failed to load quarantine', 'error');
    }
}

async function restoreFile(quarantineId) {
    try {
        setStatus('Restoring file...', 'working');
        const resp = await fetch(`${API}/api/restore`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ ids: [quarantineId] })
        });
        const data = await resp.json();

        const result = data.results[0];
        if (result.success) {
            showToast(`Restored to: ${result.restored_to}`, 'success');
        } else {
            showToast(`Restore failed: ${result.error}`, 'error');
        }

        loadQuarantine();
    } catch (err) {
        showToast('Restore failed: ' + err.message, 'error');
    } finally {
        setStatus('System Ready', 'ready');
    }
}

async function loadQuarantineCount() {
    try {
        const resp = await fetch(`${API}/api/quarantine`);
        const data = await resp.json();
        document.getElementById('stat-quarantine-count').textContent = data.total_count;
        updateBadge('quarantine', data.total_count);
    } catch {}
}

// ─── LOGS ─────────────────────────────────────────

document.getElementById('refresh-logs-btn').addEventListener('click', loadLogs);
document.getElementById('log-filter').addEventListener('input', filterLogs);

let allLogs = [];

async function loadLogs() {
    try {
        const resp = await fetch(`${API}/api/logs`);
        const data = await resp.json();
        allLogs = data.logs || [];
        renderLogs(allLogs);
    } catch (err) {
        showToast('Failed to load logs', 'error');
    }
}

function renderLogs(logs) {
    const container = document.getElementById('logs-list');

    if (!logs || logs.length === 0) {
        container.innerHTML = '<div class="empty-state"><i class="fas fa-clock-rotate-left"></i><p>No logs yet</p></div>';
        return;
    }

    container.innerHTML = logs.slice().reverse().map(log => {
        const isRestore = log.toLowerCase().includes('restored');
        const icon = isRestore ? 'fas fa-undo' : 'fas fa-arrow-right';
        return `
            <div class="log-entry ${isRestore ? 'restored' : ''}">
                <span class="log-icon"><i class="${icon}"></i></span>
                <span class="log-text">${escapeHtml(log)}</span>
            </div>
        `;
    }).join('');
}

function filterLogs() {
    const query = document.getElementById('log-filter').value.toLowerCase();
    const filtered = allLogs.filter(l => l.toLowerCase().includes(query));
    renderLogs(filtered);
}

// ─── UTILITIES ────────────────────────────────────

function formatDate(isoStr) {
    if (!isoStr) return '--';
    try {
        const d = new Date(isoStr);
        return d.toLocaleDateString() + ' ' + d.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
    } catch { return isoStr; }
}

function escapeHtml(text) {
    const div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
}

function updateBadge(name, count) {
    const badge = document.getElementById(`badge-${name}`);
    if (badge) {
        badge.textContent = count;
        badge.style.display = count > 0 ? 'inline' : 'none';
    }
}

function setStatus(text, type) {
    const indicator = document.getElementById('status-indicator');
    const dot = indicator.querySelector('.status-dot');
    indicator.querySelector('span').textContent = text;

    dot.style.background = type === 'working' ? 'var(--accent-orange)' : 'var(--accent-green)';
    dot.style.boxShadow = type === 'working'
        ? '0 0 8px rgba(249,115,22,0.5)'
        : '0 0 8px rgba(34,197,94,0.5)';
}

// ─── TOAST ────────────────────────────────────────

function showToast(message, type = 'info') {
    const container = document.getElementById('toast-container');
    const icons = { success: 'fas fa-check-circle', error: 'fas fa-times-circle', info: 'fas fa-info-circle' };

    const toast = document.createElement('div');
    toast.className = `toast ${type}`;
    toast.innerHTML = `
        <span class="toast-icon"><i class="${icons[type] || icons.info}"></i></span>
        <span>${escapeHtml(message)}</span>
    `;

    container.appendChild(toast);
    setTimeout(() => {
        toast.style.animation = 'fadeOut 0.3s ease forwards';
        setTimeout(() => toast.remove(), 300);
    }, 4000);
}

// ─── MODAL ────────────────────────────────────────

let modalCallback = null;

function showConfirmModal(title, body, onConfirm) {
    document.getElementById('modal-title').textContent = title;
    document.getElementById('modal-body').innerHTML = `<p>${body}</p>`;
    document.getElementById('confirm-modal').classList.add('active');
    modalCallback = onConfirm;
}

function closeModal() {
    document.getElementById('confirm-modal').classList.remove('active');
    modalCallback = null;
}

document.getElementById('modal-confirm-btn').addEventListener('click', () => {
    if (modalCallback) modalCallback();
    closeModal();
});

document.querySelector('.modal-backdrop').addEventListener('click', closeModal);

// ─── INIT ─────────────────────────────────────────

(async function init() {
    loadQuarantineCount();
})();
