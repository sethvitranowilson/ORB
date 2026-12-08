import argparse
import re
from pathlib import Path
from bs4 import BeautifulSoup, NavigableString, Tag

SUPERSCRIPT_DIGITS = str.maketrans("0123456789", "⁰¹²³⁴⁵⁶⁷⁸⁹")
ND_PATTERN = re.compile(r"\b(?:the\s+LORD|LORD)\b")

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

# Matches e.g. "2 Peter 3:3", "Romans 16:25", "Jude 1:9"
VERSE_REF_PATTERN = re.compile(
    rf"\b({_BOOK_REGEX_ALT})\s+(\d+):(\d+)\b",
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
    r"Hebrew\s+manuscripts?|LXX|Vulgate|Syriac|Masoretic(?:\s+Text)?|"
    r"Dead\s+Sea\s+Scrolls?|Samaritan(?:\s+Pentateuch)?|Targum|Peshitta|"
    r"Aquila|Symmachus|Theodotion|Old\s+Latin|manuscripts?|MSS?"
    r")\b",
    re.IGNORECASE,
)


def to_superscript(num_str: str) -> str:
    return num_str.translate(SUPERSCRIPT_DIGITS)


def clean_text(text: str) -> str:
    """Normalize internal spaces/tabs without altering wording or punctuation."""
    return re.sub(r"[ \t]+", " ", text).strip()


def resolve_book_file(raw_book: str) -> str | None:
    key = re.sub(r"\s+", " ", raw_book.strip().lower())
    return BOOK_NAME_TO_FILE.get(key)


def linkify_verse_refs_in_text(text: str, section_mode: bool = False) -> str:
    """
    Convert verse/section references into ORB v1.0 HTML links that open in a new tab.
    In section_mode:
      - If a chapter:verse is present (e.g., "2 Peter 3:1–7" or "Romans 16:25–27"),
        links to "<BookFile>.html#<chapter>-<verse>".
      - Otherwise (e.g., "2 Peter 3"), links to "<BookFile>.html#chapter<chapter>".
    In footnote mode:
      - Links "<Book> <chapter>:<verse>" to "<BookFile>.html#<chapter>-<verse>".
    """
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


def _wrap_segment_italic(prefix: str, body: str, delimiter: str) -> str:
    cleaned_body = body.strip()
    if not cleaned_body:
        return f"{prefix}{delimiter}"
    if cleaned_body.startswith("<i>") and cleaned_body.endswith("</i>"):
        return f"{prefix}{cleaned_body}{delimiter}"
    return f"{prefix}<i>{cleaned_body}</i>{delimiter}"


def _italicize_after_last_ot_witness(text: str) -> str:
    """
    Find the very last OT text-critical source in `text` and wrap the reading
    immediately after it in <i>...</i> up to ';', '.', '(', or end of string.
    """
    matches = list(OT_WITNESS_PATTERN.finditer(text))
    if not matches:
        return text

    last_match = matches[-1]
    after_witness = text[last_match.end():]
    reading_match = re.match(r"^(\s+)([^;.(]+?)([;.(]|$)", after_witness)
    if not reading_match:
        return text

    sep_space = reading_match.group(1)
    reading = reading_match.group(2).strip()
    delimiter = reading_match.group(3)
    rest = after_witness[reading_match.end():]

    if not reading or reading.startswith("<") or "<i>" in reading or "</i>" in reading:
        return text

    return f"{text[:last_match.end()]}{sep_space}<i>{reading}</i>{delimiter}{rest}"


def format_footnote_text(note_text: str) -> str:
    """
    Format footnote text with italicization, 'More literally' replacement,
    and verse-reference hyperlinks.
    """
    def wrap_or_lit(match: re.Match) -> str:
        prefix = f"{match.group(1)}{match.group(2)}{match.group(3)}"
        return _wrap_segment_italic(prefix, match.group(4), match.group(5))

    italics_applied = re.sub(
        r"(^|[\s(>])(Or|Literally)(\s+)([^;.(]*?)([;.(]|$)",
        wrap_or_lit,
        note_text,
    )

    def wrap_translated_as(match: re.Match) -> str:
        return _wrap_segment_italic(match.group(1), match.group(2), match.group(3))

    italics_applied = TRANSLATED_AS_PATTERN.sub(wrap_translated_as, italics_applied)

    def wrap_means(match: re.Match) -> str:
        return _wrap_segment_italic(match.group(1), match.group(2), match.group(3))

    italics_applied = CAPITALIZED_MEANS_PATTERN.sub(wrap_means, italics_applied)

    def wrap_leading_lang(match: re.Match) -> str:
        prefix = f"{match.group(1)}{match.group(2)}"
        return _wrap_segment_italic(prefix, match.group(3), match.group(4))

    italics_applied = LEADING_LANG_PATTERN.sub(wrap_leading_lang, italics_applied)

    def wrap_acronyms(match: re.Match) -> str:
        prefix = f"{match.group(1)}{match.group(2)}"
        return _wrap_segment_italic(prefix, match.group(3), match.group(4))

    italics_applied = ACRONYM_LIST_PATTERN.sub(wrap_acronyms, italics_applied)

    italics_applied = _italicize_after_last_ot_witness(italics_applied)

    italics_applied = re.sub(r"\bLiterally\b", "More literally", italics_applied)
    return linkify_verse_refs_in_text(italics_applied, section_mode=False)


def wrap_nd_in_element(container: Tag, soup: BeautifulSoup) -> None:
    """Wrap 'the LORD' and 'LORD' in <span class="nd">...</span> on text nodes."""
    skip_tags = {"script", "style", "a", "code", "pre"}
    for node in list(container.descendants):
        if not isinstance(node, NavigableString):
            continue
        if any(
            parent.name in skip_tags or ("nd" in (parent.get("class") or []))
            for parent in node.parents
        ):
            continue
        text = str(node)
        if "LORD" not in text:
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
                span = soup.new_tag("span", **{"class": "nd"})
                span.string = matches[idx]
                new_nodes.append(span)

        for n in new_nodes:
            node.insert_before(n)
        node.extract()


def parse_usfm(usfm_text: str) -> dict:
    """
    Single-pass parser that preserves USFM text verbatim while organizing
    chapters, headings, section references, prose/poetry lines, stanza breaks,
    verse markers, and footnotes in exact document order.
    """
    picker_book_name = ""
    display_book_name = ""
    chapters: list[dict] = []
    current_chapter: dict | None = None
    current_verse: str = ""
    pending_stanza_break = False
    mode = "prose"
    poetry_level = "1"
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

    def start_block(kind: str, level: str = "1", stanza_break: bool = False) -> dict:
        nonlocal current_block
        blk = {
            "type": kind,  # "prose", "poetry", or "list"
            "level": level,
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
            mode = "prose"
            poetry_level = "1"
            continue

        # Skip stray header/intro lines before the first chapter starts
        if current_chapter is None:
            continue

        # Section heading (\s, \s1, \s2, ...)
        s_match = re.match(r"^\\s\d*\s+(.*)$", line)
        if s_match:
            current_block = None
            pending_stanza_break = False
            current_chapter["items"].append({
                "type": "heading",
                "text": clean_text(s_match.group(1)),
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

        # Prose paragraph markers (\m, \p, \pi, \nb, \pc, \pm)
        if re.match(r"^\\(m|p|pi|nb|pc|pm)\b", line):
            mode = "prose"
            poetry_level = "1"
            rest = re.sub(r"^\\(m|p|pi|nb|pc|pm)\s*", "", line).strip()
            current_block = start_block("prose", level="1", stanza_break=False)
            pending_stanza_break = False
            if not rest:
                continue
            line = rest

        # List item markers (\li, \li1, \li2, ...)
        li_match = re.match(r"^\\li(\d*)\s*(.*)$", line)
        if li_match:
            lvl = li_match.group(1) or "1"
            rest = li_match.group(2).strip()
            mode = "list"
            poetry_level = lvl
            current_block = start_block("list", level=lvl, stanza_break=pending_stanza_break)
            pending_stanza_break = False
            if not rest:
                continue
            line = rest

        # Poetry line markers (\q1, \q2, \q3, \q)
        q_match = re.match(r"^\\q(\d*)\s*(.*)$", line)
        if q_match:
            lvl = q_match.group(1) or "1"
            rest = q_match.group(2).strip()
            mode = "poetry"
            poetry_level = lvl
            current_block = start_block("poetry", level=lvl, stanza_break=pending_stanza_break)
            pending_stanza_break = False
            if not rest:
                continue
            line = rest

        # Tokenize inline \v and \f ... \f*
        tokens = re.split(r"(\\v\s+\d+\s*|\\f\s+.*?\\f\*)", line)
        for tok in tokens:
            if not tok:
                continue

            v_match = re.match(r"^\\v\s+(\d+)\s*$", tok)
            if v_match:
                current_verse = v_match.group(1)
                if current_block is None:
                    current_block = start_block(
                        mode if mode in ("poetry", "list") else "prose",
                        level=poetry_level,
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
                note_body = format_footnote_text(raw_note)
                if current_block is None:
                    current_block = start_block(
                        mode if mode in ("poetry", "list") else "prose",
                        level=poetry_level,
                        stanza_break=False,
                    )
                current_block["parts"].append(("fn", (current_chapter["num"], ref_label, note_body)))
                continue

            txt = clean_text(tok)
            if txt:
                if current_block is None:
                    current_block = start_block(
                        mode if mode in ("poetry", "list") else "prose",
                        level=poetry_level,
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


def append_spaced_text(parent, text: str, after_fn: bool = False) -> None:
    """Append text cleanly, adding a space after a mid-line footnote marker when needed."""
    if not text:
        return
    if after_fn and not text.startswith((" ", ",", ".", ";", ":", "!", "?", "’", "”", ")", "]")):
        parent.append(" ")
    elif parent.contents and isinstance(parent.contents[-1], str):
        prev = parent.contents[-1]
        if not prev.endswith((" ", "\n")) and not text.startswith(
            (" ", ",", ".", ";", ":", "!", "?", "’", "”", ")", "]", "—")
        ):
            parent.append(" ")
    parent.append(text)


def build_nav_pickers(
    soup: BeautifulSoup,
    picker_book_name: str,
    output_filename: str,
    chap_nums: list[str],
) -> Tag:
    """Build native <select> pickers for Book and Chapter."""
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
                h4 = soup.new_tag("h4")
                if not seen_first_heading:
                    h4["id"] = f"chapter{c_num}"
                    seen_first_heading = True
                h4.string = item["text"]
                body.append("\n")
                body.append(h4)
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

            elif kind in ("prose", "poetry", "list"):
                has_content = any(
                    seg_type in ("verse", "text", "fn") for seg_type, _ in item["parts"]
                )
                if not has_content:
                    continue

                classes: list[str] = []
                if kind == "poetry":
                    classes.append("poetry")
                    if item["level"] != "1":
                        classes.append("l2")
                    if item["stanza_break"]:
                        classes.append("stanza-break")
                elif kind == "list":
                    classes.append("list")
                    if item["stanza_break"]:
                        classes.append("stanza-break")
                elif is_first_prose:
                    classes.append("no-indent")

                p_tag = soup.new_tag("p", **({"class": " ".join(classes)} if classes else {}))

                if kind == "prose" and is_first_prose:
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
                            and isinstance(p_tag.contents[-1], str)
                            and not p_tag.contents[-1].endswith((" ", "\n"))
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
            sec.append(ol)

        sec.append("\n")
        body.append("\n\n")
        body.append(sec)

    wrap_nd_in_element(body, soup)

    html_out = str(soup)
    html_out = html_out.replace("\u2060", "&#8288;")
    # Put footnote links after a closing quote mark when placed right before one
    html_out = re.sub(
        r'(<a\b[^>]*class="fn"[^>]*></a>)([”"])',
        r"\2\1",
        html_out,
    )
    # Remove spaces between en-dash/em-dash and a following versemarker span
    html_out = re.sub(
        r'([–—])\s+(<span\b[^>]*class="versemarker"[^>]*>)',
        r"\1\2",
        html_out,
    )
    html_out = html_out.replace("<!doctype html>", "<!DOCTYPE html>", 1)
    return html_out


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Format a USFM file into Open Roots Bible HTML while keeping text intact."
    )
    parser.add_argument("usfm_file", type=Path, help="Input USFM/SFM file")
    parser.add_argument("output_html", type=Path, help="Output HTML file path")
    args = parser.parse_args()

    usfm_text = args.usfm_file.read_text(encoding="utf-8")
    parsed = parse_usfm(usfm_text)
    result = render_html(parsed, output_filename=args.output_html.name)
    args.output_html.write_text(result, encoding="utf-8")
    print(f"Wrote {args.output_html}")


if __name__ == "__main__":
    main()
