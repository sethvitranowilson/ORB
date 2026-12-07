import re
import sys
from pathlib import Path
from bs4 import BeautifulSoup, NavigableString, Tag

SUPERSCRIPT_DIGITS = str.maketrans("0123456789", "⁰¹²³⁴⁵⁶⁷⁸⁹")


def to_superscript(num_str: str) -> str:
    return num_str.translate(SUPERSCRIPT_DIGITS)


def wrap_lord_nd(container: Tag, soup: BeautifulSoup) -> None:
    """Wrap 'LORD' in <span class="nd">LORD</span> outside links, headings-as-needed, and existing .nd spans."""
    skip_tags = {"script", "style", "a", "code", "pre", "b"}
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
        parts = re.split(r"(\bLORD\b)", text)
        if len(parts) == 1:
            continue
        replacement_nodes = []
        for part in parts:
            if part == "LORD":
                span = soup.new_tag("span", **{"class": "nd"})
                span.string = "LORD"
                replacement_nodes.append(span)
            elif part:
                replacement_nodes.append(NavigableString(part))
        for r_node in replacement_nodes:
            node.insert_before(r_node)
        node.extract()


def extract_chapter_footnotes(chapter_div: Tag, fallback_chap: str) -> list[dict]:
    """Extract footnotes belonging to a specific <div class="chapter">."""
    notes: list[dict] = []
    fn_containers = list(chapter_div.find_all("div", class_="footnotes"))

    sib = chapter_div.find_next_sibling()
    while sib is not None:
        if isinstance(sib, Tag):
            classes = sib.get("class") or []
            if "chapter" in classes:
                break
            if sib.name == "div" and "footnotes" in classes:
                fn_containers.append(sib)
            elif sib.name == "hr":
                pass
            else:
                if notes:
                    break
        sib = sib.find_next_sibling()

    for fn_div in fn_containers:
        caller_a = fn_div.select_one("sup.caller a")
        target_id = ""
        if caller_a and caller_a.get("href", "").startswith("#"):
            target_id = caller_a["href"][1:]

        b_tag = fn_div.find("b")
        ref_label = " ".join(b_tag.get_text().split()) if b_tag else ""
        chap_num = fallback_chap
        if ":" in ref_label:
            maybe_chap = ref_label.split(":", 1)[0].strip()
            if maybe_chap.isdigit():
                chap_num = maybe_chap

        body_parts = []
        if b_tag:
            for s in b_tag.next_siblings:
                body_parts.append(str(s))
        note_html = "".join(body_parts).strip()

        notes.append({
            "target_id": target_id,
            "chap": chap_num,
            "ref_label": ref_label,
            "note_html": note_html,
        })
        fn_div.decompose()

    return notes


def mark_stanza_breaks_in_chapter(c_div: Tag) -> None:
    """Tag poetry divs that follow two or more <br> tags with data-stanza-break='1'."""
    for p_div in c_div.find_all("div", class_=re.compile(r"^poetry-\d+$")):
        br_count = 0
        prev = p_div.previous_sibling
        while prev is not None and (
            (isinstance(prev, NavigableString) and not prev.strip())
            or (isinstance(prev, Tag) and prev.name == "br")
        ):
            if isinstance(prev, Tag) and prev.name == "br":
                br_count += 1
            prev = prev.previous_sibling

        # Also check if <br><br> appears right before a verse marker inside this poetry div
        if br_count < 2:
            first_vm = p_div.find("sup", class_="versemarker")
            if first_vm:
                cur = first_vm.previous_sibling
                inner_br = 0
                steps = 0
                while cur is not None and steps < 6:
                    if isinstance(cur, Tag) and cur.name == "br":
                        inner_br += 1
                    elif isinstance(cur, Tag) and cur.name == "div":
                        break
                    cur = cur.previous_sibling
                    steps += 1
                if inner_br >= 2:
                    br_count = inner_br

        if br_count >= 2:
            p_div["data-stanza-break"] = "1"


def flatten_poetry_divs(c_div: Tag, out_soup: BeautifulSoup) -> list[Tag]:
    """
    Convert <div class="poetry-1"> / <div class="poetry-2"> trees into a flat sequence
    of <p class="poetry..."> elements so <p> tags are never nested inside one another.
    """
    # Process outermost poetry divs first
    outer_poetry = [
        d for d in c_div.find_all("div", class_=re.compile(r"^poetry-\d+$"))
        if not any(
            isinstance(anc, Tag) and anc.name == "div" and re.search(r"\bpoetry-\d+\b", " ".join(anc.get("class") or []))
            for anc in d.parents
        )
    ]

    created_ps: list[Tag] = []

    for p_outer in outer_poetry:
        stanza_flag = p_outer.get("data-stanza-break") == "1"
        lines: list[tuple[str, list]] = []  # (level, content_nodes)
        current_level = next(
            (c.split("-")[1] for c in (p_outer.get("class") or []) if c.startswith("poetry-")),
            "1",
        )
        current_nodes: list = []

        def flush_line(lvl: str, nodes: list) -> None:
            # Trim leading/trailing whitespace-only NavigableStrings
            while nodes and isinstance(nodes[0], NavigableString) and not str(nodes[0]).strip():
                nodes.pop(0)
            while nodes and isinstance(nodes[-1], NavigableString) and not str(nodes[-1]).strip():
                nodes.pop()
            if nodes:
                lines.append((lvl, nodes))

        def walk_poetry_node(node, lvl: str) -> None:
            nonlocal current_nodes
            if isinstance(node, NavigableString):
                raw = str(node)
                # Split on newlines if a line break separates lines in raw HTML
                chunks = raw.splitlines()
                if len(chunks) <= 1:
                    if raw.strip():
                        current_nodes.append(NavigableString(raw.strip()))
                else:
                    for ch in chunks:
                        if ch.strip():
                            current_nodes.append(NavigableString(ch.strip()))
                            flush_line(lvl, current_nodes)
                            current_nodes = []
            elif isinstance(node, Tag):
                classes = node.get("class") or []
                if node.name == "div" and any(re.match(r"^poetry-\d+$", c) for c in classes):
                    flush_line(lvl, current_nodes)
                    current_nodes = []
                    inner_lvl = next((c.split("-")[1] for c in classes if c.startswith("poetry-")), "1")
                    for child in list(node.contents):
                        walk_poetry_node(child, inner_lvl)
                    flush_line(inner_lvl, current_nodes)
                    current_nodes = []
                elif node.name == "br":
                    flush_line(lvl, current_nodes)
                    current_nodes = []
                else:
                    current_nodes.append(node.extract())

        for child in list(p_outer.contents):
            walk_poetry_node(child, current_level)
        flush_line(current_level, current_nodes)

        marker = out_soup.new_tag("div", **{"data-flattened-poetry": "1"})
        for idx_line, (lvl, nodes) in enumerate(lines):
            p_classes = ["poetry"]
            if lvl != "1":
                p_classes.append("l2")
            if idx_line == 0 and stanza_flag:
                p_classes.append("stanza-break")
            p_tag = out_soup.new_tag("p", **{"class": " ".join(p_classes)})
            for n in nodes:
                if isinstance(n, Tag):
                    p_tag.append(n)
                else:
                    p_tag.append(str(n))
            marker.append(p_tag)
            created_ps.append(p_tag)

        p_outer.replace_with(marker)

    # Unwrap helper markers so <p class="poetry..."> sit directly in c_div
    for m in c_div.find_all("div", **{"data-flattened-poetry": "1"}):
        m.unwrap()

    return created_ps


def convert_html(raw_html: str, book_name: str = "Haggai") -> str:
    # Remove Word/Office footer block if present
    raw_html = re.sub(
        r'<div\s+class=["\']?FooterSection["\']?[\s\S]*?</body>',
        "</body>",
        raw_html,
        flags=re.IGNORECASE,
    )

    soup = BeautifulSoup(raw_html, "html.parser")

    # Remove converter header/TOC boilerplate and stray <hr/>
    for selector in ["div.toc", "div.header", "div.toc2-ref", "div.majortitle-1"]:
        for el in soup.select(selector):
            el.decompose()
    for hr in soup.find_all("hr"):
        hr.decompose()

    # Unwrap non-semantic layout wrappers
    for cls in ["single-space", "med-text", "resetmargin", "verse"]:
        for el in soup.find_all("div", class_=cls):
            el.unwrap()

    chapter_divs = soup.find_all("div", class_="chapter")
    notes_by_chapter: dict[str, list[dict]] = {}
    chap_nums: list[str] = []

    for idx, c_div in enumerate(chapter_divs, start=1):
        cm = c_div.find("span", class_="chaptermarker")
        c_num = cm.get_text(strip=True) if cm and cm.get_text(strip=True) else str(idx)
        chap_nums.append(c_num)

        extracted = extract_chapter_footnotes(c_div, fallback_chap=c_num)
        for item in extracted:
            notes_by_chapter.setdefault(item["chap"], []).append(item)

    # Map old footnote target IDs -> new IDs ("fn-C-N" and "ref-C-N")
    old_to_new_fn: dict[str, tuple[str, str]] = {}
    for c_num, items in notes_by_chapter.items():
        for n_idx, item in enumerate(items, start=1):
            new_id = f"fn-{c_num}-{n_idx}"
            ref_id = f"ref-{c_num}-{n_idx}"
            item["new_id"] = new_id
            item["ref_id"] = ref_id
            if item["target_id"]:
                old_to_new_fn[item["target_id"]] = (new_id, ref_id)

    # Rewrite inline footnote callers
    for sup in soup.find_all("sup", class_="caller"):
        link = sup.find("a")
        href = link.get("href", "") if link else ""
        target_key = href[1:] if href.startswith("#") else ""
        if target_key in old_to_new_fn:
            new_id, ref_id = old_to_new_fn[target_key]
            new_a = soup.new_tag("a", **{"class": "fn", "id": ref_id, "href": f"#{new_id}"})
            sup.replace_with(new_a)
        else:
            sup.decompose()

    # Convert section headings to <h4>
    for div_head in soup.find_all("div", class_="sectionhead-1"):
        h4 = soup.new_tag("h4")
        h4.string = " ".join(div_head.get_text().split())
        div_head.replace_with(h4)

    # Build clean output document
    out_soup = BeautifulSoup("<!DOCTYPE html>\n<html>\n<head></head>\n<body></body>\n</html>", "html.parser")
    head = out_soup.head
    body = out_soup.body
    body["lang"] = "en-US"
    body["text"] = "#000000"
    body["link"] = "#000080"
    body["vlink"] = "#800000"
    body["dir"] = "ltr"

    meta_ct = out_soup.new_tag("meta", **{"http-equiv": "content-type", "content": "text/html; charset=utf-8"})
    title_tag = out_soup.new_tag("title")
    title_tag.string = f"{book_name} — Open Roots Bible v1.0"
    css_link = out_soup.new_tag("link", rel="stylesheet", href="../style.css")
    meta_vp = out_soup.new_tag("meta", name="viewport", content="width=device-width, initial-scale=1.0")
    for tag in [meta_ct, title_tag, css_link, meta_vp]:
        head.append("\n    ")
        head.append(tag)
    head.append("\n")

    h1 = out_soup.new_tag("h1")
    h1.string = "Open Roots Bible 1.0"

    p_cc0 = out_soup.new_tag("p", **{"class": "center"})
    p_cc0.string = "CC0 - Public domain"

    p_exp1 = out_soup.new_tag("p", **{"class": "center"})
    a_exp1 = out_soup.new_tag("a", href="../Introduction.html", target="_blank", rel="noopener noreferrer")
    a_exp1.string = "Explanation of Translation Approach and Departures from Tradition"
    p_exp1.append(a_exp1)

    p_exp2 = out_soup.new_tag("p", **{"class": "center"})
    a_exp2 = out_soup.new_tag("a", href="../Introduction.html#symbols", target="_blank", rel="noopener noreferrer")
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

    for idx, c_div in enumerate(chapter_divs, start=1):
        cm = c_div.find("span", class_="chaptermarker")
        c_num = cm.get_text(strip=True) if cm and cm.get_text(strip=True) else str(idx)
        if cm:
            cm.decompose()

        mark_stanza_breaks_in_chapter(c_div)

        for br in c_div.find_all("br"):
            br.decompose()

        # Convert <sup class="versemarker">N</sup> -> <span id="C-V" class="versemarker">ⁿ&#8203;</span>
        for v_sup in c_div.find_all("sup", class_="versemarker"):
            v_num = v_sup.get_text(strip=True)
            v_span = out_soup.new_tag("span", id=f"{c_num}-{v_num}", **{"class": "versemarker"})
            v_span.append(f"{to_superscript(v_num)}\u200b")
            v_sup.replace_with(v_span)

        # Attach id="chapterN" to the first <h4> in the chapter
        first_h4 = c_div.find("h4")
        if first_h4:
            first_h4["id"] = f"chapter{c_num}"

        # Flatten poetry divs into clean sibling <p class="poetry..."> tags
        flatten_poetry_divs(c_div, out_soup)

        body.append("\n\n")
        current_p = None
        is_first_prose_in_chap = True

        for node in list(c_div.contents):
            if isinstance(node, NavigableString):
                txt = " ".join(str(node).split())
                if not txt:
                    continue
                if current_p is None:
                    p_cls = "no-indent" if is_first_prose_in_chap else None
                    current_p = out_soup.new_tag("p", **({"class": p_cls} if p_cls else {}))
                    if is_first_prose_in_chap:
                        c_span = out_soup.new_tag("span", **{"class": "cmarker"})
                        c_span.string = c_num
                        current_p.append(c_span)
                        current_p.append(" ")
                        is_first_prose_in_chap = False
                    body.append(current_p)
                    body.append("\n")
                current_p.append(txt)
            elif isinstance(node, Tag):
                classes = node.get("class") or []
                if node.name == "h4" or (node.name == "div" and "section-reference" in classes):
                    current_p = None
                    body.append("\n")
                    body.append(node.extract())
                    body.append("\n")
                elif node.name == "p" and "poetry" in classes:
                    current_p = None
                    body.append(node.extract())
                    body.append("\n")
                elif node.name == "div":
                    current_p = None
                    p_block = out_soup.new_tag("p")
                    for child in list(node.contents):
                        p_block.append(child.extract())
                    body.append(p_block)
                    body.append("\n")
                else:
                    if current_p is None:
                        p_cls = "no-indent" if is_first_prose_in_chap else None
                        current_p = out_soup.new_tag("p", **({"class": p_cls} if p_cls else {}))
                        if is_first_prose_in_chap:
                            c_span = out_soup.new_tag("span", **{"class": "cmarker"})
                            c_span.string = c_num
                            current_p.append(c_span)
                            current_p.append(" ")
                            is_first_prose_in_chap = False
                        body.append(current_p)
                        body.append("\n")
                    current_p.append(node.extract())

    # Append end-of-book <section class="notes-section">
    if notes_by_chapter:
        sec = out_soup.new_tag("section", **{"class": "notes-section"})
        h2_notes = out_soup.new_tag("h2")
        h2_notes.string = "Footnotes"
        sec.append("\n  ")
        sec.append(h2_notes)

        for c_num, items in notes_by_chapter.items():
            p_lbl = out_soup.new_tag("p", **{"class": "fn-chapter-label"})
            p_lbl.string = f"Chapter {c_num}"
            sec.append("\n\n  ")
            sec.append(p_lbl)

            ol = out_soup.new_tag("ol", **{"class": "footnotes"})
            for item in items:
                li = out_soup.new_tag("li", id=item["new_id"])
                b_ref = out_soup.new_tag("b")
                b_ref.string = f" {item['ref_label']} " if item["ref_label"] else " "
                li.append("\n    ")
                li.append(b_ref)

                frag = BeautifulSoup(item["note_html"], "html.parser")
                for f_node in list(frag.contents):
                    li.append(f_node.extract())

                back_a = out_soup.new_tag("a", **{"class": "fn-back", "href": f"#{item['ref_id']}"})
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

    wrap_lord_nd(body, out_soup)

    html_out = str(out_soup)
    html_out = html_out.replace("\u200b", "&#8203;")
    html_out = html_out.replace("<!doctype html>", "<!DOCTYPE html>", 1)
    return html_out


def main() -> None:
    if len(sys.argv) < 3:
        print("Usage: python convert_book.py <input_html> <output_html> [BookName]")
        sys.exit(1)

    in_path = Path(sys.argv[1])
    out_path = Path(sys.argv[2])
    book_name = sys.argv[3] if len(sys.argv) > 3 else "Haggai"

    raw_html = in_path.read_text(encoding="utf-8")
    result = convert_html(raw_html, book_name=book_name)
    out_path.write_text(result, encoding="utf-8")
    print(f"Wrote {out_path}")


if __name__ == "__main__":
    main()
