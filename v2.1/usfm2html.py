import argparse
import json
import re
from pathlib import Path
from bs4 import BeautifulSoup, NavigableString, Tag

SUPERSCRIPT_DIGITS = str.maketrans("0123456789", "⁰¹²³⁴⁵⁶⁷⁸⁹")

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

# Strip trailing disambiguation numbers from specific names while preserving the name.
NUMBERED_NAME_PATTERN = re.compile(
    r"\b(Jacob)2\b|\b(Joseph)2\b|\b(Judah)\d+\b|\b(Nazareth)[12]\b|\b(Nazarene)1\b|\b([Mm]essenger)[23](s)?\b|\b([Tt]homas)2\b"
)

# Verse marker token pattern: supports single verse (\v 1) and merged ranges (\v 7–8, \v 7\u2060–8)
VERSE_TOKEN_RE = re.compile(r"\\v\s+(\d+)(?:[\u200b-\u206f\s]*[–—-][\u200b-\u206f\s]*(\d+))?")
VERSE_SPLIT_PATTERN = r"(\\v\s+\d+(?:[\u200b-\u206f\s]*[–—-][\u200b-\u206f\s]*\d+)?)[ \t]*"

# Map bulleted word/phrase forms (case-insensitive) to BulletNotes.html#<anchor>.
# Ordered longest-first so longer forms match before shorter ones.
BULLET_WORD_TO_ANCHOR: dict[str, str] = {
    # Existing v2.0 entries
    "communities": "community",
    "community": "community",
    "gatherings": "community",
    "gathering": "community",
    "assemblies": "community",
    "assembly": "community",
    "judeans": "Jews",
    "judean": "Jews",
    "jewish": "Jews",
    "jews": "Jews",
    "jew": "Jews",
    "depths": "deep",
    "deep": "deep",
    "accuser": "Accuser",
    "satan": "Accuser",
    "cleanses": "cleanse",
    "cleansed": "cleanse",
    "cleansing": "cleanse",
    "cleanse": "cleanse",
    "homes": "home",
    "home": "home",
    "jacob": "Jacob",
    "judea": "Judea",
    "kerubs": "kerub",
    "kerub": "kerub",
    "miriam": "Miriam",
    "monsters": "monster",
    "monster": "monster",
    "rock": "Rock",
    "underworld": "Underworld",
    "declassifies": "secret",
    "declassifying": "secret",
    "declassified": "secret",
    "secrets": "secret",
    "secret": "secret",
    # Requested additions
    "acknowledges": "acknowledge",
    "acknowledged": "acknowledge",
    "acknowledging": "acknowledge",
    "acknowledge": "acknowledge",
    "sons": "sons",
    "descendants": "descendant",
    "descendant": "descendant",
    "servants": "slave",
    "servant": "slave",
    "slaves": "slave",
    "slave": "slave",
    "souls": "soul",
    "soul": "soul",
    "name": "name",
    "feared": "fear",
    "fears": "fear",
    "fearing": "fear",
    "afraid": "fear",
    "fear": "fear",
    "remembers": "remember",
    "remembered": "remember",
    "remembering": "remember",
    "remember": "remember",
    "offspring": "offspring",
    "horn": "horn",
    "law": "law",
    "nations": "peoples",
    "nation": "peoples",
    "peoples": "peoples",
    "people": "peoples",
    "foreigners": "peoples",
    "foreigner": "peoples",
    "spirits": "spirit",
    "spirit": "spirit",
    "truly": "truly",
    "skin-defiled": "defiled",
    "defiling": "defiled",
    "defiled": "defiled",
    "sons and daughters of adam": "son of a human",
    "son of the human": "son of a human",
    "son of a human": "son of a human",
    "sons of adam": "son of a human",
    "son of adam": "son of a human",
    "wail": "wail",
    "brothers and sisters": "brother",
    "brothers": "brother",
    "brother": "brother",
    "stumbling": "tripped up",
    "stumbles": "tripped up",
    "stumble": "tripped up",
    "tripping": "tripped up",
    "tripped": "tripped up",
    "trips": "tripped up",
    "trip": "tripped up",
    "i’m the one": "I’m the One",
    "i'm the one": "I’m the One",
    "reveres": "revere",
    "revered": "revere",
    "revering": "revere",
    "reverence": "revere",
    "homage": "revere",
    "revere": "revere",
}
_BULLET_TERMS_SORTED = sorted(BULLET_WORD_TO_ANCHOR.keys(), key=len, reverse=True)
_BULLET_TERMS_ALT = "|".join(
    re.escape(term).replace(r"’", r"[’']").replace(r"\ ", r"\s+")
    for term in _BULLET_TERMS_SORTED
)

BULLET_CHARS = "•∙◦▪"
_BULLET_ANY = f"[{BULLET_CHARS}]"

# Strip ALL double bullets unconditionally before any other bullet-note logic.
DOUBLE_BULLET_PATTERN = re.compile(rf"{_BULLET_ANY}{{2}}[ \t]*")

# Single bullet immediately before a target word/phrase -> replace bullet with <a href="BulletNotes.html#<anchor>">•</a>
SINGLE_BULLET_WORD_PATTERN = re.compile(
    rf"({_BULLET_ANY})({_BULLET_TERMS_ALT})\b",
    re.IGNORECASE,
)

# Closing quotes, closing parentheses, and sentence-ending punctuation that
# footnote markers should appear after when at the end of a quote/sentence.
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

# Build lookup from normalized book names and aliases to target HTML filename
BOOK_NAME_TO_FILE: dict[str, str] = {}
for _title, _fname in BIBLE_BOOKS:
    BOOK_NAME_TO_FILE[_title.lower()] = _fname
    BOOK_NAME_TO_FILE[_title.lower().replace(" ", "")] = _fname

BOOK_ALIASES: dict[str, str] = {
    "ecclesiastes": "Ecclesiastes.html",
    "ecc": "Ecclesiastes.html",
    "song of songs": "Song_of_Solomon.html",
    "song": "Song_of_Solomon.html",
    "sng": "Song_of_Solomon.html",
    "psalm": "Psalms.html",
    "mt": "Matthew.html",
    "matt": "Matthew.html",
    "mk": "Mark.html",
    "mrk": "Mark.html",
    "lk": "Luke.html",
    "luk": "Luke.html",
    "jn": "John.html",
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

# Matches chapter-only references in footnotes, e.g. "Genesis 3" or "1 Kings 17–18"
FOOTNOTE_CHAPTER_REF_PATTERN = re.compile(
    rf"\b({_BOOK_REGEX_ALT})\s+(\d+)(?:\s*[–—-]\s*(\d+))?(?!\s*:)\b",
    re.IGNORECASE,
)

SECTION_VERSE_RANGE_PATTERN = re.compile(
    rf"\b({_BOOK_REGEX_ALT})\s+(\d+):(\d+)(?:\s*[–—-]\s*\d+)?",
    re.IGNORECASE,
)

SECTION_CHAPTER_ONLY_PATTERN = re.compile(
    rf"\b({_BOOK_REGEX_ALT})\s+(\d+)\b",
    re.IGNORECASE,
)

ORDINAL_UNICODE_MAP = {
    "1ˢᵗ": "1<sup>st</sup>",
    "2ⁿᵈ": "2<sup>nd</sup>",
    "3ʳᵈ": "3<sup>rd</sup>",
    "1st": "1<sup>st</sup>",
    "2nd": "2<sup>nd</sup>",
    "3rd": "3<sup>rd</sup>",
}
ORDINAL_UNICODE_PATTERN = re.compile(
    r"(?<!\w)(?:1ˢᵗ|2ⁿᵈ|3ʳᵈ|1st|2nd|3rd)(?!\w)",
    re.IGNORECASE,
)

V2_PRE_TAG_REPLACEMENTS: list[tuple[re.Pattern, str]] = [
    (re.compile(r"\\it\s+you\\it\*#a", re.IGNORECASE), r"<i>you</i> all"),
    (re.compile(r"\\it\s+You\\it\*#g"), r"<i>You</i> guys"),
]

V2_LITERAL_REPLACEMENTS: list[tuple[str, str]] = [
    ("you#g", "you guys"),
    ("You#g", "You guys"),
    ("you#a", "you all"),
    ("You#a", "You all"),
    ("you#f", "you folks"),
    ("You#f", "You folks"),
    ("youyourselves", "you yourselves"),
    ("Youyourselves", "You yourselves"),
    ("you#z", 'you<span class="youpl">#</span>'),
    ("you#v", 'you<span class="youpl">#</span>'),
    ("you#w", 'you<span class="youpl">#</span>'),
    ("you#0", 'you<span class="youpl">#</span>'),
    ("You#z", 'You<span class="youpl">#</span>'),
    ("You#v", 'You<span class="youpl">#</span>'),
    ("You#w", 'You<span class="youpl">#</span>'),
    ("You#0", 'You<span class="youpl">#</span>'),
    ("your#0", 'your<span class="youpl">#</span>'),
    ("your#z", 'your<span class="youpl">#</span>'),
    ("Your#0", 'Your<span class="youpl">#</span>'),
    ("Your#z", 'Your<span class="youpl">#</span>'),
    ("yours#0", 'yours<span class="youpl">#</span>'),
    ("You’ll#0", 'You’ll<span class="youpl">#</span>'),
    ("you’ll#0", 'you’ll<span class="youpl">#</span>'),
    ("You’ve#0", 'You’ve<span class="youpl">#</span>'),
    ("you’ve#0", 'you’ve<span class="youpl">#</span>'),
    ("you’re#0", 'you’re<span class="youpl">#</span>'),
    ("You’re#0", 'You’re<span class="youpl">#</span>'),
    ("You'll#0", 'You\'ll<span class="youpl">#</span>'),
    ("you'll#0", 'you\'ll<span class="youpl">#</span>'),
    ("You've#0", 'You\'ve<span class="youpl">#</span>'),
    ("you've#0", 'you\'ve<span class="youpl">#</span>'),
    ("you're#0", 'you\'re<span class="youpl">#</span>'),
    ("You're#0", 'You\'re<span class="youpl">#</span>'),
    ("guys#", "guys"),
    ("everybody#0", "everybody"),
]

_CONTRACTION_MARKER_RE = re.compile(r"\b([Yy]ou[’'](?:ll|ve|re|d|m))#(?:0|z|v|w)\b")


def apply_v2_replacements(text: str) -> str:
    updated = text
    for pattern, repl in V2_PRE_TAG_REPLACEMENTS:
        updated = pattern.sub(repl, updated)
    for old, new in V2_LITERAL_REPLACEMENTS:
        if old in updated:
            updated = updated.replace(old, new)
    updated = _CONTRACTION_MARKER_RE.sub(r'\1<span class="youpl">#</span>', updated)
    return updated


def to_superscript(num_str: str) -> str:
    return num_str.translate(SUPERSCRIPT_DIGITS)


def strip_all_double_bullets(text: str) -> str:
    return DOUBLE_BULLET_PATTERN.sub("", text)


def clean_text(text: str) -> str:
    return re.sub(r"[ \t]+", " ", text).strip()


def _replace_outside_tags(html_or_text: str, pattern: re.Pattern, repl_fn) -> str:
    tokens = re.split(r"(<[^>]+>)", html_or_text)
    for i, tok in enumerate(tokens):
        if tok and not tok.startswith("<"):
            tokens[i] = pattern.sub(repl_fn, tok)
    return "".join(tokens)


def _replace_outside_anchors(html_text: str, pattern: re.Pattern, repl_fn) -> str:
    tokens = re.split(r"(<a\b[^>]*>.*?</a>|<[^>]+>)", html_text, flags=re.IGNORECASE | re.DOTALL)
    for i, tok in enumerate(tokens):
        if tok and not tok.startswith("<"):
            tokens[i] = pattern.sub(repl_fn, tok)
    return "".join(tokens)


def format_ordinal_book_title(text: str) -> str:
    def _repl(m: re.Match) -> str:
        token = m.group(0)
        return ORDINAL_UNICODE_MAP.get(token.lower(), ORDINAL_UNICODE_MAP.get(token, token))

    return _replace_outside_tags(text, ORDINAL_UNICODE_PATTERN, _repl)


def strip_numbered_names(text: str) -> str:
    def _repl_name(m: re.Match) -> str:
        if m.group(6):
            return m.group(6) + (m.group(7) or "")
        return (
            m.group(1)
            or m.group(2)
            or m.group(3)
            or m.group(4)
            or m.group(5)
            or m.group(8)
            or m.group(0)
        )

    return _replace_outside_tags(text, NUMBERED_NAME_PATTERN, _repl_name)


def linkify_bullet_notes(text: str) -> str:
    without_double = _replace_outside_tags(
        strip_all_double_bullets(text), DOUBLE_BULLET_PATTERN, lambda _m: ""
    )
    normalized_bullets = re.sub(_BULLET_ANY, "•", without_double)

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


def normalize_inline_char_markers(text: str) -> str:
    text = strip_all_double_bullets(text)
    text = apply_v2_replacements(text)

    cleaned = re.sub(r"\\\+?x\s+.*?\\\+?x\*", "", text)
    cleaned = re.sub(r"\\\+?fig\s+.*?\\\+?fig\*", "", cleaned)

    def repl_char(m: re.Match) -> str:
        tag = m.group(1)
        inner = m.group(2)
        if "|" in inner:
            inner = inner.split("|", 1)[1]
        return f'<span class="{tag}">{inner.strip()}</span>'

    def _repl_fqa_pair(m: re.Match) -> str:
        inner = m.group(1)
        for _ in range(4):
            updated_inner = re.sub(
                rf"\\\+?({CHAR_MARKER_ALT})\s+((?:(?!\\\+?(?:{CHAR_MARKER_ALT})\b|\\[a-z]+\d*\b).)*?)\\\+?\1\*",
                repl_char,
                inner,
            )
            if updated_inner == inner:
                break
            inner = updated_inner
        for _ in range(4):
            updated_inner = re.sub(
                rf"\\\+?({CHAR_MARKER_ALT})\s+(.*?)\\\+?\1\*",
                repl_char,
                inner,
            )
            if updated_inner == inner:
                break
            inner = updated_inner
        inner = re.sub(rf"\\\+?(?:{CHAR_MARKER_ALT})\*", "", inner)
        inner = re.sub(rf"\\\+?(?:{CHAR_MARKER_ALT})\b\s*", "", inner)
        return f'<span class="fqa">{inner.strip()}</span>'

    cleaned = re.sub(r"\\\+?fqa\s+(.*?)\\\+?fqa\*", _repl_fqa_pair, cleaned)

    cleaned = re.sub(
        r"\\\+?fqa\s+(.+?)(?=\\\+?(?:fqa\*|f\*|[a-z]+\d*\b)|$)",
        lambda m: f'<span class="fqa">{m.group(1).strip()}</span>',
        cleaned,
    )

    for _ in range(4):
        updated = re.sub(
            rf"\\\+?({CHAR_MARKER_ALT})\s+((?:(?!\\\+?(?:{CHAR_MARKER_ALT})\b|\\[a-z]+\d*\b).)*?)\\\+?\1\*",
            repl_char,
            cleaned,
        )
        if updated == cleaned:
            break
        cleaned = updated

    for _ in range(4):
        updated = re.sub(
            rf"\\\+?({CHAR_MARKER_ALT})\s+(.*?)\\\+?\1\*",
            repl_char,
            cleaned,
        )
        if updated == cleaned:
            break
        cleaned = updated

    cleaned = re.sub(
        r"\\\+?nd\s+([^<\\\n]+?)(?=\\\+?nd\*|[.,:;?!]|$)",
        lambda m: f'<span class="nd">{m.group(1).strip()}</span>',
        cleaned,
    )
    cleaned = re.sub(rf"\\\+?(?:{CHAR_MARKER_ALT})\*", "", cleaned)
    cleaned = re.sub(rf"\\\+?(?:{CHAR_MARKER_ALT})\b\s*", "", cleaned)

    cleaned = apply_v2_replacements(cleaned)
    cleaned = strip_numbered_names(cleaned)
    cleaned = linkify_bullet_notes(cleaned)
    return clean_text(cleaned)


def resolve_book_file(raw_book: str) -> str | None:
    key = re.sub(r"\s+", " ", raw_book.strip().lower())
    return BOOK_NAME_TO_FILE.get(key)


def _verse_in_ranges(chap: int, verse_start: int, verse_end: int, ranges: list[tuple[int, int, int, int]]) -> bool:
    v_key = (chap, verse_start)
    v_end_key = (chap, verse_end)
    for sc, sv, ec, ev in ranges:
        start_key = (sc, sv)
        end_key = (ec, ev)
        if not (v_end_key < start_key or v_key > end_key):
            return True
    return False


def is_verse_in_portions(
    book_file: str,
    chap: int,
    verse: int,
    portions_map: dict[str, list[tuple[int, int, int, int]]] | None,
) -> bool:
    if not portions_map:
        return True
    ranges = portions_map.get(book_file)
    if not ranges:
        return False
    return _verse_in_ranges(chap, verse, verse, ranges)


def is_chapter_in_portions(
    book_file: str,
    chap_start: int,
    chap_end: int,
    portions_map: dict[str, list[tuple[int, int, int, int]]] | None,
) -> bool:
    if not portions_map:
        return True
    ranges = portions_map.get(book_file)
    if not ranges:
        return False
    c_start = min(chap_start, chap_end)
    c_end = max(chap_start, chap_end)
    for sc, _sv, ec, _ev in ranges:
        if not (c_end < sc or c_start > ec):
            return True
    return False


def linkify_verse_refs_in_text(
    text: str,
    section_mode: bool = False,
    portions_map: dict[str, list[tuple[int, int, int, int]]] | None = None,
    default_book_file: str | None = None,
) -> str:
    if section_mode:
        if re.search(VERSE_REF_PATTERN, text):
            def repl_sec_verse(m: re.Match) -> str:
                book_file = resolve_book_file(m.group(1))
                if not book_file:
                    return m.group(0)
                chap = m.group(2)
                verse = m.group(3)
                return (
                    f'<a href="{book_file}#{chap}-{verse}" '
                    f'target="_blank" rel="noopener noreferrer">{m.group(0)}</a>'
                )

            return SECTION_VERSE_RANGE_PATTERN.sub(repl_sec_verse, text)

        def repl_sec_chap(m: re.Match) -> str:
            book_file = resolve_book_file(m.group(1))
            if not book_file:
                return m.group(0)
            chap = m.group(2)
            return (
                f'<a href="{book_file}#chapter{chap}" '
                f'target="_blank" rel="noopener noreferrer">{m.group(0)}</a>'
            )

        return SECTION_CHAPTER_ONLY_PATTERN.sub(repl_sec_chap, text)

    nbsp_verse_tail = r"(?:,\s*(?:\u00a0|&nbsp;)\d+(?:\s*[–—-]\s*\d+)?)*"
    chained_ref_re = re.compile(
        rf"(?P<sep>(?:,|;|\band\b|\bor\b)\s*)(?P<c_chap>\d+):(?P<c_verse>\d+)(?:\s*[–—-]\s*\d+)?{nbsp_verse_tail}",
        re.IGNORECASE,
    )
    standalone_cv_re = re.compile(
        rf"(?<!\d)(?P<s_chap>\d+):(?P<s_verse>\d+)(?:\s*[–—-]\s*\d+)?{nbsp_verse_tail}(?!\d)"
    )
    combined_fn_re = re.compile(
        rf"(?P<full_ref>\b(?P<book>{_BOOK_REGEX_ALT})\s+(?P<chap>\d+):(?P<verse>\d+)(?:\s*[–—-]\s*\d+)?{nbsp_verse_tail})"
        rf"|{chained_ref_re.pattern}",
        re.IGNORECASE,
    )

    last_book_file: str | None = None

    def _build_verse_link(book_file: str, chap: str, verse: str, label: str) -> str:
        if is_verse_in_portions(book_file, int(chap), int(verse), portions_map):
            return f'<a href="{book_file}#{chap}-{verse}">{label}</a>'
        return (
            f'<a href="../v1/{book_file}#{chap}-{verse}" '
            f'target="_blank" rel="noopener noreferrer">{label}</a>'
        )

    def repl_fn_combined(m: re.Match) -> str:
        nonlocal last_book_file
        full_ref = m.group("full_ref")
        if full_ref:
            book_file = resolve_book_file(m.group("book"))
            if not book_file:
                last_book_file = None
                return full_ref
            last_book_file = book_file
            return _build_verse_link(book_file, m.group("chap"), m.group("verse"), full_ref)

        sep = m.group("sep") or ""
        chap = m.group("c_chap")
        verse = m.group("c_verse")
        target_book = last_book_file or default_book_file
        if not target_book or not chap or not verse:
            return m.group(0)
        ref_text = m.group(0)[len(sep):]
        return sep + _build_verse_link(target_book, chap, verse, ref_text)

    parts = re.split(r"(<a\b[^>]*>.*?</a>|<[^>]+>)", text, flags=re.IGNORECASE | re.DOTALL)
    for i, part in enumerate(parts):
        if not part or part.startswith("<"):
            if part.startswith("<a "):
                href_m = re.search(r'href="(?:\.\./v1/)?([^"#]+)#', part)
                if href_m:
                    last_book_file = href_m.group(1)
            continue
        segment = combined_fn_re.sub(repl_fn_combined, part)
        if default_book_file:
            def repl_standalone_cv(m: re.Match) -> str:
                return _build_verse_link(
                    default_book_file,
                    m.group("s_chap"),
                    m.group("s_verse"),
                    m.group(0),
                )
            segment = _replace_outside_anchors(segment, standalone_cv_re, repl_standalone_cv)
        parts[i] = segment
    linked = "".join(parts)

    def repl_fn_chapter(m: re.Match) -> str:
        book_file = resolve_book_file(m.group(1))
        if not book_file:
            return m.group(0)
        chap_start = int(m.group(2))
        chap_end = int(m.group(3) or m.group(2))
        if is_chapter_in_portions(book_file, chap_start, chap_end, portions_map):
            return f'<a href="{book_file}#chapter{chap_start}">{m.group(0)}</a>'
        return (
            f'<a href="../v1/{book_file}#chapter{chap_start}" '
            f'target="_blank" rel="noopener noreferrer">{m.group(0)}</a>'
        )

    return _replace_outside_anchors(linked, FOOTNOTE_CHAPTER_REF_PATTERN, repl_fn_chapter)


def format_footnote_text(
    note_text: str,
    portions_map: dict[str, list[tuple[int, int, int, int]]] | None = None,
    default_book_file: str | None = None,
) -> str:
    with_bullets = linkify_bullet_notes(note_text)
    return linkify_verse_refs_in_text(
        with_bullets,
        section_mode=False,
        portions_map=portions_map,
        default_book_file=default_book_file,
    )


def load_fn2fnrefs(path: Path | None) -> dict[str, list[dict]]:
    if not path or not path.exists():
        return {}
    data = json.loads(path.read_text(encoding="utf-8"))
    return data if isinstance(data, dict) else {}


def _resolve_fn2fn_href(
    rule: dict,
    current_book_file: str,
    portions_map: dict[str, list[tuple[int, int, int, int]]] | None,
) -> str | None:
    target_book = (
        resolve_book_file(rule.get("target_book", ""))
        or rule.get("target_book")
        or current_book_file
    )
    chap = int(rule["target_chap"])
    verse = int(rule["target_verse"])
    anchor = rule["anchor"].lstrip("#")
    same_book = bool(rule.get("same_book", target_book == current_book_file))

    if rule.get("skip_if_outside_portions") and portions_map:
        if not is_verse_in_portions(target_book, chap, verse, portions_map):
            return None

    base_href = f"#{anchor}" if same_book else f"{target_book}#{anchor}"

    if portions_map and not is_verse_in_portions(target_book, chap, verse, portions_map):
        return f"../v1/{target_book}#{anchor}"

    return base_href


def _apply_link_attrs(a_tag: Tag, href: str) -> None:
    a_tag["href"] = href
    if href.startswith("../v1/"):
        a_tag["target"] = "_blank"
        a_tag["rel"] = "noopener noreferrer"
    else:
        a_tag.attrs.pop("target", None)
        a_tag.attrs.pop("rel", None)


def apply_fn2fn_overrides(
    html_str: str,
    output_filename: str,
    fn2fn_rules: dict[str, list[dict]],
    portions_map: dict[str, list[tuple[int, int, int, int]]] | None = None,
) -> str:
    rules = fn2fn_rules.get(output_filename)
    if not rules:
        return html_str

    soup = BeautifulSoup(html_str, "html.parser")
    changed = False

    for rule in rules:
        fn_id = rule.get("fn_id")
        needle = rule.get("text")
        if not fn_id or not needle:
            continue

        href = _resolve_fn2fn_href(rule, output_filename, portions_map)
        if not href:
            continue

        li = soup.find("li", id=fn_id)
        if li is None:
            continue

        replaced_existing = False
        for a_tag in li.find_all("a"):
            if a_tag.get_text() == needle:
                _apply_link_attrs(a_tag, href)
                replaced_existing = True
                changed = True

        if replaced_existing:
            continue

        for text_node in list(li.find_all(string=True)):
            if not isinstance(text_node, NavigableString) or isinstance(text_node, Tag):
                continue
            parent = text_node.parent
            if parent is None or parent.name == "a":
                continue
            if "fn-back" in (parent.get("class") or []):
                continue

            raw = str(text_node)
            if needle not in raw:
                continue

            parts = raw.split(needle)
            frag_nodes = []
            for idx, part in enumerate(parts):
                if part:
                    frag_nodes.append(NavigableString(part))
                if idx < len(parts) - 1:
                    a_tag = soup.new_tag("a")
                    _apply_link_attrs(a_tag, href)
                    a_tag.string = needle
                    frag_nodes.append(a_tag)

            for node in frag_nodes[:-1]:
                text_node.insert_before(node)
            text_node.replace_with(frag_nodes[-1])
            changed = True

    if not changed:
        return html_str

    out = str(soup)
    out = re.sub(r"</body>\s*</html>\s*$", FOOTNOTE_COUNTER_SCRIPT, out)
    out = out.replace("\u00a0", "&nbsp;")
    out = out.replace("&amp;ndash;", "&ndash;")
    return out


def append_parsed_html_fragment(parent: Tag, html_fragment: str) -> None:
    frag = BeautifulSoup(html_fragment, "html.parser")
    for child in list(frag.contents):
        parent.append(child.extract())


def tokenize_inline_parts(
    line: str,
    chap_num: str,
    current_verse: str,
    parts: list,
    portions_map: dict[str, list[tuple[int, int, int, int]]] | None = None,
    default_book_file: str | None = None,
) -> None:
    tokens = re.split(rf"{VERSE_SPLIT_PATTERN}|(\\f\s+.*?\\f\*)", line)
    for tok in tokens:
        if not tok:
            continue
        v_match = VERSE_TOKEN_RE.fullmatch(tok)
        if v_match:
            v_start = v_match.group(1)
            v_end = v_match.group(2)
            parts.append(("verse", (chap_num, v_start, v_end)))
            continue
        fn_match = re.match(r"^\\f\s+(.*?)\\f\*$", tok)
        if fn_match:
            fn_raw = fn_match.group(1)
            fr_match = re.search(r"\\fr\s+(.+?)(?=\\|$)", fn_raw)
            ref_label = clean_text(fr_match.group(1)) if fr_match else (current_verse or f"{chap_num}:0")
            ft_match = re.search(r"\\ft\s+(.*)$", fn_raw)
            raw_note = clean_text(ft_match.group(1)) if ft_match else clean_text(fn_raw)
            raw_note = normalize_inline_char_markers(raw_note)
            note_body = format_footnote_text(
                raw_note,
                portions_map=portions_map,
                default_book_file=default_book_file,
            )
            parts.append(("fn", (chap_num, current_verse or ref_label, ref_label, note_body)))
            continue
        txt = normalize_inline_char_markers(tok)
        if txt:
            txt = linkify_bullet_notes(txt)
            parts.append(("text", txt))


def _can_continue_prev_para(chapters: list[dict]) -> dict | None:
    for prev_ch in reversed(chapters):
        for it in reversed(prev_ch["items"]):
            kind = it["type"]
            if kind in ("heading", "section_ref"):
                return None
            if kind == "para":
                has_content = any(t in ("text", "fn", "verse") for t, _ in it["parts"])
                if not has_content:
                    return None
                if any(t in ("text", "fn") for t, _ in it["parts"]):
                    return it
                return None
    return None


def _normalize_inline_breaks_and_chapters(usfm_text: str) -> str:
    text = re.sub(r"[ \t]+(\\b)(?=\s|$)", r"\n\1", usfm_text)
    text = re.sub(r"[ \t]+(\\m)(?=\s|$)", r"\n\1", text)
    text = re.sub(r"[ \t]+(\\c\s+\d+\b)", r"\n\1", text)
    return text


def parse_usfm(
    usfm_text: str,
    portions_map: dict[str, list[tuple[int, int, int, int]]] | None = None,
) -> dict:
    usfm_text = _normalize_inline_breaks_and_chapters(usfm_text)

    picker_book_name = ""
    display_book_name = ""
    chapters: list[dict] = []
    current_chapter: dict | None = None
    current_verse: str = ""
    pending_stanza_break = False
    pending_poetry_break = False
    pending_section_break = False
    consecutive_empty_p = 0
    pending_b_before_m = False
    pending_m_no_indent = False
    pending_chapter_break_classes: list[str] = []
    pending_chapter_section_break = False
    had_explicit_break = True
    current_marker = "p"
    current_block: dict | None = None
    mid_sentence_chapters: set[str] = set()
    last_line_ended_with_dash = False

    def current_book_file() -> str | None:
        name = re.sub(r"<[^>]+>", "", picker_book_name or display_book_name).strip()
        return resolve_book_file(name) if name else None

    def ensure_chapter(c_num: str, continuation: bool = False) -> dict:
        nonlocal current_chapter, current_verse, current_block, pending_stanza_break
        for existing in chapters:
            if existing["num"] == c_num:
                current_chapter = existing
                if continuation:
                    existing["continuation_chapter"] = True
                else:
                    current_verse = ""
                    current_block = None
                pending_stanza_break = False
                return current_chapter
        current_chapter = {
            "num": c_num,
            "items": [],
            "continuation_chapter": continuation,
        }
        chapters.append(current_chapter)
        if not continuation:
            current_verse = ""
            current_block = None
        pending_stanza_break = False
        return current_chapter

    def start_block(
        marker: str,
        stanza_break: bool = False,
        extra_classes: list[str] | None = None,
    ) -> dict:
        nonlocal current_block, pending_section_break, pending_chapter_break_classes, pending_chapter_section_break, had_explicit_break
        blk_extra = list(extra_classes or [])
        if pending_chapter_section_break:
            for cls in ("section-break", "no-indent"):
                if cls not in blk_extra:
                    blk_extra.append(cls)
            pending_chapter_section_break = False
        if pending_chapter_break_classes:
            for cls in pending_chapter_break_classes:
                if cls not in blk_extra:
                    blk_extra.append(cls)
            pending_chapter_break_classes = []
        if pending_section_break:
            if "section-break" not in blk_extra:
                blk_extra.append("section-break")
            pending_section_break = False
        blk = {
            "type": "para",
            "marker": marker,
            "stanza_break": stanza_break,
            "extra_classes": blk_extra,
            "parts": [],
            "merged_continuation": False,
        }
        if current_chapter is not None:
            current_chapter["items"].append(blk)
        current_block = blk
        had_explicit_break = False
        return blk

    def emit_inline_tokens(sub_line: str) -> None:
        nonlocal current_block, current_verse, pending_stanza_break, had_explicit_break
        tokens = re.split(rf"{VERSE_SPLIT_PATTERN}|(\\f\s+.*?\\f\*)", sub_line)
        for tok in tokens:
            if not tok:
                continue
            v_match = VERSE_TOKEN_RE.fullmatch(tok)
            if v_match:
                v_start = v_match.group(1)
                v_end = v_match.group(2)
                current_verse = v_start
                if current_block is None:
                    current_block = start_block(
                        marker=current_marker,
                        stanza_break=pending_stanza_break,
                    )
                    pending_stanza_break = False
                current_block["parts"].append(("verse", (current_chapter["num"], v_start, v_end)))
                had_explicit_break = False
                continue
            fn_match = re.match(r"^\\f\s+(.*?)\\f\*$", tok)
            if fn_match:
                fn_raw = fn_match.group(1)
                fr_match = re.search(r"\\fr\s+(.+?)(?=\\|$)", fn_raw)
                ref_label = clean_text(fr_match.group(1)) if fr_match else current_verse
                ft_match = re.search(r"\\ft\s+(.*)$", fn_raw)
                raw_note = clean_text(ft_match.group(1)) if ft_match else clean_text(fn_raw)
                raw_note = normalize_inline_char_markers(raw_note)
                note_body = format_footnote_text(
                    raw_note,
                    portions_map=portions_map,
                    default_book_file=current_book_file(),
                )
                if current_block is None:
                    current_block = start_block(marker=current_marker, stanza_break=False)
                current_block["parts"].append((
                    "fn",
                    (current_chapter["num"], current_verse or ref_label, ref_label, note_body),
                ))
                had_explicit_break = False
                continue
            txt = normalize_inline_char_markers(tok)
            if txt:
                txt = linkify_bullet_notes(txt)
                if current_block is None:
                    current_block = start_block(
                        marker=current_marker,
                        stanza_break=pending_stanza_break,
                    )
                    pending_stanza_break = False
                current_block["parts"].append(("text", txt))
                had_explicit_break = False

    def handle_chapter_marker(c_num: str, has_preceding_text: bool) -> None:
        nonlocal current_block, current_marker, pending_b_before_m, pending_m_no_indent, pending_chapter_break_classes, pending_chapter_section_break, had_explicit_break, last_line_ended_with_dash
        prev_block = _can_continue_prev_para(chapters)
        is_mid_sentence = (
            (has_preceding_text or not had_explicit_break)
            and prev_block is not None
            and not pending_stanza_break
            and not pending_poetry_break
            and not pending_section_break
            and not pending_b_before_m
            and not pending_m_no_indent
        )
        if is_mid_sentence or (last_line_ended_with_dash and prev_block is not None):
            target_block = prev_block if prev_block is not None else current_block
            if target_block is not None:
                target_block["parts"].append(("chapter_break", c_num))
                target_block["merged_continuation"] = True
            mid_sentence_chapters.add(c_num)
            ensure_chapter(c_num, continuation=True)
            current_block = target_block
            last_line_ended_with_dash = False
        else:
            carried_classes: list[str] = []
            if current_chapter is not None and current_chapter["items"]:
                last_item = current_chapter["items"][-1]
                if last_item.get("type") == "para" and not any(
                    t in ("verse", "text", "fn", "chapter_break")
                    for t, _ in last_item.get("parts", [])
                ):
                    for cls in last_item.get("extra_classes") or []:
                        if cls not in carried_classes:
                            carried_classes.append(cls)
                    if last_item.get("marker") == "m" and "no-indent" not in carried_classes:
                        carried_classes.append("no-indent")
                    current_chapter["items"].pop()

            if pending_b_before_m:
                for cls in ("section-break", "no-indent"):
                    if cls not in carried_classes:
                        carried_classes.append(cls)
                pending_b_before_m = False
            if pending_m_no_indent and "no-indent" not in carried_classes:
                carried_classes.append("no-indent")
                pending_m_no_indent = False

            if carried_classes:
                pending_chapter_break_classes = carried_classes
                if "section-break" in carried_classes:
                    pending_chapter_section_break = True

            ensure_chapter(c_num, continuation=False)
            current_marker = "p"
            had_explicit_break = True
            last_line_ended_with_dash = False

    for raw_line in usfm_text.splitlines():
        line = raw_line.strip()
        if not line:
            had_explicit_break = True
            last_line_ended_with_dash = False
            continue

        if line.startswith("\\h "):
            picker_book_name = strip_numbered_names(normalize_inline_char_markers(line[3:]))
            continue
        if re.match(r"^\\mt\d*\b", line):
            title_txt = strip_numbered_names(
                normalize_inline_char_markers(re.sub(r"^\\mt\d*\s*", "", line))
            )
            if title_txt and not display_book_name:
                display_book_name = title_txt
            continue
        if line.startswith("\\id ") or re.match(r"^\\toc\d*\b", line):
            continue

        if "\\c " in line:
            c_parts = re.split(r"(\\c\s+\d+\b)", line)
            for part_idx, c_part in enumerate(c_parts):
                if not c_part or not c_part.strip():
                    continue
                c_match = re.match(r"^\\c\s+(\d+)$", c_part.strip())
                if c_match:
                    c_num = c_match.group(1)
                    has_preceding_text = bool(part_idx > 0 and "".join(c_parts[:part_idx]).strip())
                    handle_chapter_marker(c_num, has_preceding_text)
                else:
                    if current_chapter is not None:
                        emit_inline_tokens(c_part.strip())
            continue

        if current_chapter is None:
            continue

        if re.match(r"^\\ms\d*\b", line):
            current_block = None
            pending_stanza_break = False
            pending_poetry_break = False
            pending_section_break = False
            consecutive_empty_p = 0
            pending_b_before_m = False
            pending_m_no_indent = False
            pending_chapter_break_classes = []
            pending_chapter_section_break = False
            had_explicit_break = True
            ms_body = re.sub(r"^\\ms\d*\s*", "", line)
            mr_split = re.split(r"\s*(?=\\mr\b)", ms_body, maxsplit=1)
            ms_text = normalize_inline_char_markers(mr_split[0])
            if ms_text:
                current_chapter["items"].append({"type": "heading", "level": 0, "text": ms_text})
            if len(mr_split) == 2 and mr_split[1]:
                line = mr_split[1].strip()
            else:
                continue

        if re.match(r"^\\mr\b", line):
            current_block = None
            pending_stanza_break = False
            pending_poetry_break = False
            pending_section_break = False
            consecutive_empty_p = 0
            pending_b_before_m = False
            pending_m_no_indent = False
            pending_chapter_break_classes = []
            pending_chapter_section_break = False
            had_explicit_break = True
            mr_text = normalize_inline_char_markers(re.sub(r"^\\mr\s*", "", line))
            if mr_text:
                mr_blk = start_block(marker="mr", stanza_break=False)
                mr_blk["parts"].append(("text", mr_text))
                current_block = None
            continue

        if re.match(r"^\\d\b", line):
            current_block = None
            pending_stanza_break = False
            pending_poetry_break = False
            pending_section_break = False
            consecutive_empty_p = 0
            pending_b_before_m = False
            pending_m_no_indent = False
            pending_chapter_break_classes = []
            pending_chapter_section_break = False
            had_explicit_break = True
            d_raw = re.sub(r"^\\d\s*", "", line)
            if d_raw:
                d_blk = start_block(marker="descriptivetitle", stanza_break=False)
                tokenize_inline_parts(
                    d_raw,
                    current_chapter["num"],
                    current_verse,
                    d_blk["parts"],
                    portions_map=portions_map,
                    default_book_file=current_book_file(),
                )
                current_block = None
            continue

        s_match = re.match(r"^\\s(\d*)\s+(.*)$", line)
        if s_match:
            current_block = None
            pending_stanza_break = False
            pending_poetry_break = False
            pending_section_break = False
            consecutive_empty_p = 0
            pending_b_before_m = False
            pending_m_no_indent = False
            pending_chapter_break_classes = []
            pending_chapter_section_break = False
            had_explicit_break = True
            level = 2 if s_match.group(1) == "2" else 1
            current_chapter["items"].append({
                "type": "heading",
                "level": level,
                "text": strip_numbered_names(normalize_inline_char_markers(s_match.group(2))),
            })
            continue

        if line.startswith("\\r "):
            current_block = None
            pending_poetry_break = False
            pending_section_break = False
            consecutive_empty_p = 0
            pending_b_before_m = False
            pending_m_no_indent = False
            pending_chapter_break_classes = []
            pending_chapter_section_break = False
            had_explicit_break = True
            current_chapter["items"].append({
                "type": "section_ref",
                "text": strip_numbered_names(clean_text(line[3:])),
            })
            continue

        if line == "\\b":
            pending_stanza_break = True
            pending_b_before_m = True
            consecutive_empty_p = 0
            had_explicit_break = True
            current_block = None
            continue

        para_match = re.match(rf"^\\({PARAGRAPH_MARKER_ALT})\b\s*(.*)$", line)
        if para_match:
            marker = para_match.group(1)
            rest = para_match.group(2).strip()
            current_marker = marker
            extra_classes: list[str] = []
            had_explicit_break = True

            if marker == "m" and not rest:
                if pending_b_before_m:
                    pending_chapter_section_break = True
                    pending_b_before_m = False
                pending_m_no_indent = True
                current_block = None
                continue

            if pending_m_no_indent:
                extra_classes.append("no-indent")
                pending_m_no_indent = False

            if marker == "m" and pending_b_before_m:
                extra_classes.extend(["section-break", "no-indent"])
                pending_b_before_m = False

            if marker == "p" and not rest:
                consecutive_empty_p += 1
                if consecutive_empty_p >= 2:
                    pending_section_break = True
                    consecutive_empty_p = 0
                pending_poetry_break = True
                current_block = None
                continue

            consecutive_empty_p = 0

            is_poetry = marker == "q" or marker.startswith("q")
            if is_poetry:
                use_break = pending_stanza_break or pending_poetry_break
            else:
                use_break = (
                    pending_stanza_break
                    if marker.startswith(("li", "pm", "ph", "iq", "io"))
                    else False
                )

            current_block = start_block(
                marker=marker,
                stanza_break=use_break,
                extra_classes=extra_classes,
            )
            pending_stanza_break = False
            pending_poetry_break = False
            if marker == "m":
                pending_m_no_indent = True
            if not rest:
                continue
            line = rest
        else:
            consecutive_empty_p = 0
            pending_b_before_m = False

        emit_inline_tokens(line)
        last_line_ended_with_dash = line.rstrip().endswith(("—", "–"))

    final_display = strip_numbered_names(display_book_name or picker_book_name or "Haggai")
    final_picker = strip_numbered_names(picker_book_name or final_display)
    return {
        "book_name": final_display,
        "picker_book_name": final_picker,
        "chapters": chapters,
        "mid_sentence_chapters": sorted(mid_sentence_chapters),
    }


def _parse_range_list(spec: str) -> list[tuple[int, int, int, int]]:
    """Parse '1.1-8.18, 8.22-10.36, 13.9, 13.11-13' into (sc, sv, ec, ev) tuples."""
    ranges: list[tuple[int, int, int, int]] = []
    for raw in spec.split(","):
        token = raw.strip()
        if not token:
            continue
        m = re.fullmatch(r"(\d+)\.(\d+)(?:\s*[-–—]\s*(?:(\d+)\.)?(\d+))?", token)
        if not m:
            continue
        sc = int(m.group(1))
        sv = int(m.group(2))
        ec = int(m.group(3) or sc)
        ev = int(m.group(4) or sv)
        ranges.append((sc, sv, ec, ev))
    return ranges


def parse_portions_spec(spec: str | dict | None) -> dict[str, list[tuple[int, int, int, int]]]:
    """Return mapping of target HTML filename -> list of (sc, sv, ec, ev) ranges."""
    if not spec:
        return {}
    mapping: dict[str, list[tuple[int, int, int, int]]] = {}
    if isinstance(spec, dict):
        for book_key, value in spec.items():
            fname = resolve_book_file(str(book_key))
            if not fname:
                continue
            ranges = _parse_range_list(str(value))
            if ranges:
                mapping.setdefault(fname, []).extend(ranges)
        return mapping

    current_fname: str | None = None
    for raw in str(spec).split(","):
        item = raw.strip()
        if not item:
            continue
        m = re.match(r"^([1-3]?\s*[A-Za-z]+)\s*(\d+\.\d+(?:\s*[-–—]\s*(?:\d+\.)?\d+)?)$", item)
        if m:
            fname = resolve_book_file(m.group(1))
            if fname:
                current_fname = fname
                mapping.setdefault(fname, []).extend(_parse_range_list(m.group(2)))
        elif current_fname:
            mapping.setdefault(current_fname, []).extend(_parse_range_list(item))
    return mapping


def filter_parsed_portions(parsed: dict, output_filename: str, ranges: list[tuple[int, int, int, int]]) -> dict:
    """Filter chapters/paragraphs to requested verse ranges and insert gap placeholders."""
    if not ranges:
        return parsed

    filtered_chapters: list[dict] = []
    prev_included_chap: int | None = None
    for ch in parsed["chapters"]:
        c_num = int(ch["num"])
        chapter_has_any = False
        for item in ch["items"]:
            if item["type"] != "para":
                continue
            for seg_type, payload in item["parts"]:
                if seg_type == "verse":
                    cv_c, vs, ve = payload
                    if _verse_in_ranges(int(cv_c), int(vs), int(ve or vs), ranges):
                        chapter_has_any = True
                        break
            if chapter_has_any:
                break
        if not chapter_has_any:
            continue

        if prev_included_chap is not None and c_num > prev_included_chap + 1 and filtered_chapters:
            filtered_chapters[-1]["items"].append({
                "type": "para",
                "marker": "p",
                "stanza_break": False,
                "extra_classes": ["no-indent"],
                "parts": [("text", "...")],
                "merged_continuation": False,
            })

        new_items: list[dict] = []
        pending_headers: list[dict] = []
        included_verses: list[int] = []
        had_omitted_before = False
        active_include = False

        def flush_gap_if_needed(force_chapter_header: bool = False) -> None:
            nonlocal had_omitted_before
            if not had_omitted_before:
                return
            if force_chapter_header:
                new_items.append({
                    "type": "chapter_header_placeholder",
                    "chapter_num": str(c_num),
                })
            new_items.append({
                "type": "para",
                "marker": "p",
                "stanza_break": False,
                "extra_classes": ["no-indent"],
                "parts": [("text", "...")],
                "merged_continuation": False,
            })
            had_omitted_before = False

        for item in ch["items"]:
            if item["type"] in ("heading", "section_ref"):
                pending_headers.append(item)
                continue

            item_extra = list(item.get("extra_classes") or [])
            current_out_para: dict | None = None

            for seg_type, payload in item["parts"]:
                if seg_type == "chapter_break":
                    if active_include and current_out_para is not None:
                        current_out_para["parts"].append((seg_type, payload))
                    continue

                if seg_type == "verse":
                    cv_c, vs, ve = payload
                    v_chap = int(cv_c)
                    vs_i = int(vs)
                    ve_i = int(ve or vs)
                    in_range = _verse_in_ranges(v_chap, vs_i, ve_i, ranges)
                    if in_range:
                        if had_omitted_before:
                            is_missing_start = (not included_verses) and (vs_i > 1)
                            flush_gap_if_needed(force_chapter_header=is_missing_start)
                        if pending_headers:
                            new_items.extend(pending_headers)
                            pending_headers.clear()
                        included_verses.extend(range(vs_i, ve_i + 1))
                        active_include = True
                        if current_out_para is None:
                            current_out_para = {
                                "type": "para",
                                "marker": item["marker"],
                                "stanza_break": item["stanza_break"],
                                "extra_classes": list(item_extra),
                                "parts": [],
                                "merged_continuation": item.get("merged_continuation", False),
                            }
                            new_items.append(current_out_para)
                        current_out_para["parts"].append((seg_type, payload))
                    else:
                        pending_headers.clear()
                        active_include = False
                        current_out_para = None
                        had_omitted_before = True
                else:
                    if active_include:
                        if current_out_para is None:
                            current_out_para = {
                                "type": "para",
                                "marker": item["marker"],
                                "stanza_break": item["stanza_break"],
                                "extra_classes": list(item_extra),
                                "parts": [],
                                "merged_continuation": item.get("merged_continuation", False),
                            }
                            new_items.append(current_out_para)
                        current_out_para["parts"].append((seg_type, payload))

        if had_omitted_before:
            pending_headers.clear()
            flush_gap_if_needed(force_chapter_header=False)

        if new_items:
            filtered_chapters.append({
                "num": ch["num"],
                "items": new_items,
                "continuation_chapter": ch.get("continuation_chapter", False),
            })
            prev_included_chap = c_num

    return {
        **parsed,
        "chapters": filtered_chapters,
    }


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

    if "<span" in text or "<a " in text or "<i" in text:
        append_parsed_html_fragment(parent, text)
    else:
        parent.append(text)


def build_nav_pickers(
    soup: BeautifulSoup,
    picker_book_name: str,
    output_filename: str,
    chap_nums: list[str],
    allowed_book_files: set[str] | None = None,
) -> Tag:
    p_picker = soup.new_tag("p", **{"class": "center no-indent"})

    book_label = soup.new_tag("label", **{"for": "book-select"})
    book_label.string = "Book: "
    p_picker.append(book_label)

    book_select = soup.new_tag(
        "select",
        id="book-select",
        onchange="if (this.value) window.location.href = this.value;",
    )

    plain_picker = re.sub(r"<[^>]+>", "", picker_book_name).strip()

    books_to_show = BIBLE_BOOKS
    if allowed_book_files:
        books_to_show = [
            (title, fname)
            for title, fname in BIBLE_BOOKS
            if fname in allowed_book_files or fname == output_filename
        ]

    book_placeholder = soup.new_tag("option", value="", disabled="disabled")
    if not any(
        fname == output_filename or title.lower() == plain_picker.lower()
        for title, fname in books_to_show
    ):
        book_placeholder["selected"] = "selected"
    book_placeholder.string = "Select a book..."
    book_select.append(book_placeholder)

    for title, fname in books_to_show:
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

    chap_select = soup.new_tag(
        "select",
        id="chapter-select",
        onchange="if (this.value) window.location.hash = this.value;",
    )

    chap_placeholder = soup.new_tag("option", value="", disabled="disabled", selected="selected")
    chap_placeholder.string = "Select a chapter..."
    chap_select.append(chap_placeholder)

    for c_num in chap_nums:
        opt = soup.new_tag("option", value=f"chapter{c_num}")
        opt.string = c_num
        chap_select.append(opt)

    p_picker.append(chap_select)
    return p_picker


def _splice_mid_sentence_chapters(soup: BeautifulSoup, mid_sentence_chapters: list[str]) -> None:
    if not mid_sentence_chapters:
        return
    body = soup.body
    if body is None:
        return
    for c_num in mid_sentence_chapters:
        chap_p = body.find("p", id=f"chapter{c_num}")
        if chap_p is None:
            continue
        prev_p = chap_p.find_previous_sibling("p")
        if prev_p is None:
            continue
        b_tag = chap_p.find("b")
        if b_tag is not None:
            b_tag.decompose()
        if (
            chap_p.contents
            and isinstance(chap_p.contents[0], NavigableString)
            and not isinstance(chap_p.contents[0], Tag)
            and str(chap_p.contents[0]).strip() == ""
        ):
            chap_p.contents[0].extract()
        cb_span = soup.new_tag("span", id=f"chapter{c_num}")
        cb_b = soup.new_tag("b")
        cb_b.string = c_num
        cb_span.append(cb_b)
        cb_span.append(NavigableString("\u00a0"))
        if (
            prev_p.contents
            and isinstance(prev_p.contents[-1], NavigableString)
            and not isinstance(prev_p.contents[-1], Tag)
        ):
            trimmed = str(prev_p.contents[-1]).rstrip(" \n")
            prev_p.contents[-1].replace_with(trimmed)
        prev_p.append(cb_span)
        for child in list(chap_p.contents):
            prev_p.append(child.extract())
        chap_p.decompose()


def render_html(
    parsed: dict,
    output_filename: str = "",
    allowed_book_files: set[str] | None = None,
) -> str:
    book_name = parsed["book_name"]
    picker_book_name = parsed.get("picker_book_name", book_name)
    chapters = parsed["chapters"]
    chap_nums = list(dict.fromkeys(c["num"] for c in chapters))

    soup = BeautifulSoup(
        "<!DOCTYPE html>\n<html>\n<head></head>\n<body></body>\n</html>",
        "html.parser",
    )
    head = soup.head
    body = soup.body
    body["lang"] = "en-US"
    body["text"] = "#000000"
    body["link"] = "#000080"
    body["vlink"] = "#800000"
    body["dir"] = "ltr"

    meta_ct = soup.new_tag(
        "meta", **{"http-equiv": "content-type", "content": "text/html; charset=utf-8"}
    )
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
    title_tag.string = f"{plain_selector_title} — Open Roots Bible v2.0"
    css_link = soup.new_tag("link", rel="stylesheet", href="../style.css")
    meta_vp = soup.new_tag(
        "meta",
        attrs={"name": "viewport", "content": "width=device-width, initial-scale=1.0"},
    )
    for tag in [meta_ct, title_tag, css_link, meta_vp]:
        head.append("\n    ")
        head.append(tag)
    head.append("\n")

    h1 = soup.new_tag("h1")
    h1.string = "Open Roots Bible 2.0"

    p_cc0 = soup.new_tag("p", **{"class": "center"})
    p_cc0.string = "CC0 - Public domain"

    p_exp1 = soup.new_tag("p", **{"class": "center"})
    a_exp1 = soup.new_tag(
        "a", href="../Introduction.html", target="_blank", rel="noopener noreferrer"
    )
    a_exp1.string = "About This Translation"
    p_exp1.append(a_exp1)

    p_exp2 = soup.new_tag("p", **{"class": "center"})
    a_exp2 = soup.new_tag(
        "a", href="../Introduction.html#symbols", target="_blank", rel="noopener noreferrer"
    )
    a_exp2.string = "Symbols and Usage"
    p_exp2.append(a_exp2)

    p_picker = build_nav_pickers(
        soup,
        picker_book_name,
        output_filename,
        chap_nums,
        allowed_book_files=allowed_book_files,
    )

    h2_book = soup.new_tag("h2", **{"class": "center"})
    append_parsed_html_fragment(h2_book, format_ordinal_book_title(book_name))

    for header_block in [h1, p_cc0, p_exp1, p_exp2, p_picker, h2_book]:
        body.append("\n")
        body.append(header_block)

    footnotes_by_chapter: dict[str, list[dict]] = {}
    verse_fn_counts: dict[tuple[str, str], int] = {}
    rendered_block_ids: set[int] = set()

    for ch in chapters:
        c_num = ch["num"]
        is_continuation = bool(ch.get("continuation_chapter"))
        chapter_anchor_id = f"chapter{c_num}"
        chapter_anchor_placed = is_continuation
        body.append("\n\n")
        inserted_chapter_bold = is_continuation

        has_para_in_chapter = any(
            item["type"] == "para"
            and any(seg_type in ("verse", "text", "fn", "chapter_break") for seg_type, _ in item["parts"])
            for item in ch["items"]
        )
        first_para_idx = next(
            (
                idx
                for idx, item in enumerate(ch["items"])
                if item["type"] == "para"
                and any(seg_type in ("verse", "text", "fn", "chapter_break") for seg_type, _ in item["parts"])
            ),
            None,
        )

        for idx, item in enumerate(ch["items"]):
            kind = item["type"]

            if kind == "chapter_header_placeholder":
                ch_hdr = soup.new_tag("p", **{"class": "section-break no-indent", "id": f"chapter{item['chapter_num']}"})
                b_el = soup.new_tag("b")
                b_el.string = item["chapter_num"]
                ch_hdr.append(b_el)
                body.append("\n")
                body.append(ch_hdr)
                chapter_anchor_placed = True
                inserted_chapter_bold = True
                continue

            if kind == "heading":
                lvl = item.get("level")
                if lvl == 0:
                    h_el = soup.new_tag("h3", **{"class": "center"})
                elif lvl == 2:
                    h_el = soup.new_tag("p", **{"class": "section2"})
                else:
                    h_el = soup.new_tag("h4", **{"class": "center add"})
                append_parsed_html_fragment(h_el, item["text"])
                body.append("\n")
                body.append(h_el)
                body.append("\n")

            elif kind == "section_ref":
                div_ref = soup.new_tag("p", **{"class": "section-reference"})
                sec_html = linkify_verse_refs_in_text(item["text"], section_mode=True)
                sec_frag = BeautifulSoup(sec_html, "html.parser")
                for s_node in list(sec_frag.contents):
                    div_ref.append(s_node.extract())
                body.append("\n")
                body.append(div_ref)
                body.append("\n")

            elif kind == "para":
                if id(item) in rendered_block_ids:
                    continue
                has_content = any(
                    seg_type in ("verse", "text", "fn", "chapter_break") for seg_type, _ in item["parts"]
                )
                if not has_content:
                    continue

                rendered_block_ids.add(id(item))
                marker = item["marker"]
                extra_classes = list(item.get("extra_classes") or [])
                classes: list[str] = []
                if "no-indent" in extra_classes or marker == "m":
                    classes.append("no-indent")
                if marker != "p" and marker != "m":
                    classes.append(marker)
                for cls in extra_classes:
                    if cls not in classes:
                        classes.append(cls)
                if item["stanza_break"]:
                    classes.append("stanza-break")

                p_tag = soup.new_tag("p", **({"class": " ".join(classes)} if classes else {}))
                if idx == first_para_idx and not chapter_anchor_placed:
                    p_tag["id"] = chapter_anchor_id
                    chapter_anchor_placed = True

                just_inserted_fn = False
                for seg_type, payload in item["parts"]:
                    if seg_type == "chapter_break":
                        cb_num = payload
                        if (
                            p_tag.contents
                            and isinstance(p_tag.contents[-1], NavigableString)
                            and not isinstance(p_tag.contents[-1], Tag)
                        ):
                            trimmed = str(p_tag.contents[-1]).rstrip(" \n")
                            p_tag.contents[-1].replace_with(trimmed)
                        cb_span = soup.new_tag("span", id=f"chapter{cb_num}")
                        cb_b = soup.new_tag("b")
                        cb_b.string = cb_num
                        cb_span.append(cb_b)
                        cb_span.append(NavigableString("\u00a0"))
                        p_tag.append(cb_span)
                        just_inserted_fn = False

                    elif seg_type == "verse":
                        cv_c, cv_v, cv_end = payload
                        prev_text = (
                            str(p_tag.contents[-1])
                            if p_tag.contents
                            and isinstance(p_tag.contents[-1], NavigableString)
                            and not isinstance(p_tag.contents[-1], Tag)
                            else ""
                        )
                        ends_with_dash = (
                            prev_text.rstrip().endswith(("—", "–", "&mdash;", "&ndash;"))
                            or p_tag.get_text().rstrip().endswith(("—", "–"))
                        )

                        if cv_v == "1" and not inserted_chapter_bold:
                            b_chap = soup.new_tag("b")
                            b_chap.string = cv_c
                            p_tag.append(b_chap)
                            p_tag.append(" ")
                            inserted_chapter_bold = True
                        elif just_inserted_fn and not ends_with_dash:
                            p_tag.append(" ")
                        elif (
                            prev_text
                            and not prev_text.endswith((" ", "\n"))
                            and not ends_with_dash
                        ):
                            p_tag.append(" ")

                        v_span = soup.new_tag(
                            "span", id=f"{cv_c}-{cv_v}", **{"class": "versemarker"}
                        )
                        if cv_end:
                            inner_span = soup.new_tag(
                                "span", id=f"{cv_c}-{cv_end}", **{"class": "versemarker"}
                            )
                            sup_dash = soup.new_tag("sup")
                            sup_dash.string = "&ndash;"
                            inner_span.append(to_superscript(cv_v))
                            inner_span.append(sup_dash)
                            inner_span.append(f"{to_superscript(cv_end)}\u2060")
                            v_span.append(inner_span)
                        else:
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

        if not has_para_in_chapter and not chapter_anchor_placed:
            anchor_span = soup.new_tag("span", id=chapter_anchor_id)
            body.append("\n")
            body.append(anchor_span)
            body.append("\n")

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
                raw_label = (fn_item["ref_label"] or "").strip()
                if ":" in raw_label:
                    b_ref.string = raw_label
                elif raw_label:
                    b_ref.string = f"{fn_item['fn_chap']}:{raw_label}"
                else:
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

    _splice_mid_sentence_chapters(soup, parsed.get("mid_sentence_chapters") or [])
    move_footnotes_outside_closing_quotes(soup)

    html_out = str(soup)
    html_out = re.sub(r"</body>\s*</html>\s*$", FOOTNOTE_COUNTER_SCRIPT, html_out)
    html_out = html_out.replace("\u00a0", "&nbsp;")
    html_out = html_out.replace("&amp;ndash;", "&ndash;")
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


def process_file(
    input_path: Path,
    output_dir: Path | None = None,
    portions_map: dict[str, list[tuple[int, int, int, int]]] | None = None,
    fn2fn_rules: dict[str, list[dict]] | None = None,
) -> Path:
    usfm_text = input_path.read_text(encoding="utf-8")
    parsed = parse_usfm(usfm_text, portions_map=portions_map)
    out_name = get_output_filename(parsed)
    allowed_book_files: set[str] | None = None
    if portions_map:
        allowed_book_files = set(portions_map.keys())
        if out_name in portions_map:
            parsed = filter_parsed_portions(parsed, out_name, portions_map[out_name])
    html_str = render_html(
        parsed,
        output_filename=out_name,
        allowed_book_files=allowed_book_files,
    )
    if fn2fn_rules:
        html_str = apply_fn2fn_overrides(
            html_str,
            output_filename=out_name,
            fn2fn_rules=fn2fn_rules,
            portions_map=portions_map,
        )
    target_dir = output_dir or input_path.parent
    target_dir.mkdir(parents=True, exist_ok=True)
    out_path = target_dir / out_name
    out_path.write_text(html_str, encoding="utf-8")
    return out_path


def _find_default_json(explicit_path: Path | None, filename: str) -> Path | None:
    if explicit_path is not None:
        return explicit_path
    cwd_candidate = Path(filename)
    if cwd_candidate.exists():
        return cwd_candidate
    script_candidate = Path(__file__).resolve().parent / filename
    if script_candidate.exists():
        return script_candidate
    return None


def main() -> None:
    parser = argparse.ArgumentParser(description="Convert USFM Bible files to ORB v2.0 HTML.")
    parser.add_argument(
        "inputs",
        nargs="*",
        type=Path,
        help="Input USFM/SFM file(s) or directory (defaults to *.sfm in current directory)",
    )
    parser.add_argument("-o", "--output-dir", type=Path, default=None, help="Output directory")
    parser.add_argument(
        "--portions-file",
        type=Path,
        default=None,
        help="Path to JSON file mapping book names/aliases to verse ranges (defaults to portions.json)",
    )
    parser.add_argument(
        "--no-portions",
        action="store_true",
        help="Disable automatic portions.json filtering",
    )
    parser.add_argument(
        "--portions",
        type=str,
        default=None,
        help="Inline comma-separated portions override, e.g. 'Mt1.1-8.18,Mk1.1-8.29'",
    )
    parser.add_argument(
        "--fn2fn-file",
        type=Path,
        default=None,
        help="Path to fn2fnrefs.json for manual footnote-to-footnote link overrides",
    )
    args = parser.parse_args()

    portions_map: dict[str, list[tuple[int, int, int, int]]] = {}
    if not args.no_portions:
        portions_path = _find_default_json(args.portions_file, "portions.json")
        if portions_path and portions_path.exists():
            data = json.loads(portions_path.read_text(encoding="utf-8"))
            portions_map.update(parse_portions_spec(data))
    if args.portions:
        portions_map.update(parse_portions_spec(args.portions))

    fn2fn_path = _find_default_json(args.fn2fn_file, "fn2fnrefs.json")
    fn2fn_rules = load_fn2fnrefs(fn2fn_path)

    input_targets = args.inputs or [Path(".")]
    files: list[Path] = []
    for p in input_targets:
        if p.is_dir():
            files.extend(
                sorted(
                    f for f in p.iterdir()
                    if f.is_file() and f.suffix.lower() in {".sfm", ".usfm", ".txt"}
                )
            )
        else:
            files.append(p)

    for f in files:
        out_p = process_file(
            f,
            args.output_dir,
            portions_map=portions_map,
            fn2fn_rules=fn2fn_rules,
        )
        print(f"Wrote {out_p}")


if __name__ == "__main__":
    main()
