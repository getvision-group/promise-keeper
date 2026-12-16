(function () {
  "use strict";
  var view = "mine";
  var all = [];
  var SOURCES = { gmail: "Gmail", outlook: "Outlook", readai: "Read AI", fireflies: "Fireflies",
                  transcript: "Transcript", mcp: "via MCP", manual: "Added by hand",
                  paste: "Pasted", wispr: "Wispr Flow" };

  function $(id) { return document.getElementById(id); }
  function el(tag, cls, text) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (text != null) n.textContent = text;
    return n;
  }
  function api(path, opts) {
    return fetch(path, opts).then(function (r) {
      if (!r.ok) throw new Error(r.status);
      return r.json();
    });
  }
  function post(path, body) {
    return api(path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  }
  function daysFromToday(iso) {
    var t = new Date(); t.setHours(0, 0, 0, 0);
    var d = new Date(iso.slice(0, 10) + "T00:00:00");
    return Math.round((d - t) / 86400000);
  }
  function dueChip(p) {
    if (p.status === "kept") return el("span", "chip kept", "Kept");
    if (p.status === "released") return el("span", "chip", "Released");
    if (!p.due) return el("span", "chip", "No date");
    var n = daysFromToday(p.due);
    if (n < 0) return el("span", "chip overdue", (-n) + "d overdue");
    if (n === 0) return el("span", "chip soon", "Due today");
    if (n <= 2) return el("span", "chip soon", "Due in " + n + "d");
    return el("span", "chip", "Due " + p.due.slice(0, 10));
  }

  function render() {
    var list = $("list");
    list.textContent = "";
    var rows = all.filter(function (p) {
      if (view === "mine") return p.direction === "mine" && p.status === "open";
      if (view === "theirs") return p.direction === "theirs" && p.status === "open";
      if (view === "overdue") return p.overdue;
      return p.status !== "open";
    });
    $("empty").hidden = rows.length > 0;
    rows.forEach(function (p) {
      var li = el("li", "item" + (p.status !== "open" ? " done" : ""));
      var main = el("div");
      main.appendChild(el("div", "what", p.text));
      var meta = el("div", "meta");
      meta.appendChild(dueChip(p));
      if (p.counterparty) meta.appendChild(el("span", null, (p.direction === "mine" ? "to " : "from ") + p.counterparty));
      meta.appendChild(el("span", null, "· " + (SOURCES[p.source] || p.source)));
      if (p.source_title) meta.appendChild(el("span", null, "· " + p.source_title));
      main.appendChild(meta);
      if (p.quote) {
        var q = el("div", "quote", "“" + p.quote + "” ");
        if (p.source_url && /^https?:/.test(p.source_url)) {
          var a = el("a", null, "Open");
          a.href = p.source_url; a.target = "_blank"; a.rel = "noopener";
          q.appendChild(a);
        }
        main.appendChild(q);
      }
      li.appendChild(main);
      var actions = el("div", "actions");
      if (p.status === "open") {
        var keep = el("button", "btn small", p.direction === "mine" ? "Kept" : "Delivered");
        keep.type = "button";
        keep.onclick = function () { update(p.id, { status: "kept" }); };
        var rel = el("button", "btn small quiet", "Release");
        rel.type = "button";
        rel.title = "The other side no longer needs it";
        rel.onclick = function () { update(p.id, { status: "released" }); };
        actions.appendChild(keep); actions.appendChild(rel);
      } else {
        var undo = el("button", "btn small quiet", "Reopen");
        undo.type = "button";
        undo.onclick = function () { update(p.id, { status: "open" }); };
        actions.appendChild(undo);
      }
      li.appendChild(actions);
      list.appendChild(li);
    });
  }

  function renderStats(s) {
    $("k-score").textContent = s.score == null ? "-" : s.score + "%";
    $("k-meter").style.width = (s.score || 0) + "%";
    $("k-score-sub").textContent = s.came_due
      ? s.kept_on_time + " of " + s.came_due + " promises kept on time"
      : "Appears once your promises start coming due";
    $("k-open").textContent = s.open_mine;
    $("k-week").textContent = s.due_this_week;
    $("k-overdue").textContent = s.overdue_mine;
    $("k-owed").textContent = s.owed_to_me;
    $("k-owed-sub").textContent = s.overdue_theirs ? s.overdue_theirs + " overdue, time to nudge" : "";
  }

  function load() {
    return Promise.all([api("/api/promises"), api("/api/stats")]).then(function (r) {
      all = r[0]; render(); renderStats(r[1]);
    });
  }
  function update(id, body) { post("/api/promises/" + id, body).then(load); }

  document.querySelectorAll(".tabs button").forEach(function (b) {
    b.addEventListener("click", function () {
      document.querySelectorAll(".tabs button").forEach(function (x) { x.setAttribute("aria-selected", "false"); });
      b.setAttribute("aria-selected", "true");
      view = b.dataset.view;
      render();
    });
  });
  function toggle(btn, panel) {
    btn.addEventListener("click", function () {
      $(panel).hidden = !$(panel).hidden;
      btn.setAttribute("aria-expanded", String(!$(panel).hidden));
      if (panel === "sources" && !$(panel).hidden) loadSources();
      if (panel === "add-form" && !$(panel).hidden) $("add-form").elements.text.focus();
    });
  }
  toggle($("add-toggle"), "add-form");
  toggle($("sources-toggle"), "sources");
  $("add-form").addEventListener("submit", function (e) {
    e.preventDefault();
    var f = new FormData(e.target);
    post("/api/promises", {
      text: f.get("text"), counterparty: f.get("counterparty"), due: f.get("due") || null,
      direction: f.get("direction"), made_at: new Date().toISOString().slice(0, 10)
    }).then(function () { e.target.reset(); e.target.hidden = true; load(); });
  });

  // ---------------------------------------------------------------- Sources
  var GUIDE = "https://github.com/getvision-group/promise-keeper/blob/main/docs/connectors.md";
  var ANCHOR = { gmail: "#gmail--google-workspace", outlook: "#outlook--microsoft-365", readai: "#read-ai",
                 fireflies: "#firefliesai" };
  var poll = null;
  var mcpCommand = "promise-keeper";

  function btn(label, cls, fn) {
    var b = el("button", "btn small " + (cls || ""), label);
    b.type = "button"; b.onclick = fn; return b;
  }
  function setting(key, value) {
    return post("/api/sources/x/setting", { key: key, value: value });
  }
  function fieldRow(placeholder, key, isSecret) {
    var row = el("div", "row");
    var input = el("input");
    input.placeholder = placeholder; input.type = isSecret ? "password" : "text"; input.autocomplete = "off";
    row.appendChild(input);
    row.appendChild(btn("Save", "", function () {
      if (!input.value.trim()) return;
      setting(key, input.value).then(function () { input.value = ""; loadSources(); });
    }));
    return row;
  }
  function mcpSnippet() {
    var pre = el("pre", null, JSON.stringify({ mcpServers: { "promise-keeper": { command: mcpCommand, args: ["mcp"] } } }, null, 2));
    var copy = btn("Copy for Claude", "quiet", function () {
      navigator.clipboard.writeText(pre.textContent).then(function () { copy.textContent = "Copied"; });
    });
    var wrap = el("div"); wrap.appendChild(pre); wrap.appendChild(copy);
    return wrap;
  }

  function renderCard(c) {
    var card = el("article", "card");
    var h = el("h4");
    var job = c.job || {};
    var dot = "state" + (job.state === "running" || job.state === "waiting" ? " busy"
              : job.state === "error" ? " err" : c.connected ? " on" : "");
    h.appendChild(el("span", dot));
    h.appendChild(document.createTextNode(c.name));
    card.appendChild(h);
    if (c.needs) card.appendChild(el("p", "needs", "Install first: " + c.needs));
    card.appendChild(el("p", null, c.detail));
    if (job.state === "waiting" && job.code) {
      card.appendChild(el("div", "code", job.code));
      var a = el("a", null, "Open " + job.url); a.href = job.url; a.target = "_blank"; a.rel = "noopener";
      card.appendChild(a);
    } else if (job.message) {
      card.appendChild(el("p", "job" + (job.state === "error" ? " err" : ""), job.message));
    }
    var row = el("div", "row");
    c.actions.forEach(function (act) {
      if (act === "connect" && !c.needs) row.appendChild(btn(c.connected ? "Reconnect" : "Connect", "", function () {
        post("/api/sources/" + c.id + "/connect", {}).then(loadSources, showErr);
      }));
      if (act === "sync" && (c.connected || c.id === "transcripts")) row.appendChild(btn("Sync now", "ghost", function () {
        post("/api/sources/" + c.id + "/sync", {}).then(loadSources, showErr);
      }));
      if (act === "guide") {
        var g = el("a", null, "Setup guide"); g.href = GUIDE + (ANCHOR[c.id] || ""); g.target = "_blank"; g.rel = "noopener";
        row.appendChild(g);
      }
      if (act === "paste") row.appendChild(btn("Paste a note", "ghost", function () {
        $("paste-kind").value = "wispr"; $("paste-text").focus();
      }));
    });
    card.appendChild(row);
    c.actions.forEach(function (act) {
      if (act === "client_id") card.appendChild(fieldRow("Application (client) ID", "microsoft_client_id"));
      if (act === "api_key") card.appendChild(fieldRow(c.connected ? "Replace API key" : "Fireflies API key", "fireflies_api_key", true));
      if (act === "secret") card.appendChild(fieldRow(c.connected ? "Replace webhook secret" : "Webhook secret", "readai_webhook_secret", true));
      if (act === "mcp") card.appendChild(mcpSnippet());
    });
    return card;
  }

  function showErr(e) { alert("That did not work: " + e.message); }

  function loadSources() {
    return api("/api/sources").then(function (s) {
      mcpCommand = s.mcp_command || mcpCommand;
      $("demo-badge").hidden = !s.demo;
      $("engine").textContent = s.engine === "claude" ? "Reading with Claude" : "Reading offline (rules)";
      if (document.activeElement !== $("me-input")) $("me-input").value = s.me || "";
      var cards = $("cards"); cards.textContent = "";
      var live = 0, busy = false;
      s.sources.forEach(function (c) {
        if (c.connected && ["gmail", "outlook", "fireflies", "readai"].indexOf(c.id) >= 0) live++;
        if (c.job && (c.job.state === "running" || c.job.state === "waiting")) busy = true;
        cards.appendChild(renderCard(c));
      });
      $("src-count").textContent = live ? String(live) : "";
      clearTimeout(poll);
      if (busy) poll = setTimeout(function () { loadSources(); load(); }, 2000);
    });
  }

  $("me-input").addEventListener("change", function () { setting("me", $("me-input").value); });

  $("paste-go").addEventListener("click", function () {
    var out = $("paste-result");
    out.className = "result"; out.textContent = "Reading...";
    post("/api/ingest", { kind: $("paste-kind").value, text: $("paste-text").value, title: $("paste-title").value })
      .then(function (r) {
        out.textContent = r.added.length ? "Found " + r.added.length + " promise(s): " +
          r.added.map(function (p) { return p.text; }).join("; ") : "No clear promises in that text.";
        if (r.added.length) { $("paste-text").value = ""; $("paste-title").value = ""; }
        load();
      }, function (e) { out.className = "result err"; out.textContent = "Could not read it (" + e.message + ")."; });
  });

  function upload(files) {
    var out = $("drop-result");
    var list = Array.prototype.slice.call(files);
    if (!list.length) return;
    out.className = "result"; out.textContent = "Reading " + list.length + " file(s)...";
    Promise.all(list.map(function (f) {
      return f.text().then(function (t) { return { name: f.name, content: t }; });
    })).then(function (payload) {
      return post("/api/transcripts", { files: payload });
    }).then(function (r) {
      out.textContent = "Saved " + r.saved.length + " file(s). Finding promises...";
      loadSources();
    }, function (e) { out.className = "result err"; out.textContent = "Upload failed (" + e.message + ")."; });
  }
  var drop = $("drop");
  ["dragenter", "dragover"].forEach(function (ev) {
    drop.addEventListener(ev, function (e) { e.preventDefault(); drop.classList.add("over"); });
  });
  ["dragleave", "drop"].forEach(function (ev) {
    drop.addEventListener(ev, function (e) { e.preventDefault(); drop.classList.remove("over"); });
  });
  drop.addEventListener("drop", function (e) { upload(e.dataTransfer.files); });
  $("drop-input").addEventListener("change", function (e) { upload(e.target.files); e.target.value = ""; });

  // ------------------------------------------------------------------ voice
  var Rec = window.SpeechRecognition || window.webkitSpeechRecognition;
  var mic = $("mic");
  if (!Rec) {
    mic.hidden = true;
    $("say-hint").textContent = "Dictate with Wispr Flow: \"I promised Omar the MOU by Friday\". The date fills itself.";
  } else {
    var rec = null;
    mic.addEventListener("click", function () {
      if (rec) { rec.stop(); return; }
      rec = new Rec();
      rec.lang = navigator.language || "en-US";
      rec.interimResults = false;
      rec.onresult = function (e) { fillFromSpeech(e.results[0][0].transcript); };
      rec.onend = function () { rec = null; mic.classList.remove("on"); };
      mic.classList.add("on");
      rec.start();
    });
  }
  function fillFromSpeech(text) {
    post("/api/parse", { text: text }).then(function (p) {
      var f = $("add-form").elements;
      f.text.value = p.text; f.counterparty.value = p.counterparty || "";
      f.due.value = p.due || ""; f.direction.value = p.direction;
    });
  }
  // Wispr Flow types straight into the box; read the date and the person from it.
  $("add-form").elements.text.addEventListener("change", function (e) {
    var f = $("add-form").elements;
    if (!f.due.value && !f.counterparty.value && /\s\S+\s\S+/.test(e.target.value)) fillFromSpeech(e.target.value);
  });

  load();
  api("/api/sources").then(function (s) { $("demo-badge").hidden = !s.demo; });
})();
