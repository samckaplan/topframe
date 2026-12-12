/* ai-humanizer UI — vanilla JS, no build step, no dependencies. */
(() => {
  "use strict";

  const $ = (sel, root = document) => root.querySelector(sel);
  const $$ = (sel, root = document) => Array.from(root.querySelectorAll(sel));

  const els = {
    input: $("#input"),
    wordCount: $("#word-count"),
    level: $("#level"),
    strength: $("#strength-control"),
    rewriteEngine: $("#rewrite-engine"),
    modelControls: $("#model-controls"),
    model: $("#local-model"),
    modelStatus: $("#model-status"),
    refreshModels: $("#refresh-models"),
    warning: $("#rewrite-warning"),
    humanize: $("#btn-humanize"),
    sample: $("#btn-sample"),
    clear: $("#btn-clear"),
    kbd: $("#kbd-hint"),
    engine: $("#engine-text"),
    empty: $("#empty-state"),
    view: $("#view"),
    modeChip: $("#mode-chip"),
    tabs: $("#rewrite-tabs"),
    clean: $("#rewrite-clean"),
    diff: $("#rewrite-diff"),
    changeChips: $("#change-chips"),
    copy: $("#btn-copy"),
    download: $("#btn-download"),
    use: $("#btn-use"),
    toast: $("#toast"),
  };

  const state = { level: "medium", rewrite: "", busy: false, cleared: 0 };
  let preferredModel = "";
  try { preferredModel = localStorage.getItem("ai-humanizer:model") || ""; } catch {}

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

  const reducedMotion = matchMedia("(prefers-reduced-motion: reduce)").matches;
  const isMac = /Mac|iPhone|iPad/.test(navigator.platform || "");

  const fmtInt = (n) => Number(n).toLocaleString("en-US");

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
    if (!response.ok) throw new Error(payload.error || response.statusText);
    return payload;
  }

  function countWords() {
    els.wordCount.textContent = fmtInt((els.input.value.match(/\S+/g) || []).length);
  }

  function updateModelControls() {
    const useModel = els.rewriteEngine.value === "model";
    els.modelControls.hidden = !useModel;
    els.strength.hidden = useModel && els.model.selectedOptions[0]?.dataset.fixed === "true";
    els.humanize.disabled = state.busy || (useModel && !els.model.value);
  }

  async function refreshModels() {
    els.refreshModels.disabled = true;
    els.model.replaceChildren();
    els.model.disabled = true;
    els.modelStatus.textContent = "Checking local Ollama…";
    updateModelControls();
    try {
      const response = await fetch("/api/models");
      const data = await response.json();
      if (!response.ok) throw new Error(data.error || response.statusText);
      for (const model of data.models) {
        const option = new Option(model.label, model.id);
        option.dataset.fixed = String(model.fixed_settings);
        els.model.add(option);
      }
      if (data.models.some((model) => model.id === preferredModel)) els.model.value = preferredModel;
      els.model.disabled = !data.models.length;
      showModelStatus();
    } catch (error) {
      els.modelStatus.textContent = error.message;
    } finally {
      els.refreshModels.disabled = false;
      updateModelControls();
    }
  }

  function showModelStatus() {
    if (els.model.selectedOptions[0]?.dataset.fixed === "true") {
      els.modelStatus.textContent = "Uses fixed model settings. Limit 6 KB per draft.";
    } else {
      els.modelStatus.textContent = els.model.value ? "Limit 6 KB per draft."
        : "No supported Humanizer models installed. See setup, then refresh.";
    }
  }

  function renderRewrite(data, original) {
    els.empty.hidden = true;
    els.view.hidden = false;
    els.modeChip.hidden = false;
    els.modeChip.textContent = data.model ? "local model" : "rules · " + data.level;
    els.modeChip.title = data.model || "";
    els.warning.textContent = (data.warnings || []).join(" ");
    els.warning.hidden = !els.warning.textContent;
    els.clean.textContent = data.text;

    const ops = wordDiff(original, data.text);
    els.diff.innerHTML = "";
    if (!ops) {
      els.diff.textContent = "Text too long for an inline diff. Switch to Clean to read the rewrite.";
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
      els.diff.appendChild(frag);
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
    if (!any && !data.model) {
      const chip = document.createElement("span");
      chip.className = "chip";
      chip.textContent = "no rules fired on this text";
      els.changeChips.appendChild(chip);
    }

    $(".results-body").scrollTop = 0;
  }

  async function humanize() {
    const text = els.input.value;
    if (!text.trim()) { toast("Paste some text first."); return; }
    if (els.humanize.disabled || state.busy) return;
    const cleared = state.cleared;
    const model = els.rewriteEngine.value === "model" ? els.model.value : undefined;
    if (model) els.modelStatus.textContent = "Rewriting locally…";
    state.busy = true;
    els.humanize.classList.add("is-busy");
    els.humanize.disabled = true;
    try {
      const data = await api("/api/humanize", { text, level: state.level, model });
      if (cleared !== state.cleared) return;
      state.rewrite = data.text;
      renderRewrite(data, text);
      if (model && els.model.value === model) showModelStatus();
      toast("Rewritten. Review it before you use it.");
    } catch (error) {
      if (model && els.model.value === model) els.modelStatus.textContent = error.message;
      else toast(error.message);
    } finally {
      state.busy = false;
      els.humanize.classList.remove("is-busy");
      if (cleared !== state.cleared && model && els.model.value === model) showModelStatus();
      updateModelControls();
    }
  }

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
    link.download = "ai-humanizer-rewrite.txt";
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
    els.clean.hidden = showDiff;
    els.diff.hidden = !showDiff;
  }

  function wire() {
    els.input.addEventListener("input", countWords);
    els.humanize.addEventListener("click", humanize);
    els.rewriteEngine.addEventListener("change", () => {
      updateModelControls();
      if (!els.modelControls.hidden && !els.refreshModels.disabled) refreshModels();
    });
    els.refreshModels.addEventListener("click", refreshModels);
    els.model.addEventListener("change", () => {
      preferredModel = els.model.value;
      try { localStorage.setItem("ai-humanizer:model", preferredModel); } catch {}
      showModelStatus();
      updateModelControls();
    });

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
      state.cleared += 1;
      els.modeChip.hidden = true;
      els.view.hidden = true;
      els.empty.hidden = false;
    });

    els.level.addEventListener("click", (event) => {
      const button = event.target.closest("button[data-level]");
      if (!button) return;
      state.level = button.dataset.level;
      $$("button", els.level).forEach((b) => {
        b.classList.toggle("is-active", b === button);
        b.setAttribute("aria-pressed", String(b === button));
      });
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
      if ((event.metaKey || event.ctrlKey) && event.key === "Enter") {
        event.preventDefault();
        humanize();
      }
    });

    els.kbd.textContent = isMac ? "\u2318\u21b5" : "ctrl\u21b5";
  }

  async function health() {
    try {
      const response = await fetch("/api/health");
      const data = await response.json();
      els.engine.textContent = "py " + data.python + " \u00b7 " + data.rss_mb + " MB";
      els.engine.parentElement.title =
        "ai-humanizer " + data.version + " \u00b7 running locally on Python " + data.python;
    } catch {
      els.engine.textContent = "offline";
      els.engine.style.color = "var(--red)";
    }
  }

  function demo() {
    const params = new URLSearchParams(location.search);
    if (!params.get("demo")) return;
    els.input.value = SAMPLE;
    countWords();
    const run = humanize();
    if (params.get("tab") === "diff") run.then(() => selectTab("diff"));
  }

  wire();
  countWords();
  updateModelControls();
  health();
  demo();
})();
