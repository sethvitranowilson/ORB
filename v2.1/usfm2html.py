import argparse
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
    r"\b(Jacob)2\b|\b(Judah)\d+\b|\b(Nazareth)[12]\b|\b(Nazarene)1\b|\b([Mm]essenger)2(s)?\b|\b([Tt]homas)2\b"
)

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
DOUBLE_BULLET_PATTERN = re.compile(
    rf"{_BULLET_ANY}{{2}}[ \t]*"
)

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

# v2.0 USFM token replacements (applied in order; \it you\it*#a and \it You\it*#g
# run before USFM character marker conversion so they convert to <i>...</i> cleanly).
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

_CONTRACTION_MARKER_RE = re.compile(
    r"\b([Yy]ou[’'](?:ll|ve|re|d|m))#(?:0|z|v|w)\b"
)


def apply_v2_replacements(text: str) -> str:
    updated = text
    for pattern, repl in V2_PRE_TAG_REPLACEMENTS:
        updated = pattern.sub(repl, updated)
    for old, new in V2_LITERAL_REPLACEMENTS:
        if old in updated:
            updated = updated.replace(old, new)
    updated = _CONTRACTION_MARKER_RE.sub(
        r'\1<span class="youpl">#</span>', updated
    )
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


def format_ordinal_book_title(text: str) -> str:
    def _repl(m: re.Match) -> str:
        token = m.group(0)
        return ORDINAL_UNICODE_MAP.get(
            token.lower(), ORDINAL_UNICODE_MAP.get(token, token)
        )

    return _replace_outside_tags(text, ORDINAL_UNICODE_PATTERN, _repl)


def strip_numbered_names(text: str) -> str:
    def _repl_name(m: re.Match) -> str:
        if m.group(5):
            return m.group(5) + (m.group(6) or "")
        return (
            m.group(1)
            or m.group(2)
            or m.group(3)
            or m.group(4)
            or m.group(7)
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


def linkify_verse_refs_in_text(text: str, section_mode: bool = False) -> str:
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

    def repl_fn_verse(m: re.Match) -> str:
        book_file = resolve_book_file(m.group(1))
        if not book_file:
            return m.group(0)
        chap = m.group(2)
        verse = m.group(3)
        return (
            f'<a href="{book_file}#{chap}-{verse}" '
            f'target="_blank" rel="noopener noreferrer">{m.group(0)}</a>'
        )

    return VERSE_REF_PATTERN.sub(repl_fn_verse, text)


def format_footnote_text(note_text: str) -> str:
    with_bullets = linkify_bullet_notes(note_text)
    return linkify_verse_refs_in_text(with_bullets, section_mode=False)


def append_parsed_html_fragment(parent: Tag, html_fragment: str) -> None:
    frag = BeautifulSoup(html_fragment, "html.parser")
    for child in list(frag.contents):
        parent.append(child.extract())


def tokenize_inline_parts(line: str, chap_num: str, current_verse: str, parts: list) -> None:
    tokens = re.split(r"(\\v\s+\d+)[ \t]*|(\\f\s+.*?\\f\*)", line)
    for tok in tokens:
        if not tok:
            continue
        v_match = re.match(r"^\\v\s+(\d+)$", tok)
        if v_match:
            v_num = v_match.group(1)
            parts.append(("verse", (chap_num, v_num)))
            continue
        fn_match = re.match(r"^\\f\s+(.*?)\\f\*$", tok)
        if fn_match:
            fn_raw = fn_match.group(1)
            fr_match = re.search(r"\\fr\s+([^\s\\]+)", fn_raw)
            ref_label = fr_match.group(1).strip() if fr_match else (current_verse or f"{chap_num}:0")
            ft_match = re.search(r"\\ft\s+(.*)$", fn_raw)
            raw_note = clean_text(ft_match.group(1)) if ft_match else clean_text(fn_raw)
            raw_note = normalize_inline_char_markers(raw_note)
            note_body = format_footnote_text(raw_note)
            parts.append(("fn", (chap_num, current_verse or ref_label, ref_label, note_body)))
            continue
        txt = normalize_inline_char_markers(tok)
        if txt:
            txt = linkify_bullet_notes(txt)
            parts.append(("text", txt))


def parse_usfm(usfm_text: str) -> dict:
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
    current_marker = "p"
    current_block: dict | None = None

    def ensure_chapter(c_num: str, continuation: bool = False) -> dict:
        nonlocal current_chapter, current_verse, current_block, pending_stanza_break
        for existing in chapters:
            if existing["num"] == c_num:
                current_chapter = existing
                current_verse = ""
                if not continuation:
                    current_block = None
                pending_stanza_break = False
                return current_chapter
        current_chapter = {
            "num": c_num,
            "items": [],
            "continuation_chapter": continuation,
        }
        chapters.append(current_chapter)
        current_verse = ""
        if not continuation:
            current_block = None
        pending_stanza_break = False
        return current_chapter

    def start_block(
        marker: str,
        stanza_break: bool = False,
        extra_classes: list[str] | None = None,
    ) -> dict:
        nonlocal current_block, pending_section_break
        blk_extra = list(extra_classes or [])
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
        }
        if current_chapter is not None:
            current_chapter["items"].append(blk)
        current_block = blk
        return blk

    for raw_line in usfm_text.splitlines():
        line = raw_line.strip()
        if not line:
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

        # Handle \c both standalone and mid-sentence (e.g. "out of his mouth\f ...\f*— \c 12 \v 1 which is why,").
        if "\\c " in line:
            c_parts = re.split(r"(\\c\s+\d+\b)", line)
            for part_idx, c_part in enumerate(c_parts):
                if not c_part or not c_part.strip():
                    continue
                c_match = re.match(r"^\\c\s+(\d+)$", c_part.strip())
                if c_match:
                    c_num = c_match.group(1)
                    has_preceding_text = bool(
                        part_idx > 0 and "".join(c_parts[:part_idx]).strip()
                    )
                    is_mid_sentence = (
                        has_preceding_text
                        and current_block is not None
                        and any(t in ("text", "fn") for t, _ in current_block["parts"])
                        and not pending_stanza_break
                        and not pending_poetry_break
                        and not pending_section_break
                        and not pending_b_before_m
                        and not pending_m_no_indent
                    )
                    if is_mid_sentence:
                        current_block["parts"].append(("chapter_break", c_num))
                        ensure_chapter(c_num, continuation=True)
                    else:
                        ensure_chapter(c_num, continuation=False)
                        current_marker = "p"
                else:
                    sub_line = c_part.strip()
                    if current_chapter is None:
                        continue
                    tokens = re.split(r"(\\v\s+\d+)[ \t]*|(\\f\s+.*?\\f\*)", sub_line)
                    for tok in tokens:
                        if not tok:
                            continue
                        v_match = re.match(r"^\\v\s+(\d+)$", tok)
                        if v_match:
                            current_verse = v_match.group(1)
                            if current_block is None:
                                current_block = start_block(
                                    marker=current_marker,
                                    stanza_break=pending_stanza_break,
                                )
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
                            raw_note = normalize_inline_char_markers(raw_note)
                            note_body = format_footnote_text(raw_note)
                            if current_block is None:
                                current_block = start_block(marker=current_marker, stanza_break=False)
                            current_block["parts"].append((
                                "fn",
                                (current_chapter["num"], current_verse or ref_label, ref_label, note_body),
                            ))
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
            ms_body = re.sub(r"^\\ms\d*\s*", "", line)
            mr_split = re.split(r"\s*(?=\\mr\b)", ms_body, maxsplit=1)
            ms_text = normalize_inline_char_markers(mr_split[0])
            if ms_text:
                current_chapter["items"].append({
                    "type": "heading",
                    "level": 0,
                    "text": ms_text,
                })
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
            d_raw = re.sub(r"^\\d\s*", "", line)
            if d_raw:
                d_blk = start_block(marker="descriptivetitle", stanza_break=False)
                tokenize_inline_parts(d_raw, current_chapter["num"], current_verse, d_blk["parts"])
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
            current_chapter["items"].append({
                "type": "section_ref",
                "text": strip_numbered_names(clean_text(line[3:])),
            })
            continue

        if line == "\\b":
            pending_stanza_break = True
            pending_b_before_m = True
            consecutive_empty_p = 0
            current_block = None
            continue

        para_match = re.match(rf"^\\({PARAGRAPH_MARKER_ALT})\b\s*(.*)$", line)
        if para_match:
            marker = para_match.group(1)
            rest = para_match.group(2).strip()
            current_marker = marker
            extra_classes: list[str] = []

            if pending_m_no_indent:
                extra_classes.append("no-indent")
                pending_m_no_indent = False

            if marker == "m" and pending_b_before_m:
                extra_classes.extend(["no-indent", "section-break"])

            if marker == "p" and not rest:
                consecutive_empty_p += 1
                if consecutive_empty_p >= 2:
                    pending_section_break = True
                    consecutive_empty_p = 0
                pending_poetry_break = True
                pending_b_before_m = False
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
            pending_b_before_m = False
            if marker == "m":
                pending_m_no_indent = True
            if not rest:
                continue
            line = rest
        else:
            consecutive_empty_p = 0
            pending_b_before_m = False

        tokens = re.split(r"(\\v\s+\d+)[ \t]*|(\\f\s+.*?\\f\*)", line)
        for tok in tokens:
            if not tok:
                continue

            v_match = re.match(r"^\\v\s+(\d+)$", tok)
            if v_match:
                current_verse = v_match.group(1)
                if current_block is None:
                    current_block = start_block(
                        marker=current_marker,
                        stanza_break=pending_stanza_break,
                    )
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
                raw_note = normalize_inline_char_markers(raw_note)
                note_body = format_footnote_text(raw_note)
                if current_block is None:
                    current_block = start_block(
                        marker=current_marker,
                        stanza_break=False,
                    )
                current_block["parts"].append((
                    "fn",
                    (current_chapter["num"], current_verse or ref_label, ref_label, note_body),
                ))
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

    final_display = strip_numbered_names(display_book_name or picker_book_name or "Haggai")
    final_picker = strip_numbered_names(picker_book_name or final_display)
    return {
        "book_name": final_display,
        "picker_book_name": final_picker,
        "chapters": chapters,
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

    book_placeholder = soup.new_tag("option", value="", disabled="disabled")
    if not any(
        fname == output_filename or title.lower() == plain_picker.lower()
        for title, fname in BIBLE_BOOKS
    ):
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


def render_html(parsed: dict, output_filename: str = "") -> str:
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
    a_exp1.string = "Explanation of Translation Approach and Departures from Tradition"
    p_exp1.append(a_exp1)

    p_exp2 = soup.new_tag("p", **{"class": "center"})
    a_exp2 = soup.new_tag(
        "a", href="../Introduction.html#symbols", target="_blank", rel="noopener noreferrer"
    )
    a_exp2.string = "Explanation of Symbols and Usage"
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
                has_content = any(
                    seg_type in ("verse", "text", "fn", "chapter_break") for seg_type, _ in item["parts"]
                )
                if not has_content:
                    continue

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
                            and not str(p_tag.contents[-1]).endswith((" ", "\n"))
                        ):
                            p_tag.append(" ")
                        cb_span = soup.new_tag("span", id=f"chapter{cb_num}")
                        cb_b = soup.new_tag("b")
                        cb_b.string = cb_num
                        cb_span.append(cb_b)
                        p_tag.append(cb_span)
                        just_inserted_fn = False

                    elif seg_type == "verse":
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
                        v_span = soup.new_tag(
                            "span", id=f"{cv_c}-{cv_v}", **{"class": "versemarker"}
                        )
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


def process_file(input_path: Path, output_dir: Path | None = None) -> Path:
    usfm_text = input_path.read_text(encoding="utf-8")
    parsed = parse_usfm(usfm_text)
    out_name = get_output_filename(parsed)
    html_str = render_html(parsed, output_filename=out_name)
    target_dir = output_dir or input_path.parent
    target_dir.mkdir(parents=True, exist_ok=True)
    out_path = target_dir / out_name
    out_path.write_text(html_str, encoding="utf-8")
    return out_path


def main() -> None:
    parser = argparse.ArgumentParser(description="Convert USFM Bible files to ORB v2.0 HTML.")
    parser.add_argument("inputs", nargs="+", type=Path, help="Input USFM file(s) or directory")
    parser.add_argument("-o", "--output-dir", type=Path, default=None, help="Output directory")
    args = parser.parse_args()

    files: list[Path] = []
    for p in args.inputs:
        if p.is_dir():
            files.extend(
                sorted(
                    f for f in p.iterdir()
                    if f.is_file() and f.suffix.lower() in {".usfm", ".sfm", ".txt"}
                )
            )
        else:
            files.append(p)

    for f in files:
        out_p = process_file(f, args.output_dir)
        print(f"Wrote {out_p}")


if __name__ == "__main__":
    main()import argparse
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
    r"\b(Jacob)2\b|\b(Judah)\d+\b|\b(Nazareth)[12]\b|\b(Nazarene)1\b|\b([Mm]essenger)2(s)?\b|\b([Tt]homas)2\b"
)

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
DOUBLE_BULLET_PATTERN = re.compile(
    rf"{_BULLET_ANY}{{2}}[ \t]*"
)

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

# v2.0 USFM token replacements (applied in order; \it you\it*#a and \it You\it*#g
# run before USFM character marker conversion so they convert to <i>...</i> cleanly).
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

_CONTRACTION_MARKER_RE = re.compile(
    r"\b([Yy]ou[’'](?:ll|ve|re|d|m))#(?:0|z|v|w)\b"
)


def apply_v2_replacements(text: str) -> str:
    updated = text
    for pattern, repl in V2_PRE_TAG_REPLACEMENTS:
        updated = pattern.sub(repl, updated)
    for old, new in V2_LITERAL_REPLACEMENTS:
        if old in updated:
            updated = updated.replace(old, new)
    updated = _CONTRACTION_MARKER_RE.sub(
        r'\1<span class="youpl">#</span>', updated
    )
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


def format_ordinal_book_title(text: str) -> str:
    def _repl(m: re.Match) -> str:
        token = m.group(0)
        return ORDINAL_UNICODE_MAP.get(
            token.lower(), ORDINAL_UNICODE_MAP.get(token, token)
        )

    return _replace_outside_tags(text, ORDINAL_UNICODE_PATTERN, _repl)


def strip_numbered_names(text: str) -> str:
    def _repl_name(m: re.Match) -> str:
        if m.group(5):
            return m.group(5) + (m.group(6) or "")
        return (
            m.group(1)
            or m.group(2)
            or m.group(3)
            or m.group(4)
            or m.group(7)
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


def linkify_verse_refs_in_text(text: str, section_mode: bool = False) -> str:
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

    def repl_fn_verse(m: re.Match) -> str:
        book_file = resolve_book_file(m.group(1))
        if not book_file:
            return m.group(0)
        chap = m.group(2)
        verse = m.group(3)
        return (
            f'<a href="{book_file}#{chap}-{verse}" '
            f'target="_blank" rel="noopener noreferrer">{m.group(0)}</a>'
        )

    return VERSE_REF_PATTERN.sub(repl_fn_verse, text)


def format_footnote_text(note_text: str) -> str:
    with_bullets = linkify_bullet_notes(note_text)
    return linkify_verse_refs_in_text(with_bullets, section_mode=False)


def append_parsed_html_fragment(parent: Tag, html_fragment: str) -> None:
    frag = BeautifulSoup(html_fragment, "html.parser")
    for child in list(frag.contents):
        parent.append(child.extract())


def tokenize_inline_parts(line: str, chap_num: str, current_verse: str, parts: list) -> None:
    tokens = re.split(r"(\\v\s+\d+)[ \t]*|(\\f\s+.*?\\f\*)", line)
    for tok in tokens:
        if not tok:
            continue
        v_match = re.match(r"^\\v\s+(\d+)$", tok)
        if v_match:
            v_num = v_match.group(1)
            parts.append(("verse", (chap_num, v_num)))
            continue
        fn_match = re.match(r"^\\f\s+(.*?)\\f\*$", tok)
        if fn_match:
            fn_raw = fn_match.group(1)
            fr_match = re.search(r"\\fr\s+([^\s\\]+)", fn_raw)
            ref_label = fr_match.group(1).strip() if fr_match else (current_verse or f"{chap_num}:0")
            ft_match = re.search(r"\\ft\s+(.*)$", fn_raw)
            raw_note = clean_text(ft_match.group(1)) if ft_match else clean_text(fn_raw)
            raw_note = normalize_inline_char_markers(raw_note)
            note_body = format_footnote_text(raw_note)
            parts.append(("fn", (chap_num, current_verse or ref_label, ref_label, note_body)))
            continue
        txt = normalize_inline_char_markers(tok)
        if txt:
            txt = linkify_bullet_notes(txt)
            parts.append(("text", txt))


def parse_usfm(usfm_text: str) -> dict:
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
    current_marker = "p"
    current_block: dict | None = None

    def ensure_chapter(c_num: str, continuation: bool = False) -> dict:
        nonlocal current_chapter, current_verse, current_block, pending_stanza_break
        for existing in chapters:
            if existing["num"] == c_num:
                current_chapter = existing
                current_verse = ""
                if not continuation:
                    current_block = None
                pending_stanza_break = False
                return current_chapter
        current_chapter = {
            "num": c_num,
            "items": [],
            "continuation_chapter": continuation,
        }
        chapters.append(current_chapter)
        current_verse = ""
        if not continuation:
            current_block = None
        pending_stanza_break = False
        return current_chapter

    def start_block(
        marker: str,
        stanza_break: bool = False,
        extra_classes: list[str] | None = None,
    ) -> dict:
        nonlocal current_block, pending_section_break
        blk_extra = list(extra_classes or [])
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
        }
        if current_chapter is not None:
            current_chapter["items"].append(blk)
        current_block = blk
        return blk

    for raw_line in usfm_text.splitlines():
        line = raw_line.strip()
        if not line:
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

        # Handle \c both standalone and mid-sentence (e.g. "out of his mouth\f ...\f*— \c 12 \v 1 which is why,").
        if "\\c " in line:
            c_parts = re.split(r"(\\c\s+\d+\b)", line)
            for part_idx, c_part in enumerate(c_parts):
                if not c_part or not c_part.strip():
                    continue
                c_match = re.match(r"^\\c\s+(\d+)$", c_part.strip())
                if c_match:
                    c_num = c_match.group(1)
                    has_preceding_text = bool(
                        part_idx > 0 and "".join(c_parts[:part_idx]).strip()
                    )
                    is_mid_sentence = (
                        has_preceding_text
                        and current_block is not None
                        and any(t in ("text", "fn") for t, _ in current_block["parts"])
                        and not pending_stanza_break
                        and not pending_poetry_break
                        and not pending_section_break
                        and not pending_b_before_m
                        and not pending_m_no_indent
                    )
                    if is_mid_sentence:
                        current_block["parts"].append(("chapter_break", c_num))
                        ensure_chapter(c_num, continuation=True)
                    else:
                        ensure_chapter(c_num, continuation=False)
                        current_marker = "p"
                else:
                    sub_line = c_part.strip()
                    if current_chapter is None:
                        continue
                    tokens = re.split(r"(\\v\s+\d+)[ \t]*|(\\f\s+.*?\\f\*)", sub_line)
                    for tok in tokens:
                        if not tok:
                            continue
                        v_match = re.match(r"^\\v\s+(\d+)$", tok)
                        if v_match:
                            current_verse = v_match.group(1)
                            if current_block is None:
                                current_block = start_block(
                                    marker=current_marker,
                                    stanza_break=pending_stanza_break,
                                )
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
                            raw_note = normalize_inline_char_markers(raw_note)
                            note_body = format_footnote_text(raw_note)
                            if current_block is None:
                                current_block = start_block(marker=current_marker, stanza_break=False)
                            current_block["parts"].append((
                                "fn",
                                (current_chapter["num"], current_verse or ref_label, ref_label, note_body),
                            ))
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
            ms_body = re.sub(r"^\\ms\d*\s*", "", line)
            mr_split = re.split(r"\s*(?=\\mr\b)", ms_body, maxsplit=1)
            ms_text = normalize_inline_char_markers(mr_split[0])
            if ms_text:
                current_chapter["items"].append({
                    "type": "heading",
                    "level": 0,
                    "text": ms_text,
                })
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
            d_raw = re.sub(r"^\\d\s*", "", line)
            if d_raw:
                d_blk = start_block(marker="descriptivetitle", stanza_break=False)
                tokenize_inline_parts(d_raw, current_chapter["num"], current_verse, d_blk["parts"])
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
            current_chapter["items"].append({
                "type": "section_ref",
                "text": strip_numbered_names(clean_text(line[3:])),
            })
            continue

        if line == "\\b":
            pending_stanza_break = True
            pending_b_before_m = True
            consecutive_empty_p = 0
            current_block = None
            continue

        para_match = re.match(rf"^\\({PARAGRAPH_MARKER_ALT})\b\s*(.*)$", line)
        if para_match:
            marker = para_match.group(1)
            rest = para_match.group(2).strip()
            current_marker = marker
            extra_classes: list[str] = []

            if pending_m_no_indent:
                extra_classes.append("no-indent")
                pending_m_no_indent = False

            if marker == "m" and pending_b_before_m:
                extra_classes.extend(["no-indent", "section-break"])

            if marker == "p" and not rest:
                consecutive_empty_p += 1
                if consecutive_empty_p >= 2:
                    pending_section_break = True
                    consecutive_empty_p = 0
                pending_poetry_break = True
                pending_b_before_m = False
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
            pending_b_before_m = False
            if marker == "m":
                pending_m_no_indent = True
            if not rest:
                continue
            line = rest
        else:
            consecutive_empty_p = 0
            pending_b_before_m = False

        tokens = re.split(r"(\\v\s+\d+)[ \t]*|(\\f\s+.*?\\f\*)", line)
        for tok in tokens:
            if not tok:
                continue

            v_match = re.match(r"^\\v\s+(\d+)$", tok)
            if v_match:
                current_verse = v_match.group(1)
                if current_block is None:
                    current_block = start_block(
                        marker=current_marker,
                        stanza_break=pending_stanza_break,
                    )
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
                raw_note = normalize_inline_char_markers(raw_note)
                note_body = format_footnote_text(raw_note)
                if current_block is None:
                    current_block = start_block(
                        marker=current_marker,
                        stanza_break=False,
                    )
                current_block["parts"].append((
                    "fn",
                    (current_chapter["num"], current_verse or ref_label, ref_label, note_body),
                ))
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

    final_display = strip_numbered_names(display_book_name or picker_book_name or "Haggai")
    final_picker = strip_numbered_names(picker_book_name or final_display)
    return {
        "book_name": final_display,
        "picker_book_name": final_picker,
        "chapters": chapters,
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

    book_placeholder = soup.new_tag("option", value="", disabled="disabled")
    if not any(
        fname == output_filename or title.lower() == plain_picker.lower()
        for title, fname in BIBLE_BOOKS
    ):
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


def render_html(parsed: dict, output_filename: str = "") -> str:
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
    a_exp1.string = "Explanation of Translation Approach and Departures from Tradition"
    p_exp1.append(a_exp1)

    p_exp2 = soup.new_tag("p", **{"class": "center"})
    a_exp2 = soup.new_tag(
        "a", href="../Introduction.html#symbols", target="_blank", rel="noopener noreferrer"
    )
    a_exp2.string = "Explanation of Symbols and Usage"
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
                has_content = any(
                    seg_type in ("verse", "text", "fn", "chapter_break") for seg_type, _ in item["parts"]
                )
                if not has_content:
                    continue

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
                            and not str(p_tag.contents[-1]).endswith((" ", "\n"))
                        ):
                            p_tag.append(" ")
                        cb_span = soup.new_tag("span", id=f"chapter{cb_num}")
                        cb_b = soup.new_tag("b")
                        cb_b.string = cb_num
                        cb_span.append(cb_b)
                        p_tag.append(cb_span)
                        just_inserted_fn = False

                    elif seg_type == "verse":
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
                        v_span = soup.new_tag(
                            "span", id=f"{cv_c}-{cv_v}", **{"class": "versemarker"}
                        )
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


def process_file(input_path: Path, output_dir: Path | None = None) -> Path:
    usfm_text = input_path.read_text(encoding="utf-8")
    parsed = parse_usfm(usfm_text)
    out_name = get_output_filename(parsed)
    html_str = render_html(parsed, output_filename=out_name)
    target_dir = output_dir or input_path.parent
    target_dir.mkdir(parents=True, exist_ok=True)
    out_path = target_dir / out_name
    out_path.write_text(html_str, encoding="utf-8")
    return out_path


def main() -> None:
    parser = argparse.ArgumentParser(description="Convert USFM Bible files to ORB v2.0 HTML.")
    parser.add_argument("inputs", nargs="+", type=Path, help="Input USFM file(s) or directory")
    parser.add_argument("-o", "--output-dir", type=Path, default=None, help="Output directory")
    args = parser.parse_args()

    files: list[Path] = []
    for p in args.inputs:
        if p.is_dir():
            files.extend(
                sorted(
                    f for f in p.iterdir()
                    if f.is_file() and f.suffix.lower() in {".usfm", ".sfm", ".txt"}
                )
            )
        else:
            files.append(p)

    for f in files:
        out_p = process_file(f, args.output_dir)
        print(f"Wrote {out_p}")


if __name__ == "__main__":
    main()
