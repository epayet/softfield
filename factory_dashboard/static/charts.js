// The dashboard's charts (f1 D5). A page writes <div data-chart="<kind>"> followed by a
// <script type="application/json"> data block; this draws it with ECharts, using the function
// of that kind below. Tests check the JSON a route renders, not the drawing.
"use strict";

(() => {
  // The stylesheet's colours, so charts follow light and dark mode.
  function colours() {
    const css = getComputedStyle(document.documentElement);
    const get = (name) => css.getPropertyValue(name).trim();
    return {
      ink: get("--ink-2"), muted: get("--muted"), grid: get("--grid"), rule: get("--rule"),
      series: [get("--a2"), get("--a1"), get("--a3"), get("--a4"), get("--a7")],
      opus: get("--opus"), qwen: get("--qwen"), owner: get("--owner"),
      fg: get("--fg"), hazard: get("--hazard"), floor: get("--floor"), bay: get("--bay"),
      font: get("--sans"), mono: get("--mono"),
    };
  }

  // As the pages' own (app.py's usd): $1,234.50, -$5.00.
  const dollars = (value) => (value < -0.005 ? "-$" : "$")
    + Math.abs(value).toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });

  // --- the Reports page's graphs over the weeks (F59 D19) ---

  const STRENGTHS = [1, 0.7, 0.45, 0.22];  // of --opus, as .swatch.s2 to .s4 in dashboard.css
  const count = (v) => String(v);
  const hours = (v) => `${v.toFixed(1)} h`;
  const attempts = (v) => `${v} attempt${v === 1 ? "" : "s"}`;

  // The box under the pointer or the thumb, in the page's colours, never past the graph's edge.
  const box = (c) => ({
    trigger: "axis", confine: true, backgroundColor: c.floor, borderColor: c.ink, borderRadius: 0,
    padding: [6, 9], textStyle: { color: c.fg, fontFamily: c.mono, fontSize: 12 },
    axisPointer: { type: "shadow", shadowStyle: { color: c.fg, opacity: 0.08 } },
  });

  // One graph over the weeks. data: {labels, shown, ...}, shown the marked week's place or null.
  // parts, bottom up: {name, values, colour, said, none, strength, line}. A bar is stacked on the
  // bars before it, a line stands on its own; said(value) is the number with its unit, none(week)
  // the words for a week that has none (null). options: total, a last row of the box in the same
  // shape; silent(week), words in place of every row; axis(value), the scale's labels; and zero,
  // a line at 0 for numbers that go below it.
  function overWeeks(data, c, parts, { total, silent, axis = count, zero } = {}) {
    const row = (part, i) => {
      const value = part.values[i];
      const mark = part.colour ? `<i style="display:inline-block;width:8px;height:8px;margin-right:6px;`
        + `background:${part.colour};opacity:${part.strength ?? 1}"></i>` : "";
      return `${mark}${part.name}: ${value == null ? part.none(i) : part.said(value)}`;
    };
    const rows = (i) => silent?.(i) ? [silent(i)] : [...parts, ...(total ? [total] : [])].map((p) => row(p, i));
    const marks = [];
    if (zero) marks.push({ yAxis: 0, lineStyle: { color: c.muted, type: "solid", width: 1 } });
    if (data.shown != null) {
      marks.push({ xAxis: data.shown, lineStyle: { color: c.hazard, type: "dashed", width: 1.5 } });
    }
    const series = parts.flatMap((part) => {
      if (!part.line) {
        return [{
          name: part.name, type: "bar", stack: "bars", data: part.drawn ?? part.values, barMaxWidth: 28,
          itemStyle: { color: part.colour, opacity: part.strength ?? 1 },
        }];
      }
      const line = { name: part.name, type: "line", data: part.values, symbol: "rect", showAllSymbol: true };
      return [
        // the panel's colour under the line parts it from the bars it crosses
        { ...line, silent: true, z: 3, symbolSize: 9, lineStyle: { color: c.bay, width: 5 }, itemStyle: { color: c.bay } },
        { ...line, z: 4, symbolSize: 5, lineStyle: { color: part.colour, width: 2 }, itemStyle: { color: part.colour } },
      ];
    });
    series[0].markLine = { silent: true, symbol: "none", animation: false, label: { show: false }, data: marks };
    return {
      grid: { left: 8, right: 12, top: 16, bottom: 8, containLabel: true },
      tooltip: {
        ...box(c),
        formatter: (items) => {
          const i = items[0].dataIndex;
          return [`<b>Week of ${data.labels[i]}</b>`, ...rows(i)].join("<br>");
        },
      },
      xAxis: {
        type: "category", data: data.labels,
        // onZero would carry the weeks' names up to 0, over the bars below it
        axisLine: { onZero: false, lineStyle: { color: c.rule } }, axisLabel: { color: c.ink },
      },
      yAxis: {
        type: "value", minInterval: axis === count ? 1 : 0, axisLabel: { color: c.muted, formatter: axis },
        splitLine: { lineStyle: { color: c.grid } },
      },
      series,
    };
  }
  const dollarAxis = (v) => (v < 0 ? `-$${-v}` : `$${v}`);
  const hourAxis = (v) => `${v} h`;
  const notRecorded = () => "not recorded";

  // One function per kind: (data, colours) -> ECharts option.
  const kinds = {
    // First-attempt pass rate per milestone: {labels: [...], rate: [...]}.
    "milestone-rate"(data, c) {
      return {
        grid: { left: 48, right: 12, top: 16, bottom: 24 },
        tooltip: { trigger: "axis", valueFormatter: (v) => v == null ? "–" : v + "%" },
        xAxis: {
          type: "category", data: data.labels,
          axisLine: { lineStyle: { color: c.rule } }, axisLabel: { color: c.ink },
        },
        yAxis: {
          type: "value", axisLabel: { color: c.muted, formatter: (v) => v + "%" },
          splitLine: { lineStyle: { color: c.grid } },
        },
        series: [{
          name: "Rate", type: "bar", data: data.rate, barMaxWidth: 36,
          itemStyle: { color: c.series[2], borderRadius: [3, 3, 0, 0] },
        }],
      };
    },

    // Escalations per milestone: {labels: [...], count: [...]}.
    "milestone-esc"(data, c) {
      return {
        grid: { left: 48, right: 12, top: 16, bottom: 24 },
        tooltip: { trigger: "axis", valueFormatter: (v) => v },
        xAxis: {
          type: "category", data: data.labels,
          axisLine: { lineStyle: { color: c.rule } }, axisLabel: { color: c.ink },
        },
        yAxis: {
          type: "value", axisLabel: { color: c.muted },
          splitLine: { lineStyle: { color: c.grid } },
        },
        series: [{
          name: "Escalations", type: "bar", data: data.count, barMaxWidth: 36,
          itemStyle: { color: c.series[1], borderRadius: [3, 3, 0, 0] },
        }],
      };
    },

    // Claude dollars per merged ticket: {labels: [...], dollars: [...]}.
    "milestone-dollars"(data, c) {
      return {
        grid: { left: 48, right: 12, top: 16, bottom: 24 },
        tooltip: { trigger: "axis", valueFormatter: (v) => v == null ? "–" : dollars(v) },
        xAxis: {
          type: "category", data: data.labels,
          axisLine: { lineStyle: { color: c.rule } }, axisLabel: { color: c.ink },
        },
        yAxis: {
          type: "value", axisLabel: { color: c.muted, formatter: (v) => `$${v}` },
          splitLine: { lineStyle: { color: c.grid } },
        },
        series: [{
          name: "$/ticket", type: "bar", data: data.dollars, barMaxWidth: 36,
          itemStyle: { color: c.series[0], borderRadius: [3, 3, 0, 0] },
        }],
      };
    },

    // Net savings per milestone: {labels: [...], savings: [...]}.
    "milestone-savings"(data, c) {
      return {
        grid: { left: 48, right: 12, top: 16, bottom: 24 },
        tooltip: { trigger: "axis", valueFormatter: dollars },
        xAxis: {
          type: "category", data: data.labels,
          axisLine: { lineStyle: { color: c.rule } }, axisLabel: { color: c.ink },
        },
        yAxis: {
          type: "value", axisLabel: { color: c.muted, formatter: (v) => `$${v}` },
          splitLine: { lineStyle: { color: c.grid } },
        },
        series: [{
          name: "Savings", type: "bar", data: data.savings, barMaxWidth: 36,
          itemStyle: { color: c.series[2], borderRadius: [3, 3, 0, 0] },
        }],
      };
    },

    // The Reports page (F59 D4): Claude's dollars of the week shown, by kind of job, most
    // first: {rows: [[name, dollars], ...]}.
    "report-roles"(data, c) {
      const rows = [...data.rows].reverse();  // ECharts draws a category axis bottom up
      return {
        grid: { left: 8, right: 56, top: 8, bottom: 8, containLabel: true },
        tooltip: { ...box(c), valueFormatter: dollars },
        xAxis: { type: "value", show: false },
        yAxis: {
          type: "category", data: rows.map((r) => r[0]),
          axisLine: { lineStyle: { color: c.rule } }, axisLabel: { color: c.ink }, axisTick: { show: false },
        },
        series: [{
          name: "Claude's dollars", type: "bar", data: rows.map((r) => r[1]), barMaxWidth: 16,
          itemStyle: { color: c.opus },
          label: { show: true, position: "right", color: c.ink, formatter: (p) => dollars(p.value) },
        }],
      };
    },

    // Hours worked by week, the free agents' under Claude's, the owner's on top (F86 D6):
    // {labels, shown, local, claude, owner}; owner is null for a week before their first press,
    // drawn as "not recorded" above that week's bar.
    "report-hours"(data, c) {
      const drawn = data.owner.map((v) => v == null
        ? { value: 0, label: { show: true, position: "top", color: c.muted, formatter: "not recorded" } }
        : v);
      return overWeeks(data, c, [
        { name: "Local and other free agents", values: data.local, colour: c.qwen, said: hours },
        { name: "Claude", values: data.claude, colour: c.opus, said: hours },
        { name: "You", values: data.owner, drawn, colour: c.owner, said: hours, none: notRecorded },
      ], { axis: hourAxis });
    },

    // {labels, shown, merged, milestones}
    "report-finished"(data, c) {
      return overWeeks(data, c, [
        { name: "Tickets merged", values: data.merged, colour: c.ink, said: count },
        { name: "Milestones done", values: data.milestones, colour: c.fg, said: count, line: true },
      ]);
    },

    // Claude's dollars by kind of job: {labels, shown, planning, lead, review, other, total}
    "report-dollars"(data, c) {
      const kind = (name, values, n) =>
        ({ name, values, colour: c.opus, strength: STRENGTHS[n], said: dollars });
      return overWeeks(data, c, [
        kind("Planning replies", data.planning, 0), kind("Lead tickets", data.lead, 1),
        kind("Reviews", data.review, 2), kind("Everything else", data.other, 3),
      ], { total: { name: "Total", values: data.total, said: dollars }, axis: dollarAxis });
    },

    // Developer attempts: {labels, shown, passed, failed, rate}; rate is a whole percent, null in
    // a week with no attempt.
    "report-attempts"(data, c) {
      return overWeeks(data, c, [
        { name: "Passed", values: data.passed, colour: c.qwen, said: attempts },
        { name: "Not passed", values: data.failed, colour: c.rule, said: attempts },
      ], {
        total: { name: "Pass rate", values: data.rate, said: (v) => `${v}%` },
        silent: (i) => data.rate[i] == null ? "no attempts" : null,
      });
    },

    // {labels, shown, timeouts, escalations}
    "report-trouble"(data, c) {
      return overWeeks(data, c, [
        { name: "Timeouts", values: data.timeouts, colour: c.ink, said: count },
        { name: "Escalations", values: data.escalations, colour: c.opus, said: count, line: true },
      ]);
    },

    // Net dollars, below zero too: {labels, shown, savings}
    "report-savings"(data, c) {
      return overWeeks(data, c, [
        { name: "Saved", values: data.savings, colour: c.ink, said: dollars },
      ], { axis: dollarAxis, zero: true });
    },

    // The owner's hours and the median wait: {labels, shown, hours, waited}, both null before
    // their first press; waited is null too in a week when nothing was resolved.
    "report-owner"(data, c) {
      return overWeeks(data, c, [
        { name: "Your hours", values: data.hours, colour: c.owner, said: hours, none: notRecorded },
        { name: "Waited for you", values: data.waited, colour: c.muted, said: hours, line: true,
          none: (i) => data.hours[i] == null ? "not recorded" : "nothing waited" },
      ], { axis: hourAxis });
    },

    // Ratings over time: {labels: [...], agents: [...], skills: [...], scores: [...]}.
    rating(data, c) {
      const agents = [...new Set(data.agents)];
      const series = [];
      for (const agent of agents) {
        const idx = agents.indexOf(agent);
        series.push({
          name: agent,
          type: "line",
          smooth: true,
          data: data.scores.map((s, i) => data.agents[i] === agent ? s : null),
          itemStyle: { color: c.series[idx % c.series.length] },
        });
      }
      return {
        grid: { left: 48, right: 12, top: 16, bottom: 24 },
        tooltip: {
          trigger: "axis",
          formatter: (p) => {
            if (p.length && p[0].data != null) {
              return p[0].seriesName + ": " + p[0].data;
            }
            return "";
          },
        },
        xAxis: {
          type: "category", data: data.labels,
          axisLine: { lineStyle: { color: c.rule } }, axisLabel: { color: c.ink },
        },
        yAxis: {
          type: "value", axisLabel: { color: c.muted },
          splitLine: { lineStyle: { color: c.grid } },
        },
        series: series,
      };
    },
  };

  function draw(root) {
    for (const el of root.querySelectorAll("[data-chart]")) {
      const option = kinds[el.dataset.chart];
      const block = el.nextElementSibling;
      if (!option || !block || el.dataset.drawn) continue;
      const chart = echarts.init(el, null, { renderer: "svg" });
      const c = colours();
      chart.setOption({ textStyle: { fontFamily: c.font }, ...option(JSON.parse(block.textContent), c) });
      el.dataset.drawn = "1";
      el._resize = new ResizeObserver(() => chart.resize());
      el._resize.observe(el);
      // Store the chart instance for theme redraws.
      el._chart = chart;
    }
  }

  // Redraw every chart with the new theme colours (f69-01).
  function redrawAll() {
    for (const el of document.querySelectorAll("[data-chart]")) {
      const chart = el._chart;
      if (!chart) continue;
      el._resize.disconnect();
      chart.dispose();
      delete el._chart;
      delete el._resize;
      delete el.dataset.drawn;
    }
    draw(document);
  }

  document.addEventListener("DOMContentLoaded", () => {
    draw(document);
    // Partials htmx swaps in may hold charts too.
    document.body.addEventListener("htmx:afterSwap", (event) => draw(event.target));
    // Theme change: dispose and redraw every chart (f69-01).
    document.addEventListener("themechange", redrawAll);
  });
})();
