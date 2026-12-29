/*
 * Shared scoreboard + score-over-time chart renderer. Used by the
 * public landing page's teaser and the dedicated /scoreboards page
 * (the one scoreboard view for players, admins, and logged-out
 * visitors alike) -- one implementation so both render identically
 * from the same /api/public/scoreboards payload shape:
 * { game_id, game_name, entries, timeline }.
 *
 * Built per this project's own dataviz method (categorical palette
 * validated against this platform's own dark surface #0f1115; step-
 * after line for a score-over-time graph, since score is a step
 * function -- it jumps at a solve, never ramps). No chart library;
 * plain SVG, matching this project's own no-build-step convention.
 */
(function (global) {
  const NS = "http://www.w3.org/2000/svg";

  // Categorical, dark-mode, validated (node scripts/validate_palette.js
  // against surface #0f1115 -- all 6 checks pass). Fixed order, never
  // cycled or reassigned by rank.
  const SERIES_COLORS = [
    "#338ced", "#e76624", "#00a888", "#d28e05",
    "#e24d8b", "#0aac23", "#9887ef", "#eb6263",
  ];

  function el(tag, attrs, parent) {
    const node = document.createElementNS(NS, tag);
    if (attrs) {
      for (const k in attrs) node.setAttribute(k, attrs[k]);
    }
    if (parent) parent.appendChild(node);
    return node;
  }

  function fmtScore(n) {
    return n.toLocaleString();
  }

  function fmtTime(d) {
    return d.toLocaleString(undefined, {
      month: "short", day: "numeric", hour: "2-digit", minute: "2-digit",
    });
  }

  // Builds the flat <table class="scoreboard"> -- always present, so
  // every value the graph shows is also reachable without hovering.
  // `chartedCount` is how many of these entries (from the top) also
  // have a line in the chart -- compute_timeline caps at top_n and
  // iterates compute_scoreboard's own entries in order, so entries[i]
  // and the chart's i-th series are the same team for i < chartedCount.
  // Swatching only that prefix (never cycling SERIES_COLORS past it)
  // avoids implying a color match for a team that isn't actually charted.
  function buildTable(entries, ownTeamName, chartedCount) {
    const table = document.createElement("table");
    table.className = "scoreboard";
    const thead = document.createElement("thead");
    thead.innerHTML = "<tr><th>Rank</th><th>Team</th><th>Score</th></tr>";
    table.appendChild(thead);
    const tbody = document.createElement("tbody");
    if (!entries.length) {
      const tr = document.createElement("tr");
      const td = document.createElement("td");
      td.colSpan = 3;
      td.textContent = "No teams yet.";
      tr.appendChild(td);
      tbody.appendChild(tr);
    }
    entries.forEach((e, i) => {
      const tr = document.createElement("tr");
      if (ownTeamName && e.team_name === ownTeamName) tr.className = "own-team";
      const rankTd = document.createElement("td");
      rankTd.textContent = e.rank;
      const nameTd = document.createElement("td");
      if (i < chartedCount) {
        const swatch = document.createElement("span");
        swatch.className = "sc-rank-swatch";
        swatch.style.background = SERIES_COLORS[i % SERIES_COLORS.length];
        nameTd.appendChild(swatch);
      }
      nameTd.append(e.team_name); // textContent-equivalent append -- team names are untrusted data
      const scoreTd = document.createElement("td");
      scoreTd.textContent = fmtScore(e.score);
      tr.append(rankTd, nameTd, scoreTd);
      tbody.appendChild(tr);
    });
    table.appendChild(tbody);
    return table;
  }

  // Builds the score-over-time SVG line chart: a step-after line per
  // team (score is a step function -- it jumps at the solve instant,
  // never ramps toward it), direct end-labels, a legend, and a hover
  // crosshair + one shared tooltip reading every series at that X.
  function buildChart(timeline) {
    const wrap = document.createElement("div");
    wrap.className = "scoreboard-chart-wrap";
    if (!timeline.length) {
      const p = document.createElement("p");
      p.className = "challenge-desc";
      p.textContent = "No solves yet -- the graph starts once the first flag is captured.";
      wrap.appendChild(p);
      return wrap;
    }

    const W = 720, H = 320;
    // right: wide enough for the longest actual end-label, not a fixed
    // guess -- team names are admin/player-chosen and unbounded (up to
    // 64 chars), so a static margin clips real names like "Packet
    // Wranglers (100)" or cuts the trailing score off entirely (both
    // reproduced directly). .sc-end-label is a monospace font, so
    // character count * a fixed per-char advance is an accurate enough
    // width estimate without needing the SVG attached to measure it.
    const CHAR_ADVANCE = 8.4; // 14px JetBrains Mono's advance width
    const longestLabelLen = Math.max(
      9, // "Team Name".length -- floor for the empty/no-series case
      ...timeline.map((s) => `${s.team_name} (${fmtScore(s.points[s.points.length - 1].score)})`.length)
    );
    const M = { top: 16, right: Math.round(longestLabelLen * CHAR_ADVANCE) + 24, bottom: 28, left: 48 };
    const plotW = W - M.left - M.right;
    const plotH = H - M.top - M.bottom;

    let minT = Infinity, maxT = -Infinity, maxS = 0;
    for (const s of timeline) {
      for (const p of s.points) {
        const t = new Date(p.t).getTime();
        if (t < minT) minT = t;
        if (t > maxT) maxT = t;
        if (p.score > maxS) maxS = p.score;
      }
    }
    if (maxT === minT) maxT = minT + 1;
    if (maxS === 0) maxS = 1;
    const yMax = Math.ceil(maxS * 1.1 / 10) * 10 || 10;

    const x = (t) => M.left + ((t - minT) / (maxT - minT)) * plotW;
    const y = (s) => M.top + plotH - (s / yMax) * plotH;

    const svg = el("svg", {
      viewBox: `0 0 ${W} ${H}`, class: "scoreboard-chart-svg", role: "img",
      "aria-label": "Score over time, one line per team",
    });

    // Gridlines -- hairline, recessive, one-step-off-surface gray.
    const gridGroup = el("g", { class: "sc-grid" }, svg);
    const ySteps = 4;
    for (let i = 0; i <= ySteps; i++) {
      const score = (yMax / ySteps) * i;
      const yy = y(score);
      el("line", { x1: M.left, x2: W - M.right, y1: yy, y2: yy, class: "sc-gridline" }, gridGroup);
      const label = el("text", { x: M.left - 8, y: yy + 4, class: "sc-axis-label", "text-anchor": "end" }, gridGroup);
      label.textContent = fmtScore(Math.round(score));
    }
    // X axis: start and end timestamps only (recessive, few labels).
    const xAxisGroup = el("g", { class: "sc-axis-x" }, svg);
    el("line", { x1: M.left, x2: W - M.right, y1: M.top + plotH, y2: M.top + plotH, class: "sc-gridline" }, xAxisGroup);
    const startLabel = el("text", { x: M.left, y: H - 8, class: "sc-axis-label", "text-anchor": "start" }, xAxisGroup);
    startLabel.textContent = fmtTime(new Date(minT));
    const endLabel = el("text", { x: W - M.right, y: H - 8, class: "sc-axis-label", "text-anchor": "end" }, xAxisGroup);
    endLabel.textContent = fmtTime(new Date(maxT));

    // One series per team -- step-after path, end-dot, direct end-label.
    const seriesGroup = el("g", { class: "sc-series" }, svg);
    const allPoints = []; // for the crosshair/tooltip layer
    const endLabels = []; // resolved into non-overlapping positions below
    timeline.forEach((s, i) => {
      const color = SERIES_COLORS[i % SERIES_COLORS.length];
      const pts = s.points.map((p) => ({ x: x(new Date(p.t).getTime()), y: y(p.score), t: p.t, score: p.score }));
      let d = `M ${pts[0].x} ${pts[0].y}`;
      for (let k = 1; k < pts.length; k++) {
        d += ` L ${pts[k].x} ${pts[k - 1].y} L ${pts[k].x} ${pts[k].y}`;
      }
      el("path", { d, class: "sc-line", stroke: color, fill: "none" }, seriesGroup);
      const last = pts[pts.length - 1];
      el("circle", { cx: last.x, cy: last.y, r: 4, class: "sc-end-dot", fill: color }, seriesGroup);
      endLabels.push({
        color, x: last.x, trueY: last.y, labelY: last.y,
        text: `${s.team_name} (${fmtScore(last.score)})`,
      });
      allPoints.push({ color, name: s.team_name, points: pts });
    });

    // Every series ends at the same "now" timestamp (same x), so tied
    // or close scores otherwise stack their end-labels exactly on top
    // of each other -- illegible. Sort by true Y and push each label
    // down just enough to keep a minimum gap from the previous one,
    // then draw a short leader line back to its own dot wherever that
    // moved it a visible amount.
    const MIN_LABEL_GAP = 16;
    endLabels.sort((a, b) => a.trueY - b.trueY);
    for (let k = 1; k < endLabels.length; k++) {
      const minY = endLabels[k - 1].labelY + MIN_LABEL_GAP;
      if (endLabels[k].labelY < minY) endLabels[k].labelY = minY;
    }
    // The forward pass alone has no ceiling: a tie at score 0 -- the
    // state of every scoreboard before anyone's first solve, not a rare
    // edge case -- puts every tied label's trueY at the plot's own
    // bottom edge, and pushing the 2nd/3rd/... down from there runs
    // them straight past that edge into the x-axis date labels below
    // (confirmed: reproduces with any 3+ teams tied at 0). Shift the
    // whole stack up by the overflow so the lowest label never passes
    // the plot's bottom edge, preserving the gaps the forward pass
    // already established between them.
    const maxLabelY = M.top + plotH - 4;
    if (endLabels.length) {
      const overflow = endLabels[endLabels.length - 1].labelY - maxLabelY;
      if (overflow > 0) {
        for (const lbl of endLabels) lbl.labelY -= overflow;
      }
    }
    for (const lbl of endLabels) {
      if (Math.abs(lbl.labelY - lbl.trueY) > 2) {
        el("line", {
          x1: lbl.x + 5, y1: lbl.trueY, x2: lbl.x + 7, y2: lbl.labelY,
          class: "sc-end-leader", stroke: lbl.color,
        }, seriesGroup);
      }
      const labelText = el("text", {
        x: lbl.x + 8, y: lbl.labelY + 4, class: "sc-end-label", fill: lbl.color,
      }, seriesGroup);
      labelText.textContent = lbl.text;
    }

    // Legend -- always present for >= 2 series (end-labels already
    // name each line, but the legend is the dependable channel a
    // reader doesn't have to color-match from).
    if (timeline.length >= 2) {
      const legend = document.createElement("div");
      legend.className = "sc-legend";
      timeline.forEach((s, i) => {
        const item = document.createElement("span");
        item.className = "sc-legend-item";
        const swatch = document.createElement("span");
        swatch.className = "sc-legend-swatch";
        swatch.style.background = SERIES_COLORS[i % SERIES_COLORS.length];
        const label = document.createElement("span");
        label.textContent = s.team_name;
        item.append(swatch, label);
        legend.appendChild(item);
      });
      wrap.appendChild(legend);
    }

    // Hover crosshair + one shared tooltip reading every series at X.
    const crosshair = el("line", {
      x1: 0, x2: 0, y1: M.top, y2: M.top + plotH, class: "sc-crosshair", style: "display:none",
    }, svg);
    const hitArea = el("rect", {
      x: M.left, y: M.top, width: plotW, height: plotH, fill: "transparent", class: "sc-hit-area",
    }, svg);

    const tooltip = document.createElement("div");
    tooltip.className = "sc-tooltip";
    tooltip.style.display = "none";
    wrap.style.position = "relative";

    function nearestIndex(points, targetX) {
      let best = 0, bestDist = Infinity;
      points.forEach((p, idx) => {
        const dist = Math.abs(p.x - targetX);
        if (dist < bestDist) { bestDist = dist; best = idx; }
      });
      return best;
    }

    function onMove(evt) {
      const rect = svg.getBoundingClientRect();
      const px = ((evt.clientX - rect.left) / rect.width) * W;
      if (px < M.left || px > W - M.right) { hideHover(); return; }
      crosshair.setAttribute("x1", px);
      crosshair.setAttribute("x2", px);
      crosshair.style.display = "";

      const rows = allPoints.map((s) => {
        const idx = nearestIndex(s.points, px);
        return { name: s.name, color: s.color, score: s.points[idx].score };
      }).sort((a, b) => b.score - a.score);

      tooltip.innerHTML = "";
      const title = document.createElement("div");
      title.className = "sc-tooltip-title";
      title.textContent = "Standings at this point";
      tooltip.appendChild(title);
      for (const r of rows) {
        const row = document.createElement("div");
        row.className = "sc-tooltip-row";
        const key = document.createElement("span");
        key.className = "sc-tooltip-key";
        key.style.background = r.color;
        const value = document.createElement("strong");
        value.textContent = fmtScore(r.score);
        const name = document.createElement("span");
        name.className = "sc-tooltip-name";
        name.textContent = r.name;
        row.append(key, value, name);
        tooltip.appendChild(row);
      }
      tooltip.style.display = "";
      const wrapRect = wrap.getBoundingClientRect();
      const leftPct = (px / W) * 100;
      tooltip.style.left = leftPct > 60 ? "auto" : `${leftPct}%`;
      tooltip.style.right = leftPct > 60 ? `${100 - leftPct}%` : "auto";
      tooltip.style.top = "8px";
    }
    function hideHover() {
      crosshair.style.display = "none";
      tooltip.style.display = "none";
    }
    hitArea.addEventListener("pointermove", onMove);
    hitArea.addEventListener("pointerleave", hideHover);

    const scroller = document.createElement("div");
    scroller.className = "sc-svg-scroll";
    scroller.appendChild(svg);
    wrap.appendChild(scroller);
    wrap.appendChild(tooltip);
    return wrap;
  }

  // Renders one game's full scoreboard section (heading + table +
  // graph) into `container`. `opts.showHeading` (default true) toggles
  // the "<name> Scoreboard" heading, for callers that already render
  // their own heading around it.
  function renderScoreboardSection(container, game, opts) {
    opts = opts || {};
    container.innerHTML = "";
    const root = document.createElement("div");
    root.className = "scoreboard-section";
    if (opts.showHeading !== false) {
      const h = document.createElement("h3");
      h.textContent = game.game_name;
      root.appendChild(h);
    }
    const layout = document.createElement("div");
    layout.className = "scoreboard-layout";
    layout.appendChild(buildChart(game.timeline));
    layout.appendChild(buildTable(game.entries, opts.ownTeamName, game.timeline.length));
    root.appendChild(layout);
    container.appendChild(root);
  }

  global.ScoreboardChart = { renderScoreboardSection };
})(window);
