const STORAGE_KEY = "bibleV3Prefs";

let lexicon = null;
let namesData = null;
let bookData = null;
let prefs = null;
let uiWired = false;

function getBookCode() {
  const params = new URLSearchParams(window.location.search);
  return (params.get("book") || "MAT").toUpperCase();
}

async function init() {
  try {
    const [lexRes, namesRes] = await Promise.all([
      fetch("data/lexicon.json"),
      fetch("data/names.json")
    ]);

    if (!lexRes.ok || !namesRes.ok) {
      throw new Error("Could not load lexicon.json or names.json.");
    }

    lexicon = await lexRes.json();
    namesData = await namesRes.json();

    prefs = loadPrefs();
    if (!uiWired) {
      wireControls();
      uiWired = true;
    }

    await loadBook(getBookCode());
  } catch (err) {
    showError(err.message || "Failed to initialize reader.");
  }
}

async function loadBook(bookCode) {
  const code = (bookCode || "MAT").toUpperCase();
  const bookSelect = document.getElementById("bookSelect");
  if (bookSelect && [...bookSelect.options].some((o) => o.value === code)) {
    bookSelect.value = code;
  }

  const res = await fetch(`data/books/${code}.json`);
  if (!res.ok) {
    bookData = null;
    document.getElementById("bookTitle").textContent = code;
    document.title = `${code} — Reader`;
    showError(`data/books/${code}.json isn't available yet (status ${res.status}).`);
    return;
  }

  bookData = await res.json();
  const title = bookData.title || code;
  document.getElementById("bookTitle").textContent = title;
  document.title = `${title} — Reader`;
  renderBook();
}

function showError(message) {
  const reader = document.getElementById("reader");
  reader.innerHTML = `<p class="error">${message}</p>`;
}

function defaultPrefs() {
  const overrides = {};
  for (const [slotKey, slotDef] of Object.entries(lexicon.slots || {})) {
    const optionKeys = Object.keys(slotDef.options || {});
    if (optionKeys.length) overrides[slotKey] = optionKeys[0];
  }
  return {
    nameStyle: namesData.defaultStyle || "transliterated",
    overrides
  };
}

function loadPrefs() {
  const defaults = defaultPrefs();
  try {
    const saved = JSON.parse(localStorage.getItem(STORAGE_KEY));
    if (saved) {
      return {
        nameStyle: saved.nameStyle || defaults.nameStyle,
        overrides: { ...defaults.overrides, ...(saved.overrides || {}) }
      };
    }
  } catch (_) {}
  return defaults;
}

function savePrefs() {
  localStorage.setItem(STORAGE_KEY, JSON.stringify(prefs));
}

function wireControls() {
  const bookSelect = document.getElementById("bookSelect");
  if (bookSelect) {
    bookSelect.addEventListener("change", async (e) => {
      const nextCode = e.target.value;
      const url = new URL(window.location.href);
      url.searchParams.set("book", nextCode);
      history.replaceState({}, "", url);
      try {
        await loadBook(nextCode);
      } catch (err) {
        showError(err.message || "Failed to load book.");
      }
    });
  }

  const nameSelect = document.getElementById("nameStyleSelect");
  nameSelect.innerHTML = "";
  for (const style of namesData.styles || []) {
    const opt = document.createElement("option");
    opt.value = style.key;
    opt.textContent = style.label;
    nameSelect.appendChild(opt);
  }
  nameSelect.value = prefs.nameStyle;
  nameSelect.addEventListener("change", (e) => {
    prefs.nameStyle = e.target.value;
    savePrefs();
    renderBook();
  });

  const slotControls = document.getElementById("slotControls");
  slotControls.innerHTML = "";
  for (const [slotKey, slotDef] of Object.entries(lexicon.slots || {})) {
    const row = document.createElement("div");
    row.className = "slot-row";

    const label = document.createElement("label");
    label.textContent = slotDef.label || slotKey;

    const select = document.createElement("select");
    select.dataset.slot = slotKey;

    for (const [optKey, optVal] of Object.entries(slotDef.options || {})) {
      const opt = document.createElement("option");
      opt.value = optKey;
      opt.textContent = typeof optVal === "string"
        ? optVal
        : (optVal.base || optVal.with_one || optKey);
      select.appendChild(opt);
    }

    select.value = prefs.overrides[slotKey] || Object.keys(slotDef.options)[0];
    select.addEventListener("change", (e) => {
      prefs.overrides[slotKey] = e.target.value;
      savePrefs();
      renderBook();
    });

    row.append(label, select);
    slotControls.appendChild(row);
  }

  document.getElementById("togglePanelBtn").addEventListener("click", () => {
    document.getElementById("optionsPanel").classList.toggle("hidden");
  });

  document.getElementById("resetBtn").addEventListener("click", () => {
    localStorage.removeItem(STORAGE_KEY);
    prefs = defaultPrefs();
    nameSelect.value = prefs.nameStyle;
    document.querySelectorAll("#slotControls select").forEach((select) => {
      select.value = prefs.overrides[select.dataset.slot];
    });
    renderBook();
  });
}

function resolveName(key) {
  const entry = namesData.names?.[key];
  if (!entry) return key;
  return entry[prefs.nameStyle] || entry.traditional || entry.transliterated || key;
}

function resolveSlot(part) {
  const slotDef = lexicon.slots?.[part.slot];
  if (!slotDef) return part.slot;

  const optionKeys = Object.keys(slotDef.options || {});
  const chosenKey = prefs.overrides[part.slot] || optionKeys[0];
  const chosenVal = slotDef.options?.[chosenKey];

  if (typeof chosenVal === "string") return chosenVal;
  if (chosenVal && typeof chosenVal === "object") {
    const form = part.form || "base";
    return chosenVal[form] || chosenVal.base || chosenVal.with_one || chosenKey;
  }
  return chosenKey;
}

function renderParts(parts, container) {
  for (const part of parts || []) {
    if (typeof part === "string") {
      container.appendChild(document.createTextNode(part));
      continue;
    }
    if (part.c_marker !== undefined) {
      const b = document.createElement("b");
      b.id = `c${part.c_marker}`;
      b.textContent = String(part.c_marker);
      container.append(b, document.createTextNode(" "));
      continue;
    }
    if (part.v !== undefined) {
      const span = document.createElement("span");
      span.className = "versemarker";
      span.id = `${part.c}-${part.v}`;
      span.textContent = `${part.v} `;
      container.appendChild(span);
      continue;
    }
    if (part.note) {
      const a = document.createElement("a");
      a.href = `BulletNotes.html#${encodeURIComponent(part.note)}`;
      a.textContent = "•";
      container.appendChild(a);
      continue;
    }
    if (part.fn) {
      const a = document.createElement("a");
      a.className = "fn";
      a.href = `#fn-${part.fn}`;
      a.id = `ref-${part.fn}`;
      a.textContent = "*";
      container.appendChild(a);
      continue;
    }
    if (part.name) {
      const span = document.createElement("span");
      span.textContent = resolveName(part.name);
      if (prefs.nameStyle !== (namesData.defaultStyle || "transliterated")) {
        span.className = "swapped";
      }
      container.appendChild(span);
      continue;
    }
    if (part.slot) {
      const slotDef = lexicon.slots?.[part.slot];
      const defaultKey = slotDef ? Object.keys(slotDef.options || {})[0] : null;
      const chosenKey = prefs.overrides[part.slot] || defaultKey;
      const span = document.createElement("span");
      span.textContent = resolveSlot(part);
      if (defaultKey && chosenKey !== defaultKey) {
        span.className = "swapped";
      }
      container.appendChild(span);
    }
  }
}

function renderBook() {
  const reader = document.getElementById("reader");
  reader.innerHTML = "";

  for (const block of bookData?.blocks || []) {
    if (block.type === "heading") {
      const h = document.createElement(block.tag || "h4");
      if (block.id) h.id = block.id;
      if (block.classes) h.className = block.classes.join(" ");
      h.textContent = block.text || "";
      reader.appendChild(h);
      continue;
    }
    if (block.type === "ref") {
      const p = document.createElement("p");
      p.className = "section-reference";
      p.innerHTML = block.html || "";
      reader.appendChild(p);
      continue;
    }
    if (block.type === "list") {
      const listEl = document.createElement(block.ordered ? "ol" : "ul");
      if (block.classes) listEl.className = block.classes.join(" ");
      for (const itemParts of block.items || []) {
        const li = document.createElement("li");
        renderParts(itemParts, li);
        listEl.appendChild(li);
      }
      reader.appendChild(listEl);
      continue;
    }
    const el = document.createElement(block.type === "blockquote" ? "blockquote" : "p");
    if (block.classes) el.className = block.classes.join(" ");
    renderParts(block.parts, el);
    reader.appendChild(el);
  }
}

init();
