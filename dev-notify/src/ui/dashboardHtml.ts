export function getDashboardHtml(): string {
  return `<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>dev-notify — Alert & Notification Hub</title>
  <style>
    :root {
      --bg: #0b1120;
      --surface: #111827;
      --surface-2: #1e293b;
      --border: #1f2937;
      --text: #f1f5f9;
      --muted: #94a3b8;
      --emerald: #10b981;
      --amber: #f59e0b;
      --rose: #f43f5e;
      --sky: #38bdf8;
    }
    * { box-sizing: border-box; }
    body {
      margin: 0;
      font-family: ui-sans-serif, system-ui, -apple-system, Segoe UI, Roboto, sans-serif;
      background: var(--bg);
      color: var(--text);
      font-size: 13px;
      line-height: 1.45;
    }
    header {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      justify-content: space-between;
      gap: 12px;
      padding: 12px 20px;
      background: var(--surface);
      border-bottom: 1px solid var(--border);
      position: sticky;
      top: 0;
      z-index: 20;
    }
    .brand { display: flex; align-items: center; gap: 10px; font-weight: 700; font-size: 15px; }
    .dot { width: 9px; height: 9px; border-radius: 50%; background: var(--emerald); display: inline-block; }
    .dot.err { background: var(--rose); }
    .pill {
      display: inline-flex; align-items: center; gap: 6px;
      padding: 3px 10px; border-radius: 999px;
      font-size: 11px; font-weight: 600;
      background: rgba(16, 185, 129, 0.12); color: var(--emerald);
      border: 1px solid rgba(16, 185, 129, 0.3);
    }
    .pill.err { background: rgba(244, 63, 94, 0.12); color: var(--rose); border-color: rgba(244, 63, 94, 0.3); }
    .controls { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; }
    input, select, textarea {
      background: var(--bg); color: var(--text);
      border: 1px solid var(--surface-2); border-radius: 6px;
      padding: 6px 10px; font-size: 12px; outline: none;
    }
    input:focus, select:focus, textarea:focus { border-color: var(--emerald); }
    button {
      cursor: pointer; border: 1px solid var(--surface-2);
      background: var(--surface-2); color: var(--text);
      border-radius: 6px; padding: 6px 12px; font-size: 12px; font-weight: 600;
      transition: opacity .15s, border-color .15s;
    }
    button:hover { border-color: var(--emerald); }
    button.primary { background: var(--emerald); border-color: var(--emerald); color: #052e16; }
    button.warn { background: rgba(245, 158, 11, 0.15); border-color: rgba(245, 158, 11, 0.4); color: var(--amber); }
    button.sm { padding: 4px 8px; font-size: 11px; }
    main { max-width: 1280px; margin: 0 auto; padding: 18px 20px 40px; }
    .kpis { display: grid; grid-template-columns: repeat(auto-fit, minmax(180px, 1fr)); gap: 12px; margin-bottom: 18px; }
    .card {
      background: var(--surface); border: 1px solid var(--border);
      border-radius: 10px; padding: 14px 16px;
    }
    .kpi-label { color: var(--muted); font-size: 11px; text-transform: uppercase; letter-spacing: .04em; }
    .kpi-val { font-size: 24px; font-weight: 700; margin-top: 4px; }
    .tabs { display: flex; gap: 6px; border-bottom: 1px solid var(--border); margin-bottom: 14px; }
    .tab {
      background: transparent; border: none; border-bottom: 2px solid transparent;
      border-radius: 0; padding: 8px 14px; color: var(--muted); font-weight: 600;
    }
    .tab.active { color: var(--emerald); border-bottom-color: var(--emerald); }
    .panel { display: none; }
    .panel.active { display: block; }
    .toolbar { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; margin-bottom: 12px; }
    table { width: 100%; border-collapse: collapse; background: var(--surface); border-radius: 10px; overflow: hidden; border: 1px solid var(--border); }
    th, td { text-align: left; padding: 10px 12px; border-bottom: 1px solid var(--border); vertical-align: top; }
    th { font-size: 11px; text-transform: uppercase; color: var(--muted); background: rgba(30,41,59,.45); }
    tr:last-child td { border-bottom: none; }
    .badge {
      display: inline-block; padding: 2px 7px; border-radius: 5px;
      font-size: 10px; font-weight: 700; text-transform: uppercase;
    }
    .sev-critical, .st-active { background: rgba(244,63,94,.16); color: var(--rose); }
    .sev-warning, .st-acknowledged { background: rgba(245,158,11,.16); color: var(--amber); }
    .sev-info, .st-resolved { background: rgba(16,185,129,.16); color: var(--emerald); }
    .st-disabled { background: rgba(148,163,184,.16); color: var(--muted); }
    .mono { font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; font-size: 11px; }
    .grid-2 { display: grid; grid-template-columns: repeat(auto-fit, minmax(300px, 1fr)); gap: 14px; }
    .form-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(210px, 1fr)); gap: 10px; }
    .field label { display: block; font-size: 11px; color: var(--muted); margin-bottom: 4px; }
    .field input, .field select, .field textarea { width: 100%; }
    .modal-backdrop {
      position: fixed; inset: 0; background: rgba(2,6,23,.75);
      display: none; align-items: center; justify-content: center; padding: 16px; z-index: 50;
    }
    .modal-backdrop.open { display: flex; }
    .modal {
      width: 100%; max-width: 780px; max-height: 85vh; overflow: auto;
      background: var(--surface); border: 1px solid var(--surface-2); border-radius: 12px; padding: 18px;
    }
    pre {
      background: var(--bg); border: 1px solid var(--border); border-radius: 8px;
      padding: 10px; overflow: auto; font-size: 11px; margin: 6px 0 0;
    }
    .banner {
      padding: 10px 14px; border-radius: 8px; margin-bottom: 14px;
      background: rgba(244,63,94,.12); border: 1px solid rgba(244,63,94,.3); color: #fecdd3;
      display: none;
    }
    .banner.show { display: block; }
  </style>
</head>
<body>
  <header>
    <div class="brand">
      <span id="healthDot" class="dot"></span>
      <span>dev-notify</span>
      <span id="healthPill" class="pill">Checking...</span>
    </div>
    <div class="controls">
      <input id="apiKeyInput" type="password" placeholder="X-API-Key (if enabled)" style="width:200px" />
      <button class="sm" onclick="saveApiKey()">Save Key</button>
      <label style="display:inline-flex;align-items:center;gap:5px;color:var(--muted);font-size:12px;">
        <input id="autoRefresh" type="checkbox" checked /> Auto-refresh (5s)
      </label>
      <button class="sm primary" onclick="refreshAll()">Refresh</button>
    </div>
  </header>

  <main>
    <div id="authBanner" class="banner"></div>

    <section class="kpis">
      <div class="card"><div class="kpi-label">Active Incidents</div><div id="kpiActive" class="kpi-val" style="color:var(--rose)">0</div></div>
      <div class="card"><div class="kpi-label">Acknowledged</div><div id="kpiAck" class="kpi-val" style="color:var(--amber)">0</div></div>
      <div class="card"><div class="kpi-label">Resolved</div><div id="kpiResolved" class="kpi-val" style="color:var(--emerald)">0</div></div>
      <div class="card"><div class="kpi-label">Dead-Letter Queue</div><div id="kpiDlq" class="kpi-val" style="color:var(--sky)">0</div></div>
    </section>

    <div class="tabs">
      <button class="tab active" onclick="switchTab('incidents', this)">Incidents</button>
      <button class="tab" onclick="switchTab('test', this)">Send Test Alert</button>
      <button class="tab" onclick="switchTab('channels', this)">Channels &amp; Routing</button>
      <button class="tab" onclick="switchTab('dlq', this)">Dead-Letter Queue</button>
    </div>

    <!-- Incidents Tab -->
    <section id="tab-incidents" class="panel active">
      <div class="toolbar">
        <select id="filterStatus" onchange="loadIncidents()">
          <option value="">All Statuses</option>
          <option value="active">Active</option>
          <option value="acknowledged">Acknowledged</option>
          <option value="resolved">Resolved</option>
        </select>
        <select id="filterCategory" onchange="loadIncidents()">
          <option value="">All Categories</option>
          <option value="intrusion">Intrusion</option>
          <option value="power">Power</option>
          <option value="camera">Camera</option>
          <option value="system">System</option>
        </select>
        <select id="filterSeverity" onchange="loadIncidents()">
          <option value="">All Severities</option>
          <option value="critical">Critical</option>
          <option value="warning">Warning</option>
          <option value="info">Info</option>
        </select>
      </div>
      <table>
        <thead>
          <tr>
            <th>Severity / Status</th>
            <th>Source &amp; Device</th>
            <th>Event Type &amp; Message</th>
            <th>Count</th>
            <th>Last Seen</th>
            <th>Actions</th>
          </tr>
        </thead>
        <tbody id="incidentsBody">
          <tr><td colspan="6" style="color:var(--muted)">Loading incidents...</td></tr>
        </tbody>
      </table>
    </section>

    <!-- Send Test Alert Tab -->
    <section id="tab-test" class="panel">
      <div class="card">
        <div style="display:flex;flex-wrap:wrap;gap:8px;margin-bottom:14px;">
          <span style="color:var(--muted);align-self:center;">Presets:</span>
          <button class="sm" onclick="applyPreset('intrusion')">Intrusion Detected</button>
          <button class="sm" onclick="applyPreset('solar')">Solar Failed</button>
          <button class="sm" onclick="applyPreset('mains')">Mains Failed</button>
          <button class="sm" onclick="applyPreset('camera')">Camera Lost</button>
          <button class="sm" onclick="applyPreset('recover')">Camera Recovered</button>
        </div>
        <div class="form-grid">
          <div class="field"><label>Source</label><input id="tSource" value="perimeter-ai-nvr" /></div>
          <div class="field"><label>Device ID</label><input id="tDevice" value="CAM-GATE-01" /></div>
          <div class="field">
            <label>Category</label>
            <select id="tCategory">
              <option value="intrusion">intrusion</option>
              <option value="power">power</option>
              <option value="camera">camera</option>
              <option value="system">system</option>
            </select>
          </div>
          <div class="field"><label>Event Type</label><input id="tEventType" value="intrusion.detected" /></div>
          <div class="field">
            <label>Severity</label>
            <select id="tSeverity">
              <option value="critical">critical</option>
              <option value="warning">warning</option>
              <option value="info">info</option>
            </select>
          </div>
          <div class="field"><label>Message</label><input id="tMessage" value="Unauthorized person detected at North Gate" /></div>
        </div>
        <div style="margin-top:12px;display:flex;gap:10px;align-items:center;">
          <button class="primary" onclick="sendTestAlert()">Send Alert (POST /api/v1/alerts)</button>
          <span id="testResult" class="mono" style="color:var(--muted)"></span>
        </div>
      </div>
    </section>

    <!-- Channels & Routing Tab -->
    <section id="tab-channels" class="panel">
      <div class="grid-2">
        <div class="card">
          <h3 style="margin:0 0 10px;font-size:14px;">Configured Channels</h3>
          <table>
            <thead><tr><th>ID</th><th>Adapter</th><th>Status</th></tr></thead>
            <tbody id="channelsBody"></tbody>
          </table>
        </div>
        <div class="card">
          <h3 style="margin:0 0 10px;font-size:14px;">Routing Rules</h3>
          <table>
            <thead><tr><th>Rule</th><th>Match</th><th>Targets</th></tr></thead>
            <tbody id="rulesBody"></tbody>
          </table>
        </div>
      </div>
    </section>

    <!-- DLQ Tab -->
    <section id="tab-dlq" class="panel">
      <table>
        <thead>
          <tr><th>Time</th><th>Channel</th><th>Event ID</th><th>Attempts</th><th>Error</th></tr>
        </thead>
        <tbody id="dlqBody">
          <tr><td colspan="5" style="color:var(--muted)">No failed deliveries in DLQ.</td></tr>
        </tbody>
      </table>
    </section>
  </main>

  <!-- Incident Detail Modal -->
  <div id="detailModal" class="modal-backdrop" onclick="if(event.target===this)closeModal()">
    <div class="modal">
      <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:10px;">
        <h3 style="margin:0;font-size:15px;">Incident Details</h3>
        <button class="sm" onclick="closeModal()">Close</button>
      </div>
      <div id="detailContent"></div>
    </div>
  </div>

  <script>
    const KEY_STORAGE = 'dev_notify_api_key';
    const apiKeyInput = document.getElementById('apiKeyInput');
    apiKeyInput.value = localStorage.getItem(KEY_STORAGE) || '';

    function saveApiKey() {
      localStorage.setItem(KEY_STORAGE, apiKeyInput.value.trim());
      refreshAll();
    }

    function authHeaders() {
      const k = apiKeyInput.value.trim();
      return k ? { 'X-API-Key': k } : {};
    }

    async function apiFetch(url, opts = {}) {
      const res = await fetch(url, {
        ...opts,
        headers: { ...(opts.headers || {}), ...authHeaders() }
      });
      const banner = document.getElementById('authBanner');
      if (res.status === 401) {
        banner.textContent = 'Authentication required (401). Enter your X-API-Key above and click Save Key.';
        banner.classList.add('show');
        throw new Error('Unauthorized');
      }
      banner.classList.remove('show');
      return res;
    }

    function switchTab(name, btn) {
      document.querySelectorAll('.tab').forEach(t => t.classList.remove('active'));
      document.querySelectorAll('.panel').forEach(p => p.classList.remove('active'));
      btn.classList.add('active');
      document.getElementById('tab-' + name).classList.add('active');
    }

    async function loadHealth() {
      const dot = document.getElementById('healthDot');
      const pill = document.getElementById('healthPill');
      try {
        const res = await fetch('/healthz');
        const h = await res.json();
        dot.className = h.ok ? 'dot' : 'dot err';
        pill.className = h.ok ? 'pill' : 'pill err';
        pill.textContent = h.ok ? 'DB & Queue Ready' : 'Degraded';
      } catch {
        dot.className = 'dot err';
        pill.className = 'pill err';
        pill.textContent = 'Offline';
      }
    }

    async function loadIncidents() {
      const params = new URLSearchParams({ limit: '100' });
      const st = document.getElementById('filterStatus').value;
      const cat = document.getElementById('filterCategory').value;
      const sev = document.getElementById('filterSeverity').value;
      if (st) params.set('status', st);
      if (cat) params.set('category', cat);
      if (sev) params.set('severity', sev);

      try {
        const res = await apiFetch('/api/v1/alerts?' + params.toString());
        const data = await res.json();
        const items = data.items || [];

        if (!st && !cat && !sev) {
          document.getElementById('kpiActive').textContent = items.filter(i => i.status === 'active').length;
          document.getElementById('kpiAck').textContent = items.filter(i => i.status === 'acknowledged').length;
          document.getElementById('kpiResolved').textContent = items.filter(i => i.status === 'resolved').length;
        }

        const tbody = document.getElementById('incidentsBody');
        if (items.length === 0) {
          tbody.innerHTML = '<tr><td colspan="6" style="color:var(--muted)">No incidents found.</td></tr>';
          return;
        }
        tbody.innerHTML = items.map(inc => \`
          <tr>
            <td>
              <span class="badge sev-\${inc.severity}">\${inc.severity}</span>
              <span class="badge st-\${inc.status}">\${inc.status}</span>
            </td>
            <td>
              <div><strong>\${esc(inc.source)}</strong></div>
              <div class="mono" style="color:var(--muted)">\${esc(inc.device_id)} · \${esc(inc.category)}</div>
            </td>
            <td>
              <div class="mono">\${esc(inc.event_type)}</div>
              <div>\${esc(inc.message)}</div>
            </td>
            <td class="mono">\${inc.occurrence_count}x</td>
            <td class="mono">\${new Date(inc.last_seen_at).toLocaleString()}</td>
            <td>
              <div style="display:flex;gap:6px;">
                \${inc.status === 'active' ? \`<button class="sm warn" onclick="ackIncident('\${inc.id}')">Ack</button>\` : ''}
                <button class="sm" onclick="inspectIncident('\${inc.id}')">Inspect</button>
              </div>
            </td>
          </tr>
        \`).join('');
      } catch {}
    }

    async function ackIncident(id) {
      await apiFetch('/api/v1/alerts/' + id + '/ack', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ acknowledged_by: 'web-ui' })
      });
      await loadIncidents();
    }

    async function inspectIncident(id) {
      const res = await apiFetch('/api/v1/alerts/' + id);
      const detail = await res.json();
      const inc = detail.incident;
      const deliveries = detail.deliveries || [];
      const alerts = detail.alerts || [];

      document.getElementById('detailContent').innerHTML = \`
        <div class="mono" style="margin-bottom:8px;color:var(--muted)">ID: \${inc.id} · Group: \${esc(inc.group_key)}</div>
        <div style="margin-bottom:10px;"><strong>Message:</strong> \${esc(inc.message)}</div>
        <div style="margin-bottom:10px;"><strong>Metadata:</strong><pre>\${esc(JSON.stringify(inc.metadata, null, 2))}</pre></div>
        <div style="margin-bottom:10px;">
          <strong>Channel Deliveries (\${deliveries.length}):</strong>
          <pre>\${esc(JSON.stringify(deliveries, null, 2))}</pre>
        </div>
        <div>
          <strong>Recent Raw Events (\${alerts.length}):</strong>
          <pre>\${esc(JSON.stringify(alerts.slice(0, 10), null, 2))}</pre>
        </div>
      \`;
      document.getElementById('detailModal').classList.add('open');
    }

    function closeModal() {
      document.getElementById('detailModal').classList.remove('open');
    }

    async function loadChannels() {
      try {
        const res = await apiFetch('/api/v1/channels');
        const data = await res.json();
        document.getElementById('channelsBody').innerHTML = (data.channels || []).map(c => \`
          <tr>
            <td class="mono">\${esc(c.id)}</td>
            <td>\${esc(c.adapter)}</td>
            <td><span class="badge \${c.enabled ? 'st-resolved' : 'st-disabled'}">\${c.enabled ? 'enabled' : 'disabled'}</span></td>
          </tr>
        \`).join('') || '<tr><td colspan="3" style="color:var(--muted)">No channels configured.</td></tr>';

        document.getElementById('rulesBody').innerHTML = (data.rules || []).map(r => \`
          <tr>
            <td>\${esc(r.name)}</td>
            <td class="mono">\${esc(JSON.stringify(r.match))}</td>
            <td class="mono">\${esc((r.channels || []).join(', '))}</td>
          </tr>
        \`).join('') || '<tr><td colspan="3" style="color:var(--muted)">No rules configured.</td></tr>';
      } catch {}
    }

    async function loadDlq() {
      try {
        const res = await apiFetch('/api/v1/dlq');
        const data = await res.json();
        const items = data.items || [];
        document.getElementById('kpiDlq').textContent = items.length;
        document.getElementById('dlqBody').innerHTML = items.map(d => \`
          <tr>
            <td class="mono">\${new Date(d.created_at).toLocaleString()}</td>
            <td>\${esc(d.channel)} (\${esc(d.adapter)})</td>
            <td class="mono">\${esc(d.event_id)}</td>
            <td class="mono">\${d.attempts}</td>
            <td style="color:var(--rose)">\${esc(d.error)}</td>
          </tr>
        \`).join('') || '<tr><td colspan="5" style="color:var(--muted)">No failed deliveries in DLQ.</td></tr>';
      } catch {}
    }

    function applyPreset(name) {
      const presets = {
        intrusion: ['perimeter-ai-nvr', 'CAM-GATE-01', 'intrusion', 'intrusion.detected', 'critical', 'Unauthorized person detected inside North Gate'],
        solar: ['solartech-plc', 'INV-001', 'power', 'power.solar_failed', 'critical', 'Solar DC bus voltage dropped below 120V during daylight'],
        mains: ['ats-controller', 'ATS-MAIN-01', 'power', 'power.mains_failed', 'critical', 'Mains grid utility power lost; switched to backup battery'],
        camera: ['mediamtx-watchdog', 'CAM-02', 'camera', 'camera.lost', 'warning', 'RTSP stream heartbeat timeout after 30s'],
        recover: ['mediamtx-watchdog', 'CAM-02', 'camera', 'camera.recovered', 'info', 'RTSP stream restored and receiving frames']
      };
      const p = presets[name];
      if (!p) return;
      document.getElementById('tSource').value = p[0];
      document.getElementById('tDevice').value = p[1];
      document.getElementById('tCategory').value = p[2];
      document.getElementById('tEventType').value = p[3];
      document.getElementById('tSeverity').value = p[4];
      document.getElementById('tMessage').value = p[5];
    }

    async function sendTestAlert() {
      const out = document.getElementById('testResult');
      out.textContent = 'Sending...';
      const payload = {
        event_id: 'ui-' + Date.now() + '-' + Math.random().toString(36).slice(2, 6),
        source: document.getElementById('tSource').value.trim(),
        device_id: document.getElementById('tDevice').value.trim(),
        category: document.getElementById('tCategory').value,
        event_type: document.getElementById('tEventType').value.trim(),
        severity: document.getElementById('tSeverity').value,
        timestamp: new Date().toISOString(),
        message: document.getElementById('tMessage').value.trim(),
        metadata: { triggered_from: 'web-ui' }
      };
      try {
        const res = await apiFetch('/api/v1/alerts', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(payload)
        });
        const data = await res.json();
        out.textContent = 'HTTP ' + res.status + ': ' + JSON.stringify(data);
        out.style.color = res.ok ? 'var(--emerald)' : 'var(--rose)';
        setTimeout(() => refreshAll(), 400);
      } catch (e) {
        out.textContent = 'Error: ' + e.message;
        out.style.color = 'var(--rose)';
      }
    }

    function esc(str) {
      return String(str ?? '').replace(/[&<>"']/g, s => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[s]));
    }

    async function refreshAll() {
      await Promise.all([loadHealth(), loadIncidents(), loadChannels(), loadDlq()]);
    }

    refreshAll();
    setInterval(() => {
      if (document.getElementById('autoRefresh').checked) refreshAll();
    }, 5000);
  </script>
</body>
</html>`;
}
