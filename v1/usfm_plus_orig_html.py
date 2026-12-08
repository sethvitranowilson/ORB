import argparse
import re
from pathlib import Path
from bs4 import BeautifulSoup, NavigableString, Tag

SUPERSCRIPT_DIGITS = str.maketrans("0123456789", "⁰¹²³⁴⁵⁶⁷⁸⁹")


def to_superscript(num_str: str) -> str:
    return num_str.translate(SUPERSCRIPT_DIGITS)


def normalize_ws(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def load_original_html_data(orig_html_path: Path) -> tuple[dict[tuple[str, str], str], dict[str, str]]:
    """
    Extract verse text (keyed by (chapter, verse)) and footnote HTML (keyed by ref like '1:1')
    from the original HTML export.
    """
    raw = orig_html_path.read_text(encoding="utf-8")
    raw = re.sub(
        r'<div\s+class=["\']?FooterSection["\']?[\s\S]*?</body>',
        "</body>",
        raw,
        flags=re.IGNORECASE,
    )
    soup = BeautifulSoup(raw, "html.parser")

    # Extract footnotes first so they don't pollute verse text
    footnotes_by_ref: dict[str, str] = {}
    for fn_div in soup.find_all("div", class_="footnotes"):
        b_tag = fn_div.find("b")
        ref_key = normalize_ws(b_tag.get_text()) if b_tag else ""
        parts = []
        if b_tag:
            for sib in b_tag.next_siblings:
                parts.append(str(sib))
        note_html = "".join(parts).strip()
        if ref_key:
            # If duplicate ref_key exists in same verse (e.g. two notes on 2:16), keep list/unique key
            if ref_key not in footnotes_by_ref:
                footnotes_by_ref[ref_key] = note_html
            else:
                idx = 2
                while f"{ref_key}#{idx}" in footnotes_by_ref:
                    idx += 1
                footnotes_by_ref[f"{ref_key}#{idx}"] = note_html
        fn_div.decompose()

    verses_by_cv: dict[tuple[str, str], str] = {}
    for idx, c_div in enumerate(soup.find_all("div", class_="chapter"), start=1):
        cm = c_div.find("span", class_="chaptermarker")
        c_num = normalize_ws(cm.get_text()) if cm and normalize_ws(cm.get_text()) else str(idx)

        markers = c_div.find_all("sup", class_="versemarker")
        for i, vm in enumerate(markers):
            v_num = normalize_ws(vm.get_text())
            if not v_num:
                continue
            next_vm = markers[i + 1] if i + 1 < len(markers) else None

            collected: list[str] = []
            cur = vm.next_sibling
            while cur is not None and cur is not next_vm:
                if isinstance(cur, Tag):
                    # Stop if we hit another verse marker nested inside a sibling tag
                    if cur.name == "sup" and "versemarker" in (cur.get("class") or []):
                        break
                    if cur.find("sup", class_="versemarker"):
                        break
                    if cur.name == "br":
                        collected.append(" ")
                    else:
                        collected.append(cur.get_text(" ", strip=False))
                elif isinstance(cur, NavigableString):
                    collected.append(str(cur))
                cur = cur.next_sibling

            cleaned = normalize_ws("".join(collected))
            if cleaned:
                verses_by_cv[(c_num, v_num)] = cleaned

    return verses_by_cv, footnotes_by_ref


def parse_usfm_structure(usfm_text: str) -> dict:
    """
    Parse USFM into a structured representation of book metadata, chapters,
    sections, prose/poetry blocks, and verse markers.
    """
    book_name = "Haggai"
    chapters: list[dict] = []
    current_chapter: dict | None = None
    current_verse: str = ""
    pending_stanza_break = False
    mode = "prose"  # "prose" or "poetry"
    poetry_level = "1"
    current_block: dict | None = None

    def ensure_chapter(c_num: str) -> dict:
        nonlocal current_chapter, current_verse, current_block, pending_stanza_break
        current_chapter = {
            "num": c_num,
            "items": [],  # dicts: heading, ref, prose, poetry, verse_marker, fn
        }
        chapters.append(current_chapter)
        current_verse = ""
        current_block = None
        pending_stanza_break = False
        return current_chapter

    def start_block(kind: str, level: str = "1", stanza_break: bool = False) -> dict:
        nonlocal current_block
        blk = {
            "type": kind,  # "prose" or "poetry"
            "level": level,
            "stanza_break": stanza_break,
            "segments": [],  # list of ("verse", v_num) | ("text", str) | ("fn", ref_str)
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
            book_name = normalize_ws(line[3:])
            continue
        if line.startswith("\\mt1 ") and not book_name:
            book_name = normalize_ws(line[5:])
            continue
        if line.startswith("\\id ") or line.startswith("\\toc"):
            continue

        if line.startswith("\\c "):
            c_num = normalize_ws(line[3:].split()[0])
            ensure_chapter(c_num)
            continue

        if current_chapter is None:
            ensure_chapter("1")

        if re.match(r"^\\s\d*\s+", line):
            heading_txt = normalize_ws(re.sub(r"^\\s\d*\s+", "", line))
            current_block = None
            pending_stanza_break = False
            current_chapter["items"].append({"type": "heading", "text": heading_txt})
            continue

        if line.startswith("\\r "):
            ref_txt = normalize_ws(line[3:])
            current_block = None
            current_chapter["items"].append({"type": "section_ref", "text": ref_txt})
            continue

        if line == "\\b":
            pending_stanza_break = True
            current_block = None
            continue

        if line in ("\\m", "\\p", "\\pi", "\\nb"):
            mode = "prose"
            current_block = start_block("prose", level="1", stanza_break=False)
            pending_stanza_break = False
            continue

        q_match = re.match(r"^\\q(\d+)(?:\s+(.*))?$", line)
        if q_match:
            lvl = q_match.group(1)
            rest = (q_match.group(2) or "").strip()
            mode = "poetry"
            poetry_level = lvl
            current_block = start_block("poetry", level=lvl, stanza_break=pending_stanza_break)
            pending_stanza_break = False
            if rest:
                line = rest
            else:
                continue

        # Tokenize inline \v and \f ... \f* inside prose or poetry lines
        tokens = re.split(r"(\\v\s+\d+\s*|\\f\s+.*?\\f\*)", line)
        for tok in tokens:
            if not tok or not tok.strip():
                continue
            v_m = re.match(r"^\\v\s+(\d+)\s*$", tok)
            if v_m:
                current_verse = v_m.group(1)
                if current_block is None:
                    current_block = start_block(
                        "poetry" if mode == "poetry" else "prose",
                        level=poetry_level,
                        stanza_break=pending_stanza_break,
                    )
                    pending_stanza_break = False
                current_block["segments"].append(("verse", (current_chapter["num"], current_verse)))
                continue

            fn_m = re.match(r"^\\f\s+(.*?)\\f\*$", tok)
            if fn_m:
                fn_body = fn_m.group(1)
                fr_m = re.search(r"\\fr\s+([^\s\\]+)", fn_body)
                ref_label = fr_m.group(1).strip() if fr_m else current_verse
                ft_m = re.search(r"\\ft\s+(.*)$", fn_body)
                usfm_note = normalize_ws(ft_m.group(1)) if ft_m else normalize_ws(fn_body)
                if current_block is None:
                    current_block = start_block(
                        "poetry" if mode == "poetry" else "prose",
                        level=poetry_level,
                        stanza_break=False,
                    )
                current_block["segments"].append(("fn", (current_chapter["num"], ref_label, usfm_note)))
                continue

            if current_block is None:
                current_block = start_block(
                    "poetry" if mode == "poetry" else "prose",
                    level=poetry_level,
                    stanza_break=pending_stanza_break,
                )
                pending_stanza_break = False
            current_block["segments"].append(("text", normalize_ws(tok)))

    return {"book_name": book_name, "chapters": chapters}


def build_html_from_usfm_and_orig(
    usfm_text: str,
    verses_by_cv: dict[tuple[str, str], str],
    footnotes_by_ref: dict[str, str],
) -> str:
    parsed = parse_usfm_structure(usfm_text)
    book_name = parsed["book_name"]
    chapters = parsed["chapters"]
    chap_nums = [c["num"] for c in chapters]

    out_soup = BeautifulSoup(
        "<!DOCTYPE html>\n<html>\n<head></head>\n<body></body>\n</html>",
        "html.parser",
    )
    head = out_soup.head
    body = out_soup.body
    body["lang"] = "en-US"
    body["text"] = "#000000"
    body["link"] = "#000080"
    body["vlink"] = "#800000"
    body["dir"] = "ltr"

    meta_ct = out_soup.new_tag(
        "meta", **{"http-equiv": "content-type", "content": "text/html; charset=utf-8"}
    )
    title_tag = out_soup.new_tag("title")
    title_tag.string = f"{book_name} — Open Roots Bible v1.0"
    css_link = out_soup.new_tag("link", rel="stylesheet", href="../style.css")
    meta_vp = out_soup.new_tag(
        "meta",
        attrs={"name": "viewport", "content": "width=device-width, initial-scale=1.0"},
    )
    for tag in [meta_ct, title_tag, css_link, meta_vp]:
        head.append("\n    ")
        head.append(tag)
    head.append("\n")

    h1 = out_soup.new_tag("h1")
    h1.string = "Open Roots Bible 1.0"

    p_cc0 = out_soup.new_tag("p", **{"class": "center"})
    p_cc0.string = "CC0 - Public domain"

    p_exp1 = out_soup.new_tag("p", **{"class": "center"})
    a_exp1 = out_soup.new_tag(
        "a", href="../Introduction.html", target="_blank", rel="noopener noreferrer"
    )
    a_exp1.string = "Explanation of Translation Approach and Departures from Tradition"
    p_exp1.append(a_exp1)

    p_exp2 = out_soup.new_tag("p", **{"class": "center"})
    a_exp2 = out_soup.new_tag(
        "a", href="../Introduction.html#symbols", target="_blank", rel="noopener noreferrer"
    )
    a_exp2.string = "Explanation of Symbols and Usage"
    p_exp2.append(a_exp2)

    h2_book = out_soup.new_tag("h2", **{"class": "center"})
    h2_book.string = book_name

    p_nav = out_soup.new_tag("p", **{"class": "center no-indent"})
    p_nav.append("Chapter ")
    for i, c_num in enumerate(chap_nums):
        a_c = out_soup.new_tag("a", href=f"#chapter{c_num}")
        a_c.string = c_num
        p_nav.append(a_c)
        if i < len(chap_nums) - 1:
            p_nav.append(" ")

    for block in [h1, p_cc0, p_exp1, p_exp2, h2_book, p_nav]:
        body.append("\n")
        body.append(block)

    collected_notes: dict[str, list[dict]] = {}
    ref_occurrence_counter: dict[str, int] = {}

    for ch in chapters:
        c_num = ch["num"]
        body.append("\n\n")
        seen_first_heading_in_chap = False
        is_first_prose_in_chap = True

        for item in ch["items"]:
            itype = item["type"]

            if itype == "heading":
                h4 = out_soup.new_tag("h4")
                if not seen_first_heading_in_chap:
                    h4["id"] = f"chapter{c_num}"
                    seen_first_heading_in_chap = True
                h4.string = item["text"]
                body.append("\n")
                body.append(h4)
                body.append("\n")

            elif itype == "section_ref":
                div_ref = out_soup.new_tag("div", **{"class": "section-reference"})
                div_ref.string = item["text"]
                body.append("\n")
                body.append(div_ref)
                body.append("\n")

            elif itype in ("prose", "poetry"):
                classes: list[str] = []
                if itype == "poetry":
                    classes.append("poetry")
                    if item["level"] != "1":
                        classes.append("l2")
                    if item["stanza_break"]:
                        classes.append("stanza-break")
                else:
                    if is_first_prose_in_chap:
                        classes.append("no-indent")

                p_tag = out_soup.new_tag("p", **({"class": " ".join(classes)} if classes else {}))

                if itype == "prose" and is_first_prose_in_chap:
                    c_span = out_soup.new_tag("span", **{"class": "cmarker"})
                    c_span.string = c_num
                    p_tag.append(c_span)
                    p_tag.append(" ")
                    is_first_prose_in_chap = False

                # Build content using original HTML verse text when available
                active_cv: tuple[str, str] | None = None
                used_orig_verse = False

                for seg_type, payload in item["segments"]:
                    if seg_type == "verse":
                        cv = payload
                        active_cv = cv
                        used_orig_verse = False
                        v_span = out_soup.new_tag(
                            "span", id=f"{cv[0]}-{cv[1]}", **{"class": "versemarker"}
                        )
                        v_span.append(f"{to_superscript(cv[1])}\u200b")
                        p_tag.append(v_span)

                        if cv in verses_by_cv:
                            p_tag.append(verses_by_cv[cv])
                            used_orig_verse = True

                    elif seg_type == "text":
                        if not used_orig_verse:
                            if p_tag.contents and isinstance(p_tag.contents[-1], str) and not p_tag.contents[-1].endswith(" "):
                                p_tag.append(" ")
                            p_tag.append(payload)

                    elif seg_type == "fn":
                        fn_chap, ref_label, usfm_note = payload
                        ref_occurrence_counter[ref_label] = ref_occurrence_counter.get(ref_label, 0) + 1
                        occ = ref_occurrence_counter[ref_label]
                        lookup_key = ref_label if occ == 1 else f"{ref_label}#{occ}"

                        note_html = footnotes_by_ref.get(lookup_key) or footnotes_by_ref.get(ref_label) or usfm_note
                        n_idx = len(collected_notes.get(fn_chap, [])) + 1
                        fn_id = f"fn-{fn_chap}-{n_idx}"
                        ref_id = f"ref-{fn_chap}-{n_idx}"

                        a_fn = out_soup.new_tag("a", **{"class": "fn", "id": ref_id, "href": f"#{fn_id}"})
                        p_tag.append(a_fn)

                        collected_notes.setdefault(fn_chap, []).append({
                            "fn_id": fn_id,
                            "ref_id": ref_id,
                            "ref_label": ref_label,
                            "note_html": note_html,
                        })

                body.append(p_tag)
                body.append("\n")

    if collected_notes:
        sec = out_soup.new_tag("section", **{"class": "notes-section"})
        h2_notes = out_soup.new_tag("h2")
        h2_notes.string = "Footnotes"
        sec.append("\n  ")
        sec.append(h2_notes)

        for c_num, items in collected_notes.items():
            p_lbl = out_soup.new_tag("p", **{"class": "fn-chapter-label"})
            p_lbl.string = f"Chapter {c_num}"
            sec.append("\n\n  ")
            sec.append(p_lbl)

            ol = out_soup.new_tag("ol", **{"class": "footnotes"})
            for note in items:
                li = out_soup.new_tag("li", id=note["fn_id"])
                b_ref = out_soup.new_tag("b")
                b_ref.string = f" {note['ref_label']} "
                li.append("\n    ")
                li.append(b_ref)

                frag = BeautifulSoup(note["note_html"], "html.parser")
                for f_node in list(frag.contents):
                    li.append(f_node.extract())

                back_a = out_soup.new_tag(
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

    html_out = str(out_soup)
    html_out = html_out.replace("\u200b", "&#8203;")
    html_out = html_out.replace("<!doctype html>", "<!DOCTYPE html>", 1)
    return html_out


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Build Open Roots Bible HTML using USFM structure + original HTML text/footnotes."
    )
    parser.add_argument("usfm_file", type=Path, help="Input USFM/SFM file (e.g. 37HAGOSB3.SFM)")
    parser.add_argument("orig_html_file", type=Path, help="Original HTML file for verse & footnote text")
    parser.add_argument("output_html", type=Path, help="Output HTML path")
    args = parser.parse_args()

    usfm_text = args.usfm_file.read_text(encoding="utf-8")
    verses_by_cv, footnotes_by_ref = load_original_html_data(args.orig_html_file)
    result = build_html_from_usfm_and_orig(usfm_text, verses_by_cv, footnotes_by_ref)
    args.output_html.write_text(result, encoding="utf-8")
    print(f"Wrote {args.output_html}")


if __name__ == "__main__":
    main()
