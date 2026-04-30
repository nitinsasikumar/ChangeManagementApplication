/* ============================================================
   CyberChange Manager — Single-Page Application
   Vanilla JS — no framework dependencies
   ============================================================ */

'use strict';

// ── API Client ───────────────────────────────────────────────────────────────

const API_BASE = '';  // Same origin — FastAPI serves both API and frontend

const api = {
  _token: null,

  setToken(token) { this._token = token; },
  clearToken()    { this._token = null; },

  _headers() {
    const h = { 'Content-Type': 'application/json' };
    if (this._token) h['Authorization'] = `Bearer ${this._token}`;
    return h;
  },

  async _handleResponse(res) {
    const data = await res.json().catch(() => ({}));
    if (!res.ok) {
      const msg = data.detail || data.message || `HTTP ${res.status}`;
      throw new Error(typeof msg === 'string' ? msg : JSON.stringify(msg));
    }
    return data;
  },

  get(path)           { return fetch(API_BASE + path, { headers: this._headers() }).then(r => this._handleResponse(r)); },
  post(path, body)    { return fetch(API_BASE + path, { method: 'POST',   headers: this._headers(), body: JSON.stringify(body) }).then(r => this._handleResponse(r)); },
  put(path, body)     { return fetch(API_BASE + path, { method: 'PUT',    headers: this._headers(), body: JSON.stringify(body) }).then(r => this._handleResponse(r)); },
  delete(path)        { return fetch(API_BASE + path, { method: 'DELETE', headers: this._headers() }).then(r => this._handleResponse(r)); },
};


// ── State ────────────────────────────────────────────────────────────────────

const state = {
  user: null,
  token: null,
  currentView: null,
  pendingApprovalCount: 0,
};


// ── Toast Notifications ──────────────────────────────────────────────────────

function toast(message, type = 'info', duration = 4000) {
  const icons = { success: '✅', error: '❌', info: 'ℹ️' };
  const container = document.getElementById('toast-container');
  const el = document.createElement('div');
  el.className = `toast ${type}`;
  el.innerHTML = `<span>${icons[type] || ''}</span><span>${message}</span>`;
  container.appendChild(el);
  setTimeout(() => { el.style.opacity = '0'; el.style.transform = 'translateX(100%)'; el.style.transition = '0.3s'; setTimeout(() => el.remove(), 300); }, duration);
}


// ── Helpers ──────────────────────────────────────────────────────────────────

function fmt(dateStr) {
  if (!dateStr) return '—';
  const d = new Date(dateStr);
  return d.toLocaleDateString('en-GB', { day: '2-digit', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit' });
}

function fmtDate(dateStr) {
  if (!dateStr) return '—';
  return new Date(dateStr).toLocaleDateString('en-GB', { day: '2-digit', month: 'short', year: 'numeric' });
}

function statusBadge(status) {
  const map = {
    'Draft':            'badge-draft',
    'Pending Approval': 'badge-pending',
    'Approved':         'badge-approved',
    'Rejected':         'badge-rejected',
    'Implemented':      'badge-implemented',
  };
  const icons = {
    'Draft': '📝', 'Pending Approval': '⏳', 'Approved': '✅', 'Rejected': '❌', 'Implemented': '🚀',
  };
  return `<span class="badge ${map[status] || ''}">${icons[status] || ''} ${status}</span>`;
}

function riskBadge(risk) {
  const cls = { Low: 'badge-risk-low', Medium: 'badge-risk-medium', High: 'badge-risk-high', Critical: 'badge-risk-critical' };
  return `<span class="badge ${cls[risk] || ''}">${risk}</span>`;
}

function typeBadge(type) {
  const cls = type === 'Emergency/Critical' ? 'badge-emergency' : 'badge-standard';
  const icon = type === 'Emergency/Critical' ? '🚨' : '📋';
  return `<span class="badge ${cls}">${icon} ${type}</span>`;
}

function escHtml(str) {
  const div = document.createElement('div');
  div.textContent = str ?? '';
  return div.innerHTML;
}

function setLoading(containerId, isLoading) {
  const el = document.getElementById(containerId);
  if (!el) return;
  if (isLoading) {
    el.innerHTML = `<div class="loading-overlay"><div class="spinner"></div> Loading…</div>`;
  }
}

function showView(viewId) {
  document.querySelectorAll('.view').forEach(v => v.classList.remove('active'));
  const el = document.getElementById(viewId);
  if (el) el.classList.add('active');

  document.querySelectorAll('.nav-item').forEach(n => {
    n.classList.toggle('active', n.dataset.view === viewId.replace('view-', ''));
  });

  state.currentView = viewId;
  document.querySelector('.page-body').scrollTop = 0;
}


// ── Auth ─────────────────────────────────────────────────────────────────────

async function login(email, password) {
  const data = await api.post('/api/auth/login', { email, password });
  state.token = data.access_token;
  state.user  = data.user;
  api.setToken(state.token);
  localStorage.setItem('cm_token', state.token);
  initApp();
}

function logout() {
  state.token = null;
  state.user  = null;
  api.clearToken();
  localStorage.removeItem('cm_token');
  showLoginScreen();
}

async function tryAutoLogin() {
  const savedToken = localStorage.getItem('cm_token');
  if (!savedToken) return false;
  api.setToken(savedToken);
  try {
    const user = await api.get('/api/auth/me');
    state.token = savedToken;
    state.user  = user;
    return true;
  } catch {
    localStorage.removeItem('cm_token');
    api.clearToken();
    return false;
  }
}


// ── Layout ───────────────────────────────────────────────────────────────────

function showLoginScreen() {
  document.getElementById('login-screen').style.display = 'flex';
  document.getElementById('app').style.display = 'none';
}

function showAppScreen() {
  document.getElementById('login-screen').style.display = 'none';
  document.getElementById('app').style.display = 'flex';
}

function renderSidebar() {
  const { user } = state;
  const isAdmin = user.role === 'Admin';
  const isCAB   = user.role === 'CAB Member';

  document.getElementById('sidebar-user-name').textContent = user.name;
  document.getElementById('sidebar-user-role').textContent = user.role;
  document.getElementById('sidebar-user-avatar').textContent = user.name.charAt(0).toUpperCase();

  const adminNav = document.getElementById('nav-admin-section');
  if (adminNav) adminNav.style.display = isAdmin ? '' : 'none';
}

async function updatePendingBadge() {
  try {
    const stats = await api.get('/api/dashboard/stats');
    const count = stats.pending_my_approval || 0;
    state.pendingApprovalCount = count;
    const badge = document.getElementById('pending-badge');
    if (badge) {
      badge.textContent = count;
      badge.style.display = count > 0 ? '' : 'none';
    }
  } catch { /* silent */ }
}


// ── Dashboard ─────────────────────────────────────────────────────────────────

async function loadDashboard() {
  showView('view-dashboard');
  setLoading('dashboard-stats', true);
  setLoading('dashboard-activity', true);

  try {
    const [stats, activity] = await Promise.all([
      api.get('/api/dashboard/stats'),
      api.get('/api/dashboard/activity?limit=15'),
    ]);

    renderDashboardStats(stats);
    renderActivityFeed(activity);
  } catch (err) {
    toast(err.message, 'error');
  }
}

function renderDashboardStats(stats) {
  const byStatus = stats.by_status || {};
  const byType   = stats.by_type || {};

  document.getElementById('dashboard-stats').innerHTML = `
    <div class="stats-grid">
      <div class="stat-card" style="--accent-color: #06b6d4">
        <div class="stat-icon">📊</div>
        <div class="stat-value">${stats.total_changes}</div>
        <div class="stat-label">Total Changes</div>
      </div>
      <div class="stat-card" style="--accent-color: #d97706">
        <div class="stat-icon">⏳</div>
        <div class="stat-value">${byStatus['Pending Approval'] || 0}</div>
        <div class="stat-label">Pending Approval</div>
      </div>
      <div class="stat-card" style="--accent-color: #16a34a">
        <div class="stat-icon">✅</div>
        <div class="stat-value">${byStatus['Approved'] || 0}</div>
        <div class="stat-label">Approved</div>
      </div>
      <div class="stat-card" style="--accent-color: #dc2626">
        <div class="stat-icon">❌</div>
        <div class="stat-value">${byStatus['Rejected'] || 0}</div>
        <div class="stat-label">Rejected</div>
      </div>
      <div class="stat-card" style="--accent-color: #7c3aed">
        <div class="stat-icon">🚀</div>
        <div class="stat-value">${byStatus['Implemented'] || 0}</div>
        <div class="stat-label">Implemented</div>
      </div>
      <div class="stat-card" style="--accent-color: #dc2626">
        <div class="stat-icon">🚨</div>
        <div class="stat-value">${byType['Emergency/Critical'] || 0}</div>
        <div class="stat-label">Emergency Changes</div>
      </div>
      <div class="stat-card" style="--accent-color: #2563eb">
        <div class="stat-icon">👥</div>
        <div class="stat-value">${stats.total_users}</div>
        <div class="stat-label">Active Users</div>
      </div>
      <div class="stat-card" style="--accent-color: #f59e0b">
        <div class="stat-icon">🔔</div>
        <div class="stat-value">${stats.pending_my_approval}</div>
        <div class="stat-label">Awaiting My Vote</div>
      </div>
    </div>`;
}

function renderActivityFeed(items) {
  if (!items.length) {
    document.getElementById('dashboard-activity').innerHTML = `
      <div class="empty-state"><div class="empty-icon">📋</div>
      <div class="empty-title">No activity yet</div></div>`;
    return;
  }

  const actionIcons = {
    CREATED: '📝', UPDATED: '✏️', SUBMITTED: '📤', CAB_ASSIGNED: '👥',
    VOTE_APPROVED: '✅', VOTE_REJECTED: '❌', STATUS_APPROVED: '🎉',
    STATUS_REJECTED: '⛔', IMPLEMENTED: '🚀', AI_ANALYZED: '🤖',
    USER_CREATED: '👤', USER_DEACTIVATED: '🚫',
  };

  document.getElementById('dashboard-activity').innerHTML = `
    <ul class="timeline">
      ${items.map(item => `
        <li class="timeline-item">
          <div class="timeline-dot">${actionIcons[item.action] || '•'}</div>
          <div class="timeline-content">
            <div class="timeline-action">
              ${item.change_title ? `<a href="#" onclick="loadChangeDetail(${item.change_request_id});return false;">CR-${String(item.change_request_id).padStart(4,'0')}: ${escHtml(item.change_title)}</a>` : item.action}
            </div>
            <div class="timeline-detail">${escHtml(item.details || '')}</div>
            <div class="timeline-time">by ${escHtml(item.user_name)} · ${fmt(item.created_at)}</div>
          </div>
        </li>`).join('')}
    </ul>`;
}


// ── Change Requests List ──────────────────────────────────────────────────────

let allChanges = [];

async function loadChangesList() {
  showView('view-changes');
  setLoading('changes-table-body', true);
  try {
    allChanges = await api.get('/api/changes');
    renderChangesTable(allChanges);
  } catch (err) {
    toast(err.message, 'error');
  }
}

function renderChangesTable(changes) {
  const tbody = document.getElementById('changes-table-body');
  if (!changes.length) {
    tbody.innerHTML = `<tr><td colspan="7">
      <div class="empty-state"><div class="empty-icon">📋</div>
      <div class="empty-title">No change requests found</div>
      <div class="empty-desc">Create your first change request to get started</div></div>
    </td></tr>`;
    return;
  }

  tbody.innerHTML = changes.map(c => `
    <tr onclick="loadChangeDetail(${c.id})">
      <td><span style="font-family:monospace;color:var(--text-accent)">CR-${String(c.id).padStart(4,'0')}</span></td>
      <td><span style="font-weight:600;color:var(--text-primary)">${escHtml(c.title)}</span></td>
      <td>${typeBadge(c.change_type)}</td>
      <td>${riskBadge(c.risk_level)}</td>
      <td>${statusBadge(c.status)}</td>
      <td>${escHtml(c.requester.name)}</td>
      <td>${fmtDate(c.planned_date)}</td>
    </tr>`).join('');
}

function filterChanges() {
  const search = document.getElementById('changes-search').value.toLowerCase();
  const status = document.getElementById('changes-status-filter').value;
  const type   = document.getElementById('changes-type-filter').value;

  const filtered = allChanges.filter(c =>
    (!search || c.title.toLowerCase().includes(search) || c.requester.name.toLowerCase().includes(search)) &&
    (!status || c.status === status) &&
    (!type   || c.change_type === type)
  );
  renderChangesTable(filtered);
}


// ── Change Detail ─────────────────────────────────────────────────────────────

async function loadChangeDetail(id) {
  showView('view-change-detail');
  document.getElementById('change-detail-content').innerHTML = `
    <div class="loading-overlay"><div class="spinner"></div> Loading…</div>`;

  try {
    const [change, cabStatus] = await Promise.all([
      api.get(`/api/changes/${id}`),
      api.get(`/api/dashboard/cab-status/${id}`),
    ]);
    renderChangeDetail(change, cabStatus);
  } catch (err) {
    toast(err.message, 'error');
  }
}

function renderChangeDetail(change, cabStatus) {
  const isOwner  = state.user.id === change.requester.id;
  const isAdmin  = state.user.role === 'Admin';
  const isCAB    = state.user.role === 'CAB Member';
  const isDraft  = change.status === 'Draft';
  const isPending = change.status === 'Pending Approval';

  const myVote = change.approvals.find(a => a.user.id === state.user.id);
  const isAssignedCAB = change.cab_assignments.some(a => a.user.id === state.user.id);
  const canVote = isPending && isAssignedCAB && !myVote;
  const canEdit = isDraft && (isOwner || isAdmin);
  const canSubmit = isDraft && (isOwner || isAdmin) && change.cab_assignments.length > 0;
  const canImplement = change.status === 'Approved' && (isOwner || isAdmin);

  const riskFlags = (() => {
    try { return JSON.parse(change.ai_risk_flags || '[]'); } catch { return []; }
  })();

  document.getElementById('change-detail-content').innerHTML = `
    <div class="section-header">
      <div>
        <div style="display:flex;align-items:center;gap:12px;margin-bottom:6px;">
          <span style="font-family:monospace;color:var(--text-accent);font-size:14px;">CR-${String(change.id).padStart(4,'0')}</span>
          ${statusBadge(change.status)}
          ${typeBadge(change.change_type)}
          ${riskBadge(change.risk_level)}
        </div>
        <h1 style="font-size:22px;font-weight:800;color:var(--text-primary);margin:0 0 4px">${escHtml(change.title)}</h1>
        <div style="font-size:12px;color:var(--text-muted)">
          Requested by <strong style="color:var(--text-secondary)">${escHtml(change.requester.name)}</strong>
          · ${change.requester.department}
          · Created ${fmt(change.created_at)}
        </div>
      </div>
      <div style="display:flex;gap:8px;flex-shrink:0;flex-wrap:wrap;">
        ${canEdit ? `<button class="btn btn-secondary btn-sm" onclick="loadEditChange(${change.id})">✏️ Edit</button>` : ''}
        ${canSubmit ? `<button class="btn btn-primary btn-sm" onclick="submitChange(${change.id})">📤 Submit for Approval</button>` : ''}
        ${canImplement ? `<button class="btn btn-success btn-sm" onclick="implementChange(${change.id})">🚀 Mark Implemented</button>` : ''}
        ${canVote ? `<button class="btn btn-success btn-sm" onclick="openVoteModal(${change.id},'Approved')">✅ Approve</button>
                     <button class="btn btn-danger  btn-sm" onclick="openVoteModal(${change.id},'Rejected')">❌ Reject</button>` : ''}
        <button class="btn btn-ghost btn-sm" onclick="loadChangesList()">← Back</button>
      </div>
    </div>

    <div class="detail-grid">
      <!-- Left column -->
      <div>
        <div class="card">
          <div class="card-header"><span class="card-title">📄 Description</span></div>
          <p style="color:var(--text-secondary);line-height:1.8;white-space:pre-wrap">${escHtml(change.description)}</p>
        </div>

        <div class="detail-meta">
          <div class="meta-item"><div class="meta-label">Planned Date</div><div class="meta-value">📅 ${fmtDate(change.planned_date)}</div></div>
          <div class="meta-item"><div class="meta-label">Department</div><div class="meta-value">🏢 ${escHtml(change.requester.department)}</div></div>
          <div class="meta-item"><div class="meta-label">Last Updated</div><div class="meta-value">${fmt(change.updated_at)}</div></div>
          <div class="meta-item"><div class="meta-label">CAB Members</div><div class="meta-value">👥 ${change.cab_assignments.length} assigned</div></div>
        </div>

        ${change.ai_classification ? `
        <div class="ai-result-box">
          <div class="ai-result-header">🤖 AI Analysis (Claude)</div>
          <div class="ai-classification ${change.ai_classification === 'Emergency/Critical' ? 'emergency' : 'standard'}">
            ${change.ai_classification === 'Emergency/Critical' ? '🚨' : '📋'} AI suggests: ${escHtml(change.ai_classification)}
          </div>
          ${change.ai_reasoning ? `<p class="ai-reasoning">${escHtml(change.ai_reasoning)}</p>` : ''}
          ${riskFlags.length ? `
          <strong style="font-size:12px;color:var(--text-muted);text-transform:uppercase;letter-spacing:.05em;">Risk Flags</strong>
          <ul class="risk-flags" style="margin-top:6px">
            ${riskFlags.map(f => `<li class="risk-flag-item">${escHtml(f)}</li>`).join('')}
          </ul>` : ''}
        </div>` : (isDraft ? `
        <button class="btn btn-secondary btn-sm" style="margin-top:4px" onclick="runAIAnalysis(${change.id})">
          🤖 Run AI Analysis
        </button>` : '')}

        <!-- Audit Trail -->
        <div class="card" style="margin-top:20px">
          <div class="card-header"><span class="card-title">🕐 Audit Trail</span></div>
          ${renderAuditTimeline(change.audit_logs)}
        </div>
      </div>

      <!-- Right column -->
      <div>
        <div class="card">
          <div class="card-header"><span class="card-title">👥 CAB Review Status</span></div>
          ${cabStatus.length ? `
          <div class="cab-status-grid">
            ${cabStatus.map(m => `
            <div class="cab-status-card">
              <div class="cab-status-indicator ${m.decision.toLowerCase()}"></div>
              <div>
                <div style="font-size:13px;font-weight:600;color:var(--text-primary)">${escHtml(m.user_name)}</div>
                <div style="font-size:11px;color:var(--text-muted)">${escHtml(m.department)}</div>
                <div style="font-size:11px;margin-top:3px">
                  ${m.decision === 'Pending'
                    ? '<span style="color:var(--status-pending)">⏳ Awaiting decision</span>'
                    : m.decision === 'Approved'
                    ? '<span style="color:var(--status-approved)">✅ Approved</span>'
                    : `<span style="color:var(--status-rejected)">❌ Rejected</span>${m.reason ? `<br><em style="color:var(--text-muted)">"${escHtml(m.reason)}"</em>` : ''}`}
                </div>
                ${m.decided_at ? `<div style="font-size:10px;color:var(--text-muted);margin-top:3px">${fmt(m.decided_at)}</div>` : ''}
              </div>
            </div>`).join('')}
          </div>` : '<p style="color:var(--text-muted);font-size:13px">No CAB members assigned yet.</p>'}
        </div>
      </div>
    </div>`;
}

function renderAuditTimeline(logs) {
  if (!logs.length) return '<p style="color:var(--text-muted);font-size:13px">No audit entries yet.</p>';

  const dotClass = {
    CREATED: 'created', SUBMITTED: 'submitted',
    STATUS_APPROVED: 'approved', VOTE_APPROVED: 'approved',
    STATUS_REJECTED: 'rejected', VOTE_REJECTED: 'rejected',
    IMPLEMENTED: 'implemented',
  };
  const icons = {
    CREATED: '📝', UPDATED: '✏️', SUBMITTED: '📤', CAB_ASSIGNED: '👥',
    VOTE_APPROVED: '✅', VOTE_REJECTED: '❌', STATUS_APPROVED: '🎉',
    STATUS_REJECTED: '⛔', IMPLEMENTED: '🚀', AI_ANALYZED: '🤖',
  };

  const sorted = [...logs].sort((a, b) => new Date(b.created_at) - new Date(a.created_at));
  return `<ul class="timeline">
    ${sorted.map(log => `
    <li class="timeline-item">
      <div class="timeline-dot ${dotClass[log.action] || ''}">${icons[log.action] || '•'}</div>
      <div class="timeline-content">
        <div class="timeline-action">${escHtml(log.action.replace(/_/g,' '))}</div>
        <div class="timeline-detail">${escHtml(log.details || '')}</div>
        <div class="timeline-time">${log.user ? `by ${escHtml(log.user.name)}` : 'System'} · ${fmt(log.created_at)}</div>
      </div>
    </li>`).join('')}
  </ul>`;
}


// ── Create / Edit Change ──────────────────────────────────────────────────────

let cabMembers = [];

async function loadCreateChange() {
  showView('view-create-change');
  try {
    cabMembers = await api.get('/api/users/cab-members');
    renderChangeForm(null);
  } catch (err) {
    toast(err.message, 'error');
  }
}

async function loadEditChange(id) {
  showView('view-create-change');
  try {
    const [change, cabs] = await Promise.all([
      api.get(`/api/changes/${id}`),
      api.get('/api/users/cab-members'),
    ]);
    cabMembers = cabs;
    renderChangeForm(change);
  } catch (err) {
    toast(err.message, 'error');
  }
}

function renderChangeForm(change) {
  const isEdit = !!change;
  const selectedCABIds = isEdit ? change.cab_assignments.map(a => a.user.id) : [];

  const plannedValue = isEdit
    ? new Date(change.planned_date).toISOString().slice(0, 16)
    : '';

  document.getElementById('change-form-title').textContent = isEdit ? `Edit CR-${String(change.id).padStart(4,'0')}` : 'New Change Request';

  document.getElementById('change-form-content').innerHTML = `
    <form id="change-form" onsubmit="handleSaveChange(event, ${change?.id || 'null'})">
      <div class="form-row">
        <div class="form-group" style="grid-column:1/-1">
          <label class="form-label required">Title</label>
          <input type="text" class="form-input" id="cf-title" placeholder="Short descriptive title of the change"
                 value="${escHtml(change?.title || '')}" required maxlength="200">
        </div>
      </div>

      <div class="form-group">
        <label class="form-label required">Description</label>
        <textarea class="form-textarea" id="cf-description" rows="6" required
                  placeholder="Describe the change in detail — what, why, how, and what systems are affected…">${escHtml(change?.description || '')}</textarea>
      </div>

      <div class="form-row">
        <div class="form-group">
          <label class="form-label required">Change Type</label>
          <select class="form-select" id="cf-type">
            <option value="Standard"           ${change?.change_type !== 'Emergency/Critical' ? 'selected' : ''}>📋 Standard</option>
            <option value="Emergency/Critical" ${change?.change_type === 'Emergency/Critical' ? 'selected' : ''}>🚨 Emergency / Critical</option>
          </select>
        </div>
        <div class="form-group">
          <label class="form-label required">Risk Level</label>
          <select class="form-select" id="cf-risk">
            ${['Low','Medium','High','Critical'].map(r => `<option value="${r}" ${change?.risk_level === r ? 'selected':''}>${r}</option>`).join('')}
          </select>
        </div>
      </div>

      <div class="form-group">
        <label class="form-label required">Planned Implementation Date</label>
        <input type="datetime-local" class="form-input" id="cf-date" value="${plannedValue}" required>
      </div>

      <div class="form-group">
        <label class="form-label">Assign CAB Reviewers</label>
        <div class="cab-select-grid" id="cab-select-grid">
          ${cabMembers.length
            ? cabMembers.map(u => `
              <label class="cab-checkbox-item ${selectedCABIds.includes(u.id) ? 'selected':''}" onclick="toggleCABItem(this)">
                <input type="checkbox" value="${u.id}" ${selectedCABIds.includes(u.id) ? 'checked':''} onchange="toggleCABItem(this.closest('label'))">
                <div>
                  <div class="cab-member-name">${escHtml(u.name)}</div>
                  <div class="cab-member-dept">${escHtml(u.department)}</div>
                </div>
              </label>`).join('')
            : '<p style="color:var(--text-muted);font-size:13px;padding:8px">No active CAB members found. Add CAB members in User Management first.</p>'}
        </div>
        <div class="form-hint">All assigned CAB members must approve for the change to be approved.</div>
      </div>

      <!-- AI Analysis -->
      <div class="form-group">
        <button type="button" class="btn btn-secondary" onclick="runAIAnalysisForm()">
          🤖 Analyse with Claude AI
        </button>
        <div class="form-hint">Claude will suggest a classification and flag potential risks.</div>
        <div id="ai-result-form" style="display:none;margin-top:12px"></div>
      </div>

      <hr class="divider">

      <div style="display:flex;gap:10px;justify-content:flex-end">
        <button type="button" class="btn btn-ghost" onclick="${isEdit ? `loadChangeDetail(${change.id})` : 'loadChangesList()'}">Cancel</button>
        <button type="submit" class="btn btn-primary">
          ${isEdit ? '💾 Save Changes' : '📝 Create Draft'}
        </button>
      </div>
    </form>`;
}

function toggleCABItem(label) {
  label.classList.toggle('selected', label.querySelector('input').checked);
}

async function runAIAnalysisForm() {
  const title = document.getElementById('cf-title').value.trim();
  const desc  = document.getElementById('cf-description').value.trim();
  const risk  = document.getElementById('cf-risk').value;

  if (!title || !desc) {
    toast('Please enter a title and description first', 'error');
    return;
  }

  const resultEl = document.getElementById('ai-result-form');
  resultEl.style.display = 'block';
  resultEl.innerHTML = `<div class="loading-overlay" style="padding:20px"><div class="spinner"></div> Analysing with Claude…</div>`;

  try {
    const result = await api.post('/api/ai/analyze', { title, description: desc, risk_level: risk });
    renderAIResultInForm(result, resultEl);
  } catch (err) {
    resultEl.innerHTML = `<div class="form-error">AI analysis failed: ${escHtml(err.message)}</div>`;
  }
}

function renderAIResultInForm(result, container) {
  const isEmergency = result.suggested_classification === 'Emergency/Critical';
  container.innerHTML = `
    <div class="ai-result-box">
      <div class="ai-result-header">🤖 Claude AI Analysis</div>
      <div class="ai-classification ${isEmergency ? 'emergency':'standard'}">
        ${isEmergency ? '🚨':'📋'} Suggested: ${escHtml(result.suggested_classification)}
        <button type="button" class="btn btn-sm" style="margin-left:10px;padding:2px 8px;font-size:11px"
                onclick="document.getElementById('cf-type').value='${result.suggested_classification}'">
          Apply
        </button>
      </div>
      <p class="ai-reasoning">${escHtml(result.reasoning)}</p>
      ${result.risk_flags.length ? `
      <strong style="font-size:12px;color:var(--text-muted);text-transform:uppercase;letter-spacing:.05em;">Risk Flags</strong>
      <ul class="risk-flags" style="margin-top:6px">
        ${result.risk_flags.map(f => `<li class="risk-flag-item">${escHtml(f)}</li>`).join('')}
      </ul>` : ''}
    </div>`;
}

async function runAIAnalysis(changeId) {
  try {
    toast('Running AI analysis…', 'info');
    await api.post(`/api/changes/${changeId}/ai-analyze`, {});
    toast('AI analysis complete', 'success');
    loadChangeDetail(changeId);
  } catch (err) {
    toast(err.message, 'error');
  }
}

async function handleSaveChange(event, existingId) {
  event.preventDefault();

  const cabIds = [...document.querySelectorAll('#cab-select-grid input[type=checkbox]:checked')].map(el => +el.value);

  const payload = {
    title:          document.getElementById('cf-title').value.trim(),
    description:    document.getElementById('cf-description').value.trim(),
    change_type:    document.getElementById('cf-type').value,
    risk_level:     document.getElementById('cf-risk').value,
    planned_date:   document.getElementById('cf-date').value,
    cab_member_ids: cabIds,
  };

  const btn = event.target.querySelector('button[type=submit]');
  btn.disabled = true;
  btn.innerHTML = '<span class="spinner"></span> Saving…';

  try {
    let result;
    if (existingId) {
      await api.put(`/api/changes/${existingId}`, payload);
      // Also update CAB if changed
      await api.post(`/api/changes/${existingId}/assign-cab`, { cab_member_ids: cabIds });
      result = { id: existingId };
      toast('Change request updated', 'success');
    } else {
      result = await api.post('/api/changes', payload);
      toast('Change request created as Draft', 'success');
    }
    loadChangeDetail(result.id);
  } catch (err) {
    toast(err.message, 'error');
    btn.disabled = false;
    btn.innerHTML = existingId ? '💾 Save Changes' : '📝 Create Draft';
  }
}


// ── Submit & Implement ────────────────────────────────────────────────────────

async function submitChange(id) {
  if (!confirm('Submit this change request for CAB approval? This will notify all assigned CAB members by email.')) return;
  try {
    await api.post(`/api/changes/${id}/submit`, {});
    toast('Submitted for CAB approval', 'success');
    loadChangeDetail(id);
    updatePendingBadge();
  } catch (err) {
    toast(err.message, 'error');
  }
}

async function implementChange(id) {
  if (!confirm('Mark this change as Implemented?')) return;
  try {
    await api.post(`/api/changes/${id}/implement`, {});
    toast('Marked as Implemented', 'success');
    loadChangeDetail(id);
  } catch (err) {
    toast(err.message, 'error');
  }
}


// ── Vote Modal ────────────────────────────────────────────────────────────────

function openVoteModal(changeId, decision) {
  const isReject = decision === 'Rejected';
  document.getElementById('vote-modal-title').textContent = isReject ? '❌ Reject Change' : '✅ Approve Change';
  document.getElementById('vote-decision-display').textContent = decision;
  document.getElementById('vote-decision-display').className = `badge ${isReject ? 'badge-rejected':'badge-approved'}`;
  document.getElementById('vote-reason-section').style.display = isReject ? 'block' : 'none';
  document.getElementById('vote-reason-input').value = '';
  document.getElementById('vote-reason-input').required = isReject;
  document.getElementById('vote-submit-btn').className = `btn ${isReject ? 'btn-danger':'btn-success'}`;
  document.getElementById('vote-submit-btn').textContent = isReject ? '❌ Confirm Rejection' : '✅ Confirm Approval';

  document.getElementById('vote-submit-btn').onclick = () => submitVote(changeId, decision);
  openModal('vote-modal');
}

async function submitVote(changeId, decision) {
  const reason = document.getElementById('vote-reason-input').value.trim();
  if (decision === 'Rejected' && !reason) {
    toast('A rejection reason is required', 'error');
    return;
  }

  const btn = document.getElementById('vote-submit-btn');
  btn.disabled = true;
  btn.innerHTML = '<span class="spinner"></span> Submitting…';

  try {
    await api.post(`/api/changes/${changeId}/vote`, { decision, reason: reason || null });
    closeModal('vote-modal');
    toast(`Decision recorded: ${decision}`, 'success');
    loadChangeDetail(changeId);
    updatePendingBadge();
  } catch (err) {
    toast(err.message, 'error');
    btn.disabled = false;
    btn.textContent = decision === 'Rejected' ? '❌ Confirm Rejection' : '✅ Confirm Approval';
  }
}


// ── My Approvals ──────────────────────────────────────────────────────────────

async function loadApprovals() {
  showView('view-approvals');
  setLoading('approvals-content', true);
  try {
    const changes = await api.get('/api/approvals/pending');
    renderApprovalsList(changes);
  } catch (err) {
    toast(err.message, 'error');
  }
}

function renderApprovalsList(changes) {
  const el = document.getElementById('approvals-content');
  if (!changes.length) {
    el.innerHTML = `<div class="empty-state"><div class="empty-icon">✅</div>
      <div class="empty-title">All caught up!</div>
      <div class="empty-desc">You have no pending change requests to review.</div></div>`;
    return;
  }

  el.innerHTML = changes.map(c => `
    <div class="card" style="margin-bottom:14px">
      <div style="display:flex;align-items:flex-start;justify-content:space-between;gap:16px">
        <div style="flex:1">
          <div style="display:flex;align-items:center;gap:8px;margin-bottom:6px">
            <span style="font-family:monospace;color:var(--text-accent);font-size:13px">CR-${String(c.id).padStart(4,'0')}</span>
            ${typeBadge(c.change_type)}
            ${riskBadge(c.risk_level)}
          </div>
          <h3 style="font-size:16px;font-weight:700;color:var(--text-primary);margin-bottom:6px">${escHtml(c.title)}</h3>
          <div style="font-size:12px;color:var(--text-muted)">
            Requested by ${escHtml(c.requester.name)} · ${escHtml(c.requester.department)} · Planned: ${fmtDate(c.planned_date)}
          </div>
        </div>
        <div style="display:flex;gap:8px;flex-shrink:0">
          <button class="btn btn-success btn-sm" onclick="openVoteModal(${c.id},'Approved')">✅ Approve</button>
          <button class="btn btn-danger  btn-sm" onclick="openVoteModal(${c.id},'Rejected')">❌ Reject</button>
          <button class="btn btn-ghost   btn-sm" onclick="loadChangeDetail(${c.id})">View Details</button>
        </div>
      </div>
    </div>`).join('');
}


// ── User Management ───────────────────────────────────────────────────────────

async function loadUsers() {
  showView('view-users');
  setLoading('users-table-body', true);
  try {
    const users = await api.get('/api/users');
    renderUsersTable(users);
  } catch (err) {
    toast(err.message, 'error');
  }
}

function renderUsersTable(users) {
  const tbody = document.getElementById('users-table-body');
  if (!users.length) {
    tbody.innerHTML = `<tr><td colspan="6"><div class="empty-state"><div class="empty-icon">👥</div><div class="empty-title">No users found</div></div></td></tr>`;
    return;
  }

  const roleBadge = { 'Admin': '#7c3aed', 'CAB Member': '#0891b2', 'Change Requester': '#1e40af' };

  tbody.innerHTML = users.map(u => `
    <tr>
      <td>
        <div style="display:flex;align-items:center;gap:10px">
          <div style="width:32px;height:32px;border-radius:50%;background:linear-gradient(135deg,#1e40af,#0891b2);
                      display:flex;align-items:center;justify-content:center;font-weight:700;font-size:13px;flex-shrink:0">
            ${u.name.charAt(0).toUpperCase()}
          </div>
          <div>
            <div style="font-weight:600;color:var(--text-primary)">${escHtml(u.name)}</div>
            <div style="font-size:11px;color:var(--text-muted)">${escHtml(u.email)}</div>
          </div>
        </div>
      </td>
      <td>
        <span class="badge" style="background:${roleBadge[u.role]}22;color:${roleBadge[u.role]};border:1px solid ${roleBadge[u.role]}44">
          ${u.role}
        </span>
      </td>
      <td>${escHtml(u.department)}</td>
      <td>
        <span class="badge ${u.is_active ? 'badge-approved':'badge-rejected'}">
          ${u.is_active ? '✅ Active':'❌ Inactive'}
        </span>
      </td>
      <td>${fmtDate(u.created_at)}</td>
      <td>
        <div style="display:flex;gap:6px">
          <button class="btn btn-ghost btn-sm" onclick="openUserModal(${JSON.stringify(u).replace(/"/g,'&quot;')})">Edit</button>
          ${u.id !== state.user.id ? (u.is_active
            ? `<button class="btn btn-danger btn-sm" onclick="deactivateUser(${u.id})">Deactivate</button>`
            : `<button class="btn btn-success btn-sm" onclick="activateUser(${u.id})">Activate</button>`
          ) : '<span style="color:var(--text-muted);font-size:12px;padding:5px">You</span>'}
        </div>
      </td>
    </tr>`).join('');
}

function openUserModal(user = null) {
  const isEdit = !!user;
  document.getElementById('user-modal-title').textContent = isEdit ? 'Edit User' : 'Add New User';
  document.getElementById('user-form-fields').innerHTML = `
    <div class="form-group">
      <label class="form-label required">Full Name</label>
      <input type="text" class="form-input" id="uf-name" value="${escHtml(user?.name||'')}" required>
    </div>
    <div class="form-group">
      <label class="form-label required">Email</label>
      <input type="email" class="form-input" id="uf-email" value="${escHtml(user?.email||'')}" required>
    </div>
    <div class="form-group">
      <label class="form-label ${isEdit ? '':'required'}">Password ${isEdit ? '<span style="font-weight:400;text-transform:none">(leave blank to keep current)</span>' : ''}</label>
      <input type="password" class="form-input" id="uf-password" ${isEdit ? '' : 'required'} placeholder="${isEdit ? 'Leave blank to keep current' : 'Minimum 8 characters'}">
    </div>
    <div class="form-row">
      <div class="form-group">
        <label class="form-label required">Role</label>
        <select class="form-select" id="uf-role">
          ${['Admin','Change Requester','CAB Member'].map(r => `<option value="${r}" ${user?.role===r?'selected':''}>${r}</option>`).join('')}
        </select>
      </div>
      <div class="form-group">
        <label class="form-label required">Department</label>
        <input type="text" class="form-input" id="uf-dept" value="${escHtml(user?.department||'')}" required>
      </div>
    </div>`;

  document.getElementById('user-save-btn').onclick = () => handleSaveUser(user?.id || null);
  openModal('user-modal');
}

async function handleSaveUser(existingId) {
  const payload = {
    name:       document.getElementById('uf-name').value.trim(),
    email:      document.getElementById('uf-email').value.trim(),
    role:       document.getElementById('uf-role').value,
    department: document.getElementById('uf-dept').value.trim(),
  };
  const pw = document.getElementById('uf-password').value;
  if (pw) payload.password = pw;

  const btn = document.getElementById('user-save-btn');
  btn.disabled = true;
  btn.innerHTML = '<span class="spinner"></span> Saving…';

  try {
    if (existingId) {
      await api.put(`/api/users/${existingId}`, payload);
      toast('User updated', 'success');
    } else {
      if (!payload.password) { toast('Password is required for new users', 'error'); return; }
      await api.post('/api/users', payload);
      toast('User created', 'success');
    }
    closeModal('user-modal');
    loadUsers();
  } catch (err) {
    toast(err.message, 'error');
  } finally {
    btn.disabled = false;
    btn.textContent = 'Save User';
  }
}

async function deactivateUser(id) {
  if (!confirm('Deactivate this user? They will no longer be able to log in.')) return;
  try {
    await api.post(`/api/users/${id}/deactivate`, {});
    toast('User deactivated', 'success');
    loadUsers();
  } catch (err) { toast(err.message, 'error'); }
}

async function activateUser(id) {
  try {
    await api.post(`/api/users/${id}/activate`, {});
    toast('User activated', 'success');
    loadUsers();
  } catch (err) { toast(err.message, 'error'); }
}


// ── Modal Helpers ─────────────────────────────────────────────────────────────

function openModal(id) {
  const overlay = document.getElementById(id + '-overlay');
  if (overlay) { overlay.classList.add('open'); }
}

function closeModal(id) {
  const overlay = document.getElementById(id + '-overlay');
  if (overlay) { overlay.classList.remove('open'); }
}


// ── App Init ──────────────────────────────────────────────────────────────────

function initApp() {
  showAppScreen();
  renderSidebar();
  updatePendingBadge();
  loadDashboard();
  // Refresh badge every 2 minutes
  setInterval(updatePendingBadge, 120_000);
}

async function boot() {
  const ok = await tryAutoLogin();
  if (ok) {
    initApp();
  } else {
    showLoginScreen();
  }
}


// ── Event Listeners ───────────────────────────────────────────────────────────

document.addEventListener('DOMContentLoaded', () => {
  // Login form
  document.getElementById('login-form').addEventListener('submit', async (e) => {
    e.preventDefault();
    const email    = document.getElementById('login-email').value;
    const password = document.getElementById('login-password').value;
    const btn      = document.getElementById('login-btn');
    const errEl    = document.getElementById('login-error');

    btn.disabled = true;
    btn.innerHTML = '<span class="spinner"></span> Signing in…';
    errEl.classList.remove('show');

    try {
      await login(email, password);
    } catch (err) {
      errEl.textContent = err.message;
      errEl.classList.add('show');
      btn.disabled = false;
      btn.textContent = 'Sign In';
    }
  });

  // Nav items
  document.querySelectorAll('.nav-item[data-view]').forEach(item => {
    item.addEventListener('click', () => {
      const view = item.dataset.view;
      const actions = {
        dashboard: loadDashboard,
        changes:   loadChangesList,
        create:    loadCreateChange,
        approvals: loadApprovals,
        users:     loadUsers,
      };
      if (actions[view]) actions[view]();
    });
  });

  // Changes filter/search
  document.getElementById('changes-search')?.addEventListener('input', filterChanges);
  document.getElementById('changes-status-filter')?.addEventListener('change', filterChanges);
  document.getElementById('changes-type-filter')?.addEventListener('change', filterChanges);

  // Close modals on overlay click
  document.querySelectorAll('.modal-overlay').forEach(overlay => {
    overlay.addEventListener('click', (e) => {
      if (e.target === overlay) {
        overlay.classList.remove('open');
      }
    });
  });

  // Boot
  boot();
});
