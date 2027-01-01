const STORAGE_KEY = "bibleV3Prefs";

const BOOKS = [
  { code: "GEN", title: "Genesis", chapters: 50 },
  { code: "EXO", title: "Exodus", chapters: 40 },
  { code: "LEV", title: "Leviticus", chapters: 27 },
  { code: "NUM", title: "Numbers", chapters: 36 },
  { code: "DEU", title: "Deuteronomy", chapters: 34 },
  { code: "JOS", title: "Joshua", chapters: 24 },
  { code: "JDG", title: "Judges", chapters: 21 },
  { code: "RUT", title: "Ruth", chapters: 4 },
  { code: "1SA", title: "1 Samuel", chapters: 31 },
  { code: "2SA", title: "2 Samuel", chapters: 24 },
  { code: "1KI", title: "1 Kings", chapters: 22 },
  { code: "2KI", title: "2 Kings", chapters: 25 },
  { code: "1CH", title: "1 Chronicles", chapters: 29 },
  { code: "2CH", title: "2 Chronicles", chapters: 36 },
  { code: "EZR", title: "Ezra", chapters: 10 },
  { code: "NEH", title: "Nehemiah", chapters: 13 },
  { code: "EST", title: "Esther", chapters: 10 },
  { code: "JOB", title: "Job", chapters: 42 },
  { code: "PSA", title: "Psalms", chapters: 150 },
  { code: "PRO", title: "Proverbs", chapters: 31 },
  { code: "ECC", title: "Ecclesiastes", chapters: 12 },
  { code: "SNG", title: "Song of Solomon", chapters: 8 },
  { code: "ISA", title: "Isaiah", chapters: 66 },
  { code: "JER", title: "Jeremiah", chapters: 52 },
  { code: "LAM", title: "Lamentations", chapters: 5 },
  { code: "EZK", title: "Ezekiel", chapters: 48 },
  { code: "DAN", title: "Daniel", chapters: 12 },
  { code: "HOS", title: "Hosea", chapters: 14 },
  { code: "JOL", title: "Joel", chapters: 3 },
  { code: "AMO", title: "Amos", chapters: 9 },
  { code: "OBA", title: "Obadiah", chapters: 1 },
  { code: "JON", title: "Jonah", chapters: 4 },
  { code: "MIC", title: "Micah", chapters: 7 },
  { code: "NAM", title: "Nahum", chapters: 3 },
  { code: "HAB", title: "Habakkuk", chapters: 3 },
  { code: "ZEP", title: "Zephaniah", chapters: 3 },
  { code: "HAG", title: "Haggai", chapters: 2 },
  { code: "ZEC", title: "Zechariah", chapters: 14 },
  { code: "MAL", title: "Malachi", chapters: 4 },
  { code: "MAT", title: "Matthew", chapters: 28 },
  { code: "MRK", title: "Mark", chapters: 16 },
  { code: "LUK", title: "Luke", chapters: 24 },
  { code: "JHN", title: "John", chapters: 21 },
  { code: "ACT", title: "Acts", chapters: 28 },
  { code: "ROM", title: "Romans", chapters: 16 },
  { code: "1CO", title: "1 Corinthians", chapters: 16 },
  { code: "2CO", title: "2 Corinthians", chapters: 13 },
  { code: "GAL", title: "Galatians", chapters: 6 },
  { code: "EPH", title: "Ephesians", chapters: 6 },
  { code: "PHP", title: "Philippians", chapters: 4 },
  { code: "COL", title: "Colossians", chapters: 4 },
  { code: "1TH", title: "1 Thessalonians", chapters: 5 },
  { code: "2TH", title: "2 Thessalonians", chapters: 3 },
  { code: "1TI", title: "1 Timothy", chapters: 6 },
  { code: "2TI", title: "2 Timothy", chapters: 4 },
  { code: "TIT", title: "Titus", chapters: 3 },
  { code: "PHM", title: "Philemon", chapters: 1 },
  { code: "HEB", title: "Hebrews", chapters: 13 },
  { code: "JAS", title: "James", chapters: 5 },
  { code: "1PE", title: "1 Peter", chapters: 5 },
  { code: "2PE", title: "2 Peter", chapters: 3 },
  { code: "1JN", title: "1 John", chapters: 5 },
  { code: "2JN", title: "2 John", chapters: 1 },
  { code: "3JN", title: "3 John", chapters: 1 },
  { code: "JUD", title: "Jude", chapters: 1 },
  { code: "REV", title: "Revelation", chapters: 22 }
];

const TRANSLIT_STYLES = new Set(["transliterated", "hyper", "hyper_transliterated"]);

let lexicon = null;
let namesData = null;
let namesByLower = null;
let bookData = null;
let prefs = null;
let uiWired = false;

const SUPERSCRIPT_MAP = {
  "0": "⁰", "1": "¹", "2": "²", "3": "³", "4": "⁴",
  "5": "⁵", "6": "⁶", "7": "⁷", "8": "⁸", "9": "⁹",
};
const FN_ALPHABET = "abcdefghijklmnopqrstuvwxyz";

function toSuperscript(value) {
  return String(value).replace(/\d/g, (d) => SUPERSCRIPT_MAP[d] || d) + "\u2060";
}

function normalizeFmtList(fmt) {
  if (Array.isArray(fmt)) {
    return fmt
      .flatMap((f) => String(f || "").split(/[\s,]+/))
      .map((f) => f.trim())
      .filter(Boolean);
  }
  if (typeof fmt === "string" && fmt.trim()) {
    return fmt
      .split(/[\s,]+/)
      .map((f) => f.trim())
      .filter(Boolean);
  }
  return [];
}

function applyCase(text, caseMode) {
  if (caseMode === "upper") return String(text).toUpperCase();
  return String(text);
}

function getBookCode() {
  const params = new URLSearchParams(window.location.search);
  return (params.get("book") || "MAT").toUpperCase();
}

function isUsableVariant(val) {
  if (typeof val !== "string") return false;
  const trimmed = val.trim();
  return trimmed !== "" && trimmed.toLowerCase() !== "(blank)";
}

function parseNameKey(key) {
  const raw = String(key ?? "").trim();
  const asteriskIdx = raw.indexOf("*");
  const withoutAsterisk = asteriskIdx === -1 ? raw : raw.slice(0, asteriskIdx);
  const match = withoutAsterisk.match(/^(.*?)(\d+)$/);
  if (!match) {
    return {
      raw,
      base: withoutAsterisk,
      variantNum: null,
      hasNumberSuffix: false,
      hasAsterisk: asteriskIdx !== -1
    };
  }
  return {
    raw,
    base: match[1],
    variantNum: Number(match[2]),
    hasNumberSuffix: true,
    hasAsterisk: asteriskIdx !== -1
  };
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
    namesByLower = null;

    prefs = loadPrefs();
    if (!uiWired) {
      wireControls();
      window.addEventListener("hashchange", scrollToHashTarget);
      uiWired = true;
    }

    try {
      await loadBook(getBookCode());
    } catch (err) {
      console.error(err);
      showError(err.message || "Failed to load book.");
    }
  } catch (err) {
    console.error(err);
    showError(err.message || "Failed to initialize reader.");
  }
}

function populateBookSelect(activeCode) {
  const select = document.getElementById("book-select");
  if (!select) return;
  select.innerHTML = "";

  const placeholder = document.createElement("option");
  placeholder.value = "";
  placeholder.textContent = "Select a book...";
  placeholder.disabled = true;
  select.appendChild(placeholder);

  for (const b of BOOKS) {
    const opt = document.createElement("option");
    opt.value = b.code;
    opt.textContent = b.title;
    if (b.code === activeCode) opt.selected = true;
    select.appendChild(opt);
  }
}

function getChapterNumbers(data, fallbackCount) {
  const found = new Set();

  const scanParts = (parts) => {
    for (const p of parts || []) {
      if (p && typeof p === "object") {
        if (typeof p.c_marker === "number") found.add(p.c_marker);
        if (typeof p.c === "number") found.add(p.c);
      }
    }
  };

  for (const block of data?.blocks || []) {
    if (typeof block.c === "number") found.add(block.c);
    scanParts(block.parts);
    scanParts(block.text_parts);
    for (const item of block.items || []) scanParts(item);
  }

  if (found.size > 0) {
    return [...found].sort((a, b) => a - b);
  }
  return Array.from({ length: fallbackCount || 1 }, (_, i) => i + 1);
}

function populateChapterSelect(bookCode, data) {
  const select = document.getElementById("chapter-select");
  if (!select) return;
  select.innerHTML = "";

  const placeholder = document.createElement("option");
  placeholder.value = "";
  placeholder.textContent = "Select a chapter...";
  placeholder.disabled = true;
  placeholder.selected = true;
  select.appendChild(placeholder);

  const meta = BOOKS.find((b) => b.code === bookCode);
  const chapters = getChapterNumbers(data, meta?.chapters || 1);

  for (const ch of chapters) {
    const opt = document.createElement("option");
    opt.value = `chapter${ch}`;
    opt.textContent = String(ch);
    select.appendChild(opt);
  }

  const hash = window.location.hash.replace(/^#/, "");
  if (hash && [...select.options].some((o) => o.value === hash)) {
    select.value = hash;
  }
}

async function loadBook(bookCode) {
  const code = (bookCode || "MAT").toUpperCase();
  populateBookSelect(code);

  const res = await fetch(`data/books/${code}.json`);
  if (!res.ok) {
    bookData = null;
    const meta = BOOKS.find((b) => b.code === code);
    const label = meta?.title || code;
    document.title = `${label} — Open Roots Bible`;
    populateChapterSelect(code, null);
    showError(`data/books/${code}.json isn't available yet (status ${res.status}).`);
    return;
  }

  bookData = await res.json();
  const title = bookData.title || BOOKS.find((b) => b.code === code)?.title || code;
  document.title = `${title} — Open Roots Bible`;

  populateChapterSelect(code, bookData);
  renderBook();
  scrollToHashTarget();
}

function scrollToHashTarget() {
  const rawHash = window.location.hash.replace(/^#/, "");
  if (!rawHash) return;

  const id = decodeURIComponent(rawHash);
  const target = document.getElementById(id) || document.getElementById(`c${id}`);
  if (target) {
    target.scrollIntoView({ behavior: "auto", block: "start" });
  }
}

function showError(message) {
  const reader = document.getElementById("reader");
  if (reader) {
    reader.innerHTML = `<p class="error">${message}</p>`;
  }
}

function defaultPrefs() {
  const overrides = {};
  for (const [slotKey, slotDef] of Object.entries(lexicon.slots || {})) {
    const optionKeys = Object.keys(slotDef.options || {});
    if (optionKeys.length) overrides[slotKey] = optionKeys[0];
  }
  return {
    nameStyle: namesData.defaultStyle || "transliterated",
    spellingConsistency: "consistent",
    yahuPrefix: "yeho",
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
        spellingConsistency:
          saved.spellingConsistency === "varying" ? "varying" : defaults.spellingConsistency,
        yahuPrefix:
          saved.yahuPrefix === "yahu" || saved.yahuPrefix === "yeho"
            ? saved.yahuPrefix
            : defaults.yahuPrefix,
        overrides: { ...defaults.overrides, ...(saved.overrides || {}) }
      };
    }
  } catch (_) {}
  return defaults;
}

function savePrefs() {
  localStorage.setItem(STORAGE_KEY, JSON.stringify(prefs));
}

function ensureTranslitSuboptionsUI(nameSelect) {
  let container = document.getElementById("translitOptions");
  if (container) return container;

  const modal = document.getElementById("settingsModal");
  const anchor =
    nameSelect?.closest(".slot-row, .setting-row, .settings-row, p, div") ||
    nameSelect?.parentElement;
  if (!modal && !anchor) return null;

  container = document.createElement("div");
  container.id = "translitOptions";
  container.className = "translit-suboptions";
  container.style.marginLeft = "1.25rem";
  container.style.paddingLeft = "0.75rem";
  container.style.borderLeft = "2px solid currentColor";

  const consistencyRow = document.createElement("div");
  consistencyRow.className = "slot-row";
  const consistencyLabel = document.createElement("label");
  consistencyLabel.htmlFor = "spellingConsistencySelect";
  consistencyLabel.textContent = "Spelling variation";
  const consistencySelect = document.createElement("select");
  consistencySelect.id = "spellingConsistencySelect";
  for (const [val, text] of [
    ["consistent", "Keep spelling of names consistent"],
    ["varying", "Show when spelling varies in the text"]
  ]) {
    const opt = document.createElement("option");
    opt.value = val;
    opt.textContent = text;
    consistencySelect.appendChild(opt);
  }
  consistencyRow.append(consistencyLabel, consistencySelect);

  const yahuRow = document.createElement("div");
  yahuRow.className = "slot-row";
  const yahuLabel = document.createElement("label");
  yahuLabel.htmlFor = "yahuPrefixSelect";
  yahuLabel.textContent = "Yahu- prefix";
  const yahuSelect = document.createElement("select");
  yahuSelect.id = "yahuPrefixSelect";
  for (const [val, text] of [
    ["yahu", "Keep words starting with Yahu- consistent"],
    ["yeho", "Follow Hebrew spelling (usually Yeho-)"]
  ]) {
    const opt = document.createElement("option");
    opt.value = val;
    opt.textContent = text;
    yahuSelect.appendChild(opt);
  }
  yahuRow.append(yahuLabel, yahuSelect);

  container.append(consistencyRow, yahuRow);

  if (anchor?.parentElement) {
    anchor.insertAdjacentElement("afterend", container);
  } else {
    modal.appendChild(container);
  }

  return container;
}

function syncTranslitSuboptionsUI() {
  const show = TRANSLIT_STYLES.has(prefs.nameStyle);
  const container = document.getElementById("translitOptions");
  if (container) {
    container.hidden = !show;
    container.style.display = show ? "" : "none";
  }

  const consistencySelect = document.getElementById("spellingConsistencySelect");
  if (consistencySelect) consistencySelect.value = prefs.spellingConsistency;

  const yahuSelect = document.getElementById("yahuPrefixSelect");
  if (yahuSelect) yahuSelect.value = prefs.yahuPrefix;
}

function wireControls() {
  const bookSelect = document.getElementById("book-select");
  if (bookSelect) {
    bookSelect.addEventListener("change", async (e) => {
      const nextCode = e.target.value;
      if (!nextCode) return;
      const url = new URL(window.location.href);
      url.searchParams.set("book", nextCode);
      url.hash = "";
      history.replaceState({}, "", url);
      try {
        await loadBook(nextCode);
      } catch (err) {
        showError(err.message || "Failed to load book.");
      }
    });
  }

  const chapterSelect = document.getElementById("chapter-select");
  if (chapterSelect) {
    chapterSelect.addEventListener("change", (e) => {
      if (!e.target.value) return;
      window.location.hash = e.target.value;
    });
  }

  const nameSelect = document.getElementById("nameStyleSelect");
  ensureTranslitSuboptionsUI(nameSelect);

  if (nameSelect) {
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
      syncTranslitSuboptionsUI();
      renderBook();
      scrollToHashTarget();
    });
  }

  const consistencySelect = document.getElementById("spellingConsistencySelect");
  if (consistencySelect) {
    consistencySelect.value = prefs.spellingConsistency;
    consistencySelect.addEventListener("change", (e) => {
      prefs.spellingConsistency = e.target.value;
      savePrefs();
      renderBook();
      scrollToHashTarget();
    });
  }

  const yahuSelect = document.getElementById("yahuPrefixSelect");
  if (yahuSelect) {
    yahuSelect.value = prefs.yahuPrefix;
    yahuSelect.addEventListener("change", (e) => {
      prefs.yahuPrefix = e.target.value;
      savePrefs();
      renderBook();
      scrollToHashTarget();
    });
  }

  syncTranslitSuboptionsUI();

  const slotControls = document.getElementById("slotControls");
  if (slotControls) {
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
        scrollToHashTarget();
      });

      row.append(label, select);
      slotControls.appendChild(row);
    }
  }

  const modal = document.getElementById("settingsModal");
  const openBtn = document.getElementById("openSettingsBtn");
  const closeBtn = document.getElementById("closeSettingsBtn");
  const doneBtn = document.getElementById("doneSettingsBtn");

  const closeModal = () => {
    if (modal?.open) modal.close();
    scrollToHashTarget();
  };

  openBtn?.addEventListener("click", () => {
    syncTranslitSuboptionsUI();
    if (modal && typeof modal.showModal === "function") {
      modal.showModal();
    }
  });

  closeBtn?.addEventListener("click", closeModal);
  doneBtn?.addEventListener("click", closeModal);

  modal?.addEventListener("click", (e) => {
    if (e.target === modal) closeModal();
  });

  const resetBtn = document.getElementById("resetBtn");
  if (resetBtn) {
    resetBtn.addEventListener("click", () => {
      localStorage.removeItem(STORAGE_KEY);
      prefs = defaultPrefs();
      if (nameSelect) nameSelect.value = prefs.nameStyle;
      syncTranslitSuboptionsUI();
      document.querySelectorAll("#slotControls select").forEach((select) => {
        select.value = prefs.overrides[select.dataset.slot];
      });
      renderBook();
      scrollToHashTarget();
    });
  }
}

function getNameEntry(key) {
  const map = namesData?.names || {};
  if (map[key]) return map[key];

  if (!namesByLower) {
    namesByLower = new Map();
    for (const [k, v] of Object.entries(map)) {
      namesByLower.set(k.toLowerCase(), v);
    }
  }
  return namesByLower.get(String(key).toLowerCase());
}

function pickStyleValue(entry, style) {
  if (!entry || typeof entry !== "object") return null;
  if (isUsableVariant(entry[style])) return entry[style];
  if (style === "hyper_transliterated" && isUsableVariant(entry.hyper)) return entry.hyper;
  if (style === "hyper" && isUsableVariant(entry.hyper_transliterated)) return entry.hyper_transliterated;
  return null;
}

function resolveName(key) {
  const parsed = parseNameKey(key);
  const style = prefs.nameStyle || "transliterated";
  const isTranslit = TRANSLIT_STYLES.has(style);

  if (!isTranslit) {
    const entry = getNameEntry(parsed.raw);
    if (!entry) return parsed.base || "(blank)";
    const val = pickStyleValue(entry, style);
    return val || parsed.base || "(blank)";
  }

  let lookupKey = parsed.raw;
  if (prefs.spellingConsistency === "consistent") {
    if (parsed.base.toLowerCase() === "jesus") {
      lookupKey = "Joshua";
    } else if (parsed.hasAsterisk) {
      lookupKey = parsed.base;
    } else if (parsed.hasNumberSuffix && !getNameEntry(parsed.raw)) {
      lookupKey = parsed.base;
    }
  }

  const entry = getNameEntry(lookupKey) || getNameEntry(parsed.raw);
  if (!entry) return parsed.base || "(blank)";

  if (prefs.yahuPrefix === "yahu") {
    const yahuVal = (style === "hyper" || style === "hyper_transliterated")
      ? (entry.hyper_yahu_cons ?? entry.hyper_transliterated_yahu_cons)
      : entry.transliterated_yahu_cons;
    if (isUsableVariant(yahuVal)) return yahuVal;
  }

  const val = pickStyleValue(entry, style);
  if (val) return val;

  if (parsed.hasNumberSuffix) {
    const baseEntry = getNameEntry(parsed.base);
    const baseVal = pickStyleValue(baseEntry, style);
    if (baseVal) return baseVal;
  }
  return parsed.base || "(blank)";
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

function getFootnoteParts(fnId) {
  const raw = bookData?.footnotes?.[fnId] ?? bookData?.notes?.[fnId];
  if (!raw) return null;

  if (typeof raw === "string") {
    return [raw];
  }
  if (Array.isArray(raw)) {
    return raw;
  }
  if (typeof raw === "object") {
    if (Array.isArray(raw[prefs.nameStyle])) return raw[prefs.nameStyle];
    if (Array.isArray(raw.default)) return raw.default;
    const html = raw.html || raw.text;
    if (typeof html === "string") return [html];
  }
  return null;
}

function appendSanitizedHtmlFragment(container, htmlStr) {
  const doc = new DOMParser().parseFromString(`<span>${htmlStr}</span>`, "text/html");
  const wrapper = doc.body.firstElementChild;
  if (!wrapper) return;

  wrapper.querySelectorAll("script, style, iframe, object, embed").forEach((el) => el.remove());
  wrapper.querySelectorAll("*").forEach((el) => {
    for (const attr of [...el.attributes]) {
      const attrName = attr.name.toLowerCase();
      const val = String(attr.value || "").trim().toLowerCase();
      if (
        attrName.startsWith("on") ||
        (attrName === "href" && (val.startsWith("javascript:") || val.startsWith("data:")))
      ) {
        el.removeAttribute(attr.name);
      }
    }
  });

  for (const node of [...wrapper.childNodes]) {
    container.appendChild(document.importNode(node, true));
  }
}

function appendFootnoteBody(li, fnId) {
  const parts = getFootnoteParts(fnId);
  if (!parts || parts.length === 0) {
    li.append(" (Note text not yet exported in JSON) ");
    return;
  }

  const bodySpan = document.createElement("span");
  bodySpan.className = "fn-body";
  renderParts(parts, bodySpan, { count: 0 });
  li.append(" ", bodySpan, " ");
}

function renderParts(parts, container, fnState) {
  for (const part of parts || []) {
    if (part == null) continue;

    if (typeof part === "string") {
      if (part.includes("<a ") || part.includes("</a>") || part.includes("<span")) {
        appendSanitizedHtmlFragment(container, part);
      } else {
        container.appendChild(document.createTextNode(part));
      }
      continue;
    }

    if (typeof part !== "object") continue;

    if (part.when_style_not && part.when_style_not === prefs.nameStyle) {
      continue;
    }
    if (Array.isArray(part.parts)) {
      renderParts(part.parts, container, fnState);
      continue;
    }
    if (typeof part.html === "string") {
      appendSanitizedHtmlFragment(container, part.html);
      continue;
    }

    if (part.c_marker !== undefined) {
      fnState.count = 0;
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
      span.textContent = toSuperscript(part.v);
      container.appendChild(span);
      continue;
    }
    if (part.fn) {
      const letter = FN_ALPHABET[fnState.count % FN_ALPHABET.length];
      fnState.count += 1;
      const a = document.createElement("a");
      a.className = "fn";
      a.href = `#fn-${part.fn}`;
      a.id = `ref-${part.fn}`;
      a.textContent = letter;
      container.appendChild(a);
      continue;
    }
    if (part.name) {
      const span = document.createElement("span");
      span.textContent = applyCase(resolveName(part.name), part.case);
      const classes = normalizeFmtList(part.fmt);
      if (part.case === "upper") classes.push("allcaps");
      if (prefs.nameStyle !== (namesData.defaultStyle || "transliterated")) {
        classes.push("swapped");
      }
      if (classes.length) span.classList.add(...classes);

      if (part.note) {
        const a = document.createElement("a");
        a.href = `BulletNotes.html#${encodeURIComponent(part.note)}`;
        a.textContent = "•";
        container.append(a, span);
      } else {
        container.appendChild(span);
      }
      continue;
    }
    if (part.note) {
      const a = document.createElement("a");
      a.href = `BulletNotes.html#${encodeURIComponent(part.note)}`;
      a.textContent = "•";
      container.appendChild(a);
      continue;
    }
    if (part.slot) {
      const slotDef = lexicon.slots?.[part.slot];
      const defaultKey = slotDef ? Object.keys(slotDef.options || {})[0] : null;
      const chosenKey = prefs.overrides[part.slot] || defaultKey;
      const span = document.createElement("span");
      span.textContent = applyCase(resolveSlot(part), part.case);
      const classes = normalizeFmtList(part.fmt);
      if (part.case === "upper") classes.push("allcaps");
      if (defaultKey && chosenKey !== defaultKey) {
        classes.push("swapped");
      }
      if (classes.length) span.classList.add(...classes);
      container.appendChild(span);
      continue;
    }
    if (part.fmt !== undefined) {
      if (part.fmt === "br") {
        container.appendChild(document.createElement("br"));
        continue;
      }
      const span = document.createElement("span");
      const classes = normalizeFmtList(part.fmt);
      if (part.case === "upper") classes.push("allcaps");
      if (classes.length) span.classList.add(...classes);
      const text = applyCase(part.text || "", part.case);
      if (text.includes("<")) {
        appendSanitizedHtmlFragment(span, text);
      } else {
        span.textContent = text;
      }
      container.appendChild(span);
    }
  }
}

function renderBook() {
  const reader = document.getElementById("reader");
  if (!reader) return;
  reader.innerHTML = "";

  const bookHeading = document.createElement("h2");
  bookHeading.className = "center";
  if (Array.isArray(bookData?.title_parts) && bookData.title_parts.length) {
    renderParts(bookData.title_parts, bookHeading, { count: 0 });
  } else {
    bookHeading.textContent = bookData?.title || "";
  }
  reader.appendChild(bookHeading);

  const plainBookTitle = (bookData?.title || "").trim().toLowerCase();
  const fnState = { count: 0 };
  let currentChapter = null;
  let skippedDuplicateTitleBlock = false;
  const footnotesByChapter = new Map();

  const collectFootnotes = (parts) => {
    for (const part of parts || []) {
      if (!part || typeof part !== "object") continue;
      if (part.fn) {
        const ch = part.c ?? currentChapter ?? 1;
        if (!footnotesByChapter.has(ch)) footnotesByChapter.set(ch, []);
        const list = footnotesByChapter.get(ch);
        if (!list.includes(part.fn)) list.push(part.fn);
      }
      if (Array.isArray(part.items)) {
        for (const item of part.items) collectFootnotes(item);
      }
    }
  };

  for (const block of bookData?.blocks || []) {
    if (typeof block.c === "number" && block.c !== currentChapter) {
      currentChapter = block.c;
      fnState.count = 0;
    }

    if (block.type === "heading") {
      if (
        !skippedDuplicateTitleBlock &&
        block.tag === "h2" &&
        plainBookTitle &&
        (block.text || "").trim().toLowerCase() === plainBookTitle
      ) {
        skippedDuplicateTitleBlock = true;
        continue;
      }
      const h = document.createElement(block.tag || "h4");
      if (block.id) h.id = block.id;
      if (block.classes) h.className = block.classes.join(" ");
      if (Array.isArray(block.text_parts) && block.text_parts.length) {
        renderParts(block.text_parts, h, { count: 0 });
      } else {
        h.textContent = block.text || "";
      }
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
        collectFootnotes(itemParts);
        const li = document.createElement("li");
        renderParts(itemParts, li, fnState);
        listEl.appendChild(li);
      }
      reader.appendChild(listEl);
      continue;
    }

    collectFootnotes(block.parts);
    const el = document.createElement(block.type === "blockquote" ? "blockquote" : "p");
    if (block.classes) el.className = block.classes.join(" ");
    renderParts(block.parts, el, fnState);
    reader.appendChild(el);
  }

  if (footnotesByChapter.size > 0) {
    const notesSec = document.createElement("section");
    notesSec.className = "notes-section";

    const h2 = document.createElement("h2");
    h2.textContent = "Notes";
    notesSec.appendChild(h2);

    const chapters = [...footnotesByChapter.keys()].sort((a, b) => a - b);
    for (const ch of chapters) {
      const label = document.createElement("p");
      label.className = "fn-chapter-label";
      label.textContent = `Chapter ${ch}`;
      notesSec.appendChild(label);

      const ol = document.createElement("ol");
      ol.className = "footnotes";

      for (const fnId of footnotesByChapter.get(ch)) {
        const li = document.createElement("li");
        li.id = `fn-${fnId}`;

        const refBold = document.createElement("b");
        refBold.textContent = fnId.replace("-", ":");
        li.appendChild(refBold);

        appendFootnoteBody(li, fnId);

        const backLink = document.createElement("a");
        backLink.className = "fn-back";
        backLink.href = `#ref-${fnId}`;
        backLink.textContent = "↩";
        li.appendChild(backLink);

        ol.appendChild(li);
      }

      notesSec.appendChild(ol);
    }

    reader.appendChild(notesSec);
  }
}

init();const STORAGE_KEY = "bibleV3Prefs";

const BOOKS = [
  { code: "GEN", title: "Genesis", chapters: 50 },
  { code: "EXO", title: "Exodus", chapters: 40 },
  { code: "LEV", title: "Leviticus", chapters: 27 },
  { code: "NUM", title: "Numbers", chapters: 36 },
  { code: "DEU", title: "Deuteronomy", chapters: 34 },
  { code: "JOS", title: "Joshua", chapters: 24 },
  { code: "JDG", title: "Judges", chapters: 21 },
  { code: "RUT", title: "Ruth", chapters: 4 },
  { code: "1SA", title: "1 Samuel", chapters: 31 },
  { code: "2SA", title: "2 Samuel", chapters: 24 },
  { code: "1KI", title: "1 Kings", chapters: 22 },
  { code: "2KI", title: "2 Kings", chapters: 25 },
  { code: "1CH", title: "1 Chronicles", chapters: 29 },
  { code: "2CH", title: "2 Chronicles", chapters: 36 },
  { code: "EZR", title: "Ezra", chapters: 10 },
  { code: "NEH", title: "Nehemiah", chapters: 13 },
  { code: "EST", title: "Esther", chapters: 10 },
  { code: "JOB", title: "Job", chapters: 42 },
  { code: "PSA", title: "Psalms", chapters: 150 },
  { code: "PRO", title: "Proverbs", chapters: 31 },
  { code: "ECC", title: "Ecclesiastes", chapters: 12 },
  { code: "SNG", title: "Song of Solomon", chapters: 8 },
  { code: "ISA", title: "Isaiah", chapters: 66 },
  { code: "JER", title: "Jeremiah", chapters: 52 },
  { code: "LAM", title: "Lamentations", chapters: 5 },
  { code: "EZK", title: "Ezekiel", chapters: 48 },
  { code: "DAN", title: "Daniel", chapters: 12 },
  { code: "HOS", title: "Hosea", chapters: 14 },
  { code: "JOL", title: "Joel", chapters: 3 },
  { code: "AMO", title: "Amos", chapters: 9 },
  { code: "OBA", title: "Obadiah", chapters: 1 },
  { code: "JON", title: "Jonah", chapters: 4 },
  { code: "MIC", title: "Micah", chapters: 7 },
  { code: "NAM", title: "Nahum", chapters: 3 },
  { code: "HAB", title: "Habakkuk", chapters: 3 },
  { code: "ZEP", title: "Zephaniah", chapters: 3 },
  { code: "HAG", title: "Haggai", chapters: 2 },
  { code: "ZEC", title: "Zechariah", chapters: 14 },
  { code: "MAL", title: "Malachi", chapters: 4 },
  { code: "MAT", title: "Matthew", chapters: 28 },
  { code: "MRK", title: "Mark", chapters: 16 },
  { code: "LUK", title: "Luke", chapters: 24 },
  { code: "JHN", title: "John", chapters: 21 },
  { code: "ACT", title: "Acts", chapters: 28 },
  { code: "ROM", title: "Romans", chapters: 16 },
  { code: "1CO", title: "1 Corinthians", chapters: 16 },
  { code: "2CO", title: "2 Corinthians", chapters: 13 },
  { code: "GAL", title: "Galatians", chapters: 6 },
  { code: "EPH", title: "Ephesians", chapters: 6 },
  { code: "PHP", title: "Philippians", chapters: 4 },
  { code: "COL", title: "Colossians", chapters: 4 },
  { code: "1TH", title: "1 Thessalonians", chapters: 5 },
  { code: "2TH", title: "2 Thessalonians", chapters: 3 },
  { code: "1TI", title: "1 Timothy", chapters: 6 },
  { code: "2TI", title: "2 Timothy", chapters: 4 },
  { code: "TIT", title: "Titus", chapters: 3 },
  { code: "PHM", title: "Philemon", chapters: 1 },
  { code: "HEB", title: "Hebrews", chapters: 13 },
  { code: "JAS", title: "James", chapters: 5 },
  { code: "1PE", title: "1 Peter", chapters: 5 },
  { code: "2PE", title: "2 Peter", chapters: 3 },
  { code: "1JN", title: "1 John", chapters: 5 },
  { code: "2JN", title: "2 John", chapters: 1 },
  { code: "3JN", title: "3 John", chapters: 1 },
  { code: "JUD", title: "Jude", chapters: 1 },
  { code: "REV", title: "Revelation", chapters: 22 }
];

const TRANSLIT_STYLES = new Set(["transliterated", "hyper", "hyper_transliterated"]);

let lexicon = null;
let namesData = null;
let namesByLower = null;
let bookData = null;
let prefs = null;
let uiWired = false;

const SUPERSCRIPT_MAP = {
  "0": "⁰", "1": "¹", "2": "²", "3": "³", "4": "⁴",
  "5": "⁵", "6": "⁶", "7": "⁷", "8": "⁸", "9": "⁹",
};
const FN_ALPHABET = "abcdefghijklmnopqrstuvwxyz";

function toSuperscript(value) {
  return String(value).replace(/\d/g, (d) => SUPERSCRIPT_MAP[d] || d) + "\u2060";
}

function normalizeFmtList(fmt) {
  if (Array.isArray(fmt)) {
    return fmt
      .flatMap((f) => String(f || "").split(/[\s,]+/))
      .map((f) => f.trim())
      .filter(Boolean);
  }
  if (typeof fmt === "string" && fmt.trim()) {
    return fmt
      .split(/[\s,]+/)
      .map((f) => f.trim())
      .filter(Boolean);
  }
  return [];
}

function applyCase(text, caseMode) {
  if (caseMode === "upper") return String(text).toUpperCase();
  return String(text);
}

function getBookCode() {
  const params = new URLSearchParams(window.location.search);
  return (params.get("book") || "MAT").toUpperCase();
}

function isUsableVariant(val) {
  if (typeof val !== "string") return false;
  const trimmed = val.trim();
  return trimmed !== "" && trimmed.toLowerCase() !== "(blank)";
}

function parseNameKey(key) {
  const raw = String(key ?? "").trim();
  const asteriskIdx = raw.indexOf("*");
  const withoutAsterisk = asteriskIdx === -1 ? raw : raw.slice(0, asteriskIdx);
  const match = withoutAsterisk.match(/^(.*?)(\d+)$/);
  if (!match) {
    return {
      raw,
      base: withoutAsterisk,
      variantNum: null,
      hasNumberSuffix: false,
      hasAsterisk: asteriskIdx !== -1
    };
  }
  return {
    raw,
    base: match[1],
    variantNum: Number(match[2]),
    hasNumberSuffix: true,
    hasAsterisk: asteriskIdx !== -1
  };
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
    namesByLower = null;

    prefs = loadPrefs();
    if (!uiWired) {
      wireControls();
      window.addEventListener("hashchange", scrollToHashTarget);
      uiWired = true;
    }

    try {
      await loadBook(getBookCode());
    } catch (err) {
      console.error(err);
      showError(err.message || "Failed to load book.");
    }
  } catch (err) {
    console.error(err);
    showError(err.message || "Failed to initialize reader.");
  }
}

function populateBookSelect(activeCode) {
  const select = document.getElementById("book-select");
  if (!select) return;
  select.innerHTML = "";

  const placeholder = document.createElement("option");
  placeholder.value = "";
  placeholder.textContent = "Select a book...";
  placeholder.disabled = true;
  select.appendChild(placeholder);

  for (const b of BOOKS) {
    const opt = document.createElement("option");
    opt.value = b.code;
    opt.textContent = b.title;
    if (b.code === activeCode) opt.selected = true;
    select.appendChild(opt);
  }
}

function getChapterNumbers(data, fallbackCount) {
  const found = new Set();

  const scanParts = (parts) => {
    for (const p of parts || []) {
      if (p && typeof p === "object") {
        if (typeof p.c_marker === "number") found.add(p.c_marker);
        if (typeof p.c === "number") found.add(p.c);
      }
    }
  };

  for (const block of data?.blocks || []) {
    if (typeof block.c === "number") found.add(block.c);
    scanParts(block.parts);
    scanParts(block.text_parts);
    for (const item of block.items || []) scanParts(item);
  }

  if (found.size > 0) {
    return [...found].sort((a, b) => a - b);
  }
  return Array.from({ length: fallbackCount || 1 }, (_, i) => i + 1);
}

function populateChapterSelect(bookCode, data) {
  const select = document.getElementById("chapter-select");
  if (!select) return;
  select.innerHTML = "";

  const placeholder = document.createElement("option");
  placeholder.value = "";
  placeholder.textContent = "Select a chapter...";
  placeholder.disabled = true;
  placeholder.selected = true;
  select.appendChild(placeholder);

  const meta = BOOKS.find((b) => b.code === bookCode);
  const chapters = getChapterNumbers(data, meta?.chapters || 1);

  for (const ch of chapters) {
    const opt = document.createElement("option");
    opt.value = `chapter${ch}`;
    opt.textContent = String(ch);
    select.appendChild(opt);
  }

  const hash = window.location.hash.replace(/^#/, "");
  if (hash && [...select.options].some((o) => o.value === hash)) {
    select.value = hash;
  }
}

async function loadBook(bookCode) {
  const code = (bookCode || "MAT").toUpperCase();
  populateBookSelect(code);

  const res = await fetch(`data/books/${code}.json`);
  if (!res.ok) {
    bookData = null;
    const meta = BOOKS.find((b) => b.code === code);
    const label = meta?.title || code;
    document.title = `${label} — Open Roots Bible`;
    populateChapterSelect(code, null);
    showError(`data/books/${code}.json isn't available yet (status ${res.status}).`);
    return;
  }

  bookData = await res.json();
  const title = bookData.title || BOOKS.find((b) => b.code === code)?.title || code;
  document.title = `${title} — Open Roots Bible`;

  populateChapterSelect(code, bookData);
  renderBook();
  scrollToHashTarget();
}

function scrollToHashTarget() {
  const rawHash = window.location.hash.replace(/^#/, "");
  if (!rawHash) return;

  const id = decodeURIComponent(rawHash);
  const target = document.getElementById(id) || document.getElementById(`c${id}`);
  if (target) {
    target.scrollIntoView({ behavior: "auto", block: "start" });
  }
}

function showError(message) {
  const reader = document.getElementById("reader");
  if (reader) {
    reader.innerHTML = `<p class="error">${message}</p>`;
  }
}

function defaultPrefs() {
  const overrides = {};
  for (const [slotKey, slotDef] of Object.entries(lexicon.slots || {})) {
    const optionKeys = Object.keys(slotDef.options || {});
    if (optionKeys.length) overrides[slotKey] = optionKeys[0];
  }
  return {
    nameStyle: namesData.defaultStyle || "transliterated",
    spellingConsistency: "consistent",
    yahuPrefix: "yeho",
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
        spellingConsistency:
          saved.spellingConsistency === "varying" ? "varying" : defaults.spellingConsistency,
        yahuPrefix:
          saved.yahuPrefix === "yahu" || saved.yahuPrefix === "yeho"
            ? saved.yahuPrefix
            : defaults.yahuPrefix,
        overrides: { ...defaults.overrides, ...(saved.overrides || {}) }
      };
    }
  } catch (_) {}
  return defaults;
}

function savePrefs() {
  localStorage.setItem(STORAGE_KEY, JSON.stringify(prefs));
}

function ensureTranslitSuboptionsUI(nameSelect) {
  let container = document.getElementById("translitOptions");
  if (container) return container;

  const modal = document.getElementById("settingsModal");
  const anchor =
    nameSelect?.closest(".slot-row, .setting-row, .settings-row, p, div") ||
    nameSelect?.parentElement;
  if (!modal && !anchor) return null;

  container = document.createElement("div");
  container.id = "translitOptions";
  container.className = "translit-suboptions";
  container.style.marginLeft = "1.25rem";
  container.style.paddingLeft = "0.75rem";
  container.style.borderLeft = "2px solid currentColor";

  const consistencyRow = document.createElement("div");
  consistencyRow.className = "slot-row";
  const consistencyLabel = document.createElement("label");
  consistencyLabel.htmlFor = "spellingConsistencySelect";
  consistencyLabel.textContent = "Spelling variation";
  const consistencySelect = document.createElement("select");
  consistencySelect.id = "spellingConsistencySelect";
  for (const [val, text] of [
    ["consistent", "Keep spelling of names consistent"],
    ["varying", "Show when spelling varies in the text"]
  ]) {
    const opt = document.createElement("option");
    opt.value = val;
    opt.textContent = text;
    consistencySelect.appendChild(opt);
  }
  consistencyRow.append(consistencyLabel, consistencySelect);

  const yahuRow = document.createElement("div");
  yahuRow.className = "slot-row";
  const yahuLabel = document.createElement("label");
  yahuLabel.htmlFor = "yahuPrefixSelect";
  yahuLabel.textContent = "Yahu- prefix";
  const yahuSelect = document.createElement("select");
  yahuSelect.id = "yahuPrefixSelect";
  for (const [val, text] of [
    ["yahu", "Keep words starting with Yahu- consistent"],
    ["yeho", "Follow Hebrew spelling (usually Yeho-)"]
  ]) {
    const opt = document.createElement("option");
    opt.value = val;
    opt.textContent = text;
    yahuSelect.appendChild(opt);
  }
  yahuRow.append(yahuLabel, yahuSelect);

  container.append(consistencyRow, yahuRow);

  if (anchor?.parentElement) {
    anchor.insertAdjacentElement("afterend", container);
  } else {
    modal.appendChild(container);
  }

  return container;
}

function syncTranslitSuboptionsUI() {
  const show = TRANSLIT_STYLES.has(prefs.nameStyle);
  const container = document.getElementById("translitOptions");
  if (container) {
    container.hidden = !show;
    container.style.display = show ? "" : "none";
  }

  const consistencySelect = document.getElementById("spellingConsistencySelect");
  if (consistencySelect) consistencySelect.value = prefs.spellingConsistency;

  const yahuSelect = document.getElementById("yahuPrefixSelect");
  if (yahuSelect) yahuSelect.value = prefs.yahuPrefix;
}

function wireControls() {
  const bookSelect = document.getElementById("book-select");
  if (bookSelect) {
    bookSelect.addEventListener("change", async (e) => {
      const nextCode = e.target.value;
      if (!nextCode) return;
      const url = new URL(window.location.href);
      url.searchParams.set("book", nextCode);
      url.hash = "";
      history.replaceState({}, "", url);
      try {
        await loadBook(nextCode);
      } catch (err) {
        showError(err.message || "Failed to load book.");
      }
    });
  }

  const chapterSelect = document.getElementById("chapter-select");
  if (chapterSelect) {
    chapterSelect.addEventListener("change", (e) => {
      if (!e.target.value) return;
      window.location.hash = e.target.value;
    });
  }

  const nameSelect = document.getElementById("nameStyleSelect");
  ensureTranslitSuboptionsUI(nameSelect);

  if (nameSelect) {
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
      syncTranslitSuboptionsUI();
      renderBook();
      scrollToHashTarget();
    });
  }

  const consistencySelect = document.getElementById("spellingConsistencySelect");
  if (consistencySelect) {
    consistencySelect.value = prefs.spellingConsistency;
    consistencySelect.addEventListener("change", (e) => {
      prefs.spellingConsistency = e.target.value;
      savePrefs();
      renderBook();
      scrollToHashTarget();
    });
  }

  const yahuSelect = document.getElementById("yahuPrefixSelect");
  if (yahuSelect) {
    yahuSelect.value = prefs.yahuPrefix;
    yahuSelect.addEventListener("change", (e) => {
      prefs.yahuPrefix = e.target.value;
      savePrefs();
      renderBook();
      scrollToHashTarget();
    });
  }

  syncTranslitSuboptionsUI();

  const slotControls = document.getElementById("slotControls");
  if (slotControls) {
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
        scrollToHashTarget();
      });

      row.append(label, select);
      slotControls.appendChild(row);
    }
  }

  const modal = document.getElementById("settingsModal");
  const openBtn = document.getElementById("openSettingsBtn");
  const closeBtn = document.getElementById("closeSettingsBtn");
  const doneBtn = document.getElementById("doneSettingsBtn");

  const closeModal = () => {
    if (modal?.open) modal.close();
    scrollToHashTarget();
  };

  openBtn?.addEventListener("click", () => {
    syncTranslitSuboptionsUI();
    if (modal && typeof modal.showModal === "function") {
      modal.showModal();
    }
  });

  closeBtn?.addEventListener("click", closeModal);
  doneBtn?.addEventListener("click", closeModal);

  modal?.addEventListener("click", (e) => {
    if (e.target === modal) closeModal();
  });

  const resetBtn = document.getElementById("resetBtn");
  if (resetBtn) {
    resetBtn.addEventListener("click", () => {
      localStorage.removeItem(STORAGE_KEY);
      prefs = defaultPrefs();
      if (nameSelect) nameSelect.value = prefs.nameStyle;
      syncTranslitSuboptionsUI();
      document.querySelectorAll("#slotControls select").forEach((select) => {
        select.value = prefs.overrides[select.dataset.slot];
      });
      renderBook();
      scrollToHashTarget();
    });
  }
}

function getNameEntry(key) {
  const map = namesData?.names || {};
  if (map[key]) return map[key];

  if (!namesByLower) {
    namesByLower = new Map();
    for (const [k, v] of Object.entries(map)) {
      namesByLower.set(k.toLowerCase(), v);
    }
  }
  return namesByLower.get(String(key).toLowerCase());
}

function pickStyleValue(entry, style) {
  if (!entry || typeof entry !== "object") return null;
  if (isUsableVariant(entry[style])) return entry[style];
  if (style === "hyper_transliterated" && isUsableVariant(entry.hyper)) return entry.hyper;
  if (style === "hyper" && isUsableVariant(entry.hyper_transliterated)) return entry.hyper_transliterated;
  return null;
}

function resolveName(key) {
  const parsed = parseNameKey(key);
  const style = prefs.nameStyle || "transliterated";
  const isTranslit = TRANSLIT_STYLES.has(style);

  if (!isTranslit) {
    const entry = getNameEntry(parsed.raw);
    if (!entry) return parsed.base || "(blank)";
    const val = pickStyleValue(entry, style);
    return val || parsed.base || "(blank)";
  }

  let lookupKey = parsed.raw;
  if (prefs.spellingConsistency === "consistent") {
    if (parsed.base.toLowerCase() === "jesus") {
      lookupKey = "Joshua";
    } else if (parsed.hasAsterisk) {
      lookupKey = parsed.base;
    } else if (parsed.hasNumberSuffix && !getNameEntry(parsed.raw)) {
      lookupKey = parsed.base;
    }
  }

  const entry = getNameEntry(lookupKey) || getNameEntry(parsed.raw);
  if (!entry) return parsed.base || "(blank)";

  if (prefs.yahuPrefix === "yahu") {
    const yahuVal = (style === "hyper" || style === "hyper_transliterated")
      ? (entry.hyper_yahu_cons ?? entry.hyper_transliterated_yahu_cons)
      : entry.transliterated_yahu_cons;
    if (isUsableVariant(yahuVal)) return yahuVal;
  }

  const val = pickStyleValue(entry, style);
  if (val) return val;

  if (parsed.hasNumberSuffix) {
    const baseEntry = getNameEntry(parsed.base);
    const baseVal = pickStyleValue(baseEntry, style);
    if (baseVal) return baseVal;
  }
  return parsed.base || "(blank)";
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

function getFootnoteParts(fnId) {
  const raw = bookData?.footnotes?.[fnId] ?? bookData?.notes?.[fnId];
  if (!raw) return null;

  if (typeof raw === "string") {
    return [raw];
  }
  if (Array.isArray(raw)) {
    return raw;
  }
  if (typeof raw === "object") {
    if (Array.isArray(raw[prefs.nameStyle])) return raw[prefs.nameStyle];
    if (Array.isArray(raw.default)) return raw.default;
    const html = raw.html || raw.text;
    if (typeof html === "string") return [html];
  }
  return null;
}

function appendSanitizedHtmlFragment(container, htmlStr) {
  const doc = new DOMParser().parseFromString(`<span>${htmlStr}</span>`, "text/html");
  const wrapper = doc.body.firstElementChild;
  if (!wrapper) return;

  wrapper.querySelectorAll("script, style, iframe, object, embed").forEach((el) => el.remove());
  wrapper.querySelectorAll("*").forEach((el) => {
    for (const attr of [...el.attributes]) {
      const attrName = attr.name.toLowerCase();
      const val = String(attr.value || "").trim().toLowerCase();
      if (
        attrName.startsWith("on") ||
        (attrName === "href" && (val.startsWith("javascript:") || val.startsWith("data:")))
      ) {
        el.removeAttribute(attr.name);
      }
    }
  });

  for (const node of [...wrapper.childNodes]) {
    container.appendChild(document.importNode(node, true));
  }
}

function appendFootnoteBody(li, fnId) {
  const parts = getFootnoteParts(fnId);
  if (!parts || parts.length === 0) {
    li.append(" (Note text not yet exported in JSON) ");
    return;
  }

  const bodySpan = document.createElement("span");
  bodySpan.className = "fn-body";
  renderParts(parts, bodySpan, { count: 0 });
  li.append(" ", bodySpan, " ");
}

function renderParts(parts, container, fnState) {
  for (const part of parts || []) {
    if (part == null) continue;

    if (typeof part === "string") {
      if (part.includes("<a ") || part.includes("</a>") || part.includes("<span")) {
        appendSanitizedHtmlFragment(container, part);
      } else {
        container.appendChild(document.createTextNode(part));
      }
      continue;
    }

    if (typeof part !== "object") continue;

    if (part.when_style_not && part.when_style_not === prefs.nameStyle) {
      continue;
    }
    if (Array.isArray(part.parts)) {
      renderParts(part.parts, container, fnState);
      continue;
    }
    if (typeof part.html === "string") {
      appendSanitizedHtmlFragment(container, part.html);
      continue;
    }

    if (part.c_marker !== undefined) {
      fnState.count = 0;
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
      span.textContent = toSuperscript(part.v);
      container.appendChild(span);
      continue;
    }
    if (part.fn) {
      const letter = FN_ALPHABET[fnState.count % FN_ALPHABET.length];
      fnState.count += 1;
      const a = document.createElement("a");
      a.className = "fn";
      a.href = `#fn-${part.fn}`;
      a.id = `ref-${part.fn}`;
      a.textContent = letter;
      container.appendChild(a);
      continue;
    }
    if (part.name) {
      const span = document.createElement("span");
      span.textContent = applyCase(resolveName(part.name), part.case);
      const classes = normalizeFmtList(part.fmt);
      if (part.case === "upper") classes.push("allcaps");
      if (prefs.nameStyle !== (namesData.defaultStyle || "transliterated")) {
        classes.push("swapped");
      }
      if (classes.length) span.classList.add(...classes);

      if (part.note) {
        const a = document.createElement("a");
        a.href = `BulletNotes.html#${encodeURIComponent(part.note)}`;
        a.textContent = "•";
        container.append(a, span);
      } else {
        container.appendChild(span);
      }
      continue;
    }
    if (part.note) {
      const a = document.createElement("a");
      a.href = `BulletNotes.html#${encodeURIComponent(part.note)}`;
      a.textContent = "•";
      container.appendChild(a);
      continue;
    }
    if (part.slot) {
      const slotDef = lexicon.slots?.[part.slot];
      const defaultKey = slotDef ? Object.keys(slotDef.options || {})[0] : null;
      const chosenKey = prefs.overrides[part.slot] || defaultKey;
      const span = document.createElement("span");
      span.textContent = applyCase(resolveSlot(part), part.case);
      const classes = normalizeFmtList(part.fmt);
      if (part.case === "upper") classes.push("allcaps");
      if (defaultKey && chosenKey !== defaultKey) {
        classes.push("swapped");
      }
      if (classes.length) span.classList.add(...classes);
      container.appendChild(span);
      continue;
    }
    if (part.fmt !== undefined) {
      if (part.fmt === "br") {
        container.appendChild(document.createElement("br"));
        continue;
      }
      const span = document.createElement("span");
      const classes = normalizeFmtList(part.fmt);
      if (part.case === "upper") classes.push("allcaps");
      if (classes.length) span.classList.add(...classes);
      const text = applyCase(part.text || "", part.case);
      if (text.includes("<")) {
        appendSanitizedHtmlFragment(span, text);
      } else {
        span.textContent = text;
      }
      container.appendChild(span);
    }
  }
}

function renderBook() {
  const reader = document.getElementById("reader");
  if (!reader) return;
  reader.innerHTML = "";

  const bookHeading = document.createElement("h2");
  bookHeading.className = "center";
  if (Array.isArray(bookData?.title_parts) && bookData.title_parts.length) {
    renderParts(bookData.title_parts, bookHeading, { count: 0 });
  } else {
    bookHeading.textContent = bookData?.title || "";
  }
  reader.appendChild(bookHeading);

  const plainBookTitle = (bookData?.title || "").trim().toLowerCase();
  const fnState = { count: 0 };
  let currentChapter = null;
  let skippedDuplicateTitleBlock = false;
  const footnotesByChapter = new Map();

  const collectFootnotes = (parts) => {
    for (const part of parts || []) {
      if (!part || typeof part !== "object") continue;
      if (part.fn) {
        const ch = part.c ?? currentChapter ?? 1;
        if (!footnotesByChapter.has(ch)) footnotesByChapter.set(ch, []);
        const list = footnotesByChapter.get(ch);
        if (!list.includes(part.fn)) list.push(part.fn);
      }
      if (Array.isArray(part.items)) {
        for (const item of part.items) collectFootnotes(item);
      }
    }
  };

  for (const block of bookData?.blocks || []) {
    if (typeof block.c === "number" && block.c !== currentChapter) {
      currentChapter = block.c;
      fnState.count = 0;
    }

    if (block.type === "heading") {
      if (
        !skippedDuplicateTitleBlock &&
        block.tag === "h2" &&
        plainBookTitle &&
        (block.text || "").trim().toLowerCase() === plainBookTitle
      ) {
        skippedDuplicateTitleBlock = true;
        continue;
      }
      const h = document.createElement(block.tag || "h4");
      if (block.id) h.id = block.id;
      if (block.classes) h.className = block.classes.join(" ");
      if (Array.isArray(block.text_parts) && block.text_parts.length) {
        renderParts(block.text_parts, h, { count: 0 });
      } else {
        h.textContent = block.text || "";
      }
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
        collectFootnotes(itemParts);
        const li = document.createElement("li");
        renderParts(itemParts, li, fnState);
        listEl.appendChild(li);
      }
      reader.appendChild(listEl);
      continue;
    }

    collectFootnotes(block.parts);
    const el = document.createElement(block.type === "blockquote" ? "blockquote" : "p");
    if (block.classes) el.className = block.classes.join(" ");
    renderParts(block.parts, el, fnState);
    reader.appendChild(el);
  }

  if (footnotesByChapter.size > 0) {
    const notesSec = document.createElement("section");
    notesSec.className = "notes-section";

    const h2 = document.createElement("h2");
    h2.textContent = "Notes";
    notesSec.appendChild(h2);

    const chapters = [...footnotesByChapter.keys()].sort((a, b) => a - b);
    for (const ch of chapters) {
      const label = document.createElement("p");
      label.className = "fn-chapter-label";
      label.textContent = `Chapter ${ch}`;
      notesSec.appendChild(label);

      const ol = document.createElement("ol");
      ol.className = "footnotes";

      for (const fnId of footnotesByChapter.get(ch)) {
        const li = document.createElement("li");
        li.id = `fn-${fnId}`;

        const refBold = document.createElement("b");
        refBold.textContent = fnId.replace("-", ":");
        li.appendChild(refBold);

        appendFootnoteBody(li, fnId);

        const backLink = document.createElement("a");
        backLink.className = "fn-back";
        backLink.href = `#ref-${fnId}`;
        backLink.textContent = "↩";
        li.appendChild(backLink);

        ol.appendChild(li);
      }

      notesSec.appendChild(ol);
    }

    reader.appendChild(notesSec);
  }
}

init();
