const STORAGE_KEY = "bibleV3Prefs";
const TRANSLIT_STYLES = new Set(["transliterated", "hyper", "hyper_transliterated"]);

let lexicon = null;
let namesData = null;
let namesByLower = null;
let notesData = null;
let prefs = null;
let uiWired = false;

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

function defaultPrefs() {
  const overrides = {};
  for (const [slotKey, slotDef] of Object.entries(lexicon?.slots || {})) {
    const optionKeys = Object.keys(slotDef.options || {});
    if (optionKeys.length) overrides[slotKey] = optionKeys[0];
  }
  return {
    nameStyle: namesData?.defaultStyle || "transliterated",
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
        spellingConsistency: saved.spellingConsistency === "varying" ? "varying" : defaults.spellingConsistency,
        yahuPrefix: saved.yahuPrefix === "yahu" || saved.yahuPrefix === "yeho" ? saved.yahuPrefix : defaults.yahuPrefix,
        overrides: { ...defaults.overrides, ...(saved.overrides || {}) }
      };
    }
  } catch (_) {}
  return defaults;
}

function savePrefs() {
  localStorage.setItem(STORAGE_KEY, JSON.stringify(prefs));
}

function getNameEntry(key) {
  const map = namesData?.names || {};
  if (map[key]) return map[key];
  if (!namesByLower) {
    namesByLower = new Map();
    for (const [k, v] of Object.entries(map)) namesByLower.set(k.toLowerCase(), v);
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
    if (!entry) return "(blank)";
    return pickStyleValue(entry, style) || "(blank)";
  }

  let lookupKey = parsed.raw;
  if (prefs.spellingConsistency === "consistent") {
    if (parsed.base.toLowerCase() === "jesus") lookupKey = "Joshua";
    else if (parsed.hasAsterisk) lookupKey = parsed.base;
    else if (parsed.hasNumberSuffix && !getNameEntry(parsed.raw)) lookupKey = parsed.base;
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
  return "(blank)";
}

function resolveSlot(part) {
  const slotDef = lexicon?.slots?.[part.slot];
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

function appendSanitizedHtmlFragment(container, htmlStr) {
  const doc = new DOMParser().parseFromString(`<span>${htmlStr}</span>`, "text/html");
  const wrapper = doc.body.firstElementChild;
  if (!wrapper) return;
  wrapper.querySelectorAll("script, style, iframe, object, embed").forEach((el) => el.remove());
  wrapper.querySelectorAll("*").forEach((el) => {
    for (const attr of [...el.attributes]) {
      const attrName = attr.name.toLowerCase();
      const val = String(attr.value || "").trim().toLowerCase();
      if (attrName.startsWith("on") || (attrName === "href" && (val.startsWith("javascript:") || val.startsWith("data:")))) {
        el.removeAttribute(attr.name);
      }
    }
  });
  for (const node of [...wrapper.childNodes]) {
    container.appendChild(document.importNode(node, true));
  }
}

function applyParagraphRulesToParts(entry, pParts) {
  const rules = entry?.paragraph_rules;
  if (!Array.isArray(rules) || !rules.length) return pParts;

  const style = String(prefs?.nameStyle || "").toLowerCase();
  const activePhrases = [];
  for (const rule of rules) {
    if (!rule || typeof rule !== "object") continue;
    const hideStyles = (rule.hide_styles || []).map((s) => String(s).toLowerCase());
    if (!hideStyles.includes(style)) continue;
    const phrase = rule.remove || rule.contains;
    if (typeof phrase === "string" && phrase.trim()) {
      activePhrases.push(phrase.trim());
    }
  }
  if (!activePhrases.length) return pParts;

  const cloned = (pParts || []).map((part) =>
    typeof part === "object" && part !== null ? { ...part } : part
  );

  for (const phrase of activePhrases) {
    // Build a flat character map across strings and formatted objects (e.g., fqa/it)
    const tokens = [];
    for (let i = 0; i < cloned.length; i++) {
      const part = cloned[i];
      if (typeof part === "string") {
        for (const ch of part) tokens.push({ partIdx: i, kind: "str", ch });
      } else if (part && typeof part === "object" && typeof part.text === "string") {
        for (const ch of part.text) tokens.push({ partIdx: i, kind: "obj", ch });
      } else {
        tokens.push({ partIdx: i, kind: "other", ch: "\u0000" });
      }
    }

    const flat = tokens.map((t) => t.ch).join("");
    const lowerFlat = flat.toLowerCase();
    const lowerPhrase = phrase.toLowerCase();
    let searchFrom = 0;

    while (true) {
      const idx = lowerFlat.indexOf(lowerPhrase, searchFrom);
      if (idx === -1) break;

      let start = idx;
      let end = idx + lowerPhrase.length;

      // Expand to absorb leading/trailing punctuation/separators around the removed phrase
      let before = start - 1;
      while (before >= 0 && /\s/.test(tokens[before].ch)) before--;
      const hasLeadingSep = before >= 0 && /[;,.\u2014\u2013-]/.test(tokens[before].ch);

      let after = end;
      while (after < tokens.length && /\s/.test(tokens[after].ch)) after++;
      const hasTrailingPunct = after < tokens.length && /[;,.\u2014\u2013-]/.test(tokens[after].ch);

      if (hasTrailingPunct) {
        // e.g. "Traditionally James;" -> remove ";" and trailing spaces
        end = after + 1;
        while (end < tokens.length && /[ \t]/.test(tokens[end].ch)) end++;
        // If there was a leading separator right before it, drop that too so we don't leave "foo; "
        if (hasLeadingSep) {
          start = before;
        } else {
          while (start > 0 && /[ \t]/.test(tokens[start - 1].ch)) start--;
        }
      } else if (hasLeadingSep) {
        // e.g. "; Traditionally Mary" -> remove ";" and spaces between them
        start = before;
        while (end < tokens.length && /[ \t]/.test(tokens[end].ch)) end++;
      } else {
        while (end < tokens.length && /[ \t]/.test(tokens[end].ch)) end++;
      }

      for (let t = start; t < end; t++) {
        if (tokens[t].kind !== "other") {
          tokens[t].ch = "";
        }
      }

      searchFrom = end;
    }

    // Write back updated text into each part
    const byPart = new Map();
    for (const tok of tokens) {
      if (tok.kind === "other") continue;
      byPart.set(tok.partIdx, (byPart.get(tok.partIdx) || "") + tok.ch);
    }
    for (let i = 0; i < cloned.length; i++) {
      if (!byPart.has(i)) continue;
      const cleaned = byPart.get(i);
      if (typeof cloned[i] === "string") {
        cloned[i] = cleaned;
      } else if (cloned[i] && typeof cloned[i] === "object") {
        cloned[i].text = cleaned;
      }
    }
  }

  return cloned
    .map((part) => {
      if (typeof part === "string") {
        return part
          .replace(/[ \t]{2,}/g, " ")
          .replace(/\s+([,.;:!?])/g, "$1")
          .replace(/^\s*[,;]\s*/gm, "");
      }
      if (part && typeof part === "object" && typeof part.text === "string") {
        part.text = part.text
          .replace(/[ \t]{2,}/g, " ")
          .replace(/\s+([,.;:!?])/g, "$1")
          .replace(/^\s*[,;]\s*/gm, "");
        if (part.text.trim() === "" && part.fmt !== "br") return null;
        return part;
      }
      return part;
    })
    .filter((part) => part !== null && part !== "");
}

function renderParts(parts, container) {
  for (const part of parts || []) {
    if (part == null) continue;
    if (typeof part === "string") {
      container.appendChild(document.createTextNode(part));
      continue;
    }
    if (typeof part !== "object") continue;
    if (typeof part.html === "string") {
      appendSanitizedHtmlFragment(container, part.html);
      continue;
    }
    if (part.name) {
      const span = document.createElement("span");
      span.textContent = resolveName(part.name);
      const classes = [];
      if (part.fmt) classes.push(part.fmt);
      if (prefs.nameStyle !== (namesData?.defaultStyle || "transliterated")) classes.push("swapped");
      if (classes.length) span.className = classes.join(" ");
      container.appendChild(span);
      continue;
    }
    if (part.note) {
      const a = document.createElement("a");
      a.href = `#${encodeURIComponent(part.note)}`;
      a.textContent = "•";
      container.appendChild(a);
      continue;
    }
    if (part.slot) {
      const slotDef = lexicon?.slots?.[part.slot];
      const defaultKey = slotDef ? Object.keys(slotDef.options || {})[0] : null;
      const chosenKey = prefs.overrides[part.slot] || defaultKey;
      const span = document.createElement("span");
      span.textContent = resolveSlot(part);
      if (defaultKey && chosenKey !== defaultKey) span.className = "swapped";
      container.appendChild(span);
      continue;
    }
    if (part.fmt !== undefined) {
      if (part.fmt === "br") {
        container.appendChild(document.createElement("br"));
        continue;
      }
      const span = document.createElement("span");
      span.className = part.fmt;
      const text = part.text || "";
      if (text.includes("<")) appendSanitizedHtmlFragment(span, text);
      else span.textContent = text;
      container.appendChild(span);
    }
  }
}

function wireControls() {
  const nameSelect = document.getElementById("nameStyleSelect");
  if (nameSelect) {
    nameSelect.innerHTML = "";
    for (const style of namesData?.styles || []) {
      const opt = document.createElement("option");
      opt.value = style.key;
      opt.textContent = style.label;
      nameSelect.appendChild(opt);
    }
    nameSelect.value = prefs.nameStyle;
    nameSelect.addEventListener("change", (e) => {
      prefs.nameStyle = e.target.value;
      savePrefs();
      renderNotes();
    });
  }

  const consistencySelect = document.getElementById("spellingConsistencySelect");
  if (consistencySelect) {
    consistencySelect.value = prefs.spellingConsistency;
    consistencySelect.addEventListener("change", (e) => {
      prefs.spellingConsistency = e.target.value;
      savePrefs();
      renderNotes();
    });
  }

  const yahuSelect = document.getElementById("yahuPrefixSelect");
  if (yahuSelect) {
    yahuSelect.value = prefs.yahuPrefix;
    yahuSelect.addEventListener("change", (e) => {
      prefs.yahuPrefix = e.target.value;
      savePrefs();
      renderNotes();
    });
  }

  const slotControls = document.getElementById("slotControls");
  if (slotControls) {
    slotControls.innerHTML = "";
    for (const [slotKey, slotDef] of Object.entries(lexicon?.slots || {})) {
      const row = document.createElement("div");
      row.className = "slot-row";
      const label = document.createElement("label");
      label.textContent = slotDef.label || slotKey;
      const select = document.createElement("select");
      select.dataset.slot = slotKey;
      for (const [optKey, optVal] of Object.entries(slotDef.options || {})) {
        const opt = document.createElement("option");
        opt.value = optKey;
        opt.textContent = typeof optVal === "string" ? optVal : (optVal.base || optVal.with_one || optKey);
        select.appendChild(opt);
      }
      select.value = prefs.overrides[slotKey] || Object.keys(slotDef.options)[0];
      select.addEventListener("change", (e) => {
        prefs.overrides[slotKey] = e.target.value;
        savePrefs();
        renderNotes();
      });
      row.append(label, select);
      slotControls.appendChild(row);
    }
  }

  const modal = document.getElementById("settingsModal");
  document.getElementById("openSettingsBtn")?.addEventListener("click", () => modal?.showModal?.());
  document.getElementById("closeSettingsBtn")?.addEventListener("click", () => modal?.close?.());
  document.getElementById("doneSettingsBtn")?.addEventListener("click", () => modal?.close?.());
  modal?.addEventListener("click", (e) => { if (e.target === modal) modal.close(); });
}

function renderNotes() {
  const root = document.getElementById("bulletNotesReader");
  if (!root) return;
  root.innerHTML = "";

  for (const entry of notesData?.entries || []) {
    const section = document.createElement("section");
    section.id = entry.id;
    section.className = "bullet-note-entry";

    const heading = document.createElement("p");
    heading.className = "section-break no-indent";
    const strong = document.createElement("b");

    const hasHeadingParts = Array.isArray(entry.heading_parts) && entry.heading_parts.length > 0;
    const headingParts = hasHeadingParts ? entry.heading_parts : entry.title_parts;

    if (hasHeadingParts) {
      const startsWithBullet = headingParts.some(
        (p) => typeof p === "string" && p.trimStart().startsWith("•")
      );
      if (!startsWithBullet) {
        strong.appendChild(document.createTextNode("•"));
      }
    }

    renderParts(headingParts, strong);
    heading.appendChild(strong);
    section.appendChild(heading);

    for (const pParts of entry.paragraphs || []) {
      const filteredParts = applyParagraphRulesToParts(entry, pParts);
      if (!filteredParts.length) continue;
      const p = document.createElement("p");
      p.className = "no-indent";
      renderParts(filteredParts, p);
      section.appendChild(p);
    }

    root.appendChild(section);
  }

  if (window.location.hash) {
    const target = document.getElementById(decodeURIComponent(window.location.hash.slice(1)));
    target?.scrollIntoView({ behavior: "auto", block: "start" });
  }
}

async function init() {
  const [lexRes, namesRes, notesRes] = await Promise.all([
    fetch("data/lexicon.json").catch(() => null),
    fetch("data/names.json").catch(() => null),
    fetch("data/bullet_notes.json")
  ]);
  lexicon = lexRes && lexRes.ok ? await lexRes.json() : { slots: {} };
  namesData = namesRes && namesRes.ok ? await namesRes.json() : { names: {}, styles: [] };
  notesData = await notesRes.json();
  prefs = loadPrefs();
  if (!uiWired) {
    wireControls();
    window.addEventListener("hashchange", renderNotes);
    uiWired = true;
  }
  renderNotes();
}

init().catch((err) => {
  const root = document.getElementById("bulletNotesReader");
  if (root) {
    root.innerHTML = `<p class="center">Could not load bullet notes: ${err.message}</p>`;
  }
});
