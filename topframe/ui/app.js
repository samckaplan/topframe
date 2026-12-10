/* topframe UI — vanilla JS, no build step, no dependencies. */
(() => {
  "use strict";

  const $ = (sel, root = document) => root.querySelector(sel);
  const $$ = (sel, root = document) => Array.from(root.querySelectorAll(sel));

  const els = {
    input: $("#input"),
    wordCount: $("#word-count"),
    level: $("#level"),
    analyze: $("#btn-analyze"),
    humanize: $("#btn-humanize"),
    sample: $("#btn-sample"),
    clear: $("#btn-clear"),
    kbd: $("#kbd-hint"),
    engine: $("#engine-text"),
    empty: $("#empty-state"),
    view: $("#view"),
    card: $("#score-card"),
    ring: $("#ring"),
    score: $("#score"),
    verdict: $("#verdict"),
    delta: $("#delta"),
    confidence: $("#confidence"),
    words: $("#words"),
    sentences: $("#sentences"),
    marker: $("#scale-marker"),
    signals: $("#signals"),
    suspects: $("#suspects"),
    rewriteBlock: $("#rewrite-block"),
    rewriteClean: $("#rewrite-clean"),
    rewriteDiff: $("#rewrite-diff"),
    changeChips: $("#change-chips"),
    modeChip: $("#mode-chip"),
    tabs: $("#rewrite-tabs"),
    copy: $("#btn-copy"),
    download: $("#btn-download"),
    use: $("#btn-use"),
    toast: $("#toast"),
  };

  const state = { level: "medium", mode: "detect", rewrite: "", busy: false, baseline: null };

  const SAMPLE = [
    [
      "In today's fast-paced world, artificial intelligence has become a pivotal force in reshaping how",
      "organizations approach content creation. Furthermore, the integration of these systems into everyday",
      "workflows \u2014 from drafting emails to summarizing reports \u2014 has unlocked unprecedented levels of",
      "efficiency. Moreover, it is important to note that a comprehensive understanding of these tools is",
      "essential for fostering collaboration and driving innovation across teams.",
    ].join(" "),
    [
      "Additionally, businesses that embrace this transformative technology consistently report significant",
      "improvements in operational velocity. Consequently, the ability to leverage AI for routine tasks allows",
      "professionals to focus on higher-value strategic initiatives. Notably, this paradigm shift underscores",
      "the importance of developing a holistic approach to digital transformation.",
    ].join(" "),
    [
      "In conclusion, the adoption of cutting-edge AI platforms represents a testament to the ever-evolving",
      "landscape of modern work. Ultimately, organizations that navigate these complexities effectively will",
      "be well positioned to unlock their full potential and achieve sustainable growth in an increasingly",
      "competitive environment.",
    ].join(" "),
  ].join("\n\n");

  const CHANGE_LABELS = {
    cliches: "phrasings",
    contractions: "contractions",
    em_dashes: "dashes",
    splits: "splits",
    openers: "openers",
    merges: "joins",
    parentheticals: "asides",
    intensifiers: "intensifiers",
    tightened: "tightened",
    paragraph_breaks: "paragraph breaks",
  };

  const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const isMac = /Mac|iPhone|iPad/.test(navigator.platform || "");

  // ---------------------------------------------------------------- utils

  const fmtInt = (n) => Number(n).toLocaleString("en-US");
  const escapeHtml = (s) =>
    String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

  function tone(score) {
    if (score < 40) return "--green";
    if (score < 60) return "--amber";
    return "--red";
  }

  function cssVar(name) {
    return getComputedStyle(document.documentElement).getPropertyValue(name).trim();
  }

  let toastTimer = null;
  function toast(message) {
    els.toast.textContent = message;
    els.toast.hidden = false;
    requestAnimationFrame(() => els.toast.classList.add("is-on"));
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => {
      els.toast.classList.remove("is-on");
      setTimeout(() => { els.toast.hidden = true; }, 220);
    }, 2400);
  }

  async function api(path, body) {
    const response = await fetch(path, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
    const payload = await response.json().catch(() => ({}));
    if (!response.ok) throw new Error(payload.error || response.statusText || "request failed");
    return payload;
  }

  function setBusy(button, busy) {
    button.classList.toggle("is-busy", busy);
    button.setAttribute("aria-busy", String(busy));
  }

  function lock(on) {
    state.busy = on;
    els.analyze.disabled = on;
    els.humanize.disabled = on;
  }

  function countWords() {
    const n = (els.input.value.match(/\S+/g) || []).length;
    els.wordCount.textContent = fmtInt(n);
  }

  function animateNumber(to) {
    if (reducedMotion) { els.score.textContent = to.toFixed(1); return; }
    const start = performance.now();
    const duration = 720;
    const step = (now) => {
      const p = Math.min(1, (now - start) / duration);
      const eased = 1 - Math.pow(1 - p, 3);
      els.score.textContent = p >= 1 ? to.toFixed(1) : (to * eased).toFixed(1);
      if (p < 1) requestAnimationFrame(step);
    };
    requestAnimationFrame(step);
  }

  function fmtValue(value) {
    const abs = Math.abs(value);
    if (abs >= 1000) return fmtInt(value);
    if (abs >= 10) return value.toFixed(1);
    return value.toFixed(2);
  }

  // -------------------------------------------------------------- render

  function renderReport(report, meta = {}) {
    els.empty.hidden = true;
    els.view.hidden = false;

    const score = report.score || 0;
    const color = cssVar(tone(score));
    els.card.style.setProperty("--score-color", color);
    els.card.hidden = false;

    els.verdict.textContent = report.verdict;
    els.verdict.style.color = color;
    els.confidence.textContent = (report.confidence * 100).toFixed(0) + "%";
    els.words.textContent = fmtInt(report.words);
    els.sentences.textContent = fmtInt(report.sentences);

    els.delta.hidden = meta.before == null;
    if (meta.before != null) {
      const diff = meta.before - score;
      els.delta.textContent = (diff >= 0 ? "\u2193 " : "\u2191 ") + Math.abs(diff).toFixed(1) + " from " + meta.before.toFixed(1);
      els.delta.style.color = diff >= 0 ? cssVar("--green") : cssVar("--red");
    }

    const circumference = 2 * Math.PI * 66;
    els.ring.style.strokeDasharray = String(circumference);
    els.ring.style.strokeDashoffset = String(circumference * (1 - score / 100));
    animateNumber(score);

    els.marker.style.left = Math.max(0, Math.min(100, score)) + "%";

    renderSignals(report.signals || []);
    renderSuspects(report.suspects || []);

    els.modeChip.hidden = false;
    els.modeChip.textContent = meta.mode === "humanize" ? "after · " + state.level : "detect";
    $(".results-body").scrollTop = 0;
  }

  function renderSignals(signals) {
    els.signals.innerHTML = "";
    for (const signal of signals) {
      const dir = signal.ai_ness >= 0.6 ? "ai" : signal.ai_ness <= 0.4 ? "human" : "mixed";
      const li = document.createElement("li");
      li.className = "signal";
      li.dataset.dir = dir;
      li.title = signal.ai_ness.toFixed(2) + " toward the model end of the scale";

      const label = document.createElement("span");
      label.className = "s-label";
      label.textContent = signal.label;

      const bar = document.createElement("span");
      bar.className = "s-bar";
      const fill = document.createElement("i");
      bar.appendChild(fill);

      const value = document.createElement("span");
      value.className = "s-value";
      value.textContent = fmtValue(signal.value);
      const unit = document.createElement("em");
      unit.textContent = signal.unit;
      value.appendChild(unit);

      const weight = document.createElement("span");
      weight.className = "s-weight";
      weight.textContent = Math.round(signal.weight * 100) + "%";

      li.append(label, bar, value, weight);
      els.signals.appendChild(li);

      if (reducedMotion) fill.style.width = signal.ai_ness * 100 + "%";
      else requestAnimationFrame(() => { fill.style.width = signal.ai_ness * 100 + "%"; });
    }
  }

  function renderSuspects(suspects) {
    els.suspects.innerHTML = "";
    for (const suspect of suspects) {
      const li = document.createElement("li");
      li.className = "suspect";
      li.tabIndex = 0;
      li.setAttribute("role", "button");
      li.setAttribute("aria-label", "Locate this sentence in the editor");

      const quote = document.createElement("blockquote");
      quote.textContent = "\u201c" + suspect.text + "\u201d";

      const chips = document.createElement("div");
      chips.className = "chips";
      for (const reason of suspect.reasons) {
        const chip = document.createElement("span");
        chip.className = "chip warn";
        chip.textContent = reason;
        chips.appendChild(chip);
      }

      li.append(quote, chips);
      const go = () => locate(suspect.text);
      li.addEventListener("click", go);
      li.addEventListener("keydown", (e) => {
        if (e.key === "Enter" || e.key === " ") { e.preventDefault(); go(); }
      });
      els.suspects.appendChild(li);
    }
  }

  function locate(text) {
    const haystack = els.input.value;
    const index = haystack.indexOf(text);
    if (index < 0) { toast("That sentence is not in the editor any more."); return; }
    els.input.focus();
    els.input.setSelectionRange(index, index + text.length);
    const ratio = index / Math.max(1, haystack.length);
    els.input.scrollTop = Math.max(0, ratio * els.input.scrollHeight - els.input.clientHeight / 3);
    toast("Located in your text");
  }

  function renderRewrite(data) {
    els.rewriteBlock.hidden = false;
    // When you asked for a rewrite, the rewrite is the answer: put it directly
    // under the score instead of below the diagnostics.
    const signalsBlock = $("#signals-block");
    if (signalsBlock && els.rewriteBlock.nextElementSibling !== signalsBlock) {
      els.view.insertBefore(els.rewriteBlock, signalsBlock);
    }
    els.rewriteClean.textContent = data.text;

    const ops = wordDiff(els.input.value, data.text);
    els.rewriteDiff.innerHTML = "";
    if (!ops) {
      els.rewriteDiff.textContent = "Text too long for an inline diff. Switch to Clean to read the rewrite.";
    } else {
      const frag = document.createDocumentFragment();
      for (const [type, token] of ops) {
        const word = token.replace(/\s+$/, "");
        const space = token.slice(word.length);
        if (type === "same" || !word) {
          frag.appendChild(document.createTextNode(word || space));
        } else {
          const span = document.createElement("span");
          span.className = type === "add" ? "add" : "del";
          span.textContent = word;
          frag.appendChild(span);
        }
        if (word && space) frag.appendChild(document.createTextNode(space));
      }
      els.rewriteDiff.appendChild(frag);
    }

    els.changeChips.innerHTML = "";
    const changes = data.changes || {};
    let any = false;
    for (const [key, count] of Object.entries(changes)) {
      if (!count) continue;
      any = true;
      const chip = document.createElement("span");
      chip.className = "chip";
      chip.textContent = count + " " + (CHANGE_LABELS[key] || key);
      els.changeChips.appendChild(chip);
    }
    if (!any) {
      const chip = document.createElement("span");
      chip.className = "chip";
      chip.textContent = "no rules fired on this text";
      els.changeChips.appendChild(chip);
    }
  }

  // ---------------------------------------------------------------- diff

  function tokenize(text) {
    // Each token carries its trailing whitespace so the diff keeps its layout.
    return text.match(/\S+\s*/g) || [];
  }

  function wordDiff(before, after) {
    const A = tokenize(before);
    const B = tokenize(after);
    const n = A.length;
    const m = B.length;
    if (n * m > 4_000_000) return null;

    const width = m + 1;
    const table = new Int32Array((n + 1) * width);
    for (let i = n - 1; i >= 0; i--) {
      for (let j = m - 1; j >= 0; j--) {
        table[i * width + j] =
          A[i] === B[j]
            ? table[(i + 1) * width + j + 1] + 1
            : Math.max(table[(i + 1) * width + j], table[i * width + j + 1]);
      }
    }

    const ops = [];
    let i = 0;
    let j = 0;
    while (i < n && j < m) {
      if (A[i] === B[j]) { ops.push(["same", A[i]]); i++; j++; }
      else if (table[(i + 1) * width + j] >= table[i * width + j + 1]) { ops.push(["del", A[i]]); i++; }
      else { ops.push(["add", B[j]]); j++; }
    }
    while (i < n) ops.push(["del", A[i++]]);
    while (j < m) ops.push(["add", B[j++]]);
    return ops;
  }

  // ------------------------------------------------------------- actions

  async function analyze() {
    const text = els.input.value;
    if (!text.trim()) { toast("Paste some text first."); return; }
    if (state.busy) return;
    lock(true);
    setBusy(els.analyze, true);
    try {
      const report = await api("/api/detect", { text });
      state.mode = "detect";
      els.rewriteBlock.hidden = true;
      renderReport(report, { mode: "detect" });
    } catch (error) {
      toast(error.message);
    } finally {
      setBusy(els.analyze, false);
      lock(false);
    }
  }

  async function humanize() {
    const text = els.input.value;
    if (!text.trim()) { toast("Paste some text first."); return; }
    if (state.busy) return;
    lock(true);
    setBusy(els.humanize, true);
    try {
      const data = await api("/api/humanize", { text, level: state.level });
      state.mode = "humanize";
      state.rewrite = data.text;
      renderReport(data.report, { mode: "humanize", before: data.before });
      renderRewrite(data);
      toast("Rewritten. Review it before you use it.");
    } catch (error) {
      toast(error.message);
    } finally {
      setBusy(els.humanize, false);
      lock(false);
    }
  }

  async function copy() {
    if (!state.rewrite) return;
    try {
      await navigator.clipboard.writeText(state.rewrite);
      toast("Copied to clipboard");
    } catch {
      toast("Clipboard blocked \u2014 select the text and copy manually.");
    }
  }

  function download() {
    if (!state.rewrite) return;
    const blob = new Blob([state.rewrite + "\n"], { type: "text/plain;charset=utf-8" });
    const link = document.createElement("a");
    link.href = URL.createObjectURL(blob);
    link.download = "topframe-rewrite.txt";
    document.body.appendChild(link);
    link.click();
    link.remove();
    setTimeout(() => URL.revokeObjectURL(link.href), 1000);
    toast("Downloaded");
  }

  function useAsInput() {
    if (!state.rewrite) return;
    els.input.value = state.rewrite;
    countWords();
    els.input.focus();
    els.input.setSelectionRange(0, 0);
    els.input.scrollTop = 0;
    toast("Rewrite moved into the editor");
  }

  function selectTab(name) {
    $$(".tab", els.tabs).forEach((tab) => {
      const active = tab.dataset.tab === name;
      tab.classList.toggle("is-active", active);
      tab.setAttribute("aria-selected", String(active));
    });
    const showDiff = name === "diff";
    els.rewriteClean.hidden = showDiff;
    els.rewriteDiff.hidden = !showDiff;
  }

  // --------------------------------------------------------------- setup

  function wire() {
    els.input.addEventListener("input", countWords);

    els.analyze.addEventListener("click", analyze);
    els.humanize.addEventListener("click", humanize);
    els.sample.addEventListener("click", () => {
      els.input.value = SAMPLE;
      countWords();
      els.input.focus();
      els.input.setSelectionRange(0, 0);
      els.input.scrollTop = 0;
    });
    els.clear.addEventListener("click", () => {
      els.input.value = "";
      countWords();
      els.input.focus();
      els.input.scrollTop = 0;
      state.rewrite = "";
      els.view.hidden = true;
      els.empty.hidden = false;
      els.rewriteBlock.hidden = true;
    });

    els.level.addEventListener("click", (event) => {
      const button = event.target.closest("button[data-level]");
      if (!button) return;
      state.level = button.dataset.level;
      $$("button", els.level).forEach((b) => b.classList.toggle("is-active", b === button));
    });

    els.tabs.addEventListener("click", (event) => {
      const tab = event.target.closest(".tab");
      if (tab) selectTab(tab.dataset.tab);
    });

    els.copy.addEventListener("click", copy);
    els.download.addEventListener("click", download);
    els.use.addEventListener("click", useAsInput);

    const onScroll = () => document.body.classList.toggle("is-scrolled", window.scrollY > 2);
    window.addEventListener("scroll", onScroll, { passive: true });
    onScroll();

    document.addEventListener("keydown", (event) => {
      const mod = event.metaKey || event.ctrlKey;
      if (!mod || event.key !== "Enter") return;
      event.preventDefault();
      if (event.shiftKey) humanize();
      else analyze();
    });

    els.kbd.textContent = isMac ? "\u2318\u21b5" : "ctrl\u21b5";
  }

  async function health() {
    try {
      const response = await fetch("/api/health");
      const data = await response.json();
      els.engine.textContent = "py " + data.python + " \u00b7 " + data.rss_mb + " MB";
      els.engine.parentElement.title = "topframe " + data.version + " \u00b7 running locally on Python " + data.python;
    } catch {
      els.engine.textContent = "offline";
      els.engine.style.color = "var(--red)";
    }
  }

  /* ?demo=detect or ?demo=rewrite fills the editor with the sample and runs
     immediately. Handy for sharing a link or grabbing a screenshot. */
  function demo() {
    const params = new URLSearchParams(window.location.search);
    const mode = params.get("demo");
    if (!mode) return;
    els.input.value = SAMPLE;
    countWords();
    if (mode === "rewrite") {
      const run = humanize();
      if (params.get("tab") === "diff") run.then(() => selectTab("diff"));
    } else {
      analyze();
    }
  }

  wire();
  countWords();
  health();
  demo();
})();