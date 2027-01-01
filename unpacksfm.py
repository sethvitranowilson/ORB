import argparse
import json
import re
from pathlib import Path
from bs4 import BeautifulSoup, NavigableString, Tag

# =====================================================================
# Constants & Configuration
# =====================================================================

SFM_EXTENSIONS = {".usfm", ".sfm", ".txt"}
SUPERSCRIPT_DIGITS = str.maketrans("0123456789", "⁰¹²³⁴⁵⁶⁷⁸⁹")
V1_SCRIPTURE_HREF_TEMPLATE = "{file}#{anchor}"
SCRIPTURE_HREF_TEMPLATE = "index.html?book={code}#{anchor}"

VERSE_ID_RE = re.compile(r"^(\d+)-(\d+)$")
CHAPTER_ID_RE = re.compile(r"^chapter(\d+)$")
HEADING_TAGS = {"h1", "h2", "h3", "h4", "h5", "h6"}
# Exclude h2 so the book title isn't duplicated as both title_parts and a heading block.
BLOCK_TAGS = ["h1", "h3", "h4", "h5", "h6", "p", "ul", "ol", "blockquote"]
ALLOWED_NOTE_TAGS = {"a", "b", "strong", "i", "em", "span", "u", "sub", "sup", "br"}

INLINE_FORMAT_CLASSES = {
    "add", "addpn", "bd", "bdit", "bk", "dc", "em", "fk", "fl", "fp", "fq",
    "fqa", "fr", "ft", "fv", "it", "k", "lik", "lit", "litl", "nd", "ndx",
    "no", "ord", "pn", "png", "pro", "qt", "rb", "rq", "sc", "sig", "sls",
    "sup", "tl", "wj", "youpl",
}
TAG_TO_FORMAT_CLASS = {
    "i": "it",
    "em": "it",
    "b": "bd",
    "strong": "bd",
    "u": "u",
    "sup": "sup",
    "sub": "sub",
}

PARAGRAPH_MARKERS = (
    "pmo", "pmc", "pmr", "pm",
    "pi4", "pi3", "pi2", "pi1", "pi",
    "ph3", "ph2", "ph1", "ph",
    "qm3", "qm2", "qm1", "qm",
    "q5", "q4", "q3", "q2", "q1", "qr", "qc", "qd", "qs", "qa", "q",
    "lim4", "lim3", "lim2", "lim1", "lim",
    "li5", "li4", "li3", "li2", "li1", "li", "lh", "lf",
    "ili2", "ili1", "ili",
    "io4", "io3", "io2", "io1", "iot", "io",
    "is2", "is1", "is",
    "ipi", "ipq", "imq", "ip", "im",
    "iq3", "iq2", "iq1", "iq", "ib",
    "po", "pr", "cls", "mi", "nb", "pc", "m", "p",
)
PARAGRAPH_MARKER_ALT = "|".join(PARAGRAPH_MARKERS)

CHAR_MARKERS = (
    "addpn", "bdit", "fqa", "litl", "liv3", "liv2", "liv1", "liv",
    "add", "bk", "dc", "k", "lit", "nd", "ord", "pn", "png", "qt", "rq",
    "sig", "sls", "tl", "wj", "em", "bd", "it", "no", "sc", "sup", "ndx",
    "rb", "pro", "va", "vp", "ca", "cp", "w", "wg", "wh", "wa",
    "lik", "fq", "fk", "fl", "fw", "fp", "fv", "ft", "xo", "xt", "xk", "xq",
)
CHAR_MARKER_ALT = "|".join(CHAR_MARKERS)

# Strip trailing disambiguation/variant numbers from specific names while preserving the name.
NUMBERED_NAME_PATTERN = re.compile(
    r"\b(Jacob|Judah|Joseph|Rahhab|Miriam|Hebrew|Nazareth|Nazarene|Egypt|Jew|Thomas|Immanuel|Cainite|Shiloah)\d+\b"
)
VARIANT_KEY_SUFFIX_RE = re.compile(r"\d+$")

# Names that should not be auto-tagged from names.json keys (e.g., "Mary" in traditional footnotes).
EXCLUDED_TAG_VARIANTS = {"mary"}

BULLET_WORD_TO_ANCHOR: dict[str, str] = {}
_BULLET_TERMS_SORTED: list[str] = []
_BULLET_TERMS_ALT = ""

BULLET_CHARS = "•∙◦▪"
_BULLET_ANY = f"[{BULLET_CHARS}]"

DOUBLE_BULLET_PATTERN = re.compile(rf"{_BULLET_ANY}{{2}}[ \t]*")
SINGLE_BULLET_WORD_PATTERN: re.Pattern | None = None
TRAILING_BULLET_RE = re.compile(rf"{_BULLET_ANY}[ \t]*$")

TRAILING_AFTER_FN = ("”", '"', "’", "'", ")", ".", "!", "?")

FOOTNOTE_COUNTER_SCRIPT = """<script>
  document.addEventListener("DOMContentLoaded", () => {
    const alphabet = "abcdefghijklmnopqrstuvwxyz";
    let count = 0;

    // Walk all elements in document order
    const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_ELEMENT);
    let node = walker.currentNode;

    while (node) {
      if (node.id && node.id.startsWith("chapter")) {
        count = 0; // Reset at each chapter marker
      } else if (node.matches && node.matches("a.fn")) {
        const letter = alphabet[count % alphabet.length];
        node.textContent = letter;
        count++;
      }
      node = walker.nextNode();
    }
  });
</script>
	
</body>
</html>"""

BIBLE_BOOKS: list[tuple[str, str]] = [
    ("Genesis", "Genesis.html"),
    ("Exodus", "Exodus.html"),
    ("Leviticus", "Leviticus.html"),
    ("Numbers", "Numbers.html"),
    ("Deuteronomy", "Deuteronomy.html"),
    ("Joshua", "Joshua.html"),
    ("Judges", "Judges.html"),
    ("Ruth", "Ruth.html"),
    ("1 Samuel", "1_Samuel.html"),
    ("2 Samuel", "2_Samuel.html"),
    ("1 Kings", "1_Kings.html"),
    ("2 Kings", "2_Kings.html"),
    ("1 Chronicles", "1_Chronicles.html"),
    ("2 Chronicles", "2_Chronicles.html"),
    ("Ezra", "Ezra.html"),
    ("Nehemiah", "Nehemiah.html"),
    ("Esther", "Esther.html"),
    ("Job", "Job.html"),
    ("Psalms", "Psalms.html"),
    ("Proverbs", "Proverbs.html"),
    ("Ecclesiastes", "Ecclesiastes.html"),
    ("Song of Solomon", "Song_of_Solomon.html"),
    ("Isaiah", "Isaiah.html"),
    ("Jeremiah", "Jeremiah.html"),
    ("Lamentations", "Lamentations.html"),
    ("Ezekiel", "Ezekiel.html"),
    ("Daniel", "Daniel.html"),
    ("Hosea", "Hosea.html"),
    ("Joel", "Joel.html"),
    ("Amos", "Amos.html"),
    ("Obadiah", "Obadiah.html"),
    ("Jonah", "Jonah.html"),
    ("Micah", "Micah.html"),
    ("Nahum", "Nahum.html"),
    ("Habakkuk", "Habakkuk.html"),
    ("Zephaniah", "Zephaniah.html"),
    ("Haggai", "Haggai.html"),
    ("Zechariah", "Zechariah.html"),
    ("Malachi", "Malachi.html"),
    ("Matthew", "Matthew.html"),
    ("Mark", "Mark.html"),
    ("Luke", "Luke.html"),
    ("John", "John.html"),
    ("Acts", "Acts.html"),
    ("Romans", "Romans.html"),
    ("1 Corinthians", "1_Corinthians.html"),
    ("2 Corinthians", "2_Corinthians.html"),
    ("Galatians", "Galatians.html"),
    ("Ephesians", "Ephesians.html"),
    ("Philippians", "Philippians.html"),
    ("Colossians", "Colossians.html"),
    ("1 Thessalonians", "1_Thessalonians.html"),
    ("2 Thessalonians", "2_Thessalonians.html"),
    ("1 Timothy", "1_Timothy.html"),
    ("2 Timothy", "2_Timothy.html"),
    ("Titus", "Titus.html"),
    ("Philemon", "Philemon.html"),
    ("Hebrews", "Hebrews.html"),
    ("James", "James.html"),
    ("1 Peter", "1_Peter.html"),
    ("2 Peter", "2_Peter.html"),
    ("1 John", "1_John.html"),
    ("2 John", "2_John.html"),
    ("3 John", "3_John.html"),
    ("Jude", "Jude.html"),
    ("Revelation", "Revelation.html"),
]

# Keyed by NNXXX prefix so edition suffixes like OSB3 can change freely.
# Value tuple: (book_code, html_filename, display_title)
BOOK_PREFIX_MAP: dict[str, tuple[str, str, str]] = {
    "01GEN": ("GEN", "Genesis.html", "Genesis"),
    "02EXO": ("EXO", "Exodus.html", "Exodus"),
    "03LEV": ("LEV", "Leviticus.html", "Leviticus"),
    "04NUM": ("NUM", "Numbers.html", "Numbers"),
    "05DEU": ("DEU", "Deuteronomy.html", "Deuteronomy"),
    "06JOS": ("JOS", "Joshua.html", "Joshua"),
    "07JDG": ("JDG", "Judges.html", "Judges"),
    "08RUT": ("RUT", "Ruth.html", "Ruth"),
    "091SA": ("1SA", "1_Samuel.html", "1 Samuel"),
    "102SA": ("2SA", "2_Samuel.html", "2 Samuel"),
    "111KI": ("1KI", "1_Kings.html", "1 Kings"),
    "122KI": ("2KI", "2_Kings.html", "2 Kings"),
    "131CH": ("1CH", "1_Chronicles.html", "1 Chronicles"),
    "142CH": ("2CH", "2_Chronicles.html", "2 Chronicles"),
    "15EZR": ("EZR", "Ezra.html", "Ezra"),
    "16NEH": ("NEH", "Nehemiah.html", "Nehemiah"),
    "17EST": ("EST", "Esther.html", "Esther"),
    "18JOB": ("JOB", "Job.html", "Job"),
    "19PSA": ("PSA", "Psalms.html", "Psalms"),
    "20PRO": ("PRO", "Proverbs.html", "Proverbs"),
    "21ECC": ("ECC", "Ecclesiastes.html", "Ecclesiastes"),
    "22SNG": ("SNG", "Song_of_Solomon.html", "Song of Solomon"),
    "23ISA": ("ISA", "Isaiah.html", "Isaiah"),
    "24JER": ("JER", "Jeremiah.html", "Jeremiah"),
    "25LAM": ("LAM", "Lamentations.html", "Lamentations"),
    "26EZK": ("EZK", "Ezekiel.html", "Ezekiel"),
    "27DAN": ("DAN", "Daniel.html", "Daniel"),
    "28HOS": ("HOS", "Hosea.html", "Hosea"),
    "29JOL": ("JOL", "Joel.html", "Joel"),
    "30AMO": ("AMO", "Amos.html", "Amos"),
    "31OBA": ("OBA", "Obadiah.html", "Obadiah"),
    "32JON": ("JON", "Jonah.html", "Jonah"),
    "33MIC": ("MIC", "Micah.html", "Micah"),
    "34NAM": ("NAM", "Nahum.html", "Nahum"),
    "35HAB": ("HAB", "Habakkuk.html", "Habakkuk"),
    "36ZEP": ("ZEP", "Zephaniah.html", "Zephaniah"),
    "37HAG": ("HAG", "Haggai.html", "Haggai"),
    "38ZEC": ("ZEC", "Zechariah.html", "Zechariah"),
    "39MAL": ("MAL", "Malachi.html", "Malachi"),
    "41MAT": ("MAT", "Matthew.html", "Matthew"),
    "42MRK": ("MRK", "Mark.html", "Mark"),
    "43LUK": ("LUK", "Luke.html", "Luke"),
    "44JHN": ("JHN", "John.html", "John"),
    "45ACT": ("ACT", "Acts.html", "Acts"),
    "46ROM": ("ROM", "Romans.html", "Romans"),
    "471CO": ("1CO", "1_Corinthians.html", "1 Corinthians"),
    "482CO": ("2CO", "2_Corinthians.html", "2 Corinthians"),
    "49GAL": ("GAL", "Galatians.html", "Galatians"),
    "50EPH": ("EPH", "Ephesians.html", "Ephesians"),
    "51PHP": ("PHP", "Philippians.html", "Philippians"),
    "52COL": ("COL", "Colossians.html", "Colossians"),
    "531TH": ("1TH", "1_Thessalonians.html", "1 Thessalonians"),
    "542TH": ("2TH", "2_Thessalonians.html", "2 Thessalonians"),
    "551TI": ("1TI", "1_Timothy.html", "1 Timothy"),
    "562TI": ("2TI", "2_Timothy.html", "2 Timothy"),
    "57TIT": ("TIT", "Titus.html", "Titus"),
    "58PHM": ("PHM", "Philemon.html", "Philemon"),
    "59HEB": ("HEB", "Hebrews.html", "Hebrews"),
    "60JAS": ("JAS", "James.html", "James"),
    "611PE": ("1PE", "1_Peter.html", "1 Peter"),
    "622PE": ("2PE", "2_Peter.html", "2 Peter"),
    "631JN": ("1JN", "1_John.html", "1 John"),
    "642JN": ("2JN", "2_John.html", "2 John"),
    "653JN": ("3JN", "3_John.html", "3 John"),
    "66JUD": ("JUD", "Jude.html", "Jude"),
    "67REV": ("REV", "Revelation.html", "Revelation"),
}

BOOK_CODE_TO_FILE = {code: fname for code, fname, _ in BOOK_PREFIX_MAP.values()}
FILE_TO_BOOK_CODE = {fname.lower(): code for code, fname, _ in BOOK_PREFIX_MAP.values()}

BOOK_NAME_TO_FILE: dict[str, str] = {}
for _title, _fname in BIBLE_BOOKS:
    BOOK_NAME_TO_FILE[_title.lower()] = _fname
    BOOK_NAME_TO_FILE[_title.lower().replace(" ", "")] = _fname

BOOK_ALIASES: dict[str, str] = {
    "ecclesiastes": "Ecclesiastes.html", "ecc": "Ecclesiastes.html",
    "song of songs": "Song_of_Solomon.html", "song": "Song_of_Solomon.html", "sng": "Song_of_Solomon.html",
    "psalm": "Psalms.html",
    "1 sam": "1_Samuel.html", "2 sam": "2_Samuel.html",
    "1 kgs": "1_Kings.html", "2 kgs": "2_Kings.html",
    "1 chr": "1_Chronicles.html", "2 chr": "2_Chronicles.html",
    "1 cor": "1_Corinthians.html", "2 cor": "2_Corinthians.html",
    "1 thess": "1_Thessalonians.html", "2 thess": "2_Thessalonians.html",
    "1 tim": "1_Timothy.html", "2 tim": "2_Timothy.html",
    "1 pet": "1_Peter.html", "2 pet": "2_Peter.html",
    "1 jn": "1_John.html", "2 jn": "2_John.html", "3 jn": "3_John.html",
    "rev": "Revelation.html",
}
BOOK_NAME_TO_FILE.update(BOOK_ALIASES)

_BOOK_NAMES_SORTED = sorted(BOOK_NAME_TO_FILE.keys(), key=len, reverse=True)
_BOOK_REGEX_ALT = "|".join(re.escape(name) for name in _BOOK_NAMES_SORTED)

VERSE_REF_PATTERN = re.compile(rf"\b({_BOOK_REGEX_ALT})\s+(\d+):(\d+)(?:\s*[–—-]\s*\d+)?", re.IGNORECASE)
SECTION_VERSE_RANGE_PATTERN = re.compile(rf"\b({_BOOK_REGEX_ALT})\s+(\d+):(\d+)(?:\s*[–—-]\s*\d+)?", re.IGNORECASE)
SECTION_CHAPTER_ONLY_PATTERN = re.compile(rf"\b({_BOOK_REGEX_ALT})\s+(\d+)\b", re.IGNORECASE)

ORDINAL_UNICODE_MAP = {
    "1ˢᵗ": "1<sup>st</sup>", "2ⁿᵈ": "2<sup>nd</sup>", "3ʳᵈ": "3<sup>rd</sup>",
    "1st": "1<sup>st</sup>", "2nd": "2<sup>nd</sup>", "3rd": "3<sup>rd</sup>",
}
ORDINAL_UNICODE_PATTERN = re.compile(r"(?<!\w)(?:1ˢᵗ|2ⁿᵈ|3ʳᵈ|1st|2nd|3rd)(?!\w)", re.IGNORECASE)

# =====================================================================
# USFM / Bullet Notes / HTML Rendering Functions
# =====================================================================

def match_book_prefix(path: Path) -> tuple[str, str, str] | None:
    stem = path.stem.upper()
    prefix = stem[:5]
    if prefix in BOOK_PREFIX_MAP:
        return BOOK_PREFIX_MAP[prefix]
    for key, entry in BOOK_PREFIX_MAP.items():
        if stem.startswith(key):
            return entry
    return None


def to_superscript(num_str: str) -> str:
    return num_str.translate(SUPERSCRIPT_DIGITS)


def strip_all_double_bullets(text: str) -> str:
    return DOUBLE_BULLET_PATTERN.sub("", text)


def clean_text(text: str) -> str:
    return re.sub(r"[ \t]+", " ", text).strip()


def _replace_outside_tags(html_or_text: str, pattern: re.Pattern, repl_fn) -> str:
    tokens = re.split(r"(<[^>]+>)", html_or_text)
    in_anchor = False
    for i, tok in enumerate(tokens):
        if not tok:
            continue
        if tok.startswith("<"):
            lower = tok.lower()
            if re.match(r"^<a\b", lower) and not lower.endswith("/>"):
                in_anchor = True
            elif lower.startswith("</a"):
                in_anchor = False
            continue
        if not in_anchor:
            tokens[i] = pattern.sub(repl_fn, tok)
    return "".join(tokens)


def format_ordinal_book_title(text: str) -> str:
    def _repl(m: re.Match) -> str:
        token = m.group(0)
        return ORDINAL_UNICODE_MAP.get(token.lower(), ORDINAL_UNICODE_MAP.get(token, token))
    return _replace_outside_tags(text, ORDINAL_UNICODE_PATTERN, _repl)


def strip_numbered_names(text: str) -> str:
    def _repl_name(m: re.Match) -> str:
        return next((g for g in m.groups() if g is not None), m.group(0))
    return _replace_outside_tags(text, NUMBERED_NAME_PATTERN, _repl_name)


def set_bullet_word_map(mapping: dict[str, str]) -> None:
    global BULLET_WORD_TO_ANCHOR, _BULLET_TERMS_SORTED, _BULLET_TERMS_ALT, SINGLE_BULLET_WORD_PATTERN
    BULLET_WORD_TO_ANCHOR = {
        re.sub(r"\s+", " ", str(k).strip().lower()).replace("'", "’"): str(v).strip()
        for k, v in mapping.items()
        if str(k).strip() and str(v).strip()
    }
    _BULLET_TERMS_SORTED = sorted(BULLET_WORD_TO_ANCHOR.keys(), key=len, reverse=True)
    if _BULLET_TERMS_SORTED:
        _BULLET_TERMS_ALT = "|".join(
            re.escape(term).replace(r"’", r"[’']").replace(r"\ ", r"\s+")
            for term in _BULLET_TERMS_SORTED
        )
        SINGLE_BULLET_WORD_PATTERN = re.compile(
            rf"({_BULLET_ANY})({_BULLET_TERMS_ALT})(?=$|[\s,.;:!?\"'”’\)\]<&])",
            re.IGNORECASE,
        )
    else:
        _BULLET_TERMS_ALT = ""
        SINGLE_BULLET_WORD_PATTERN = None


def load_bullet_notes(path: Path | None) -> dict[str, str]:
    if not path or not path.exists():
        return {}
    data = json.loads(path.read_text(encoding="utf-8"))
    return data if isinstance(data, dict) else {}


def resolve_bullet_notes_path(explicit_path: Path | None, html_dir: Path) -> Path | None:
    """Resolve bulletnotes.json strictly for the active edition (no cross-version fallback)."""
    if explicit_path is not None:
        return explicit_path
    candidate = html_dir / "bulletnotes.json"
    if candidate.exists():
        return candidate
    if html_dir.name == "v1":
        v1_candidate = Path("v1/bulletnotes.json")
        if v1_candidate.exists():
            return v1_candidate
    return None


def linkify_bullet_notes(text: str) -> str:
    without_double = _replace_outside_tags(
        strip_all_double_bullets(text), DOUBLE_BULLET_PATTERN, lambda _m: ""
    )
    normalized_bullets = re.sub(_BULLET_ANY, "•", without_double)
    if SINGLE_BULLET_WORD_PATTERN is None or not BULLET_WORD_TO_ANCHOR:
        return normalized_bullets

    def _repl_single(m: re.Match) -> str:
        matched_text = m.group(2)
        lookup_key = re.sub(r"\s+", " ", matched_text.strip().lower()).replace("'", "’")
        anchor = BULLET_WORD_TO_ANCHOR.get(lookup_key)
        if not anchor:
            return m.group(0)
        return f'<a href="BulletNotes.html#{anchor}">•</a>{matched_text}'

    return _replace_outside_tags(normalized_bullets, SINGLE_BULLET_WORD_PATTERN, _repl_single)


def move_footnotes_outside_closing_quotes(soup: BeautifulSoup) -> None:
    for fn_link in list(soup.find_all("a", class_="fn")):
        nxt = fn_link.next_sibling
        if not isinstance(nxt, NavigableString) or isinstance(nxt, Tag):
            continue
        raw_str = str(nxt)
        trail_len = 0
        while trail_len < len(raw_str) and raw_str[trail_len] in TRAILING_AFTER_FN:
            trail_len += 1
        if trail_len == 0:
            continue

        trail_part = raw_str[:trail_len]
        remainder_part = raw_str[trail_len:]
        if nxt.parent is None:
            continue

        fn_link.extract()
        nxt.insert_before(trail_part)
        nxt.insert_before(fn_link)
        if remainder_part:
            nxt.replace_with(remainder_part)
        else:
            nxt.extract()


def normalize_inline_char_markers(text: str, strip_names: bool = False) -> str:
    text = strip_all_double_bullets(text)
    cleaned = re.sub(r"\\\+?x\s+.*?\\\+?x\*", "", text)
    cleaned = re.sub(r"\\\+?fig\s+.*?\\\+?fig\*", "", cleaned)

    def repl_char(m: re.Match) -> str:
        tag = m.group(1)
        inner = m.group(2)
        if "|" in inner:
            inner = inner.split("|", 1)[1]
        return f'<span class="{tag}">{inner.strip()}</span>'

    # Convert inner markers (including \+nd inside \fqa) before wrapping \fqa.
    for _ in range(5):
        updated = re.sub(
            rf"\\\+?({CHAR_MARKER_ALT})\s+((?:(?!\\\+?(?:{CHAR_MARKER_ALT})\b|\\[a-z]+\d*\b).)*?)\\\+?\1\*",
            repl_char,
            cleaned,
            flags=re.DOTALL,
        )
        if updated == cleaned:
            break
        cleaned = updated

    cleaned = re.sub(
        r"\\\+?fqa\s+(.*?)\\\+?fqa\*",
        lambda m: f'<span class="fqa">{m.group(1).strip()}</span>',
        cleaned,
        flags=re.DOTALL,
    )
    cleaned = re.sub(r"\\\+?fqa\*", "", cleaned)

    cleaned = re.sub(
        r"\\\+?nd\s+([^<\\\n]+?)(?=\\\+?nd\*|[.,:;?!]|$)",
        lambda m: f'<span class="nd">{m.group(1).strip()}</span>',
        cleaned,
    )
    cleaned = re.sub(rf"\\\+?(?:{CHAR_MARKER_ALT})\*", "", cleaned)
    cleaned = re.sub(rf"\\\+?(?:{CHAR_MARKER_ALT})\b\s*", "", cleaned)

    if strip_names:
        cleaned = strip_numbered_names(cleaned)
    cleaned = linkify_bullet_notes(cleaned)
    return clean_text(cleaned)


def resolve_book_file(raw_book: str) -> str | None:
    key = re.sub(r"\s+", " ", raw_book.strip().lower())
    return BOOK_NAME_TO_FILE.get(key)


def resolve_book_code(raw_book: str) -> str | None:
    book_file = resolve_book_file(raw_book)
    if not book_file:
        return None
    return FILE_TO_BOOK_CODE.get(book_file.lower())


def format_scripture_href(
    raw_book: str,
    anchor: str,
    href_template: str = V1_SCRIPTURE_HREF_TEMPLATE,
) -> str | None:
    book_file = resolve_book_file(raw_book)
    if not book_file:
        return None
    book_code = FILE_TO_BOOK_CODE.get(book_file.lower())
    if book_code:
        return href_template.format(code=book_code, anchor=anchor, file=book_file)
    return f"{book_file}#{anchor}"


def linkify_verse_refs_in_text(
    text: str,
    section_mode: bool = False,
    href_template: str = V1_SCRIPTURE_HREF_TEMPLATE,
) -> str:
    if section_mode:
        if re.search(VERSE_REF_PATTERN, text):
            def repl_sec_verse(m: re.Match) -> str:
                href = format_scripture_href(m.group(1), f"{m.group(2)}-{m.group(3)}", href_template)
                if not href:
                    return m.group(0)
                return f'<a href="{href}" target="_blank" rel="noopener noreferrer">{m.group(0)}</a>'
            return _replace_outside_tags(text, SECTION_VERSE_RANGE_PATTERN, repl_sec_verse)

        def repl_sec_chap(m: re.Match) -> str:
            href = format_scripture_href(m.group(1), f"chapter{m.group(2)}", href_template)
            if not href:
                return m.group(0)
            return f'<a href="{href}" target="_blank" rel="noopener noreferrer">{m.group(0)}</a>'
        return _replace_outside_tags(text, SECTION_CHAPTER_ONLY_PATTERN, repl_sec_chap)

    def repl_fn_verse(m: re.Match) -> str:
        href = format_scripture_href(m.group(1), f"{m.group(2)}-{m.group(3)}", href_template)
        if not href:
            return m.group(0)
        return f'<a href="{href}" target="_blank" rel="noopener noreferrer">{m.group(0)}</a>'
    return _replace_outside_tags(text, VERSE_REF_PATTERN, repl_fn_verse)


def format_footnote_text(
    note_text: str,
    href_template: str = V1_SCRIPTURE_HREF_TEMPLATE,
) -> str:
    with_bullets = linkify_bullet_notes(note_text)
    return linkify_verse_refs_in_text(with_bullets, section_mode=False, href_template=href_template)


def append_parsed_html_fragment(parent: Tag, html_fragment: str) -> None:
    frag = BeautifulSoup(html_fragment, "html.parser")
    for child in list(frag.contents):
        parent.append(child.extract())


def tokenize_inline_parts(
    line: str,
    chap_num: str,
    current_verse: str,
    parts: list,
    strip_names: bool = False,
    href_template: str = V1_SCRIPTURE_HREF_TEMPLATE,
) -> None:
    tokens = re.split(r"(\\v\s+\d+)[ \t]*|(\\f\s+.*?\\f\*)", line)
    for tok in tokens:
        if not tok:
            continue
        v_match = re.match(r"^\\v\s+(\d+)$", tok)
        if v_match:
            parts.append(("verse", (chap_num, v_match.group(1))))
            continue
        fn_match = re.match(r"^\\f\s+(.*?)\\f\*$", tok)
        if fn_match:
            fn_raw = fn_match.group(1)
            fr_match = re.search(r"\\fr\s+([^\s\\]+)", fn_raw)
            ref_label = fr_match.group(1).strip() if fr_match else (current_verse or f"{chap_num}:0")
            ft_match = re.search(r"\\ft\s+(.*)$", fn_raw)
            raw_note = clean_text(ft_match.group(1)) if ft_match else clean_text(fn_raw)
            raw_note = normalize_inline_char_markers(raw_note, strip_names=strip_names)
            note_body = format_footnote_text(raw_note, href_template=href_template)
            parts.append(("fn", (chap_num, current_verse or ref_label, ref_label, note_body)))
            continue
        txt = normalize_inline_char_markers(tok, strip_names=strip_names)
        if txt:
            txt = linkify_bullet_notes(txt)
            parts.append(("text", txt))


def parse_usfm(
    usfm_text: str,
    strip_names: bool = False,
    href_template: str = V1_SCRIPTURE_HREF_TEMPLATE,
) -> dict:
    picker_book_name = ""
    display_book_name = ""
    chapters: list[dict] = []
    current_chapter: dict | None = None
    current_verse: str = ""
    pending_stanza_break = False
    current_marker = "p"
    current_block: dict | None = None

    def ensure_chapter(c_num: str) -> dict:
        nonlocal current_chapter, current_verse, current_block, pending_stanza_break
        for existing in chapters:
            if existing["num"] == c_num:
                current_chapter = existing
                current_verse = ""
                current_block = None
                pending_stanza_break = False
                return current_chapter
        current_chapter = {"num": c_num, "items": []}
        chapters.append(current_chapter)
        current_verse = ""
        current_block = None
        pending_stanza_break = False
        return current_chapter

    def start_block(marker: str, stanza_break: bool = False) -> dict:
        nonlocal current_block
        blk = {"type": "para", "marker": marker, "stanza_break": stanza_break, "parts": []}
        if current_chapter is not None:
            current_chapter["items"].append(blk)
        current_block = blk
        return blk

    for raw_line in usfm_text.splitlines():
        line = raw_line.strip()
        if not line:
            continue

        if line.startswith("\\h "):
            picker_book_name = normalize_inline_char_markers(line[3:], strip_names=strip_names)
            continue
        if re.match(r"^\\mt\d*\b", line):
            title_txt = normalize_inline_char_markers(re.sub(r"^\\mt\d*\s*", "", line), strip_names=strip_names)
            if title_txt and not display_book_name:
                display_book_name = title_txt
            continue
        if line.startswith("\\id ") or re.match(r"^\\toc\d*\b", line):
            continue

        if line.startswith("\\c "):
            c_num = clean_text(line[3:]).split()[0]
            ensure_chapter(c_num)
            current_marker = "p"
            continue

        if current_chapter is None:
            continue

        if re.match(r"^\\ms\d*\b", line):
            current_block = None
            pending_stanza_break = False
            ms_body = re.sub(r"^\\ms\d*\s*", "", line)
            mr_split = re.split(r"\s*(?=\\mr\b)", ms_body, maxsplit=1)
            ms_text = normalize_inline_char_markers(mr_split[0], strip_names=strip_names)
            if ms_text:
                current_chapter["items"].append({"type": "heading", "level": 0, "text": ms_text})
            if len(mr_split) == 2 and mr_split[1]:
                line = mr_split[1].strip()
            else:
                continue

        if re.match(r"^\\mr\b", line):
            current_block = None
            pending_stanza_break = False
            mr_text = normalize_inline_char_markers(re.sub(r"^\\mr\s*", "", line), strip_names=strip_names)
            if mr_text:
                mr_blk = start_block(marker="mr", stanza_break=False)
                mr_blk["parts"].append(("text", mr_text))
                current_block = None
            continue

        if re.match(r"^\\d\b", line):
            current_block = None
            pending_stanza_break = False
            d_raw = re.sub(r"^\\d\s*", "", line)
            if d_raw:
                d_blk = start_block(marker="descriptivetitle", stanza_break=False)
                tokenize_inline_parts(
                    d_raw,
                    current_chapter["num"],
                    current_verse,
                    d_blk["parts"],
                    strip_names=strip_names,
                    href_template=href_template,
                )
                current_block = None
            continue

        s_match = re.match(r"^\\s(\d*)\s+(.*)$", line)
        if s_match:
            current_block = None
            pending_stanza_break = False
            level = 2 if s_match.group(1) == "2" else 1
            current_chapter["items"].append({
                "type": "heading",
                "level": level,
                "text": normalize_inline_char_markers(s_match.group(2), strip_names=strip_names),
            })
            continue

        if line.startswith("\\r "):
            current_block = None
            ref_txt = clean_text(line[3:])
            if strip_names:
                ref_txt = strip_numbered_names(ref_txt)
            current_chapter["items"].append({
                "type": "section_ref",
                "text": ref_txt,
            })
            continue

        if line == "\\b":
            pending_stanza_break = True
            current_block = None
            continue

        para_match = re.match(rf"^\\({PARAGRAPH_MARKER_ALT})\b\s*(.*)$", line)
        if para_match:
            marker = para_match.group(1)
            rest = para_match.group(2).strip()
            current_marker = marker
            use_break = pending_stanza_break if marker.startswith(("q", "li", "pm", "ph", "iq", "io")) else False
            current_block = start_block(marker=marker, stanza_break=use_break)
            pending_stanza_break = False
            if not rest:
                continue
            line = rest

        tokens = re.split(r"(\\v\s+\d+)[ \t]*|(\\f\s+.*?\\f\*)", line)
        for tok in tokens:
            if not tok:
                continue

            v_match = re.match(r"^\\v\s+(\d+)$", tok)
            if v_match:
                current_verse = v_match.group(1)
                if current_block is None:
                    current_block = start_block(marker=current_marker, stanza_break=pending_stanza_break)
                    pending_stanza_break = False
                current_block["parts"].append(("verse", (current_chapter["num"], current_verse)))
                continue

            fn_match = re.match(r"^\\f\s+(.*?)\\f\*$", tok)
            if fn_match:
                fn_raw = fn_match.group(1)
                fr_match = re.search(r"\\fr\s+([^\s\\]+)", fn_raw)
                ref_label = fr_match.group(1).strip() if fr_match else current_verse
                ft_match = re.search(r"\\ft\s+(.*)$", fn_raw)
                raw_note = clean_text(ft_match.group(1)) if ft_match else clean_text(fn_raw)
                raw_note = normalize_inline_char_markers(raw_note, strip_names=strip_names)
                note_body = format_footnote_text(raw_note, href_template=href_template)
                if current_block is None:
                    current_block = start_block(marker=current_marker, stanza_break=False)
                current_block["parts"].append(("fn", (current_chapter["num"], current_verse or ref_label, ref_label, note_body)))
                continue

            txt = normalize_inline_char_markers(tok, strip_names=strip_names)
            if txt:
                txt = linkify_bullet_notes(txt)
                if current_block is None:
                    current_block = start_block(marker=current_marker, stanza_break=pending_stanza_break)
                    pending_stanza_break = False
                current_block["parts"].append(("text", txt))

    final_display = display_book_name or picker_book_name or "Haggai"
    final_picker = picker_book_name or final_display
    if strip_names:
        final_display = strip_numbered_names(final_display)
        final_picker = strip_numbered_names(final_picker)
    return {"book_name": final_display, "picker_book_name": final_picker, "chapters": chapters}


def append_spaced_text(parent: Tag, text: str, after_fn: bool = False) -> None:
    if not text:
        return
    prev_el = parent.contents[-1] if parent.contents else None
    after_versemarker = (
        isinstance(prev_el, Tag)
        and prev_el.name == "span"
        and "versemarker" in (prev_el.get("class") or [])
    )

    stripped_leading_tags = re.sub(r"^(?:<[^>]+>)+", "", text).lstrip()
    no_space_after_fn_prefixes = (
        " ", ",", ".", ";", ":", "!", "?", "’", "”", '"', "'", ")", "]", "—", "–", "&mdash;", "&ndash;",
    )

    needs_space = False
    if after_versemarker:
        needs_space = False
    elif after_fn and not stripped_leading_tags.startswith(no_space_after_fn_prefixes):
        needs_space = True
    elif isinstance(prev_el, NavigableString) and not isinstance(prev_el, Tag):
        prev = str(prev_el)
        first_char = stripped_leading_tags[:1]
        if not prev.endswith((" ", "\n")) and first_char and first_char not in (
            ",", ".", ";", ":", "!", "?", "’", "”", ")", "]", "—",
        ):
            needs_space = True
    elif isinstance(prev_el, Tag):
        first_char = stripped_leading_tags[:1]
        if first_char and first_char not in (",", ".", ";", ":", "!", "?", "’", "”", ")", "]", "—"):
            needs_space = True

    if needs_space:
        parent.append(" ")

    if "<span" in text or "<a " in text:
        append_parsed_html_fragment(parent, text)
    else:
        parent.append(text)


def build_nav_pickers(soup: BeautifulSoup, picker_book_name: str, output_filename: str, chap_nums: list[str]) -> Tag:
    p_picker = soup.new_tag("p", **{"class": "center no-indent"})

    book_label = soup.new_tag("label", **{"for": "book-select"})
    book_label.string = "Book: "
    p_picker.append(book_label)

    book_select = soup.new_tag("select", id="book-select", onchange="if (this.value) window.location.href = this.value;")
    plain_picker = re.sub(r"<[^>]+>", "", picker_book_name).strip()

    book_placeholder = soup.new_tag("option", value="", disabled="disabled")
    if not any(fname == output_filename or title.lower() == plain_picker.lower() for title, fname in BIBLE_BOOKS):
        book_placeholder["selected"] = "selected"
    book_placeholder.string = "Select a book..."
    book_select.append(book_placeholder)

    for title, fname in BIBLE_BOOKS:
        opt = soup.new_tag("option", value=fname)
        if fname == output_filename or title.lower() == plain_picker.lower():
            opt["selected"] = "selected"
        opt.string = re.sub(r"<[^>]+>", "", format_ordinal_book_title(title))
        book_select.append(opt)

    p_picker.append(book_select)
    p_picker.append(" ")

    chap_label = soup.new_tag("label", **{"for": "chapter-select"})
    chap_label.string = "Chapter: "
    p_picker.append(chap_label)

    chap_select = soup.new_tag("select", id="chapter-select", onchange="if (this.value) window.location.hash = this.value;")
    chap_placeholder = soup.new_tag("option", value="", disabled="disabled", selected="selected")
    chap_placeholder.string = "Select a chapter..."
    chap_select.append(chap_placeholder)

    for c_num in chap_nums:
        opt = soup.new_tag("option", value=f"chapter{c_num}")
        opt.string = c_num
        chap_select.append(opt)

    p_picker.append(chap_select)
    return p_picker


def render_html(
    parsed: dict,
    output_filename: str = "",
    strip_numbers: bool = True,
    scripture_href_template: str = V1_SCRIPTURE_HREF_TEMPLATE,
) -> str:
    book_name = parsed["book_name"]
    picker_book_name = parsed.get("picker_book_name", book_name)
    chapters = parsed["chapters"]
    chap_nums = list(dict.fromkeys(c["num"] for c in chapters))

    soup = BeautifulSoup("<!DOCTYPE html>\n<html>\n<head></head>\n<body></body>\n</html>", "html.parser")
    head = soup.head
    body = soup.body
    body["lang"] = "en-US"
    body["text"] = "#000000"
    body["link"] = "#000080"
    body["vlink"] = "#800000"
    body["dir"] = "ltr"

    meta_ct = soup.new_tag("meta", **{"http-equiv": "content-type", "content": "text/html; charset=utf-8"})
    plain_picker = re.sub(r"<[^>]+>", "", picker_book_name).strip()
    selector_title = plain_picker
    if output_filename:
        for t, fn in BIBLE_BOOKS:
            if fn == output_filename:
                selector_title = t
                break
    if not selector_title:
        selector_title = re.sub(r"<[^>]+>", "", book_name).strip() or "Haggai"

    title_tag = soup.new_tag("title")
    plain_selector_title = re.sub(r"<[^>]+>", "", format_ordinal_book_title(selector_title))
    title_tag.string = f"{plain_selector_title} — Open Roots Bible v1.0"
    css_link = soup.new_tag("link", rel="stylesheet", href="../style.css")
    meta_vp = soup.new_tag("meta", attrs={"name": "viewport", "content": "width=device-width, initial-scale=1.0"})
    for tag in [meta_ct, title_tag, css_link, meta_vp]:
        head.append("\n    ")
        head.append(tag)
    head.append("\n")

    h1 = soup.new_tag("h1")
    h1.string = "Open Roots Bible 1.0"

    p_cc0 = soup.new_tag("p", **{"class": "center"})
    p_cc0.string = "CC0 - Public domain"

    p_exp1 = soup.new_tag("p", **{"class": "center"})
    a_exp1 = soup.new_tag("a", href="../Introduction.html", target="_blank", rel="noopener noreferrer")
    a_exp1.string = "About This Translation"
    p_exp1.append(a_exp1)

    p_exp2 = soup.new_tag("p", **{"class": "center"})
    a_exp2 = soup.new_tag("a", href="../Introduction.html#symbols", target="_blank", rel="noopener noreferrer")
    a_exp2.string = "Symbols and Usage"
    p_exp2.append(a_exp2)

    p_picker = build_nav_pickers(soup, picker_book_name, output_filename, chap_nums)

    h2_book = soup.new_tag("h2", **{"class": "center"})
    append_parsed_html_fragment(h2_book, format_ordinal_book_title(book_name))

    for header_block in [h1, p_cc0, p_exp1, p_exp2, p_picker, h2_book]:
        body.append("\n")
        body.append(header_block)

    footnotes_by_chapter: dict[str, list[dict]] = {}
    verse_fn_counts: dict[tuple[str, str], int] = {}

    for ch in chapters:
        c_num = ch["num"]
        body.append("\n\n")
        seen_first_heading = False
        inserted_chapter_bold = False
        seen_first_para_in_chapter = False

        for item in ch["items"]:
            kind = item["type"]

            if kind == "heading":
                lvl = item.get("level")
                if lvl == 0:
                    h_el = soup.new_tag("h3", **{"class": "center"})
                elif lvl == 2:
                    h_el = soup.new_tag("p", **{"class": "section2"})
                else:
                    h_el = soup.new_tag("h4", **{"class": "center add"})
                if not seen_first_heading:
                    h_el["id"] = f"chapter{c_num}"
                    seen_first_heading = True
                append_parsed_html_fragment(h_el, item["text"])
                body.append("\n")
                body.append(h_el)
                body.append("\n")

            elif kind == "section_ref":
                div_ref = soup.new_tag("p", **{"class": "section-reference"})
                sec_html = linkify_verse_refs_in_text(
                    item["text"],
                    section_mode=True,
                    href_template=scripture_href_template,
                )
                sec_frag = BeautifulSoup(sec_html, "html.parser")
                for s_node in list(sec_frag.contents):
                    div_ref.append(s_node.extract())
                body.append("\n")
                body.append(div_ref)
                body.append("\n")

            elif kind == "para":
                has_content = any(seg_type in ("verse", "text", "fn") for seg_type, _ in item["parts"])
                if not has_content:
                    continue

                marker = item["marker"]
                classes: list[str] = []
                if marker != "p":
                    classes.append(marker)
                if item["stanza_break"]:
                    classes.append("stanza-break")
                if not seen_first_para_in_chapter:
                    classes.append("no-indent")
                    seen_first_para_in_chapter = True

                p_tag = soup.new_tag("p", **({"class": " ".join(classes)} if classes else {}))

                just_inserted_fn = False
                for seg_type, payload in item["parts"]:
                    if seg_type == "verse":
                        cv_c, cv_v = payload
                        if cv_v == "1" and not inserted_chapter_bold:
                            b_chap = soup.new_tag("b")
                            b_chap.string = cv_c
                            p_tag.append(b_chap)
                            p_tag.append(" ")
                            inserted_chapter_bold = True
                        elif just_inserted_fn:
                            p_tag.append(" ")
                        elif (
                            p_tag.contents
                            and isinstance(p_tag.contents[-1], NavigableString)
                            and not isinstance(p_tag.contents[-1], Tag)
                            and not str(p_tag.contents[-1]).endswith((" ", "\n"))
                        ):
                            p_tag.append(" ")
                        v_span = soup.new_tag("span", id=f"{cv_c}-{cv_v}", **{"class": "versemarker"})
                        v_span.append(f"{to_superscript(cv_v)}\u2060")
                        p_tag.append(v_span)
                        just_inserted_fn = False

                    elif seg_type == "text":
                        append_spaced_text(p_tag, payload, after_fn=just_inserted_fn)
                        just_inserted_fn = False

                    elif seg_type == "fn":
                        fn_chap, fn_verse, ref_label, note_body = payload
                        key = (fn_chap, fn_verse)
                        occurrence = verse_fn_counts.get(key, 0) + 1
                        verse_fn_counts[key] = occurrence
                        suffix = "" if occurrence == 1 else chr(ord("a") + occurrence - 1)
                        fn_id = f"fn-{fn_chap}-{fn_verse}{suffix}"
                        ref_id = f"ref-{fn_chap}-{fn_verse}{suffix}"

                        a_fn = soup.new_tag("a", **{"class": "fn", "id": ref_id, "href": f"#{fn_id}"})
                        p_tag.append(a_fn)
                        footnotes_by_chapter.setdefault(fn_chap, []).append({
                            "fn_id": fn_id,
                            "ref_id": ref_id,
                            "ref_label": ref_label,
                            "fn_chap": fn_chap,
                            "fn_verse": fn_verse,
                            "note_body": note_body,
                        })
                        just_inserted_fn = True

                body.append("\n")
                body.append(p_tag)

    if footnotes_by_chapter:
        notes_sec = soup.new_tag("section", **{"class": "notes-section"})
        notes_h2 = soup.new_tag("h2")
        notes_h2.string = "Notes"
        notes_sec.append("\n  ")
        notes_sec.append(notes_h2)

        for c_num in chap_nums:
            ch_notes = footnotes_by_chapter.get(c_num, [])
            if not ch_notes:
                continue
            p_lbl = soup.new_tag("p", **{"class": "fn-chapter-label"})
            p_lbl.string = f"Chapter {c_num}"
            notes_sec.append("\n  ")
            notes_sec.append(p_lbl)

            ol_el = soup.new_tag("ol", **{"class": "footnotes"})
            for fn_item in ch_notes:
                li_el = soup.new_tag("li", id=fn_item["fn_id"])
                b_ref = soup.new_tag("b")
                b_ref.string = f"{fn_item['fn_chap']}:{fn_item['fn_verse']}"
                li_el.append(b_ref)
                li_el.append(" ")
                frag = BeautifulSoup(fn_item["note_body"], "html.parser")
                for child in list(frag.contents):
                    li_el.append(child.extract())
                a_back = soup.new_tag("a", **{"class": "fn-back", "href": f"#{fn_item['ref_id']}"})
                a_back.string = "↩"
                li_el.append(" ")
                li_el.append(a_back)
                ol_el.append("\n    ")
                ol_el.append(li_el)
            ol_el.append("\n  ")
            notes_sec.append("\n  ")
            notes_sec.append(ol_el)

        notes_sec.append("\n")
        body.append("\n\n")
        body.append(notes_sec)

    move_footnotes_outside_closing_quotes(soup)

    html_out = str(soup)
    html_out = re.sub(r"</body>\s*</html>\s*$", FOOTNOTE_COUNTER_SCRIPT, html_out)
    if strip_numbers:
        html_out = strip_numbered_names(html_out)
    return html_out


def get_output_filename(parsed: dict) -> str:
    raw_name = parsed.get("picker_book_name") or parsed.get("book_name") or ""
    raw_name = re.sub(r"<[^>]+>", "", raw_name).strip()
    normalized = re.sub(r"\s+", " ", raw_name.lower())
    if normalized in {"song", "song of songs", "song of solomon", "sng"}:
        return "Song_of_Solomon.html"
    for t, fn in BIBLE_BOOKS:
        if t.lower() == normalized:
            return fn
    base_name = raw_name.replace(" ", "_") or "Haggai"
    return f"{base_name}.html"


# =====================================================================
# HTML -> JSON Conversion & Tagging Functions
# =====================================================================

def _lookup_bullet_anchor_for_name(name_key: str) -> str | None:
    if not BULLET_WORD_TO_ANCHOR:
        return None
    raw = str(name_key or "").strip().lower().replace("'", "’")
    if not raw:
        return None
    if raw in BULLET_WORD_TO_ANCHOR:
        return BULLET_WORD_TO_ANCHOR[raw]
    base = VARIANT_KEY_SUFFIX_RE.sub("", raw).strip()
    if base and base in BULLET_WORD_TO_ANCHOR:
        return BULLET_WORD_TO_ANCHOR[base]
    return None


def attach_bullet_notes_to_names(parts: list) -> list:
    """Fold preceding bullet-note tokens or trailing bullets onto adjacent name tokens."""
    out: list = []
    i = 0
    n = len(parts)
    while i < n:
        cur = parts[i]
        nxt = parts[i + 1] if i + 1 < n else None

        # Case 1: {"note": anchor} immediately before {"name": ...}
        if (
            isinstance(cur, dict)
            and set(cur.keys()) == {"note"}
            and isinstance(nxt, dict)
            and "name" in nxt
        ):
            merged = dict(nxt)
            merged.setdefault("note", cur["note"])
            out.append(merged)
            i += 2
            continue

        # Case 2: string ending with "•" immediately before {"name": ...}
        if (
            isinstance(cur, str)
            and TRAILING_BULLET_RE.search(cur)
            and isinstance(nxt, dict)
            and "name" in nxt
        ):
            anchor = _lookup_bullet_anchor_for_name(nxt["name"])
            if anchor:
                trimmed = TRAILING_BULLET_RE.sub("", cur)
                if trimmed:
                    out.append(trimmed)
                merged = dict(nxt)
                merged.setdefault("note", anchor)
                out.append(merged)
                i += 2
                continue

        out.append(cur)
        i += 1
    return out


def _normalize_fmt_value(fmt) -> str | list[str] | None:
    if isinstance(fmt, list):
        items = [str(x) for x in fmt if x]
        if not items:
            return None
        return items[0] if len(items) == 1 else items
    if isinstance(fmt, str) and fmt:
        return fmt
    return None


def _fmt_equal(a, b) -> bool:
    na = _normalize_fmt_value(a)
    nb = _normalize_fmt_value(b)
    if isinstance(na, list) or isinstance(nb, list):
        la = na if isinstance(na, list) else ([na] if na else [])
        lb = nb if isinstance(nb, list) else ([nb] if nb else [])
        return la == lb
    return na == nb


def clean_parts(parts: list) -> list:
    cleaned = []
    for p in parts:
        if isinstance(p, str):
            if not p.strip() and not cleaned:
                continue
            if cleaned and isinstance(cleaned[-1], str):
                cleaned[-1] += p
            else:
                cleaned.append(p)
        elif (
            isinstance(p, dict)
            and "fmt" in p
            and "text" in p
            and cleaned
            and isinstance(cleaned[-1], dict)
            and _fmt_equal(cleaned[-1].get("fmt"), p["fmt"])
            and set(cleaned[-1].keys()) == {"fmt", "text"}
            and set(p.keys()) == {"fmt", "text"}
        ):
            cleaned[-1]["text"] += p["text"]
        else:
            cleaned.append(p)
    return attach_bullet_notes_to_names(cleaned)


def is_header_chrome(el: Tag) -> bool:
    if el.name == "p" and (el.find(id="book-select") is not None or el.find(id="chapter-select") is not None):
        return True
    classes = set(el.get("class", []))
    if el.name == "p" and "center" in classes:
        text = el.get_text(" ", strip=True)
        if text in {
            "CC0 - Public domain",
            "About This Translation",
            "Symbols and Usage",
            "About This Translation Symbols and Usage",
        }:
            return True
    return False


def sanitize_note_html(li: Tag) -> str:
    clone = BeautifulSoup(str(li), "html.parser").find("li")
    if not clone:
        return ""

    for back in clone.select("a.fn-back"):
        back.decompose()

    first_child = next(
        (c for c in clone.contents if not (isinstance(c, NavigableString) and not c.strip())),
        None,
    )
    if (
        isinstance(first_child, Tag)
        and first_child.name == "b"
        and re.fullmatch(r"\d+:\d+[a-z]?", first_child.get_text(strip=True))
    ):
        first_child.decompose()

    for outer_a in list(clone.find_all("a")):
        for inner_a in list(outer_a.find_all("a")):
            inner_a.unwrap()

    for tag in clone.find_all(True):
        if tag.name not in ALLOWED_NOTE_TAGS:
            tag.unwrap()
            continue
        for attr in list(tag.attrs):
            val = tag.attrs[attr]
            val_str = " ".join(val).strip().lower() if isinstance(val, list) else str(val).strip().lower()
            if attr.lower().startswith("on") or (attr.lower() == "href" and val_str.startswith("javascript:")):
                del tag.attrs[attr]

    html_out = "".join(str(c) for c in clone.contents).replace("\u2060", "").strip()
    html_out = re.sub(r"\s*↩\s*$", "", html_out).strip()
    return html_out


def extract_footnotes(soup: BeautifulSoup) -> dict[str, str]:
    footnotes: dict[str, str] = {}
    notes_sec = soup.find("section", class_="notes-section")
    if not notes_sec:
        return footnotes

    for li in notes_sec.select("ol.footnotes > li[id]"):
        raw_id = (li.get("id") or "").strip()
        fn_id = raw_id.removeprefix("fn-")
        if not fn_id:
            continue
        body_html = sanitize_note_html(li)
        if body_html:
            footnotes[fn_id] = body_html

    return footnotes


def detect_inline_format(node: Tag) -> str | None:
    for cls in (node.get("class") or []):
        if cls in INLINE_FORMAT_CLASSES:
            return cls
    return TAG_TO_FORMAT_CLASS.get(node.name)


def extract_formatted_text_parts(el: Tag) -> list:
    parts = []

    def walk(node, fmt_stack: list[str]):
        if isinstance(node, NavigableString):
            text = str(node).replace("\u2060", "")
            if text:
                fmt_val = _normalize_fmt_value(fmt_stack)
                parts.append({"fmt": fmt_val, "text": text} if fmt_val else text)
            return
        if not isinstance(node, Tag):
            return
        cls = detect_inline_format(node)
        next_stack = [*fmt_stack, cls] if (cls and cls not in fmt_stack) else fmt_stack
        for child in node.children:
            walk(child, next_stack)

    for child in el.children:
        walk(child, [])
    return clean_parts(parts)


def parse_html_to_book_json(html_text: str, book_code: str, title: str | None = None) -> dict:
    soup = BeautifulSoup(html_text, "html.parser")
    body = soup.body or soup

    h2_title = body.find("h2", class_="center")
    title_parts = extract_formatted_text_parts(h2_title) if h2_title else []
    h2_plain = re.sub(r"\s+", " ", h2_title.get_text(" ", strip=True)).strip() if h2_title else ""

    current_c = 1
    blocks = []
    past_chrome = False
    skipped_top_h1 = False

    def make_walker():
        parts = []

        def walk(node, fmt_stack: list[str]):
            nonlocal current_c
            if isinstance(node, NavigableString):
                text = str(node).replace("\u2060", "")
                if text:
                    fmt_val = _normalize_fmt_value(fmt_stack)
                    parts.append({"fmt": fmt_val, "text": text} if fmt_val else text)
                return

            if not isinstance(node, Tag):
                return

            if not fmt_stack and node.name == "b" and node.get_text(strip=True).isdigit():
                current_c = int(node.get_text(strip=True))
                parts.append({"c_marker": current_c})
                return

            classes = node.get("class") or []
            if "versemarker" in classes:
                m = VERSE_ID_RE.match(node.get("id", ""))
                if m:
                    current_c = int(m.group(1))
                    parts.append({"c": current_c, "v": int(m.group(2))})
                return

            href = node.get("href", "")
            if node.name == "a" and "BulletNotes.html#" in href:
                parts.append({"note": href.split("#", 1)[1]})
                return

            if node.name == "a" and "fn" in classes:
                fn_id = node.get("id", "").removeprefix("ref-")
                if fn_id:
                    parts.append({"fn": fn_id})
                return

            cls = detect_inline_format(node)
            next_stack = [*fmt_stack, cls] if (cls and cls not in fmt_stack) else fmt_stack
            for child in node.children:
                walk(child, next_stack)

        return walk, parts

    for el in body.find_all(BLOCK_TAGS, recursive=True):
        if el.find_parent(BLOCK_TAGS) is not None or el.find_parent("section", class_="notes-section") is not None:
            continue

        if not past_chrome:
            if el.name == "h1" and not skipped_top_h1:
                skipped_top_h1 = True
                continue
            if is_header_chrome(el):
                if el.find(id="chapter-select") is not None or el.find(id="book-select") is not None:
                    past_chrome = True
                continue
            past_chrome = True

        if el.name in HEADING_TAGS:
            el_id = el.get("id", "")
            m = CHAPTER_ID_RE.match(el_id)
            if m:
                current_c = int(m.group(1))
            block = {
                "type": "heading",
                "tag": el.name,
                "c": current_c,
                "text": el.get_text(" ", strip=True).replace("\u2060", ""),
            }
            if el_id:
                block["id"] = el_id
            if el.get("class"):
                block["classes"] = el.get("class")
            blocks.append(block)
            continue

        if el.name in ("ul", "ol"):
            items = []
            for li in el.find_all("li", recursive=False):
                walk, parts = make_walker()
                for child in li.children:
                    walk(child, [])
                cleaned = clean_parts(parts)
                if cleaned:
                    items.append(cleaned)
            if items:
                block = {"type": "list", "ordered": el.name == "ol", "c": current_c, "items": items}
                if el.get("class"):
                    block["classes"] = el.get("class")
                blocks.append(block)
            continue

        classes = el.get("class", [])
        if "section-reference" in classes:
            blocks.append({
                "type": "ref",
                "c": current_c,
                "html": "".join(str(x) for x in el.contents).replace("\u2060", ""),
            })
            continue

        walk, parts = make_walker()
        for child in el.children:
            walk(child, [])
        cleaned = clean_parts(parts)
        if cleaned:
            block = {
                "type": "blockquote" if el.name == "blockquote" else "p",
                "c": current_c,
                "parts": cleaned,
            }
            if classes:
                block["classes"] = classes
            blocks.append(block)

    resolved_title = title or h2_plain
    if not resolved_title:
        first_heading = next((b["text"] for b in blocks if b.get("type") == "heading" and b.get("text")), None)
        resolved_title = first_heading or book_code

    payload = {
        "book": book_code,
        "title": resolved_title,
        "blocks": blocks,
        "footnotes": extract_footnotes(soup),
    }
    if title_parts:
        payload["title_parts"] = title_parts
    return payload


# =====================================================================
# Tagging & Unpacking Orchestration
# =====================================================================

def _is_usable_variant(value: str) -> bool:
    cleaned = value.strip()
    if not cleaned:
        return False
    return cleaned.lower() not in {"(blank)", "blank", "n/a", "none", "-"}


def build_tag_rules(names_path: Path | None, lexicon_path: Path | None) -> list:
    name_rules = []
    slot_rules = []

    if names_path and names_path.exists():
        names_data = json.loads(names_path.read_text(encoding="utf-8"))
        names_map = names_data.get("names") or {}

        for key in names_map.keys():
            if not isinstance(key, str) or not _is_usable_variant(key):
                continue
            key_clean = key.strip()
            if key_clean.lower() in EXCLUDED_TAG_VARIANTS:
                continue

            has_variant_suffix = bool(VARIANT_KEY_SUFFIX_RE.search(key_clean))
            priority = 3 if has_variant_suffix else 2
            pattern = re.compile(rf"\b{re.escape(key_clean)}\b", re.IGNORECASE)
            name_rules.append((len(key_clean), priority, pattern, {"name": key_clean}))

    if lexicon_path and lexicon_path.exists():
        lexicon_data = json.loads(lexicon_path.read_text(encoding="utf-8"))
        for slot_key, slot_def in (lexicon_data.get("slots") or {}).items():
            for opt_val in (slot_def.get("options") or {}).values():
                forms = (
                    [("base", opt_val)]
                    if isinstance(opt_val, str)
                    else list(opt_val.items()) if isinstance(opt_val, dict) else []
                )
                for form_name, phrase in forms:
                    if isinstance(phrase, str) and _is_usable_variant(phrase):
                        p = phrase.strip()
                        pattern = re.compile(rf"\b{re.escape(p)}\b", re.IGNORECASE)
                        slot_rules.append((len(p), 0, pattern, {"slot": slot_key, "form": form_name}))

    name_rules.sort(key=lambda r: (r[0], r[1]), reverse=True)
    slot_rules.sort(key=lambda r: (r[0], r[1]), reverse=True)
    return [(r[2], r[3]) for r in slot_rules] + [(r[2], r[3]) for r in name_rules]


def _tag_string_with_rules(text: str, rules: list) -> list:
    segments = [text]
    for pattern, token in rules:
        next_segments = []
        for seg in segments:
            if not isinstance(seg, str):
                next_segments.append(seg)
                continue
            pos = 0
            for match in pattern.finditer(seg):
                if match.start() > pos:
                    next_segments.append(seg[pos:match.start()])
                next_segments.append(dict(token))
                pos = match.end()
            if pos < len(seg):
                next_segments.append(seg[pos:])
        segments = next_segments
    return segments


def _merge_fmt(existing_fmt, outer_fmt: str) -> str | list[str]:
    if not existing_fmt:
        return outer_fmt
    existing_list = existing_fmt if isinstance(existing_fmt, list) else [existing_fmt]
    if outer_fmt in existing_list:
        return _normalize_fmt_value(existing_list) or outer_fmt
    merged = [outer_fmt, *existing_list]
    return _normalize_fmt_value(merged) or outer_fmt


def tag_parts(parts: list, rules: list) -> list:
    if not rules:
        return attach_bullet_notes_to_names(parts or [])
    out = []
    for part in parts or []:
        if isinstance(part, str):
            out.extend(_tag_string_with_rules(part, rules))
            continue
        if isinstance(part, dict) and "html" in part and "fmt" not in part and "name" not in part and "slot" not in part:
            out.append(part)
            continue
        if isinstance(part, dict) and "fmt" in part and isinstance(part.get("text"), str):
            tagged_inner = _tag_string_with_rules(part["text"], rules)
            fmt_raw = part["fmt"]
            fmt_list = fmt_raw if isinstance(fmt_raw, list) else ([fmt_raw] if fmt_raw else [])
            if any(isinstance(x, dict) for x in tagged_inner):
                for item in tagged_inner:
                    if isinstance(item, str):
                        out.append({"fmt": _normalize_fmt_value(fmt_list), "text": item})
                    elif isinstance(item, dict) and "name" in item:
                        tagged_obj = dict(item)
                        outer = tagged_obj.get("fmt")
                        combined = []
                        for f in ([outer] if isinstance(outer, str) and outer else (outer or [])) + fmt_list:
                            if f in INLINE_FORMAT_CLASSES and f not in combined:
                                combined.append(f)
                        if combined:
                            tagged_obj["fmt"] = _normalize_fmt_value(combined)
                        out.append(tagged_obj)
                    else:
                        out.append(item)
                continue
        out.append(part)
    return clean_parts(out)


def tokenize_footnote_html(note_html: str, rules: list) -> list:
    """Convert sanitized footnote HTML into structured parts and tag names/slots."""
    soup = BeautifulSoup(note_html, "html.parser")
    parts: list = []

    def walk(node, fmt_stack: list[str]) -> None:
        if isinstance(node, NavigableString):
            text = str(node).replace("\u2060", "")
            if text:
                fmt_val = _normalize_fmt_value(fmt_stack)
                parts.append({"fmt": fmt_val, "text": text} if fmt_val else text)
            return
        if not isinstance(node, Tag):
            return

        href = node.get("href", "")
        if node.name == "a" and "BulletNotes.html#" in href:
            parts.append({"note": href.split("#", 1)[1]})
            return

        if node.name == "a" and href:
            clean_a = BeautifulSoup(str(node), "html.parser").find("a")
            if clean_a:
                for nested in list(clean_a.find_all("a")):
                    nested.unwrap()
                parts.append({"html": str(clean_a)})
            return

        if node.name == "br":
            parts.append({"fmt": "br", "text": ""})
            return

        cls = detect_inline_format(node)
        next_stack = [*fmt_stack, cls] if (cls and cls not in fmt_stack) else fmt_stack
        for child in node.children:
            walk(child, next_stack)

    for child in soup.contents:
        walk(child, [])

    cleaned = clean_parts(parts)
    return tag_parts(cleaned, rules) if rules else cleaned


def load_footnote_overrides(data_dir: Path) -> dict:
    path = data_dir / "footnote_overrides.json"
    if not path.exists():
        return {}
    data = json.loads(path.read_text(encoding="utf-8"))
    return data if isinstance(data, dict) else {}


def tag_book_data(data: dict, rules: list) -> dict:
    for block in data.get("blocks", []):
        if block.get("type") == "heading" and isinstance(block.get("text"), str) and rules:
            tagged_heading = _tag_string_with_rules(block["text"], rules)
            if any(isinstance(x, dict) for x in tagged_heading):
                block["text_parts"] = clean_parts(tagged_heading)
        if "parts" in block:
            block["parts"] = tag_parts(block["parts"], rules)
        if block.get("type") == "list":
            block["items"] = [tag_parts(item, rules) for item in block.get("items", [])]
    return data


def infer_book_code(usfm_text: str, input_path: Path, html_filename: str) -> str:
    mapped = match_book_prefix(input_path)
    if mapped:
        return mapped[0]
    m = re.search(r"^\\id\s+([A-Za-z0-9]{3})\b", usfm_text, flags=re.MULTILINE)
    if m:
        code = m.group(1).upper()
        if code in BOOK_CODE_TO_FILE:
            return code
    if html_filename.lower() in FILE_TO_BOOK_CODE:
        return FILE_TO_BOOK_CODE[html_filename.lower()]
    stem_m = re.search(r"([A-Za-z0-9]{3})", input_path.stem)
    if stem_m and stem_m.group(1).upper() in BOOK_CODE_TO_FILE:
        return stem_m.group(1).upper()
    return input_path.stem[:3].upper()


def process_sfm_file(
    input_path: Path,
    html_dir: Path,
    data_dir: Path,
    rules: list,
    bullet_notes_path: Path | None = None,
    no_tag: bool = False,
    footnote_overrides: dict | None = None,
    scripture_href_template: str = SCRIPTURE_HREF_TEMPLATE,
) -> tuple[Path, Path]:
    resolved_bullet_path = resolve_bullet_notes_path(bullet_notes_path, html_dir)
    set_bullet_word_map(load_bullet_notes(resolved_bullet_path))

    usfm_text = input_path.read_text(encoding="utf-8")

    mapped = match_book_prefix(input_path)
    if mapped:
        book_code, html_name, display_title = mapped
    else:
        probe_parsed = parse_usfm(usfm_text, strip_names=True, href_template=V1_SCRIPTURE_HREF_TEMPLATE)
        html_name = get_output_filename(probe_parsed)
        book_code = infer_book_code(usfm_text, input_path, html_name)
        display_title = probe_parsed.get("book_name") or book_code

    # v1 HTML keeps standalone <Book>.html#<anchor> links.
    v1_parsed = parse_usfm(usfm_text, strip_names=True, href_template=V1_SCRIPTURE_HREF_TEMPLATE)
    if mapped:
        if not v1_parsed.get("book_name"):
            v1_parsed["book_name"] = display_title
        if not v1_parsed.get("picker_book_name"):
            v1_parsed["picker_book_name"] = display_title
    html_dir.mkdir(parents=True, exist_ok=True)
    html_out_path = html_dir / html_name
    html_out_path.write_text(
        render_html(
            v1_parsed,
            output_filename=html_name,
            strip_numbers=True,
            scripture_href_template=V1_SCRIPTURE_HREF_TEMPLATE,
        ),
        encoding="utf-8",
    )

    # v1SO JSON uses index.html?book={code}#{anchor} links.
    so_parsed = parse_usfm(usfm_text, strip_names=False, href_template=scripture_href_template)
    if mapped:
        if not so_parsed.get("book_name"):
            so_parsed["book_name"] = display_title
        if not so_parsed.get("picker_book_name"):
            so_parsed["picker_book_name"] = display_title
    numbered_html = render_html(
        so_parsed,
        output_filename=html_name,
        strip_numbers=False,
        scripture_href_template=scripture_href_template,
    )
    book_json = parse_html_to_book_json(numbered_html, book_code)
    final_json = book_json if no_tag else tag_book_data(book_json, rules)

    if not no_tag and rules and isinstance(final_json.get("footnotes"), dict):
        overrides = footnote_overrides or {}
        tokenized_notes = {}
        for fn_id, note_html in final_json["footnotes"].items():
            parts = tokenize_footnote_html(note_html, rules)
            override_entry = overrides.get(f"{book_code}:{fn_id}") or overrides.get(fn_id)
            if isinstance(override_entry, dict):
                variant_map = {"default": parts}
                for style_key, style_val in override_entry.items():
                    if style_key == "default":
                        continue
                    if isinstance(style_val, str):
                        variant_map[style_key] = tokenize_footnote_html(style_val, rules)
                    elif isinstance(style_val, list):
                        variant_map[style_key] = attach_bullet_notes_to_names(style_val)
                tokenized_notes[fn_id] = variant_map
            else:
                tokenized_notes[fn_id] = parts
        final_json["footnotes"] = tokenized_notes

    books_dir = data_dir / "books"
    books_dir.mkdir(parents=True, exist_ok=True)
    json_out_path = books_dir / f"{book_code}.json"
    json_out_path.write_text(json.dumps(final_json, ensure_ascii=False, indent=2), encoding="utf-8")

    return html_out_path, json_out_path


def discover_sfm_inputs(root: Path) -> list[Path]:
    if root.is_file():
        return [root]

    candidates = [root / "v1" / "SFM", root / "SFM", root]
    for sfm_dir in candidates:
        if sfm_dir.is_dir():
            files = sorted(
                f for f in sfm_dir.iterdir()
                if f.is_file() and f.suffix.lower() in SFM_EXTENSIONS
            )
            if files:
                return files
    return []


def resolve_layout_dirs(root: Path, html_dir: Path | None, data_dir: Path | None) -> tuple[Path, Path]:
    base = root if root.is_dir() else root.parent
    return html_dir or (base / "v1"), data_dir or (base / "v1SO" / "data")


def main() -> None:
    parser = argparse.ArgumentParser(description="Standalone SFM/USFM unpacker for v1 HTML and v1SO JSON.")
    parser.add_argument(
        "inputs",
        nargs="*",
        type=Path,
        default=[Path(".")],
        help="Project root (default: .), SFM directory, or SFM file(s)",
    )
    parser.add_argument("--html-dir", type=Path, default=None, help="Override HTML output directory (default: <root>/v1)")
    parser.add_argument("--data-dir", type=Path, default=None, help="Override data directory (default: <root>/v1SO/data)")
    parser.add_argument("--bullet-notes-file", type=Path, default=None, help="Optional bulletnotes.json path")
    parser.add_argument(
        "--scripture-href-template",
        default=SCRIPTURE_HREF_TEMPLATE,
        help="Template for v1SO scripture links (supports {code}, {anchor}, {file}; default: index.html?book={code}#{anchor})",
    )
    parser.add_argument("--no-tag", action="store_true", help="Skip tagging JSON with names.json and lexicon.json")
    args = parser.parse_args()

    for target in args.inputs:
        html_dir, data_dir = resolve_layout_dirs(target, args.html_dir, args.data_dir)
        bullet_path = resolve_bullet_notes_path(args.bullet_notes_file, html_dir)
        set_bullet_word_map(load_bullet_notes(bullet_path))

        rules = [] if args.no_tag else build_tag_rules(data_dir / "names.json", data_dir / "lexicon.json")
        footnote_overrides = {} if args.no_tag else load_footnote_overrides(data_dir)

        files = discover_sfm_inputs(target)
        if not files:
            print(f"No SFM/USFM files found for {target}")
            continue

        for sfm_path in files:
            html_p, json_p = process_sfm_file(
                sfm_path,
                html_dir,
                data_dir,
                rules,
                bullet_path,
                no_tag=args.no_tag,
                footnote_overrides=footnote_overrides,
                scripture_href_template=args.scripture_href_template,
            )
            print(f"Wrote {html_p} and {json_p}")


if __name__ == "__main__":
    main()
