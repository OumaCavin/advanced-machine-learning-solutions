/* ==========================================================================
   SDS 6217 Question Atlas - application script
   Vanilla ES2019. No framework, no bundler, no network calls beyond the
   three local JSON documents in app/data.
   ========================================================================== */
(function () {
  "use strict";

  /* --------------------------------------------------------------- state */
  var state = {
    analysis: null,
    questions: [],
    answers: null,
    answersLoaded: false,
    filter: { search: "", theme: "", classification: "", recommendation: "", examOnly: false },
    sort: { key: "id", dir: "asc" },
    page: 1,
    pageSize: 40,
    answerFilter: { search: "", theme: "", onlyUnanswered: false },
    answerPage: 1,
    answerPageSize: 20,
    currentQuestion: null
  };

  var PAGE_SIZE = 40;
  var ANSWER_PAGE_SIZE = 20;

  var DIAGRAMS = [
    {
      file: "system-architecture",
      title: "System architecture",
      caption: "The offline Python pipeline produces the JSON payload; the browser application consumes it read-only. There is no server and no database."
    },
    {
      file: "data-flow",
      title: "Data flow",
      caption: "From the Word document to a rendered answer card. Every arrow corresponds to a step in python -m pipeline build."
    },
    {
      file: "classification-engine",
      title: "Classification engine",
      caption: "Normalisation, exact matching, dual-signal similarity, anchored clustering, canonical election and the retention decision."
    },
    {
      file: "ci-cd-pipeline",
      title: "CI/CD pipeline",
      caption: "Every push runs the quality gate, the pipeline drift check and the deployment to GitHub Pages."
    },
    {
      file: "question-lifecycle",
      title: "Question lifecycle",
      caption: "How one question travels from the source document to its published audit verdict and reader-facing answer."
    },
    {
      file: "deployment-topology",
      title: "Deployment topology",
      caption: "The static bundle is served from GitHub Pages, with the repository and the raw data available alongside it."
    }
  ];

  /* -------------------------------------------------------------- helpers */
  function $(selector, root) { return (root || document).querySelector(selector); }
  function $$(selector, root) { return Array.prototype.slice.call((root || document).querySelectorAll(selector)); }

  function escapeHtml(value) {
    return String(value == null ? "" : value)
      .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;").replace(/'/g, "&#39;");
  }

  function formatNumber(value) {
    if (typeof value === "string") {
      // Tolerate an already-formatted value so formatting stays idempotent.
      var cleaned = value.replace(/[^0-9.]/g, "");
      var parsed = parseFloat(cleaned);
      return isNaN(parsed) ? "0" : parsed.toLocaleString("en-GB");
    }
    return Number(value || 0).toLocaleString("en-GB");
  }

  function percent(value) {
    return (Math.round((Number(value) || 0) * 1000) / 10).toFixed(1) + "%";
  }

  function debounce(fn, wait) {
    var timer = null;
    return function () {
      var args = arguments, ctx = this;
      clearTimeout(timer);
      timer = setTimeout(function () { fn.apply(ctx, args); }, wait);
    };
  }

  function highlight(text, term) {
    var safe = escapeHtml(text);
    if (!term) { return safe; }
    var pattern = term.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
    if (!pattern) { return safe; }
    try {
      return safe.replace(new RegExp("(" + pattern + ")", "gi"), '<mark>$1</mark>');
    } catch (error) {
      return safe;
    }
  }

  function classChip(kind) {
    var label = kind === "near-duplicate" ? "Near-duplicate"
      : kind === "duplicate" ? "Duplicate" : "Unique";
    return '<span class="chip chip-' + escapeHtml(kind) + '">' + label + "</span>";
  }

  function decisionChip(kind) {
    var label = kind === "retain" ? "Retain" : kind === "merge" ? "Merge" : "Consolidate";
    return '<span class="chip chip-' + escapeHtml(kind) + '">' + label + "</span>";
  }

  /* ------------------------------------------------------------- theme */
  function initTheme() {
    var stored = null;
    try { stored = localStorage.getItem("atlas-theme"); } catch (error) { stored = null; }
    var preferred = window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
    applyTheme(stored || preferred);

    var toggle = $("#themeToggle");
    if (toggle) {
      toggle.addEventListener("click", function () {
        var next = document.documentElement.getAttribute("data-theme") === "dark" ? "light" : "dark";
        applyTheme(next);
        try { localStorage.setItem("atlas-theme", next); } catch (error) { /* storage blocked */ }
      });
    }
  }

  function applyTheme(theme) {
    document.documentElement.setAttribute("data-theme", theme);
  }

  /* -------------------------------------------------------------- charts */
  function renderThemeChart(themes) {
    var host = $("#themeChart");
    if (!host) { return; }
    var width = 900;
    var rowHeight = 34;
    var labelWidth = 290;
    var barWidth = width - labelWidth - 70;
    var height = themes.length * rowHeight + 16;
    var max = Math.max.apply(null, themes.map(function (t) { return t.count; }));

    var parts = ['<svg viewBox="0 0 ' + width + ' ' + height + '" width="100%" role="img" aria-label="Questions by theme">'];
    themes.forEach(function (theme, index) {
      var y = index * rowHeight + 12;
      var barH = 18;
      var totalW = (theme.count / max) * barWidth;
      var uniqueW = (theme.unique / max) * barWidth;
      var dupW = (theme.duplicate / max) * barWidth;
      var nearW = (theme.near_duplicate / max) * barWidth;

      var label = theme.label;
      if (label.length > 36) { label = label.slice(0, 35).trim() + "\u2026"; }
      parts.push('<text x="0" y="' + (y + 13) + '" font-size="12" fill="currentColor" opacity=".78">' +
        escapeHtml(label) + "<title>" + escapeHtml(theme.label) + " - " + theme.count + " questions</title></text>");
      parts.push('<rect x="' + labelWidth + '" y="' + y + '" width="' + totalW + '" height="' + barH + '" rx="4" fill="var(--grid)"></rect>');
      if (uniqueW > 0) { parts.push('<rect x="' + labelWidth + '" y="' + y + '" width="' + uniqueW + '" height="' + barH + '" rx="4" fill="var(--ok)"></rect>'); }
      var offset = labelWidth + uniqueW;
      if (dupW > 0) { parts.push('<rect x="' + offset + '" y="' + y + '" width="' + dupW + '" height="' + barH + '" fill="var(--danger)"></rect>'); offset += dupW; }
      if (nearW > 0) { parts.push('<rect x="' + offset + '" y="' + y + '" width="' + nearW + '" height="' + barH + '" rx="4" fill="var(--warn)"></rect>'); }
      parts.push('<text x="' + (width - 6) + '" y="' + (y + 13) + '" font-size="12" font-weight="700" text-anchor="end" fill="currentColor">' + theme.count + "</text>");
    });
    parts.push("</svg>");
    host.innerHTML = parts.join("");
  }

  function renderDonut(host, segments, total) {
    if (!host) { return; }
    var size = 210, radius = 78, thickness = 26;
    var cx = size / 2, cy = size / 2;
    var circumference = 2 * Math.PI * radius;
    var offset = 0;
    var parts = ['<svg viewBox="0 0 ' + size + ' ' + size + '" width="' + size + '" height="' + size + '" role="img" aria-label="Classification split">'];
    parts.push('<circle cx="' + cx + '" cy="' + cy + '" r="' + radius + '" fill="none" stroke="var(--grid)" stroke-width="' + thickness + '"></circle>');

    segments.forEach(function (segment) {
      var share = total ? segment.value / total : 0;
      var dash = circumference * share;
      parts.push('<circle cx="' + cx + '" cy="' + cy + '" r="' + radius + '" fill="none" stroke="' + segment.color +
        '" stroke-width="' + thickness + '" stroke-dasharray="' + dash + " " + (circumference - dash) +
        '" stroke-dashoffset="' + (-offset) + '" transform="rotate(-90 ' + cx + " " + cy + ')"><title>' +
        escapeHtml(segment.label + ": " + segment.value) + "</title></circle>");
      offset += dash;
    });

    parts.push('<text x="' + cx + '" y="' + (cy - 2) + '" text-anchor="middle" font-size="30" font-weight="800" fill="currentColor">' + total + "</text>");
    parts.push('<text x="' + cx + '" y="' + (cy + 18) + '" text-anchor="middle" font-size="11" fill="currentColor" opacity=".6">questions</text>');
    parts.push("</svg>");

    var legend = segments.map(function (segment) {
      return '<span><i class="dot" style="background:' + segment.color + '"></i>' + escapeHtml(segment.label) + " (" + segment.value + ")</span>";
    }).join("");
    host.innerHTML = parts.join("") + '<div class="legend" style="margin-top:.9rem;justify-content:center;gap:.9rem">' + legend + "</div>";
  }

  function renderClusterChart(groups) {
    var host = $("#clusterChart");
    if (!host) { return; }
    var buckets = {};
    groups.forEach(function (group) {
      buckets[group.size] = (buckets[group.size] || 0) + 1;
    });
    var sizes = Object.keys(buckets).map(Number).sort(function (a, b) { return a - b; });
    if (!sizes.length) { host.innerHTML = '<p class="empty">No clusters.</p>'; return; }

    var width = 320, height = 200, padBottom = 34, padTop = 18;
    var max = Math.max.apply(null, sizes.map(function (size) { return buckets[size]; }));
    var slot = (width - 40) / sizes.length;
    var barW = Math.min(46, slot * 0.6);

    var parts = ['<svg viewBox="0 0 ' + width + ' ' + height + '" width="100%" role="img" aria-label="Cluster size distribution">'];
    sizes.forEach(function (size, index) {
      var count = buckets[size];
      var barH = ((height - padBottom - padTop) * count) / max;
      var x = 20 + index * slot + (slot - barW) / 2;
      var y = height - padBottom - barH;
      parts.push('<rect x="' + x + '" y="' + y + '" width="' + barW + '" height="' + barH + '" rx="5" fill="var(--accent)" opacity=".85"><title>' + count + " clusters of size " + size + "</title></rect>");
      parts.push('<text x="' + (x + barW / 2) + '" y="' + (y - 6) + '" text-anchor="middle" font-size="12" font-weight="700" fill="currentColor">' + count + "</text>");
      parts.push('<text x="' + (x + barW / 2) + '" y="' + (height - padBottom + 18) + '" text-anchor="middle" font-size="11" fill="currentColor" opacity=".65">' + size + "</text>");
    });
    parts.push('<line x1="14" y1="' + (height - padBottom) + '" x2="' + (width - 14) + '" y2="' + (height - padBottom) + '" stroke="var(--border)"></line>');
    parts.push('<text x="' + (width / 2) + '" y="' + (height - 4) + '" text-anchor="middle" font-size="10" fill="currentColor" opacity=".55">questions per cluster</text>');
    parts.push("</svg>");
    host.innerHTML = parts.join("");
  }

  /* --------------------------------------------------------- stats / KPI */
  function renderStats(stats) {
    var hero = [
      { value: stats.questionMarkCount, label: "Question marks in the source", kind: "stat-accent" },
      { value: stats.questionCount, label: "Distinct questions extracted", kind: "" },
      { value: stats.duplicateCount + stats.nearDuplicateCount, label: "Duplicated or reworded", kind: "stat-warn" },
      { value: stats.clusterCount, label: "Duplicate clusters", kind: "" }
    ];
    $("#heroStats").innerHTML = hero.map(function (item) {
      return '<div class="stat ' + item.kind + '"><div class="stat-value">' + formatNumber(item.value) +
        '</div><div class="stat-label">' + escapeHtml(item.label) + "</div></div>";
    }).join("");

    var total = stats.questionCount || 1;
    var kpis = [
      { value: stats.uniqueCount, label: "Unique questions", sub: percent(stats.uniqueCount / total) + " of the set", kind: "k-ok" },
      { value: stats.duplicateCount, label: "Exact duplicates", sub: "identical after normalisation", kind: "k-danger" },
      { value: stats.nearDuplicateCount, label: "Near-duplicates", sub: "reworded equivalents", kind: "k-warn" },
      { value: stats.themeCount, label: "Thematic groups", sub: "every question is placed", kind: "k-info" },
      { value: stats.linkedAnswerCount, label: "Answers linked", sub: "of " + stats.answerCount + " written answers", kind: "" },
      { value: stats.answeredCount, label: "Answer coverage", sub: percent((stats.answeredCount || 0) / (stats.answerCount || 1)) + " of headings answered", kind: "k-warn" },
      { value: stats.unansweredCount, label: "Asked but unanswered", sub: "no answer body in the source", kind: "k-danger" },
      { value: stats.answerWordCount, label: "Answer words", sub: "readable in the library", kind: "" }
    ];
    $("#kpiRow").innerHTML = kpis.map(function (item) {
      return '<div class="kpi ' + item.kind + '"><div class="kpi-value">' + formatNumber(item.value) +
        '</div><div class="kpi-label">' + escapeHtml(item.label) + "</div>" +
        '<div class="kpi-sub">' + escapeHtml(item.sub) + "</div></div>";
    }).join("");

    var meta = state.analysis.meta || {};
    $("#footerGenerated").textContent = "Analysis generated " + (state.analysis.generatedOn || "") + " · " + (meta.courseUnit || "");
  }

  /* ----------------------------------------------------------- inventory */
  function applyFilters() {
    var filter = state.filter;
    var term = filter.search.trim().toLowerCase();

    return state.questions.filter(function (question) {
      if (filter.theme && question.theme !== filter.theme) { return false; }
      if (filter.classification && question.classification !== filter.classification) { return false; }
      if (filter.recommendation && question.recommendation !== filter.recommendation) { return false; }
      if (filter.examOnly && !question.isExamVariant) { return false; }
      if (term) {
        var haystack = (question.text + " " + question.themeLabel).toLowerCase();
        if (haystack.indexOf(term) === -1) { return false; }
      }
      return true;
    });
  }

  function sortQuestions(rows) {
    var key = state.sort.key, dir = state.sort.dir === "asc" ? 1 : -1;
    var sorted = rows.slice();
    sorted.sort(function (a, b) {
      var left = a[key], right = b[key];
      if (typeof left === "string" || typeof right === "string") {
        return String(left).localeCompare(String(right)) * dir;
      }
      return ((left || 0) - (right || 0)) * dir;
    });
    return sorted;
  }

  function renderInventory() {
    var filtered = applyFilters();
    var total = filtered.length;
    var pages = Math.max(1, Math.ceil(total / PAGE_SIZE));
    if (state.page > pages) { state.page = pages; }
    var start = (state.page - 1) * PAGE_SIZE;
    var rows = sortQuestions(filtered).slice(start, start + PAGE_SIZE);

    $("#resultCount").innerHTML = "Showing <strong>" + formatNumber(total) + "</strong> of " +
      formatNumber(state.questions.length) + " questions";

    var body = $("#inventoryBody");
    if (!rows.length) {
      body.innerHTML = "";
      $("#inventoryEmpty").hidden = false;
    } else {
      $("#inventoryEmpty").hidden = true;
      body.innerHTML = rows.map(function (question) {
        var examTag = question.isExamVariant ? '<span class="exam-tag">exam</span>' : "";
        var simWidth = Math.round((question.similarity || 0) * 100);
        return "<tr data-id=\"" + question.id + "\" tabindex=\"0\" role=\"button\" aria-label=\"Open question " + question.id + "\">" +
          '<td class="col-id"><span class="qid">Q' + question.id + "</span></td>" +
          '<td data-label="Question"><span class="qtext">' + highlight(question.text, state.filter.search.trim()) + "</span>" + examTag + "</td>" +
          '<td data-label="Theme"><span class="chip chip-theme">' + escapeHtml(question.themeLabel) + "</span></td>" +
          '<td data-label="Class">' + classChip(question.classification) + "</td>" +
          '<td data-label="Similarity"><span class="sim">' + (question.similarity >= 1 ? "1.00" : question.similarity.toFixed(2)) +
          '</span><span class="sim-bar"><i style="width:' + simWidth + '%"></i></span></td>' +
          '<td data-label="Decision">' + decisionChip(question.recommendation) + "</td>" +
          "</tr>";
      }).join("");
    }

    $("#pageInfo").textContent = "Page " + state.page + " of " + pages;
    $("#prevPage").disabled = state.page <= 1;
    $("#nextPage").disabled = state.page >= pages;
  }

  function populateThemeFilter() {
    var themes = state.analysis.themes || [];
    var options = themes.map(function (theme) {
      return '<option value="' + escapeHtml(theme.key) + '">' + escapeHtml(theme.label) + " (" + theme.count + ")</option>";
    }).join("");
    $("#filterTheme").innerHTML = '<option value="">All themes</option>' + options;
    $("#answerTheme").innerHTML = '<option value="">All themes</option>' + options;
  }

  /* ------------------------------------------------------------ clusters */
  function renderClusters() {
    var groups = state.analysis.groups || [];
    var host = $("#clusterGrid");
    if (!groups.length) {
      host.innerHTML = '<p class="empty">No duplicate clusters were detected.</p>';
      return;
    }
    host.innerHTML = groups.map(function (group) {
      var byId = {};
      state.questions.forEach(function (question) { byId[question.id] = question; });
      var items = group.members.filter(function (id) { return id !== group.canonicalId; }).map(function (id) {
        var question = byId[id];
        if (!question) { return ""; }
        var isExact = group.exactMembers.indexOf(id) !== -1;
        return '<li class="' + (isExact ? "exact" : "") + '"><b>Q' + id + "</b>" + escapeHtml(question.text) +
          ' <span class="chip chip-soft">' + (isExact ? "exact" : percent(question.similarity)) + "</span></li>";
      }).join("");
      return '<article class="cluster">' +
        '<div class="cluster-head"><span class="cluster-num">Cluster ' + group.groupId + "</span>" +
        '<span class="chip chip-soft">' + group.size + " questions</span></div>" +
        '<p class="cluster-canonical"><span class="chip chip-retain">Retain</span> ' + escapeHtml(group.canonicalText) + "</p>" +
        '<ul class="cluster-list">' + items + "</ul></article>";
    }).join("");
  }

  /* ------------------------------------------------------------- answers */
  function loadAnswers() {
    if (state.answersLoaded) { return Promise.resolve(state.answers); }
    return fetch("data/answers.json").then(function (response) {
      if (!response.ok) { throw new Error("Unable to load answers"); }
      return response.json();
    }).then(function (answers) {
      state.answers = answers;
      state.answersLoaded = true;
      state.answersById = {};
      answers.forEach(function (answer) { state.answersById[answer.id] = answer; });
      renderAnswers();
      return answers;
    }).catch(function (error) {
      $("#answersList").innerHTML = '<div class="empty"><p>Answers could not be loaded.</p></div>';
      throw error;
    });
  }

  function filteredAnswers() {
    var filter = state.answerFilter;
    var term = filter.search.trim().toLowerCase();
    return (state.answers || []).filter(function (answer) {
      if (state.answerFilter.onlyUnanswered && answer.answered) { return false; }
      if (term) {
        var haystack = (answer.question + " " + stripHtml(answer.html)).toLowerCase();
        if (haystack.indexOf(term) === -1) { return false; }
      }
      return true;
    });
  }

  function stripHtml(html) {
    var wrapper = document.createElement("div");
    wrapper.innerHTML = html || "";
    return wrapper.textContent || "";
  }

  function renderAnswers() {
    if (!state.answersLoaded) { return; }
    var rows = filteredAnswers();
    var pages = Math.max(1, Math.ceil(rows.length / ANSWER_PAGE_SIZE));
    if (state.answerPage > pages) { state.answerPage = pages; }
    var start = (state.answerPage - 1) * ANSWER_PAGE_SIZE;
    var slice = rows.slice(start, start + ANSWER_PAGE_SIZE);

    $("#answerCount").innerHTML = "Showing <strong>" + formatNumber(rows.length) + "</strong> of " +
      formatNumber(state.answers.length) + " answers";

    $("#answersList").innerHTML = slice.map(function (answer) {
      var meta = answer.answered
        ? "<span>" + answer.wordCount + " words</span>"
        : '<span class="chip chip-duplicate">not answered</span>';
      return '<article class="answer' + (answer.answered ? "" : " answer-empty") + '" data-answer="' + answer.id + '">' +
        '<div class="answer-head" role="button" tabindex="0" aria-expanded="false">' +
        '<div class="answer-q">' + highlight(answer.question, state.answerFilter.search.trim()) + "</div>" +
        '<div class="answer-meta">' + meta +
        '<svg class="answer-caret" viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="m6 9 6 6 6-6"></path></svg>' +
        "</div></div>" +
        '<div class="answer-body">' + answer.html + "</div></article>";
    }).join("") || '<div class="empty"><p>No answers match your search.</p></div>';

    var pager = $("#answersPager");
    pager.hidden = pages <= 1;
    $("#answersPageInfo").textContent = "Page " + state.answerPage + " of " + pages;
    $("#answersPrev").disabled = state.answerPage <= 1;
    $("#answersNext").disabled = state.answerPage >= pages;
  }

  /* -------------------------------------------------------------- drawer */
  function openQuestion(questionId) {
    var question = state.questions.filter(function (item) { return item.id === questionId; })[0];
    if (!question) { return; }
    state.currentQuestion = question;

    var byId = {};
    state.questions.forEach(function (item) { byId[item.id] = item; });

    var group = (state.analysis.groups || []).filter(function (item) {
      return item.groupId === question.groupId;
    })[0];

    var html = '<p class="drawer-q">' + escapeHtml(question.text) + "</p>";
    html += '<div class="drawer-chips">' + classChip(question.classification) + decisionChip(question.recommendation) +
      '<span class="chip chip-theme">' + escapeHtml(question.themeLabel) + "</span>" +
      '<span class="chip chip-soft">' + formatNumber(question.wordCount) + " words</span></div>";

    html += "<h3>Audit rationale</h3><p>" + escapeHtml(question.rationale) + "</p>";

    html += "<h3>Cluster members</h3>";
    if (group) {
      html += '<ul class="cluster-list">' + group.members.map(function (id) {
        var member = byId[id];
        var marker = id === question.canonicalId
          ? '<span class="chip chip-retain">retain</span> '
          : '<span class="chip chip-' + escapeHtml(member ? member.classification : "unique") + '">' +
            escapeHtml(member ? member.classification : "") + "</span> ";
        return "<li>" + marker + "<b>Q" + id + "</b>" + escapeHtml(member ? member.text : "") + "</li>";
      }).join("") + "</ul>";
    } else {
      html += '<p>This question stands alone; no equivalent phrasing was found in the source document.</p>';
    }

    html += "<h3>Answer</h3>";
    if (question.answerId && state.answersById && state.answersById[question.answerId]) {
      html += '<div class="drawer-answer">' + state.answersById[question.answerId].html + "</div>";
      if (question.answerConfidence < 1) {
        html += '<p style="margin-top:.6rem;font-size:.8rem;color:var(--text-faint)">Linked by similarity (' +
          percent(question.answerConfidence) + " match), not by an exact heading.</p>";
      }
    } else {
      html += '<p>No written answer was found for this question in the source document.</p>';
    }

    $("#drawerBody").innerHTML = html;
    $("#drawerId").textContent = "Question " + question.id + " · Cluster " + question.groupId;
    $("#drawerTitle").textContent = question.classification === "unique" ? "Unique question" :
      question.classification === "duplicate" ? "Duplicate question" : "Near-duplicate question";
    $("#questionDrawer").hidden = false;
    $("#drawerBackdrop").hidden = false;
    document.body.style.overflow = "hidden";
    $("#drawerClose").focus();
  }

  function closeDrawer() {
    $("#questionDrawer").hidden = true;
    $("#drawerBackdrop").hidden = true;
    document.body.style.overflow = "";
  }

  /* ------------------------------------------------------------- palette */
  function openPalette() {
    $("#paletteBackdrop").hidden = false;
    $("#paletteInput").value = "";
    renderPaletteResults("");
    $("#paletteInput").focus();
  }

  function closePalette() {
    $("#paletteBackdrop").hidden = true;
  }

  function renderPaletteResults(term) {
    var query = term.trim().toLowerCase();
    var results = [];

    if (query.length >= 2) {
      state.questions.slice(0, 600).forEach(function (question) {
        if (question.text.toLowerCase().indexOf(query) !== -1) {
          results.push({
            type: "Question",
            title: question.text,
            sub: "Q" + question.id + " · " + question.themeLabel + " · " + question.classification,
            action: function () { openQuestion(question.id); }
          });
        }
      });
      if (state.answersLoaded) {
        state.answers.forEach(function (answer) {
          if (answer.question.toLowerCase().indexOf(query) !== -1) {
            results.push({
              type: "Answer",
              title: answer.question,
              sub: "Answer " + answer.id + " · " + answer.wordCount + " words",
              action: function () {
                var element = document.querySelector('.answer[data-answer="' + answer.id + '"]');
                if (element) {
                  element.classList.add("open");
                  element.scrollIntoView({ behavior: "smooth", block: "center" });
                }
              }
            });
          }
        });
      }
    }

    var host = $("#paletteResults");
    if (!results.length) {
      host.innerHTML = '<p class="palette-empty">Type at least two characters to search every question and answer.</p>';
      return;
    }
    host.innerHTML = results.slice(0, 40).map(function (result, index) {
      return '<button class="palette-item" type="button" data-index="' + index + '">' +
        '<span class="pi-title">' + escapeHtml(result.title) + "</span>" +
        '<span class="pi-sub">' + escapeHtml(result.type) + " · " + escapeHtml(result.sub) + "</span></button>";
    }).join("");

    $$(".palette-item", host).forEach(function (button) {
      button.addEventListener("click", function () {
        var index = Number(button.getAttribute("data-index"));
        closePalette();
        if (results[index]) { results[index].action(); }
      });
    });
  }

  /* ----------------------------------------------------------- diagrams */
  function renderDiagramTabs() {
    var host = $("#diagramTabs");
    if (!host) { return; }
    host.innerHTML = DIAGRAMS.map(function (diagram, index) {
      return '<button class="diagram-tab' + (index === 0 ? " active" : "") + '" type="button" data-index="' + index + '">' +
        escapeHtml(diagram.title) + "</button>";
    }).join("");

    $$(".diagram-tab", host).forEach(function (button) {
      button.addEventListener("click", function () {
        $$(".diagram-tab", host).forEach(function (other) { other.classList.remove("active"); });
        button.classList.add("active");
        showDiagram(Number(button.getAttribute("data-index")));
      });
    });
    showDiagram(0);
  }

  function showDiagram(index) {
    var diagram = DIAGRAMS[index];
    if (!diagram) { return; }
    var stage = $("#diagramStage");
    stage.innerHTML = '<p class="empty">Loading diagram&hellip;</p>';
    $("#diagramCaption").textContent = diagram.caption;
    fetch("assets/img/diagrams/" + diagram.file + ".svg")
      .then(function (response) {
        if (!response.ok) { throw new Error("missing"); }
        return response.text();
      })
      .then(function (svg) { stage.innerHTML = svg; })
      .catch(function () {
        stage.innerHTML = '<p class="empty">This diagram has not been rendered yet. Run <code>python -m pipeline diagrams</code>.</p>';
      });
  }

  /* ------------------------------------------------------ scroll & nav */
  function initScrollBehaviour() {
    var progress = $("#scrollProgress");
    var header = $("#siteHeader");
    var sections = $$("main section[id]");

    function onScroll() {
      var scrollTop = window.scrollY || document.documentElement.scrollTop;
      var height = document.documentElement.scrollHeight - window.innerHeight;
      progress.style.width = (height > 0 ? (scrollTop / height) * 100 : 0) + "%";
      header.style.boxShadow = scrollTop > 8 ? "var(--shadow-sm)" : "none";

      var current = "";
      sections.forEach(function (section) {
        if (section.offsetTop - 120 <= scrollTop) { current = section.id; }
      });
      $$("#primaryNav a").forEach(function (link) {
        link.classList.toggle("active", link.getAttribute("href") === "#" + current);
      });
    }

    window.addEventListener("scroll", onScroll, { passive: true });
    onScroll();
  }

  function initNav() {
    var toggle = $("#navToggle");
    var nav = $("#primaryNav");
    if (!toggle || !nav) { return; }
    toggle.addEventListener("click", function () {
      var open = nav.classList.toggle("open");
      toggle.setAttribute("aria-expanded", open ? "true" : "false");
    });
    $$("#primaryNav a").forEach(function (link) {
      link.addEventListener("click", function () {
        nav.classList.remove("open");
        toggle.setAttribute("aria-expanded", "false");
      });
    });
  }

  /* ------------------------------------------------------------- wiring */
  function bindEvents() {
    var search = $("#inventorySearch");
    search.addEventListener("input", debounce(function () {
      state.filter.search = search.value;
      state.page = 1;
      renderInventory();
    }, 160));

    $("#filterTheme").addEventListener("change", function (event) {
      state.filter.theme = event.target.value; state.page = 1; renderInventory();
    });
    $("#filterClass").addEventListener("change", function (event) {
      state.filter.classification = event.target.value; state.page = 1; renderInventory();
    });
    $("#filterRec").addEventListener("change", function (event) {
      state.filter.recommendation = event.target.value; state.page = 1; renderInventory();
    });
    $("#filterExam").addEventListener("change", function (event) {
      state.filter.examOnly = event.target.checked; state.page = 1; renderInventory();
    });
    $("#resetFilters").addEventListener("click", function () {
      state.filter = { search: "", theme: "", classification: "", recommendation: "", examOnly: false };
      state.page = 1;
      $("#inventorySearch").value = "";
      $("#filterTheme").value = "";
      $("#filterClass").value = "";
      $("#filterRec").value = "";
      $("#filterExam").checked = false;
      renderInventory();
    });

    $$("#inventoryTable th.sortable").forEach(function (header) {
      header.addEventListener("click", function () {
        var key = header.getAttribute("data-sort");
        if (state.sort.key === key) {
          state.sort.dir = state.sort.dir === "asc" ? "desc" : "asc";
        } else {
          state.sort.key = key;
          state.sort.dir = key === "id" ? "asc" : "asc";
        }
        $$("#inventoryTable th.sortable").forEach(function (other) { other.classList.remove("sorted", "asc"); });
        header.classList.add("sorted");
        if (state.sort.dir === "desc") { header.classList.add("asc"); }
        renderInventory();
      });
    });

    $("#inventoryBody").addEventListener("click", function (event) {
      var row = event.target.closest("tr[data-id]");
      if (row) { openQuestion(Number(row.getAttribute("data-id"))); }
    });
    $("#inventoryBody").addEventListener("keydown", function (event) {
      if (event.key !== "Enter" && event.key !== " ") { return; }
      var row = event.target.closest("tr[data-id]");
      if (row) { event.preventDefault(); openQuestion(Number(row.getAttribute("data-id"))); }
    });

    $("#prevPage").addEventListener("click", function () { if (state.page > 1) { state.page--; renderInventory(); window.scrollTo({ top: $("#inventory").offsetTop - 80, behavior: "smooth" }); } });
    $("#nextPage").addEventListener("click", function () { state.page++; renderInventory(); window.scrollTo({ top: $("#inventory").offsetTop - 80, behavior: "smooth" }); });

    $("#drawerClose").addEventListener("click", closeDrawer);
    $("#drawerBackdrop").addEventListener("click", closeDrawer);

    $("#answersSearch").addEventListener("input", debounce(function () {
      state.answerFilter.search = $("#answersSearch").value;
      state.answerPage = 1;
      renderAnswers();
    }, 180));
    $("#answerTheme").addEventListener("change", function (event) {
      state.answerFilter.theme = event.target.value;
      state.answerPage = 1;
      renderAnswers();
    });
    $("#filterUnanswered").addEventListener("change", function (event) {
      state.answerFilter.onlyUnanswered = event.target.checked;
      state.answerPage = 1;
      renderAnswers();
    });
    $("#answersPrev").addEventListener("click", function () { if (state.answerPage > 1) { state.answerPage--; renderAnswers(); } });
    $("#answersNext").addEventListener("click", function () { state.answerPage++; renderAnswers(); });

    $("#answersList").addEventListener("click", function (event) {
      var head = event.target.closest(".answer-head");
      if (!head) { return; }
      var card = head.closest(".answer");
      var open = card.classList.toggle("open");
      head.setAttribute("aria-expanded", open ? "true" : "false");
    });
    $("#answersList").addEventListener("keydown", function (event) {
      if (event.key !== "Enter" && event.key !== " ") { return; }
      var head = event.target.closest(".answer-head");
      if (!head) { return; }
      event.preventDefault();
      head.click();
    });

    $("#searchTrigger").addEventListener("click", openPalette);
    $("#paletteBackdrop").addEventListener("click", function (event) {
      if (event.target === $("#paletteBackdrop")) { closePalette(); }
    });
    $("#paletteInput").addEventListener("input", debounce(function (event) {
      renderPaletteResults(event.target.value);
    }, 120));

    document.addEventListener("keydown", function (event) {
      var combo = (event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "k";
      if (combo) { event.preventDefault(); openPalette(); return; }
      if (event.key === "Escape") {
        if (!$("#paletteBackdrop").hidden) { closePalette(); }
        else if (!$("#questionDrawer").hidden) { closeDrawer(); }
      }
    });

    var answersSection = $("#answers");
    if ("IntersectionObserver" in window && answersSection) {
      var observer = new IntersectionObserver(function (entries) {
        entries.forEach(function (entry) {
          if (entry.isIntersecting) { loadAnswers(); observer.disconnect(); }
        });
      }, { rootMargin: "200px" });
      observer.observe(answersSection);
    } else {
      loadAnswers();
    }
  }

  /* --------------------------------------------------------------- boot */
  function boot() {
    initTheme();
    initNav();
    initScrollBehaviour();
    renderDiagramTabs();
    bindEvents();

    Promise.all([
      fetch("data/analysis.json").then(function (r) { if (!r.ok) { throw new Error("analysis"); } return r.json(); }),
      fetch("data/questions.json").then(function (r) { if (!r.ok) { throw new Error("questions"); } return r.json(); })
    ]).then(function (payloads) {
      state.analysis = payloads[0];
      state.questions = payloads[1];
      renderStats(state.analysis.stats);
      populateThemeFilter();
      renderThemeChart(state.analysis.themes || []);
      renderDonut($("#classChart"), [
        { label: "Unique", value: state.analysis.stats.uniqueCount, color: "var(--ok)" },
        { label: "Duplicate", value: state.analysis.stats.duplicateCount, color: "var(--danger)" },
        { label: "Near-duplicate", value: state.analysis.stats.nearDuplicateCount, color: "var(--warn)" }
      ], state.analysis.stats.questionCount);
      renderClusterChart(state.analysis.groups || []);
      renderClusters();
      renderInventory();
      state.answersById = {};
    }).catch(function (error) {
      $("#resultCount").innerHTML = '<span style="color:var(--danger)">The analysis data could not be loaded. Run <code>python -m pipeline build</code> and reload.</span>';
      $("#inventoryBody").innerHTML = "";
    });
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", boot);
  } else {
    boot();
  }
})();