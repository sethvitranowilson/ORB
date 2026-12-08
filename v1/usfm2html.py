import argparse
import re
from pathlib import Path
from bs4 import BeautifulSoup, NavigableString, Tag

SUPERSCRIPT_DIGITS = str.maketrans("0123456789", "⁰¹²³⁴⁵⁶⁷⁸⁹")
ND_PATTERN = re.compile(r"\b(?:[Tt]he\s+LORD|LORD|Lord\s+GOD)\b")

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

# Text-critical witnesses other than Hebrew/Hebrew manuscripts
OTHER_OT_WITNESS_PATTERN = re.compile(
    r"\b(?:(?:Most|Many|Some|A\s+few|All)\s+)?(?:"
    r"SP|Samaritan(?:\s+Pentateuch)?|"
    r"LXX|Vulgate|Syriac|Masoretic(?:\s+Text)?|"
    r"Dead\s+Sea\s+Scrolls?|DSS|Targum|Peshitta|"
    r"Aquila|Symmachus|Theodotion|Old\s+Latin|manuscripts?|MSS?"
    r")\b",
    re.IGNORECASE,
)

# Recognizes an individual OT textual/manuscript source so we can target only the last one
OT_WITNESS_PATTERN = re.compile(
    r"\b(?:(?:Most|Many|Some|A\s+few|All)\s+)?(?:"
    r"Hebrew\s+manuscripts?|Hebrew|SP|Samaritan(?:\s+Pentateuch)?|"
    r"LXX|Vulgate|Syriac|Masoretic(?:\s+Text)?|"
    r"Dead\s+Sea\s+Scrolls?|DSS|Targum|Peshitta|"
    r"Aquila|Symmachus|Theodotion|Old\s+Latin|manuscripts?|MSS?"
    r")\b",
    re.IGNORECASE,
)


def to_superscript(num_str: str) -> str:
    return num_str.translate(SUPERSCRIPT_DIGITS)


def clean_text(text: str) -> str:
    # Normalize internal spaces/tabs without altering wording or punctuation.
    return re.sub(r"[ \t]+", " ", text).strip()


def normalize_inline_char_markers(text: str) -> str:
    # Convert inline USFM character markers into HTML <span class="<tag>">...</span> elements.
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
    # Convert verse/section references into ORB v1.0 HTML links that open in a new tab.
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


def _wrap_segment_fqa(prefix: str, body: str, delimiter: str) -> str:
    cleaned_body = body.strip()
    if not cleaned_body:
        return f"{prefix}{delimiter}"
    if cleaned_body.startswith('<span class="fqa">') and cleaned_body.endswith("</span>"):
        return f"{prefix}{cleaned_body}{delimiter}"
    return f'{prefix}<span class="fqa">{cleaned_body}</span>{delimiter}'


def _split_trailing_period(reading: str, delimiter: str, rest: str) -> tuple[str, str, str]:
    # Keep trailing periods outside </span> when a reading ends a sentence cleanly,
    # while preserving closing quotes/colons inside </span>.
    if (
        delimiter == "."
        and not rest.strip()
        and not reading.endswith(('"', "”", "'", "’", ":", "?", "!"))
        and not re.search(r"\b(?:v|vv|cf|e\.g|i\.e|etc)\.$", reading, re.IGNORECASE)
    ):
        return reading, ".", rest
    return f"{reading}{delimiter}" if delimiter else reading, "", rest


def _has_other_ot_witnesses(text: str) -> bool:
    return bool(OTHER_OT_WITNESS_PATTERN.search(text))


def _fqa_after_last_ot_witness(text: str) -> str:
    # Find the very last OT text-critical source in text and wrap the reading
    # immediately after it in <span class="fqa">...</span>.
    # Only treat "Hebrew" as a text-critical witness when other witnesses are also present.
    include_hebrew_witness = _has_other_ot_witnesses(text)
    matches = []
    for m in OT_WITNESS_PATTERN.finditer(text):
        token = m.group(0).strip().lower()
        if not include_hebrew_witness and token.startswith("hebrew"):
            continue
        matches.append(m)

    if not matches:
        return text

    last_match = matches[-1]
    after_witness = text[last_match.end():]
    reading_match = re.match(r"^(\s+)([^;.(]+?)([;.(]|$)", after_witness)
    if not reading_match:
        return text

    sep_space = reading_match.group(1)
    raw_reading = reading_match.group(2).strip()
    delimiter = reading_match.group(3)
    rest = after_witness[reading_match.end():]

    if not raw_reading or raw_reading.startswith("<") or 'class="fqa"' in raw_reading or "</span>" in raw_reading:
        return text

    wrapped_inner, outer_delim, remaining = _split_trailing_period(raw_reading, delimiter, rest)
    return (
        f'{text[:last_match.end()]}{sep_space}'
        f'<span class="fqa">{wrapped_inner}</span>{outer_delim}{remaining}'
    )


def format_footnote_text(note_text: str) -> str:
    # Format footnote text by wrapping alternate/variant readings in <span class="fqa">...</span>,
    # replacing 'Literally' with 'More literally', and linkifying verse references.
    def wrap_or_lit(match: re.Match) -> str:
        prefix = f"{match.group(1)}{match.group(2)}{match.group(3)}"
        return _wrap_segment_fqa(prefix, match.group(4), match.group(5))

    fqa_applied = re.sub(
        r"(^|[\s(>])(Or|Literally)(\s+)([^;.(]*?)([;.(]|$)",
        wrap_or_lit,
        note_text,
    )

    def wrap_translated_as(match: re.Match) -> str:
        return _wrap_segment_fqa(match.group(1), match.group(2), match.group(3))

    fqa_applied = TRANSLATED_AS_PATTERN.sub(wrap_translated_as, fqa_applied)

    def wrap_means(match: re.Match) -> str:
        return _wrap_segment_fqa(match.group(1), match.group(2), match.group(3))

    fqa_applied = CAPITALIZED_MEANS_PATTERN.sub(wrap_means, fqa_applied)

    def wrap_leading_lang(match: re.Match) -> str:
        prefix = f"{match.group(1)}{match.group(2)}"
        return _wrap_segment_fqa(prefix, match.group(3), match.group(4))

    fqa_applied = LEADING_LANG_PATTERN.sub(wrap_leading_lang, fqa_applied)

    def wrap_acronyms(match: re.Match) -> str:
        prefix = f"{match.group(1)}{match.group(2)}"
        return _wrap_segment_fqa(prefix, match.group(3), match.group(4))

    fqa_applied = ACRONYM_LIST_PATTERN.sub(wrap_acronyms, fqa_applied)

    fqa_applied = _fqa_after_last_ot_witness(fqa_applied)

    fqa_applied = re.sub(r"\bLiterally\b", "More literally", fqa_applied)
    return linkify_verse_refs_in_text(fqa_applied, section_mode=False)


def wrap_nd_in_element(container: Tag, soup: BeautifulSoup) -> None:
    # Wrap 'the LORD', 'The LORD', 'LORD', and 'GOD' in 'Lord GOD' in <span class="nd">...</span> on text nodes.
    skip_tags = {"script", "style", "a", "code", "pre"}
    for node in list(container.descendants):
        if not isinstance(node, NavigableString):
            continue
        if any(
            parent.name in skip_tags
            or ("nd" in (parent.get("class") or []))
            or any(c in CHAR_MARKERS for c in (parent.get("class") or []))
            for parent in node.parents
        ):
            continue
        text = str(node)
        if "LORD" not in text and "GOD" not in text:
            continue
        parts = ND_PATTERN.split(text)
        matches = ND_PATTERN.findall(text)
        if not matches:
            continue

        new_nodes = []
        for idx, chunk in enumerate(parts):
            if chunk:
                new_nodes.append(NavigableString(chunk))
            if idx < len(matches):
                matched = matches[idx]
                lord_god_match = re.match(r"^(Lord\s+)(GOD)$", matched)
                if lord_god_match:
                    new_nodes.append(NavigableString(lord_god_match.group(1)))
                    span = soup.new_tag("span", **{"class": "nd"})
                    span.string = lord_god_match.group(2)
                    new_nodes.append(span)
                else:
                    span = soup.new_tag("span", **{"class": "nd"})
                    span.string = matched
                    new_nodes.append(span)

        for n in new_nodes:
            node.insert_before(n)
        node.extract()


def append_parsed_html_fragment(parent: Tag, html_fragment: str) -> None:
    # Append a text/HTML fragment (such as <span class="add">...</span>) into parent.
    frag = BeautifulSoup(html_fragment, "html.parser")
    for child in list(frag.contents):
        parent.append(child.extract())


def parse_usfm(usfm_text: str) -> dict:
    # Single-pass parser that preserves USFM text verbatim while organizing
    # chapters, headings, section references, paragraph/line blocks with their
    # USFM marker classes, verse markers, and footnotes in exact document order.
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
        current_chapter = {
            "num": c_num,
            "items": [],
        }
        chapters.append(current_chapter)
        current_verse = ""
        current_block = None
        pending_stanza_break = False
        return current_chapter

    def start_block(marker: str, stanza_break: bool = False) -> dict:
        nonlocal current_block
        blk = {
            "type": "para",
            "marker": marker,
            "stanza_break": stanza_break,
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

        # Book title & header metadata
        if line.startswith("\\h "):
            picker_book_name = clean_text(line[3:])
            continue
        if re.match(r"^\\mt\d*\b", line):
            title_txt = clean_text(re.sub(r"^\\mt\d*\s*", "", line))
            if title_txt and not display_book_name:
                display_book_name = title_txt
            continue
        if line.startswith("\\id ") or re.match(r"^\\toc\d*\b", line):
            continue

        # New chapter
        if line.startswith("\\c "):
            c_num = clean_text(line[3:]).split()[0]
            ensure_chapter(c_num)
            current_marker = "p"
            continue

        # Skip stray header/intro lines before the first chapter starts
        if current_chapter is None:
            continue

        # Section heading (\s, \s1, \s2, ...)
        s_match = re.match(r"^\\s(\d*)\s+(.*)$", line)
        if s_match:
            current_block = None
            pending_stanza_break = False
            level = 2 if s_match.group(1) == "2" else 1
            current_chapter["items"].append({
                "type": "heading",
                "level": level,
                "text": clean_text(s_match.group(2)),
            })
            continue

        # Section reference (\r ...)
        if line.startswith("\\r "):
            current_block = None
            current_chapter["items"].append({
                "type": "section_ref",
                "text": clean_text(line[3:]),
            })
            continue

        # Blank line / stanza break (\b)
        if line == "\\b":
            pending_stanza_break = True
            current_block = None
            continue

        # Paragraph / line USFM markers (\pmo, \pm, \li1, \q1, \q2, \p, \m, etc.)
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

        # Tokenize inline \v (consuming trailing spaces/tabs) and \f ... \f*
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
                current_block["parts"].append(("fn", (current_chapter["num"], ref_label, note_body)))
                continue

            txt = normalize_inline_char_markers(tok)
            if txt:
                if current_block is None:
                    current_block = start_block(
                        marker=current_marker,
                        stanza_break=pending_stanza_break,
                    )
                    pending_stanza_break = False
                current_block["parts"].append(("text", txt))

    final_display = display_book_name or picker_book_name or "Haggai"
    final_picker = picker_book_name or final_display
    return {
        "book_name": final_display,
        "picker_book_name": final_picker,
        "chapters": chapters,
    }


def append_spaced_text(parent: Tag, text: str, after_fn: bool = False) -> None:
    # Append text or inline HTML fragment cleanly, keeping verse markers flush with the first word.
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
        " ",
        ",",
        ".",
        ";",
        ":",
        "!",
        "?",
        "’",
        "”",
        '"',
        "'",
        ")",
        "]",
        "—",
        "–",
        "&mdash;",
        "&ndash;",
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
            ",",
            ".",
            ";",
            ":",
            "!",
            "?",
            "’",
            "”",
            ")",
            "]",
            "—",
        ):
            needs_space = True
    elif isinstance(prev_el, Tag):
        first_char = stripped_leading_tags[:1]
        if first_char and first_char not in (",", ".", ";", ":", "!", "?", "’", "”", ")", "]", "—"):
            needs_space = True

    if needs_space:
        parent.append(" ")

    if "<span" in text:
        append_parsed_html_fragment(parent, text)
    else:
        parent.append(text)


def build_nav_pickers(
    soup: BeautifulSoup,
    picker_book_name: str,
    output_filename: str,
    chap_nums: list[str],
) -> Tag:
    # Build native <select> pickers for Book and Chapter.
    p_picker = soup.new_tag("p", **{"class": "center no-indent"})

    book_label = soup.new_tag("label", **{"for": "book-select"})
    book_label.string = "Book: "
    p_picker.append(book_label)

    book_select = soup.new_tag(
        "select",
        id="book-select",
        onchange="if (this.value) window.location.href = this.value;",
    )

    book_placeholder = soup.new_tag("option", value="", disabled="disabled")
    if not any(
        fname == output_filename or title.lower() == picker_book_name.lower()
        for title, fname in BIBLE_BOOKS
    ):
        book_placeholder["selected"] = "selected"
    book_placeholder.string = "Select a book..."
    book_select.append(book_placeholder)

    for title, fname in BIBLE_BOOKS:
        opt = soup.new_tag("option", value=fname)
        if fname == output_filename or title.lower() == picker_book_name.lower():
            opt["selected"] = "selected"
        opt.string = title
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
    title_tag = soup.new_tag("title")
    title_tag.string = f"{book_name} — Open Roots Bible v1.0"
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
    h1.string = "Open Roots Bible 1.0"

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
    h2_book.string = book_name

    for header_block in [h1, p_cc0, p_exp1, p_exp2, p_picker, h2_book]:
        body.append("\n")
        body.append(header_block)

    footnotes_by_chapter: dict[str, list[dict]] = {}

    for ch in chapters:
        c_num = ch["num"]
        body.append("\n\n")
        seen_first_heading = False
        is_first_prose = True

        for item in ch["items"]:
            kind = item["type"]

            if kind == "heading":
                heading_tag = "h5" if item.get("level") == 2 else "h4"
                h_el = soup.new_tag(heading_tag)
                if not seen_first_heading:
                    h_el["id"] = f"chapter{c_num}"
                    seen_first_heading = True
                h_el.string = item["text"]
                body.append("\n")
                body.append(h_el)
                body.append("\n")

            elif kind == "section_ref":
                div_ref = soup.new_tag("div", **{"class": "section-reference"})
                sec_html = linkify_verse_refs_in_text(item["text"], section_mode=True)
                sec_frag = BeautifulSoup(sec_html, "html.parser")
                for s_node in list(sec_frag.contents):
                    div_ref.append(s_node.extract())
                body.append("\n")
                body.append(div_ref)
                body.append("\n")

            elif kind == "para":
                has_content = any(
                    seg_type in ("verse", "text", "fn") for seg_type, _ in item["parts"]
                )
                if not has_content:
                    continue

                marker = item["marker"]
                classes: list[str] = []
                if marker != "p":
                    classes.append(marker)
                if item["stanza_break"]:
                    classes.append("stanza-break")
                if marker == "p" and is_first_prose:
                    classes.append("no-indent")

                p_tag = soup.new_tag("p", **({"class": " ".join(classes)} if classes else {}))

                if marker == "p" and is_first_prose:
                    c_span = soup.new_tag("span", **{"class": "cmarker"})
                    c_span.string = c_num
                    p_tag.append(c_span)
                    p_tag.append(" ")
                    is_first_prose = False

                just_inserted_fn = False
                for seg_type, payload in item["parts"]:
                    if seg_type == "verse":
                        cv_c, cv_v = payload
                        if just_inserted_fn:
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
                        fn_chap, ref_label, note_body = payload
                        n_idx = len(footnotes_by_chapter.get(fn_chap, [])) + 1
                        fn_id = f"fn-{fn_chap}-{n_idx}"
                        ref_id = f"ref-{fn_chap}-{n_idx}"

                        a_fn = soup.new_tag(
                            "a", **{"class": "fn", "id": ref_id, "href": f"#{fn_id}"}
                        )
                        p_tag.append(a_fn)
                        just_inserted_fn = True

                        footnotes_by_chapter.setdefault(fn_chap, []).append({
                            "fn_id": fn_id,
                            "ref_id": ref_id,
                            "ref_label": ref_label,
                            "note_body": note_body,
                        })

                body.append(p_tag)
                body.append("\n")

    if footnotes_by_chapter:
        sec = soup.new_tag("section", **{"class": "notes-section"})
        h2_notes = soup.new_tag("h2")
        h2_notes.string = "Footnotes"
        sec.append("\n  ")
        sec.append(h2_notes)

        for c_num, notes in footnotes_by_chapter.items():
            p_lbl = soup.new_tag("p", **{"class": "fn-chapter-label"})
            p_lbl.string = f"Chapter {c_num}"
            sec.append("\n\n  ")
            sec.append(p_lbl)

            ol = soup.new_tag("ol", **{"class": "footnotes"})
            for note in notes:
                li = soup.new_tag("li", id=note["fn_id"])
                b_ref = soup.new_tag("b")
                b_ref.string = f" {note['ref_label']} "
                li.append("\n    ")
                li.append(b_ref)

                note_frag = BeautifulSoup(note["note_body"], "html.parser")
                for f_node in list(note_frag.contents):
                    li.append(f_node.extract())

                back_a = soup.new_tag(
                    "a", **{"class": "fn-back", "href": f"#{note['ref_id']}"}
                )
                back_a.string = "↩"
                li.append(" ")
                li.append(back_a)
                li.append("\n  ")

                ol.append("\n    ")
                ol.append(li)

            ol.append("\n  ")
            sec.append("\n  ")
            sec.append(ol)

        sec.append("\n")
        body.append("\n")
        body.append(sec)

    wrap_nd_in_element(body, soup)
    body.append("\n")
    return soup.encode(formatter="html").decode("utf-8")


BOOK_TITLE_TO_FILE: dict[str, str] = {
    title.lower(): fname for title, fname in BIBLE_BOOKS
}


def resolve_output_html_path(
    input_sfm: Path,
    parsed: dict,
    output_dir: Path | None = None,
) -> Path:
    book_key = (parsed.get("picker_book_name") or parsed.get("book_name") or "").strip().lower()
    mapped_name = BOOK_TITLE_TO_FILE.get(book_key)
    out_name = mapped_name or input_sfm.with_suffix(".html").name
    target_dir = output_dir or input_sfm.parent
    return target_dir / out_name


def convert_one(
    input_sfm: Path,
    explicit_out: Path | None = None,
    output_dir: Path | None = None,
) -> Path:
    usfm_text = input_sfm.read_text(encoding="utf-8")
    parsed = parse_usfm(usfm_text)
    if explicit_out is not None:
        out_path = explicit_out
    else:
        out_path = resolve_output_html_path(input_sfm, parsed, output_dir=output_dir)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    html_out = render_html(parsed, output_filename=out_path.name)
    out_path.write_text(html_out, encoding="utf-8")
    print(f"Wrote {out_path}")
    return out_path


def main() -> None:
    parser = argparse.ArgumentParser(description="Convert USFM Bible files to ORB HTML.")
    parser.add_argument("input_sfm", type=Path, help="Path to input .SFM file or folder")
    parser.add_argument("output_pos", nargs="?", type=Path, help="Optional output .html file")
    parser.add_argument("-o", "--output", dest="output_opt", type=Path, help="Path to output .html file")
    parser.add_argument(
        "-d", "--output-dir", type=Path, help="Optional directory for batch output .html files"
    )
    args = parser.parse_args()

    if args.input_sfm.is_dir():
        sfm_files = sorted(
            p for p in args.input_sfm.iterdir()
            if p.is_file() and p.suffix.lower() == ".sfm"
        )
        for sfm_file in sfm_files:
            convert_one(sfm_file, output_dir=args.output_dir)
        return

    explicit_out = args.output_opt or args.output_pos
    convert_one(args.input_sfm, explicit_out=explicit_out, output_dir=args.output_dir)


if __name__ == "__main__":
    main()
