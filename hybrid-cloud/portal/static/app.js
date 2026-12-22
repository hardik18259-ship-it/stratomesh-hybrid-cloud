"use strict";

const $ = (s) => document.querySelector(s);
const page = $("#page");
const modal = $("#modal");

const esc = (v) =>
  String(v ?? "").replace(/[&<>"']/g, (c) => ({
    "&": "&amp;",
    "<": "&lt;",
    ">": "&gt;",
    '"': "&quot;",
    "'": "&#39;",
  }[c]));

const state = {
  page: "overview",
  data: null,
  mode: "hybrid",
  chosen: new Set(),
  name: "Sample web application",
  firewallTarget: "",
  rules: [],
  ruleError: "",
  logsId: null,
  editId: null,
};

const titles = {
  overview: "Overview",
  deploy: "Deploy application",
  infra: "Infrastructure",
  pipelines: "Deployments",
  firewall: "Firewall rules",
};

const icons = {
  grid: '<svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="2"><rect x="3" y="3" width="7" height="7" rx="1"></rect><rect x="14" y="3" width="7" height="7" rx="1"></rect><rect x="14" y="14" width="7" height="7" rx="1"></rect><rect x="3" y="14" width="7" height="7" rx="1"></rect></svg>',
  server: '<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2"><rect x="2" y="2" width="20" height="8" rx="2"></rect><rect x="2" y="14" width="20" height="8" rx="2"></rect><circle cx="6" cy="6" r="1"></circle><circle cx="6" cy="18" r="1"></circle></svg>',
  cloud: '<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2"><path d="M17.5 19H9a7 7 0 1 1 6.71-9h1.79a4.5 4.5 0 1 1 0 9Z"></path></svg>',
  check: '<svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="2.2"><polyline points="20 6 9 17 4 12"></polyline></svg>',
};

async function api(path, options = {}) {
  const response = await fetch(path, {
    ...options,
    headers: {
      "Content-Type": "application/json",
      "X-Portal-Request": "1",
      ...(options.headers || {}),
    },
  });
  let result;
  try {
    result = await response.json();
  } catch {
    throw new Error("Unexpected server response");
  }
  if (!response.ok) {
    throw new Error(
      typeof result.detail === "string"
        ? result.detail
        : JSON.stringify(result.detail || result)
    );
  }
  return result;
}

function note(message, error = false) {
  const el = $("#notice");
  el.textContent = message;
  el.className = "notice" + (error ? " error" : "");
}

function clearNote() {
  $("#notice").className = "notice hidden";
}

function badge(value) {
  return '<span class="pill ' + esc(String(value).toLowerCase()) + '">' + esc(value) + "</span>";
}

const heading = (title, subtitle, action = "") =>
  '<div class="page-heading"><div><h1>' +
  title +
  "</h1><p>" +
  subtitle +
  "</p></div>" +
  action +
  "</div>";

const targetById = (id) => state.data.targets.find((t) => t.id === id);

function date(ts) {
  return new Date(ts).toLocaleString([], {
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

function empty(title, desc) {
  return (
    '<div class="empty"><div class="empty-icon">' +
    icons.grid +
    "</div><strong>" +
    title +
    "</strong>" +
    desc +
    "</div>"
  );
}

function history(rows) {
  if (!rows.length) {
    return empty("No deployments yet", "Start a deployment to see Jenkins activity here.");
  }
  return (
    '<div class="table-scroll"><table><thead><tr><th>Application</th><th>Environment</th><th>Targets</th><th>Status</th><th>Started</th><th></th></tr></thead><tbody>' +
    rows
      .map(
        (r) =>
          "<tr><td><strong>" +
          esc(r.name) +
          '</strong><br><span class="muted">' +
          (r.build ? "Build #" + r.build : esc(r.id.slice(0, 8))) +
          "</span></td><td>" +
          badge(r.mode) +
          "</td><td>" +
          esc(r.targets.map((x) => targetById(x)?.name || x).join(", ")) +
          "</td><td>" +
          badge(r.status) +
          "</td><td>" +
          date(r.created_at) +
          '</td><td><button class="link-btn" data-logs="' +
          esc(r.id) +
          '">View logs</button></td></tr>'
      )
      .join("") +
    "</tbody></table></div>"
  );
}

function overview() {
  const t = state.data.targets;
  const d = state.data.deployments;
  const metrics = [
    ["Configured targets", t.length, "Private and public", icons.grid],
    ["Private targets", t.filter((x) => x.type === "private").length, "Local virtual machines", icons.server],
    ["Public targets", t.filter((x) => x.type === "public").length, "Azure virtual machines", icons.cloud],
    ["Successful deployments", d.filter((x) => x.status === "SUCCESS").length, "Latest 50 pipeline runs", icons.check],
  ];

  return (
    heading(
      "Overview",
      "Manage deployments across StratoMesh local infrastructure and Azure.",
      '<button class="primary" data-go="deploy">+ New deployment</button>'
    ) +
    '<div class="metric-grid">' +
    metrics
      .map(
        (m) =>
          '<div class="metric"><div class="metric-top">' +
          m[0] +
          '<span class="metric-icon">' +
          m[3] +
          '</span></div><div class="number">' +
          m[1] +
          "</div><small>" +
          m[2] +
          "</small></div>"
      )
      .join("") +
    '</div><div class="two-col"><div class="panel"><div class="panel-title"><div><h2>Hybrid infrastructure</h2><p>Configured deployment environments</p></div><button class="link-btn" data-go="infra">View targets</button></div><div class="topology"><div class="cloud-block private"><div class="cloud-title"><span class="cloud-icon">' +
    icons.server +
    '</span>Private cloud</div><div class="count">' +
    t.filter((x) => x.type === "private").length +
    '</div><p>VirtualBox / local VMs</p></div><div class="bridge">Jenkins</div><div class="cloud-block"><div class="cloud-title"><span class="cloud-icon">' +
    icons.cloud +
    '</span>Azure cloud</div><div class="count">' +
    t.filter((x) => x.type === "public").length +
    '</div><p>Azure Ubuntu VMs</p></div></div></div><div class="panel"><div class="panel-title"><div><h2>CI/CD workflow</h2><p>Jenkins automated deployment</p></div>' +
    badge(state.data.demo ? "Simulation" : "Configured") +
    '</div><ol class="pipeline">' +
    ["Checkout", "Build", "Test", "Deploy", "Verify"]
      .map((x, i) => '<li><div class="step">' + (i + 1) + "</div>" + x + "</li>")
      .join("") +
    '</ol><p class="small-info">One pipeline packages the sample application and verifies it on the selected targets.</p></div></div><div class="panel"><div class="panel-title"><div><h2>Recent deployments</h2><p>Latest pipeline runs</p></div><button class="link-btn" data-go="pipelines">View all</button></div>' +
    history(d.slice(0, 5)) +
    "</div>"
  );
}

function available() {
  return state.data.targets.filter((t) => state.mode === "hybrid" || t.type === state.mode);
}

function deployment() {
  const choices = [
    ["private", "Private", "Local VMs"],
    ["public", "Public", "Azure VM"],
    ["hybrid", "Hybrid", "Both environments"],
  ];
  const selectedCount = available().filter((t) => state.chosen.has(t.id)).length;

  return (
    heading("Deploy application", "Choose a deployment environment and the target virtual machines.") +
    '<div class="form-grid"><div class="panel"><div class="panel-title"><h2>Deployment configuration</h2></div><form id="deploy-form"><label class="field"><span>Deployment name</span><input id="deploy-name" required maxlength="60" value="' +
    esc(state.name) +
    '"></label><div class="section-label">Deployment type</div><div class="choice-grid">' +
    choices
      .map(
        (c) =>
          '<label class="choice"><input type="radio" name="mode" value="' +
          c[0] +
          '" ' +
          (state.mode === c[0] ? "checked" : "") +
          "><strong>" +
          c[1] +
          "</strong><small>" +
          c[2] +
          "</small></label>"
      )
      .join("") +
    '</div><div class="section-label">Deployment targets</div><div>' +
    available()
      .map(
        (t) =>
          '<label class="target-option"><input type="checkbox" data-target="' +
          esc(t.id) +
          '" ' +
          (state.chosen.has(t.id) ? "checked" : "") +
          '><span class="target-info"><strong>' +
          esc(t.name) +
          "</strong><small>" +
          esc(t.platform) +
          " · " +
          esc(t.host) +
          "</small></span>" +
          badge(t.runtime) +
          "</label>"
      )
      .join("") +
    '</div><div class="hint">The trusted sample application repository is configured in Jenkins. Each target uses its configured container runtime.</div></form></div><div class="panel"><h2>Deployment summary</h2><div class="summary-row"><span>Deployment type</span><strong>' +
    esc(state.mode) +
    '</strong></div><div class="summary-row"><span>Selected targets</span><strong>' +
    selectedCount +
    '</strong></div><div class="summary-row"><span>Pipeline</span><strong>Jenkins</strong></div><div class="summary-row"><span>Application port</span><strong>8081 / TCP</strong></div><p class="small-info">Jenkins builds, runs unit tests, transfers the container image, starts the application and checks its health.</p><button class="primary full-width" type="submit" form="deploy-form">Start deployment</button></div></div>'
  );
}

function infra() {
  return (
    heading("Infrastructure", "Register target VMs in the server-side configuration and check their SSH connectivity.") +
    '<div class="target-grid">' +
    state.data.targets
      .map(
        (t) =>
          '<div class="target-card"><div class="target-head"><span class="cloud-icon">' +
          (t.type === "private" ? icons.server : icons.cloud) +
          "</span><div><h3>" +
          esc(t.name) +
          "</h3>" +
          badge(t.type) +
          '</div></div><div class="summary-row"><span>Platform</span><strong>' +
          esc(t.platform) +
          '</strong></div><div class="summary-row"><span>SSH host</span><strong class="mono">' +
          esc(t.host) +
          '</strong></div><div class="summary-row"><span>Runtime</span><strong>' +
          esc(t.runtime) +
          '</strong></div><div class="status-text">' +
          esc(t.check?.status || "Connectivity not checked") +
          " " +
          (t.check ? "· " + date(t.check.checked * 1000) : "") +
          '</div><div class="actions"><button class="secondary compact" data-check="' +
          esc(t.id) +
          '">Check connection</button><button class="secondary compact" data-fw="' +
          esc(t.id) +
          '">Firewall</button></div><p class="small-info">Application: ' +
          (state.data.demo
            ? '<span class="mono">' + esc(t.app_host) + ":8081</span>"
            : '<a href="http://' + esc(t.app_host) + ':8081/" target="_blank" rel="noopener noreferrer">Open :8081</a>') +
          "</p></div>"
      )
      .join("") +
    "</div>"
  );
}

function firewall() {
  const t = targetById(state.firewallTarget);
  return (
    heading("Firewall rules", "Manage inbound allow rules for your selected environment.") +
    '<div class="panel"><div class="security-toolbar"><label><strong>Target</strong><select class="control" id="firewall-target">' +
    state.data.targets
      .map(
        (item) =>
          '<option value="' +
          esc(item.id) +
          '" ' +
          (item.id === state.firewallTarget ? "selected" : "") +
          ">" +
          esc(item.name) +
          "</option>"
      )
      .join("") +
    '</select></label><button class="primary" id="add-rule" ' +
    (state.ruleError ? "disabled" : "") +
    '>+ Add rule</button></div><div class="hint">' +
    (t?.type === "public" ? "Azure NSG inbound rules" : "Ubuntu UFW inbound rules") +
    ". Only rules created by this portal are listed and editable. Management access rules remain protected.</div>" +
    (state.ruleError
      ? '<div class="notice error">' + esc(state.ruleError) + "</div>"
      : state.rules.length
      ? '<div class="table-scroll"><table><thead><tr><th>Protocol</th><th>Port</th><th>Source IPv4 / CIDR</th><th>Action</th><th></th></tr></thead><tbody>' +
        state.rules
          .map(
            (r) =>
              "<tr><td>" +
              esc(r.protocol.toUpperCase()) +
              '</td><td class="mono">' +
              esc(r.port) +
              '</td><td class="mono">' +
              esc(r.source) +
              "</td><td>" +
              badge("Allow") +
              '</td><td class="row-actions"><button class="link-btn" data-edit="' +
              esc(r.id) +
              '">Edit</button><button class="link-btn danger-text" data-delete="' +
              esc(r.id) +
              '">Delete</button></td></tr>'
          )
          .join("") +
        "</tbody></table></div>"
      : empty("No managed rules", "Add an inbound rule to allow traffic from a specific IP address or network.")) +
    "</div>"
  );
}

function render() {
  if (!state.data) return;
  document
    .querySelectorAll("[data-page]")
    .forEach((b) => b.classList.toggle("selected", b.dataset.page === state.page));
  $("#crumb").textContent = titles[state.page];
  $("#side-mode").textContent = state.data.demo ? "Simulation mode" : "Live mode";
  const banner = $("#banner");
  banner.className = state.data.demo ? "banner" : "banner hidden";
  banner.textContent =
    "Simulation mode — no Jenkins, virtual machines or Azure firewall changes are performed.";

  page.innerHTML =
    state.page === "overview"
      ? overview()
      : state.page === "deploy"
      ? deployment()
      : state.page === "infra"
      ? infra()
      : state.page === "firewall"
      ? firewall()
      : heading(
          "Deployments",
          "Track Jenkins runs and inspect pipeline output.",
          '<button class="primary" data-go="deploy">+ New deployment</button>'
        ) +
        '<div class="panel">' +
        history(state.data.deployments) +
        "</div>";
}

async function refresh() {
  try {
    state.data = await api("/api/overview");
    if (!state.firewallTarget) state.firewallTarget = state.data.targets[0]?.id || "";
    if (state.page === "firewall") await loadRules();
    else render();
  } catch (e) {
    note(e.message, true);
  }
}

async function loadRules() {
  const target = state.firewallTarget;
  if (!target) return;
  state.ruleError = "";
  try {
    const rules = await api("/api/targets/" + target + "/rules");
    if (target !== state.firewallTarget) return;
    state.rules = rules;
  } catch (e) {
    if (target !== state.firewallTarget) return;
    state.rules = [];
    state.ruleError = e.message;
  }
  render();
}

function go(p) {
  clearNote();
  state.page = p;
  if (p === "firewall") {
    state.rules = [];
    render();
    loadRules();
  } else {
    render();
  }
}

function showModal(title, subtitle, body) {
  $("#modal-title").textContent = title;
  $("#modal-sub").textContent = subtitle;
  $("#modal-body").innerHTML = body;
  if (!modal.open) modal.showModal();
}

async function showLogs(id) {
  state.logsId = id;
  showModal(
    "Pipeline output",
    "Live Jenkins console output (or clearly labelled simulation).",
    '<div class="logs" id="log-text">Loading…</div><div class="modal-actions"><button class="secondary" id="reload-logs">Refresh logs</button></div>'
  );
  try {
    const r = await api("/api/deployments/" + id + "/logs");
    if (state.logsId === id && modal.open) {
      $("#log-text").textContent = r.text;
      $("#modal-sub").textContent = r.status;
    }
  } catch (e) {
    if ($("#log-text")) $("#log-text").textContent = e.message;
  }
}

function editRule(r) {
  state.editId = r?.id || null;
  showModal(
    r ? "Edit inbound rule" : "Add inbound rule",
    "Allow traffic only from the selected IPv4 source.",
    '<form id="rule-form"><label class="field"><span>Protocol</span><select id="rule-proto"><option value="tcp">TCP</option><option value="udp" ' +
      (r?.protocol === "udp" ? "selected" : "") +
      '>UDP</option></select></label><label class="field"><span>Destination port</span><input id="rule-port" type="number" min="1" max="65535" value="' +
      esc(r?.port || 8081) +
      '" required></label><label class="field"><span>Source IPv4 address / CIDR</span><input id="rule-source" value="' +
      esc(r?.source || "") +
      '" placeholder="192.168.56.1/32" required><small>Use your own IP /32 where possible. 0.0.0.0/0 permits every IPv4 address.</small></label><div id="rule-error" class="notice error hidden"></div><div class="modal-actions"><button type="button" class="secondary" id="cancel-rule">Cancel</button><button class="primary" type="submit">Save rule</button></div></form>'
  );
}

document.addEventListener("click", async (e) => {
  const b = e.target.closest("button");
  if (!b) return;
  if (b.dataset.page || b.dataset.go) {
    go(b.dataset.page || b.dataset.go);
    return;
  }
  if (b.id === "refresh") {
    b.disabled = true;
    await refresh();
    b.disabled = false;
    return;
  }
  if (b.dataset.logs) {
    showLogs(b.dataset.logs);
    return;
  }
  if (b.id === "close-modal" || b.id === "cancel-rule") {
    modal.close();
    state.logsId = null;
    return;
  }
  if (b.id === "reload-logs") {
    showLogs(state.logsId);
    return;
  }
  if (b.dataset.fw) {
    state.firewallTarget = b.dataset.fw;
    go("firewall");
    return;
  }
  if (b.dataset.check) {
    b.disabled = true;
    b.textContent = "Checking…";
    try {
      const r = await api("/api/targets/" + b.dataset.check + "/check", { method: "POST" });
      note(r.status, r.status.startsWith("Unreachable"));
      await refresh();
    } catch (err) {
      note(err.message, true);
    } finally {
      b.disabled = false;
    }
    return;
  }
  if (b.id === "add-rule") {
    editRule(null);
    return;
  }
  if (b.dataset.edit) {
    editRule(state.rules.find((r) => r.id === b.dataset.edit));
    return;
  }
  if (b.dataset.delete && confirm("Delete this managed inbound firewall rule?")) {
    b.disabled = true;
    try {
      await api("/api/targets/" + state.firewallTarget + "/rules/" + b.dataset.delete, {
        method: "DELETE",
      });
      note(state.data.demo ? "Simulated rule deleted" : "Rule deleted");
      await loadRules();
    } catch (err) {
      note(err.message, true);
    } finally {
      b.disabled = false;
    }
  }
});

document.addEventListener("input", (e) => {
  if (e.target.id === "deploy-name") state.name = e.target.value;
});

document.addEventListener("change", (e) => {
  if (e.target.name === "mode") {
    state.mode = e.target.value;
    state.chosen = new Set([...state.chosen].filter((id) => available().some((t) => t.id === id)));
    render();
  }
  if (e.target.dataset.target) {
    if (e.target.checked) state.chosen.add(e.target.dataset.target);
    else state.chosen.delete(e.target.dataset.target);
    render();
  }
  if (e.target.id === "firewall-target") {
    state.firewallTarget = e.target.value;
    state.rules = [];
    loadRules();
  }
});

document.addEventListener("submit", async (e) => {
  e.preventDefault();
  if (e.target.id === "deploy-form") {
    const btn = document.querySelector('button[form="deploy-form"]');
    if (btn) btn.disabled = true;
    try {
      await api("/api/deployments", {
        method: "POST",
        body: JSON.stringify({
          name: state.name,
          mode: state.mode,
          targets: [...state.chosen],
        }),
      });
      state.chosen.clear();
      go("pipelines");
      note("Deployment queued. Check its pipeline output.");
      await refresh();
    } catch (err) {
      note(err.message, true);
    } finally {
      if (btn) btn.disabled = false;
    }
  }
  if (e.target.id === "rule-form") {
    const btn = e.target.querySelector('[type="submit"]');
    if (btn) btn.disabled = true;
    try {
      const source = $("#rule-source").value.trim();
      if (source === "0.0.0.0/0" && !confirm("Allow this port from every IPv4 address?")) return;
      await api(
        "/api/targets/" + state.firewallTarget + "/rules" + (state.editId ? "/" + state.editId : ""),
        {
          method: state.editId ? "PUT" : "POST",
          body: JSON.stringify({
            port: Number($("#rule-port").value),
            protocol: $("#rule-proto").value,
            source,
          }),
        }
      );
      modal.close();
      note(state.data.demo ? "Simulated firewall rule saved" : "Firewall rule saved and verified");
      await loadRules();
    } catch (err) {
      $("#rule-error").textContent = err.message;
      $("#rule-error").className = "notice error";
    } finally {
      if (btn) btn.disabled = false;
    }
  }
});

refresh();
setInterval(() => {
  if (!modal.open && ["overview", "pipelines"].includes(state.page)) refresh();
}, 10000);