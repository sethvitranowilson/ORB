import argparse
import re
from pathlib import Path
from bs4 import BeautifulSoup, NavigableString, Tag

SUPERSCRIPT_DIGITS = str.maketrans("0123456789", "⁰¹²³⁴⁵⁶⁷⁸⁹")
ND_PATTERN = re.compile(r"\b(?:the\s+LORD|LORD)\b")

# Paragraph/line USFM markers mapped directly to <p class="<marker>">
# Ordered longest-first within prefixes so markers like pmo, pi1, li1, q1 match cleanly.
PARAGRAPH_MARKERS = (
    "pmo",
    "pmc",
    "pmr",
    "pm",
    "pi4",
    "pi3",
    "pi2",
    "pi1",
    "pi",
    "ph3",
    "ph2",
    "ph1",
    "ph",
    "qm3",
    "qm2",
    "qm1",
    "qm",
    "q5",
    "q4",
    "q3",
    "q2",
    "q1",
    "qr",
    "qc",
    "qd",
    "qs",
    "qa",
    "q",
    "lim4",
    "lim3",
    "lim2",
    "lim1",
    "lim",
    "li5",
    "li4",
    "li3",
    "li2",
    "li1",
    "li",
    "lh",
    "lf",
    "ili2",
    "ili1",
    "ili",
    "io4",
    "io3",
    "io2",
    "io1",
    "iot",
    "io",
    "is2",
    "is1",
    "is",
    "ipi",
    "ipq",
    "imq",
    "ip",
    "im",
    "iq3",
    "iq2",
    "iq1",
    "iq",
    "ib",
    "po",
    "pr",
    "cls",
    "mi",
    "nb",
    "pc",
    "m",
    "p",
)
PARAGRAPH_MARKER_ALT = "|".join(PARAGRAPH_MARKERS)

# Inline character USFM markers mapped to <span class="<marker>">...</span>
CHAR_MARKERS = (
    "addpn",
    "bdit",
    "fqa",
    "litl",
    "liv3",
    "liv2",
    "liv1",
    "liv",
    "add",
    "bk",
    "dc",
    "k",
    "lit",
    "nd",
    "ord",
    "pn",
    "png",
    "qt",
    "rq",
    "sig",
    "sls",
    "tl",
    "wj",
    "em",
    "bd",
    "it",
    "no",
    "sc",
    "sup",
    "ndx",
    "rb",
    "pro",
    "va",
    "vp",
    "ca",
    "cp",
    "w",
    "wg",
    "wh",
    "wa",
    "lik",
    "fq",
    "fk",
    "fl",
    "fw",
    "fp",
    "fv",
    "ft",
    "xo",
    "xt",
    "xk",
    "xq",
)
CHAR_MARKER_ALT = "|".join(CHAR_MARKERS)

# Update filenames to match your repository's generated HTML files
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
    ("Haggai", "Haggai_formatted.html"),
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

# Build lookup from normalized book names and aliases to target HTML filename
BOOK_NAME_TO_FILE: dict[str, str] = {}
for _title, _fname in BIBLE_BOOKS:
    BOOK_NAME_TO_FILE[_title.lower()] = _fname
    BOOK_NAME_TO_FILE[_title.lower().replace(" ", "")] = _fname

BOOK_ALIASES: dict[str, str] = {
    "song of songs": "Song_of_Solomon.html",
    "song": "Song_of_Solomon.html",
    "psalm": "Psalms.html",
    "1 sam": "1_Samuel.html",
    "2 sam": "2_Samuel.html",
    "1 kgs": "1_Kings.html",
    "2 kgs": "2_Kings.html",
    "1 chr": "1_Chronicles.html",
    "2 chr": "2_Chronicles.html",
    "1 cor": "1_Corinthians.html",
    "2 cor": "2_Corinthians.html",
    "1 thess": "1_Thessalonians.html",
    "2 thess": "2_Thessalonians.html",
    "1 tim": "1_Timothy.html",
    "2 tim": "2_Timothy.html",
    "1 pet": "1_Peter.html",
    "2 pet": "2_Peter.html",
    "1 jn": "1_John.html",
    "2 jn": "2_John.html",
    "3 jn": "3_John.html",
    "rev": "Revelation.html",
}
BOOK_NAME_TO_FILE.update(BOOK_ALIASES)

_BOOK_NAMES_SORTED = sorted(BOOK_NAME_TO_FILE.keys(), key=len, reverse=True)
_BOOK_REGEX_ALT = "|".join(re.escape(name) for name in _BOOK_NAMES_SORTED)

# Matches e.g. "2 Peter 3:3", "Leviticus 25:25–55", "Jude 1:9"
VERSE_REF_PATTERN = re.compile(
    rf"\b({_BOOK_REGEX_ALT})\s+(\d+):(\d+)(?:\s*[–—-]\s*\d+)?",
    re.IGNORECASE,
)

# Matches e.g. "(2 Peter 3:1–7)" or "(2 Peter 3:1-7)" or "(Romans 16:25–27)"
SECTION_VERSE_RANGE_PATTERN = re.compile(
    rf"\b({_BOOK_REGEX_ALT})\s+(\d+):(\d+)(?:\s*[–—-]\s*\d+)?",
    re.IGNORECASE,
)

# Matches e.g. "(2 Peter 3)" or "(2 Peter 3:1–7)" when no verse is given
SECTION_CHAPTER_ONLY_PATTERN = re.compile(
    rf"\b({_BOOK_REGEX_ALT})\s+(\d+)\b",
    re.IGNORECASE,
)

# Matches lists of 2-3 letter uppercase acronyms like "NE, WH, BYZ, and TR"
ACRONYM_LIST_PATTERN = re.compile(
    r"(?:^|(?<=[\s(;]))([A-Z]{2,3}(?:\s*,\s*[A-Z]{2,3})*(?:,?\s+(?:and|or)\s+[A-Z]{2,3}))(\s+)([^;.(]+?)([;.(]|$)"
)

# Matches "translated as <text>" or "translated <words> as <text>"
TRANSLATED_AS_PATTERN = re.compile(
    r"(\btranslated\b(?:[^;.(]*?)\bas\s+)([^;.(]+?)([;.(]|$)",
    re.IGNORECASE,
)

# Matches "<CapitalizedWord> means <text>"
CAPITALIZED_MEANS_PATTERN = re.compile(
    r"(\b[A-Z][A-Za-z’'-]*\s+means\s+)([^;.(]+?)([;.(]|$)"
)

# Matches a footnote starting with "Greek" or "Hebrew"
LEADING_LANG_PATTERN = re.compile(
    r"^((?:Greek|Hebrew)\b[^;.(]*?)(\s+)([^;.(]+?)([;.(]|$)"
)

# Recognizes an individual OT textual/manuscript source so we can target only the last one
OT_WITNESS_PATTERN = re.compile(
    r"\b(?:(?:Most|Many|Some|A\s+few|All)\s+)?(?:"
    r"Hebrew\s+manuscripts?|Hebrew|SP|Samaritan(?:\s+Pentateuch)?|"
    r"LXX|Vulgate|Syriac|Masoretic(?:\s+Text)?|"
    r"Dead\s+Sea\s+Scrolls?|Targum|Peshitta|"
    r"Aquila|Symmachus|Theodotion|Old\s+Latin|manuscripts?|MSS?"
    r")\b",
    re.IGNORECASE,
)


def to_superscript(num_str: str) -> str:
    return num_str.translate(SUPERSCRIPT_DIGITS)


def clean_text(text: str) -> str:
    """Normalize internal spaces/tabs without altering wording or punctuation."""
    return re.sub(r"[ \t]+", " ", text).strip()


def normalize_inline_char_markers(text: str) -> str:
    """
    Convert inline USFM character markers (including nested '+' variants and
    \\w lemma="foo"|word\\w*) into HTML <span class="<tag>">...</span> elements.
    """
    cleaned = re.sub(r"\\x\s+.*?\\x\*", "", text)
    cleaned = re.sub(r"\\fig\s+.*?\\fig\*", "", cleaned)

    cleaned = re.sub(
        r"\\\+?fqa\s+(.+?)(?=\\\+?(?:fqa\*|f\*|[a-z]+\d*\b)|$)",
        lambda m: f'<span class="fqa">{m.group(1).strip()}</span>',
        cleaned,
    )

    def repl_char(m: re.Match) -> str:
        tag = m.group(1)
        inner = m.group(2)
        if "|" in inner:
            inner = inner.split("|", 1)[1]
        return f'<span class="{tag}">{inner.strip()}</span>'

    cleaned = re.sub(
        rf"\\\+?({CHAR_MARKER_ALT})\s+(.*?)\\\+?\1\*",
        repl_char,
        cleaned,
    )
    cleaned = re.sub(rf"\\\+?(?:{CHAR_MARKER_ALT})\*", "", cleaned)
    return clean_text(cleaned)


def resolve_book_file(raw_book: str) -> str | None:
    key = re.sub(r"\s+", " ", raw_book.strip().lower())
    return BOOK_NAME_TO_FILE.get(key)


def linkify_verse_refs_in_text(text: str, section_mode: bool = False) -> str:
    """
    Convert verse/section references into ORB v1.0 HTML links that open in a new tab.
    In section_mode:
      - If a chapter:verse is present (e.g., "2 Peter 3:1–7" or "Romans 16:25–27"),
        links to "<BookFile>.html#<chapter>-<verse>".
      - Otherwise (e.g., "2 Peter 3"), links to "<BookFile>.
