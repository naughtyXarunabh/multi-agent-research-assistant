class App {
  constructor() {
    this.state = {
      page: "chat",
      mode: "chat",
      sessionId: null,
      agentSessionId: null,
      models: [],
      agents: [],
      streaming: false,
      token: null,
      user: null,
    };
    this.init();
  }

  async init() {
    await this.checkHealth();
    await this.loadModels();
    await this.loadSessions();
    this.bindEvents();
  }

  el(id) { return document.getElementById(id); }
  qs(sel) { return document.querySelector(sel); }

  async api(path, opts = {}) {
    const headers = { "Content-Type": "application/json", ...opts.headers };
    if (this.state.token) headers["Authorization"] = `Bearer ${this.state.token}`;
    const res = await fetch(path, { ...opts, headers });
    if (!res.ok) {
      const err = await res.json().catch(() => ({ detail: res.statusText }));
      throw new Error(err.detail || "API error");
    }
    return res;
  }

  async checkHealth() {
    try {
      const res = await this.api("/api/health");
      const data = await res.json();
      const badge = this.el("status-badge");
      if (data.ollama_connected) {
        badge.textContent = "Online";
        badge.className = "online";
      } else {
        badge.textContent = "Ollama Offline";
        badge.className = "offline";
      }
    } catch {
      const badge = this.el("status-badge");
      badge.textContent = "Offline";
      badge.className = "offline";
    }
  }

  async loadModels() {
    try {
      const res = await this.api("/api/models");
      const data = await res.json();
      this.state.models = data.models || [];
      const selects = ["model-select", "settings-model"];
      selects.forEach(id => {
        const sel = this.el(id);
        if (!sel) return;
        sel.innerHTML = this.state.models.map(m =>
          `<option value="${m.id}">${m.name}</option>`
        ).join("");
      });
    } catch {}
  }

  async loadSessions() {
    try {
      const res = await this.api("/api/sessions");
      const data = await res.json();
      const list = this.el("session-list");
      list.innerHTML = (data.sessions || []).map(s =>
        `<div class="session-item" data-id="${s.id}">
          <span>${s.title}</span>
          <span style="font-size:11px;color:var(--text-2);">${s.message_count}</span>
        </div>`
      ).join("");
      list.querySelectorAll(".session-item").forEach(el => {
        el.addEventListener("click", () => this.loadSession(el.dataset.id));
      });
    } catch {}
  }

  async loadSession(id) {
    this.state.sessionId = id;
    try {
      const res = await this.api(`/api/sessions/${id}/messages`);
      const data = await res.json();
      const container = this.el("messages");
      container.innerHTML = "";
      (data.messages || []).forEach(m => this.addMessage(m.role, m.content, m.agent_name));
      this.el("session-label").textContent = `Session ${id.slice(0, 8)}`;
      this.el("session-list").querySelectorAll(".session-item").forEach(el => {
        el.classList.toggle("active", el.dataset.id === id);
      });
    } catch {}
  }

  async loadDocuments() {
    try {
      const res = await this.api("/api/documents");
      const data = await res.json();
      const list = this.el("document-list");
      list.innerHTML = (data.documents || []).map(d =>
        `<div class="doc-item">
          <span>${d.filename}</span>
          <span style="font-size:11px;color:var(--text-2);">${d.chunk_count} chunks</span>
        </div>`
      ).join("");
    } catch {}
  }

  async loadAgents() {
    try {
      const res = await this.api("/api/agents/");
      const data = await res.json();
      this.state.agents = data.agents || [];
      const grid = this.el("agent-list");
      grid.innerHTML = this.state.agents.map(a =>
        `<div class="agent-card" data-agent="${a.name}">
          <h3>${a.name.charAt(0).toUpperCase() + a.name.slice(1)}</h3>
          <p>${a.description}</p>
          <div class="agent-tools">
            ${(a.available_tools || []).map(t => `<span class="agent-tool-tag">${t}</span>`).join("")}
          </div>
        </div>`
      ).join("");
      grid.querySelectorAll(".agent-card").forEach(el => {
        el.addEventListener("click", () => this.openAgentChat(el.dataset.agent));
      });
    } catch {}
  }

  async loadDashboard() {
    try {
      const res = await this.api("/api/health");
      const data = await res.json();
      const sys = this.el("dash-system").querySelector(".dash-stats");
      sys.innerHTML = `
        <div class="dash-stat"><span>Status</span><span class="val">${data.status}</span></div>
        <div class="dash-stat"><span>Ollama</span><span class="val">${data.ollama_connected ? "Connected" : "Offline"}</span></div>
        <div class="dash-stat"><span>Model</span><span class="val">${data.default_model}</span></div>
        <div class="dash-stat"><span>Version</span><span class="val">${data.version}</span></div>
      `;

      const docsRes = await this.api("/api/documents");
      const docsData = await docsRes.json();
      const docs = this.el("dash-docs").querySelector(".dash-stats");
      docs.innerHTML = `
        <div class="dash-stat"><span>Documents</span><span class="val">${(docsData.documents || []).length}</span></div>
      `;

      const tasksRes = await this.api("/api/tasks");
      const tasksData = await tasksRes.json();
      const tasks = this.el("dash-tasks");
      const tasksList = this.el("task-list");
      tasksList.innerHTML = (tasksData.tasks || []).slice(0, 5).map(t =>
        `<div class="dash-stat"><span>${t.title.slice(0, 40)}</span><span class="val">${t.status}</span></div>`
      ).join("") || "No tasks yet.";
    } catch {}
  }

  async loadEvalResults() {
    try {
      const res = await this.api("/api/eval/runs");
      const data = await res.json();
      const el = this.el("eval-results");
      const runs = data.runs || [];
      if (runs.length === 0) { el.textContent = "No eval runs yet."; return; }
      el.innerHTML = runs.slice(0, 5).map(r =>
        `<div style="margin-bottom:6px;font-size:12px;">
          <strong>${r.model}</strong> — HR: ${(r.hit_rate * 100).toFixed(1)}% |
          MRR: ${r.mrr.toFixed(3)} |
          Overlap: ${(r.avg_term_overlap * 100).toFixed(1)}% |
          ${r.passed}/${r.num_questions} passed
        </div>`
      ).join("");
    } catch {}
  }

  addMessage(role, content, agentName) {
    const container = this.state.page === "agents" ? this.el("agent-messages") : this.el("messages");
    const div = document.createElement("div");
    div.className = `msg ${role}`;
    if (agentName) {
      const label = document.createElement("div");
      label.className = "agent-label";
      label.textContent = agentName;
      div.appendChild(label);
    }
    div.textContent += content;
    container.appendChild(div);
    container.scrollTop = container.scrollHeight;
  }

  addPhaseBadge(text, className) {
    const container = this.state.page === "agents" ? this.el("agent-messages") : this.el("messages");
    const div = document.createElement("div");
    div.className = `msg system`;
    const badge = document.createElement("span");
    badge.className = `phase-badge ${className}`;
    badge.textContent = text;
    div.appendChild(badge);
    container.appendChild(div);
    container.scrollTop = container.scrollHeight;
  }

  bindEvents() {
    // Page navigation
    document.querySelectorAll(".nav-btn").forEach(btn => {
      btn.addEventListener("click", () => this.switchPage(btn.dataset.page));
    });

    // Chat input
    const input = this.el("message-input");
    const sendBtn = this.el("send-btn");
    input.addEventListener("input", () => {
      sendBtn.disabled = !input.value.trim();
      input.style.height = "auto";
      input.style.height = Math.min(input.scrollHeight, 120) + "px";
    });
    input.addEventListener("keydown", e => {
      if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); this.sendMessage(); }
    });
    sendBtn.addEventListener("click", () => this.sendMessage());

    // Agent input
    const agentInput = this.el("agent-input");
    const agentSendBtn = this.el("agent-send-btn");
    agentInput.addEventListener("input", () => {
      agentSendBtn.disabled = !agentInput.value.trim();
    });
    agentInput.addEventListener("keydown", e => {
      if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); this.sendAgentMessage(); }
    });
    agentSendBtn.addEventListener("click", () => this.sendAgentMessage());

    // Mode toggles
    this.el("mode-chat").addEventListener("click", () => this.setMode("chat"));
    this.el("mode-agents").addEventListener("click", () => this.setMode("agents"));
    this.el("mode-rag").addEventListener("click", () => this.setMode("rag"));

    // Upload
    this.el("upload-btn").addEventListener("click", () => this.uploadDocument());
    this.el("refresh-docs").addEventListener("click", () => this.loadDocuments());

    // Sessions
    this.el("new-session").addEventListener("click", () => this.newSession());
    this.el("clear-chat").addEventListener("click", () => { this.el("messages").innerHTML = ""; });

    // Models refresh
    this.el("refresh-models").addEventListener("click", () => this.loadModels());

    // Agents back
    this.el("agent-back").addEventListener("click", () => {
      this.el("agent-list").classList.remove("hidden");
      this.el("agent-chat-area").classList.add("hidden");
    });

    // Dashboard eval
    this.el("run-eval-btn").addEventListener("click", () => this.runEval());

    // Settings
    this.el("save-settings").addEventListener("click", () => this.saveSettings());
    this.el("settings-temp").addEventListener("input", () => {
      this.el("settings-temp-val").textContent = this.el("settings-temp").value;
    });

    // Auth
    this.el("login-btn").addEventListener("click", () => this.login());
    this.el("register-btn").addEventListener("click", () => this.register());
    this.el("logout-btn").addEventListener("click", () => this.logout());
    this.el("show-register").addEventListener("click", () => {
      this.el("login-form").classList.add("hidden");
      this.el("register-form").classList.remove("hidden");
    });
    this.el("show-login").addEventListener("click", () => {
      this.el("register-form").classList.add("hidden");
      this.el("login-form").classList.remove("hidden");
    });
  }

  switchPage(page) {
    this.state.page = page;
    document.querySelectorAll(".page").forEach(p => p.classList.remove("active"));
    document.querySelectorAll(".nav-btn").forEach(b => b.classList.remove("active"));
    this.el(`page-${page}`).classList.add("active");
    document.querySelector(`.nav-btn[data-page="${page}"]`).classList.add("active");

    if (page === "agents") this.loadAgents();
    if (page === "dashboard") { this.loadDashboard(); this.loadEvalResults(); }
    if (page === "settings") this.loadSettings();
  }

  setMode(mode) {
    this.state.mode = mode;
    document.querySelectorAll(".mode-btn").forEach(b => b.classList.remove("active"));
    this.el(`mode-${mode}`).classList.add("active");
    this.el("rag-panel").classList.toggle("hidden", mode !== "rag");
    const indicator = this.el("mode-indicator");
    if (mode === "rag") {
      indicator.textContent = "RAG";
      indicator.classList.remove("hidden");
    } else if (mode === "agents") {
      indicator.textContent = "Multi-Agent";
      indicator.classList.remove("hidden");
    } else {
      indicator.classList.add("hidden");
    }
  }

  async sendMessage() {
    const input = this.el("message-input");
    const text = input.value.trim();
    if (!text || this.state.streaming) return;

    input.value = "";
    this.el("send-btn").disabled = true;
    this.state.streaming = true;
    this.addMessage("user", text);

    const isAgent = this.state.mode === "agents";

    try {
      if (isAgent) {
        this.addPhaseBadge("Starting Multi-Agent Orchestration", "phase-planning");
        const res = await fetch("/api/agents/run", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ query: text, use_all_agents: true }),
        });

        const reader = res.body.getReader();
        const decoder = new TextDecoder();
        let buffer = "";

        while (true) {
          const { done, value } = await reader.read();
          if (done) break;
          buffer += decoder.decode(value, { stream: true });

          const lines = buffer.split("\n");
          buffer = lines.pop() || "";

          for (const line of lines) {
            if (line.startsWith("data: ")) {
              const payload = line.slice(6);
              if (payload === "[DONE]") continue;
              try {
                const event = JSON.parse(payload);
                this.handleAgentEvent(event);
              } catch {}
            }
            if (line.startsWith("event: ")) {
              const eventType = line.slice(7).trim();
              continue;
            }
          }
        }
        this.addPhaseBadge("Multi-Agent Task Complete", "phase-planning");
      } else {
        const useRag = this.state.mode === "rag";
        const model = this.el("model-select").value;
        const res = await fetch("/api/chat", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            session_id: this.state.sessionId,
            message: text,
            model: model || undefined,
            use_rag: useRag,
          }),
        });

        const reader = res.body.getReader();
        const decoder = new TextDecoder();
        let buffer = "";
        let fullResponse = "";
        let assistantDiv = null;

        while (true) {
          const { done, value } = await reader.read();
          if (done) break;
          buffer += decoder.decode(value, { stream: true });

          const lines = buffer.split("\n");
          buffer = lines.pop() || "";

          for (const line of lines) {
            if (line.startsWith("data: ")) {
              const payload = line.slice(6);
              if (payload === "[DONE]") continue;
              try {
                const parsed = JSON.parse(payload);
                if (parsed.token) {
                  if (!assistantDiv) {
                    assistantDiv = document.createElement("div");
                    assistantDiv.className = "msg assistant";
                    this.el("messages").appendChild(assistantDiv);
                  }
                  assistantDiv.textContent += parsed.token;
                  this.el("messages").scrollTop = this.el("messages").scrollHeight;
                } else if (parsed.session_id) {
                  this.state.sessionId = parsed.session_id;
                  this.loadSessions();
                } else if (parsed.sources) {
                  this.addPhaseBadge(`RAG: ${parsed.result_count} sources from ${parsed.sources.join(", ")}`, "phase-researching");
                }
              } catch {}
            }
          }
        }
      }
    } catch (err) {
      this.addMessage("system", `Error: ${err.message}`);
    }

    this.state.streaming = false;
    this.el("send-btn").disabled = false;
  }

  handleAgentEvent(event) {
    switch (event.type) {
      case "task_created":
        this.el("session-label").textContent = `Task: ${event.query.slice(0, 50)}`;
        break;
      case "phase":
        this.addPhaseBadge(`Phase: ${event.phase}`, `phase-${event.phase}`);
        break;
      case "plan":
        this.addPhaseBadge(`Plan created: ${event.plan.length} steps`, "phase-planning");
        break;
      case "step":
        this.addPhaseBadge(`Step ${event.step}/${event.total}: ${event.agent}`, `phase-${event.agent === "coder" ? "coding" : event.agent}`);
        break;
      case "agent_result":
        this.addMessage(event.agent, event.output_preview);
        break;
      case "agent_error":
        this.addMessage("system", `Error from ${event.agent}: ${event.error}`);
        break;
      case "critic_approved":
        this.addPhaseBadge("Critic Approved", "phase-reviewing");
        break;
      case "critic_revise":
        this.addPhaseBadge(`Revision round ${event.round}: ${(event.issues || []).join(", ")}`, "phase-reviewing");
        break;
      case "completed":
        this.addMessage("assistant", event.output);
        break;
      case "error":
        this.addMessage("system", `Error: ${event.error}`);
        break;
    }
  }

  async sendAgentMessage() {
    const input = this.el("agent-input");
    const text = input.value.trim();
    if (!text || this.state.streaming) return;

    input.value = "";
    this.el("agent-send-btn").disabled = true;
    this.state.streaming = true;
    this.addMessage("user", text);

    try {
      this.addPhaseBadge("Starting Orchestration", "phase-planning");
      const res = await fetch("/api/agents/run", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ query: text, use_all_agents: true }),
      });

      const reader = res.body.getReader();
      const decoder = new TextDecoder();
      let buffer = "";

      while (true) {
        const { done, value } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });

        const lines = buffer.split("\n");
        buffer = lines.pop() || "";
        for (const line of lines) {
          if (line.startsWith("data: ")) {
            const payload = line.slice(6);
            if (payload === "[DONE]") continue;
            try {
              const event = JSON.parse(payload);
              this.handleAgentEvent(event);
            } catch {}
          }
        }
      }
      this.addPhaseBadge("Task Complete", "phase-planning");
    } catch (err) {
      this.addMessage("system", `Error: ${err.message}`);
    }

    this.state.streaming = false;
    this.el("agent-send-btn").disabled = false;
  }

  openAgentChat(name) {
    this.el("agent-list").classList.add("hidden");
    this.el("agent-chat-area").classList.remove("hidden");
    this.el("agent-chat-name").textContent = `Multi-Agent System: All 6 agents`;
    this.el("agent-messages").innerHTML = "";
  }

  async uploadDocument() {
    const input = this.el("file-input");
    const file = input.files[0];
    if (!file) return;
    const form = new FormData();
    form.append("file", file);
    try {
      const res = await fetch("/api/documents/upload", {
        method: "POST",
        headers: this.state.token ? { "Authorization": `Bearer ${this.state.token}` } : {},
        body: form,
      });
      const data = await res.json();
      this.addMessage("system", `Uploaded: ${data.filename} (${data.chunk_count} chunks)`);
      input.value = "";
      this.loadDocuments();
    } catch (err) {
      this.addMessage("system", `Upload failed: ${err.message}`);
    }
  }

  async newSession() {
    try {
      const res = await this.api("/api/sessions", {
        method: "POST",
        body: JSON.stringify({ title: "New Conversation" }),
      });
      const data = await res.json();
      this.state.sessionId = data.id;
      this.el("messages").innerHTML = "";
      this.el("session-label").textContent = "New Conversation";
      this.loadSessions();
    } catch {}
  }

  async runEval() {
    const btn = this.el("run-eval-btn");
    btn.textContent = "Running...";
    btn.disabled = true;
    try {
      const res = await this.api("/api/eval/run", {
        method: "POST",
        body: JSON.stringify({ num_questions: 10 }),
      });
      const data = await res.json();
      this.el("eval-results").innerHTML = `
        <div style="margin-bottom:6px;">
          <strong>${data.model}</strong><br>
          Hit Rate: ${(data.hit_rate * 100).toFixed(1)}%<br>
          MRR: ${data.mrr.toFixed(3)}<br>
          Term Overlap: ${(data.avg_term_overlap * 100).toFixed(1)}%<br>
          Passed: ${data.passed}/${data.num_questions}<br>
          Duration: ${data.duration_s.toFixed(1)}s
        </div>
      `;
    } catch (err) {
      this.el("eval-results").textContent = `Eval failed: ${err.message}`;
    }
    btn.textContent = "Run Eval (10 questions)";
    btn.disabled = false;
  }

  async loadSettings() {
    try {
      const res = await this.api("/api/config");
      const data = await res.json();
      this.el("settings-model").value = data.default_model || "";
      this.el("settings-temp").value = data.temperature || 0.7;
      this.el("settings-temp-val").textContent = data.temperature || 0.7;
      this.el("settings-maxtokens").value = data.max_tokens ?? -1;
      this.el("settings-prompt").value = data.system_prompt || "";
      this.el("settings-topk").value = data.top_k || 4;
      this.el("settings-chunk").value = data.chunk_size || 1000;
    } catch {}
  }

  async saveSettings() {
    const body = {
      default_model: this.el("settings-model").value,
      temperature: parseFloat(this.el("settings-temp").value),
      max_tokens: parseInt(this.el("settings-maxtokens").value),
      system_prompt: this.el("settings-prompt").value,
      top_k: parseInt(this.el("settings-topk").value),
      chunk_size: parseInt(this.el("settings-chunk").value),
    };
    try {
      await this.api("/api/config", {
        method: "PUT",
        body: JSON.stringify(body),
      });
      this.addMessage("system", "Settings saved");
      this.loadModels();
    } catch (err) {
      this.addMessage("system", `Save failed: ${err.message}`);
    }
  }

  async login() {
    const username = this.el("login-username").value;
    const password = this.el("login-password").value;
    try {
      const res = await this.api("/api/auth/login", {
        method: "POST",
        body: JSON.stringify({ username, password }),
      });
      const data = await res.json();
      this.state.token = data.access_token;
      this.state.user = data.username;
      this.showProfile();
    } catch (err) {
      alert(err.message);
    }
  }

  async register() {
    const username = this.el("reg-username").value;
    const password = this.el("reg-password").value;
    try {
      const res = await this.api("/api/auth/register", {
        method: "POST",
        body: JSON.stringify({ username, password }),
      });
      const data = await res.json();
      this.state.token = data.access_token;
      this.state.user = data.username;
      this.showProfile();
    } catch (err) {
      alert(err.message);
    }
  }

  logout() {
    this.state.token = null;
    this.state.user = null;
    this.el("login-form").classList.remove("hidden");
    this.el("register-form").classList.add("hidden");
    this.el("user-profile").classList.add("hidden");
    this.el("user-info").textContent = "";
  }

  showProfile() {
    this.el("login-form").classList.add("hidden");
    this.el("register-form").classList.add("hidden");
    this.el("user-profile").classList.remove("hidden");
    this.el("profile-username").textContent = this.state.user;
    this.el("user-info").textContent = `Logged in: ${this.state.user}`;
  }
}

new App();
