(function () {
  "use strict";
  var view = "mine";
  var all = [];
  var SOURCES = { gmail: "Gmail", outlook: "Outlook", readai: "Read AI", fireflies: "Fireflies",
                  transcript: "Transcript", mcp: "via MCP", manual: "Added by hand" };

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
  $("add-toggle").addEventListener("click", function () { $("add-form").hidden = !$("add-form").hidden; });
  $("add-form").addEventListener("submit", function (e) {
    e.preventDefault();
    var f = new FormData(e.target);
    post("/api/promises", {
      text: f.get("text"), counterparty: f.get("counterparty"), due: f.get("due") || null,
      direction: f.get("direction"), made_at: new Date().toISOString().slice(0, 10)
    }).then(function () { e.target.reset(); e.target.hidden = true; load(); });
  });
  load();
})();
