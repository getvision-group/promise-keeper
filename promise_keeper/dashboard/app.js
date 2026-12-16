(function () {
  "use strict";
  var view = "mine";
  var all = [];
  var poll = null;
  var mcpCommand = "promise-keeper";
  var SOURCES = { gmail: "Gmail", outlook: "Outlook", readai: "Read AI", fireflies: "Fireflies",
                  transcript: "Transcript", mcp: "via MCP", manual: "Added by hand",
                  paste: "Pasted", wispr: "Wispr Flow" };
  var GUIDE = "https://github.com/getvision-group/promise-keeper/blob/main/docs/connectors.md";
  var ANCHOR = { gmail: "#gmail--google-workspace", outlook: "#outlook--microsoft-365", readai: "#read-ai",
                 fireflies: "#firefliesai" };
  var LOGO = { gmail: "gmail.png", outlook: "outlook.svg", readai: "readai.png", fireflies: "fireflies.png",
               wispr: "wispr.png", claude: "claude.svg" };
  var RECORDERS = [["zoom.svg", "Zoom"], ["teams.svg", "Microsoft Teams"], ["meet.png", "Google Meet"],
                   ["otter.png", "Otter"], ["granola.svg", "Granola"]];
  function logoImg(file, alt, cls) {
    var i = el("img", cls); i.src = "logos/" + file; i.alt = alt; i.loading = "lazy"; i.decoding = "async";
    return i;
  }
  function tile(c) {
    var t = el("span", "tile" + (LOGO[c.id] ? " logo-tile" : " t-" + c.id));
    if (LOGO[c.id]) t.appendChild(logoImg(LOGO[c.id], ""));
    else t.innerHTML = '<svg viewBox="0 0 24 24" width="20" height="20" aria-hidden="true"><path fill="currentColor" d="M6 2h8l6 6v12a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2Zm7 1.5V9h5.5L13 3.5ZM8 13h8v1.5H8V13Zm0 3.5h8V18H8v-1.5Z"/></svg>';
    return t;
  }

  // ----------------------------------------------------------------- helpers
  function $(id) { return document.getElementById(id); }
  function el(tag, cls, text) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (text != null) n.textContent = text;
    return n;
  }
  function api(path, opts) {
    return fetch(path, opts).then(function (r) {
      return r.json().catch(function () { return {}; }).then(function (body) {
        if (!r.ok) throw new Error(body.error || r.status);
        return body;
      });
    });
  }
  function post(path, body) {
    return api(path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body || {}) });
  }
  function btn(label, cls, fn) {
    var b = el("button", "btn small " + (cls || ""), label);
    b.type = "button"; b.onclick = fn; return b;
  }
  function link(label, href) {
    var a = el("a", null, label); a.href = href; a.target = "_blank"; a.rel = "noopener"; return a;
  }

  // ------------------------------------------------------------- navigation
  function route() {
    var sources = location.hash === "#sources";
    $("view-promises").hidden = sources;
    $("view-sources").hidden = !sources;
    $("nav-promises").setAttribute("aria-current", sources ? "false" : "page");
    $("nav-sources").setAttribute("aria-current", sources ? "page" : "false");
    document.title = sources ? "Sources - Promise Keeper" : "Promise Keeper";
    if (sources) loadSources();
  }
  window.addEventListener("hashchange", route);

  // --------------------------------------------------------------- promises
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
        if (p.source_url && /^https?:/.test(p.source_url)) q.appendChild(link("Open", p.source_url));
        main.appendChild(q);
      }
      li.appendChild(main);
      var actions = el("div", "actions");
      if (p.status === "open") {
        actions.appendChild(btn(p.direction === "mine" ? "Kept" : "Delivered", "", function () { update(p.id, { status: "kept" }); }));
        var rel = btn("Release", "quiet", function () { update(p.id, { status: "released" }); });
        rel.title = "The other side no longer needs it";
        actions.appendChild(rel);
      } else {
        actions.appendChild(btn("Reopen", "quiet", function () { update(p.id, { status: "open" }); }));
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

  function setAddOpen(open) {
    var f = $("add-form"), b = $("add-toggle");
    f.hidden = !open;
    b.setAttribute("aria-expanded", String(open));
    b.textContent = open ? "Close" : "+ Add a promise";
    if (open) f.elements.text.focus();
  }
  $("add-toggle").addEventListener("click", function () { setAddOpen($("add-form").hidden); });
  document.addEventListener("keydown", function (e) {
    if (e.key === "Escape" && !$("add-form").hidden) { setAddOpen(false); $("add-toggle").focus(); }
  });
  $("add-form").addEventListener("submit", function (e) {
    e.preventDefault();
    var f = new FormData(e.target);
    post("/api/promises", {
      text: f.get("text"), counterparty: f.get("counterparty"), due: f.get("due") || null,
      direction: f.get("direction"), made_at: new Date().toISOString().slice(0, 10)
    }).then(function () {
      e.target.reset();
      setAddOpen(false);
      if (location.hash === "#sources") location.hash = "#promises";
      load();
    });
  });

  // ---------------------------------------------------------------- sources
  function setting(key, value) { return post("/api/sources/x/setting", { key: key, value: value }); }

  function fieldRow(placeholder, key, isSecret) {
    var row = el("div", "row");
    var input = el("input");
    input.placeholder = placeholder; input.type = isSecret ? "password" : "text"; input.autocomplete = "off";
    input.setAttribute("aria-label", placeholder);
    row.appendChild(input);
    row.appendChild(btn("Save", "", function () {
      if (!input.value.trim()) return;
      setting(key, input.value).then(function () { input.value = ""; loadSources(); }, showErr);
    }));
    return row;
  }
  function mcpSnippet() {
    var pre = el("pre", null, JSON.stringify({ mcpServers: { "promise-keeper": { command: mcpCommand, args: ["mcp"] } } }, null, 2));
    var copy = btn("Copy for Claude", "quiet", function () {
      navigator.clipboard.writeText(pre.textContent).then(function () { copy.textContent = "Copied"; });
    });
    var wrap = el("div", "snippet"); wrap.appendChild(pre); wrap.appendChild(copy);
    return wrap;
  }

  function pill(c) {
    var job = c.job || {};
    if (job.state === "running") return el("span", "pill busy", "Syncing");
    if (job.state === "waiting") return el("span", "pill busy", "Waiting for sign-in");
    if (job.state === "error") return el("span", "pill err", "Needs attention");
    if (c.id === "transcripts" || c.id === "wispr" || c.id === "claude") return el("span", "pill neutral", "Ready");
    return c.connected ? el("span", "pill on", "Connected") : el("span", "pill", "Not connected");
  }

  function primary(c) {
    var has = function (a) { return c.actions.indexOf(a) >= 0; };
    if (c.needs) return null;
    if (has("connect") && !c.connected) return btn("Connect", "", function () { connect(c.id); });
    if (has("sync") && (c.connected || c.id === "transcripts")) {
      return btn("Sync now", "ghost", function () { post("/api/sources/" + c.id + "/sync").then(loadSources, showErr); });
    }
    if (c.id === "wispr") return btn("Paste a note", "ghost", function () {
      $("paste-kind").value = "wispr"; $("paste-text").focus(); $("paste").scrollIntoView({ behavior: "smooth", block: "center" });
    });
    return null;
  }

  function connect(id) { post("/api/sources/" + id + "/connect").then(loadSources, showErr); }

  function renderRow(c, open) {
    var row = el("article", "src");
    var head = el("div", "src-row");
    head.appendChild(tile(c));
    var text = el("div", "src-text");
    text.appendChild(el("h3", null, c.name));
    text.appendChild(el("p", null, c.blurb || ""));
    if (c.id === "transcripts") {
      var strip = el("div", "logo-strip");
      RECORDERS.forEach(function (r) { var i = logoImg(r[0], r[1]); i.title = r[1]; strip.appendChild(i); });
      text.appendChild(strip);
    }
    head.appendChild(text);
    head.appendChild(pill(c));
    var p = primary(c);
    var setup = el("details", "setup");
    if (!p && !c.connected) setup.classList.add("bare");
    if (!p && !c.connected) {
      p = btn("", "ghost toggle", function () {
        setup.open = !setup.open;
        if (setup.open) { var i = setup.querySelector("input"); if (i && i.type !== "file") i.focus(); }
      });
      var label = function () {
        p.textContent = setup.open ? "Close" : "Set up";
        p.setAttribute("aria-expanded", String(setup.open));
      };
      setup.addEventListener("toggle", function () { label(); openSetups[c.id] = setup.open; });
      setTimeout(label, 0);
    }
    if (p) head.appendChild(p);
    row.appendChild(head);

    var job = c.job || {};
    if (job.state === "waiting" && job.code) {
      var w = el("div", "src-job");
      w.appendChild(el("span", null, "Enter this code at Microsoft:"));
      w.appendChild(el("strong", "code", job.code));
      w.appendChild(link("Open " + job.url, job.url));
      row.appendChild(w);
    } else if (job.message) {
      row.appendChild(el("p", "src-job" + (job.state === "error" ? " err" : ""), job.message));
    }

    setup.open = !!open;
    var sum = el("summary", null, c.connected && c.id !== "claude" ? "Settings" : "Set up");
    setup.addEventListener("toggle", function () {
      sum.textContent = setup.open ? "Close" : (c.connected && c.id !== "claude" ? "Settings" : "Set up");
      openSetups[c.id] = setup.open;
    });
    setup.appendChild(sum);
    var body = el("div", "setup-body");
    if (c.needs) body.appendChild(el("p", "needs", "Install first: " + c.needs));
    body.appendChild(el("p", null, c.detail));
    c.actions.forEach(function (act) {
      if (act === "client_id") body.appendChild(fieldRow("Application (client) ID", "microsoft_client_id"));
      if (act === "api_key") body.appendChild(fieldRow(c.connected ? "Replace API key" : "Fireflies API key", "fireflies_api_key", true));
      if (act === "secret") body.appendChild(fieldRow(c.connected ? "Replace webhook secret" : "Webhook secret", "readai_webhook_secret", true));
      if (act === "mcp") body.appendChild(mcpSnippet());
      if (act === "client_json") {
        var pick = el("label", "btn small ghost filepick", "Choose the Google client JSON");
        var input = el("input"); input.type = "file"; input.accept = ".json,application/json";
        input.onchange = function () {
          var file = input.files[0]; if (!file) return;
          file.text().then(function (t) { return post("/api/sources/gmail/client", { content: t }); })
            .then(function () { openSetups.gmail = true; loadSources(); }, showErr);
        };
        pick.appendChild(input);
        body.appendChild(pick);
      }
    });
    var extra = el("div", "row");
    if (c.actions.indexOf("connect") >= 0 && c.connected && !c.needs) extra.appendChild(btn("Reconnect", "quiet", function () { connect(c.id); }));
    if (c.actions.indexOf("guide") >= 0) extra.appendChild(link("Step-by-step guide", GUIDE + (ANCHOR[c.id] || "")));
    if (extra.childNodes.length) body.appendChild(extra);
    setup.appendChild(body);
    row.appendChild(setup);
    return row;
  }

  function showErr(e) {
    var box = el("div", "toast", "That did not work: " + e.message);
    document.body.appendChild(box);
    setTimeout(function () { box.remove(); }, 5000);
  }

  var openSetups = {};
  function loadSources() {
    return api("/api/sources").then(function (s) {
      mcpCommand = s.mcp_command || mcpCommand;
      $("demo-badge").hidden = !s.demo;
      $("engine").textContent = s.engine === "claude" ? "Reading with Claude" : "Reading offline (rules)";
      $("engine").title = s.engine === "claude"
        ? "Each email or transcript is read by Claude under your Anthropic key."
        : "Nothing leaves this computer. Set ANTHROPIC_API_KEY to read with Claude.";
      if (document.activeElement !== $("me-input")) $("me-input").value = s.me || "";
      ["email", "meetings", "voice", "ai"].forEach(function (g) {
        var box = $("g-" + g);
        box.querySelectorAll("details.setup").forEach(function (d) {
          openSetups[d.parentNode.dataset.id] = d.open;
        });
        box.textContent = "";
      });
      var live = 0, busy = false;
      s.sources.forEach(function (c) {
        if (c.connected && ["gmail", "outlook", "fireflies", "readai"].indexOf(c.id) >= 0) live++;
        if (c.job && (c.job.state === "running" || c.job.state === "waiting")) busy = true;
        var row = renderRow(c, openSetups[c.id]);
        row.dataset.id = c.id;
        $("g-" + c.group).appendChild(row);
      });
      $("src-count").textContent = live ? String(live) : "";
      clearTimeout(poll);
      if (busy) poll = setTimeout(function () { loadSources(); load(); }, 2000);
    });
  }

  $("me-input").addEventListener("change", function () { setting("me", $("me-input").value).catch(showErr); });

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
    $("say-hint").textContent = "Dictate with Wispr Flow: \"I promised Omar the MOU by Friday\". The person and the date fill themselves.";
  } else {
    var rec = null;
    mic.addEventListener("click", function () {
      if (rec) { rec.stop(); return; }
      rec = new Rec();
      rec.lang = navigator.language || "en-US";
      rec.interimResults = false;
      rec.onresult = function (e) { fillFromSpeech(e.results[0][0].transcript); };
      rec.onerror = function () { mic.hidden = true; };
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
  // Wispr Flow types straight into the box; read the person and the date from it.
  $("add-form").elements.text.addEventListener("change", function (e) {
    var f = $("add-form").elements;
    if (!f.due.value && !f.counterparty.value && /\s\S+\s\S+/.test(e.target.value)) fillFromSpeech(e.target.value);
  });

  load();
  api("/api/sources").then(function (s) {
    $("demo-badge").hidden = !s.demo;
    var live = s.sources.filter(function (c) {
      return c.connected && ["gmail", "outlook", "fireflies", "readai"].indexOf(c.id) >= 0;
    }).length;
    $("src-count").textContent = live ? String(live) : "";
  });
  route();
})();
