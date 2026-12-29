import json
import re
import sys
from pathlib import Path
from bs4 import BeautifulSoup, NavigableString, Tag

from tag_books import tag_book_file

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
            and cleaned[-1].get("fmt") == p["fmt"]
            and set(cleaned[-1].keys()) == {"fmt", "text"}
            and set(p.keys()) == {"fmt", "text"}
        ):
            cleaned[-1]["text"] += p["text"]
        else:
            cleaned.append(p)
    return cleaned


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
    classes = node.get("class") or []
    for cls in classes:
        if cls in INLINE_FORMAT_CLASSES:
            return cls
    if node.name in TAG_TO_FORMAT_CLASS:
        return TAG_TO_FORMAT_CLASS[node.name]
    return None


def extract_formatted_text_parts(el: Tag) -> list:
    parts = []

    def walk(node, active_fmt: str | None = None):
        if isinstance(node, NavigableString):
            text = str(node).replace("\u2060", "")
            if text:
                parts.append({"fmt": active_fmt, "text": text} if active_fmt else text)
            return
        if not isinstance(node, Tag):
            return
        next_fmt = detect_inline_format(node) or active_fmt
        for child in node.children:
            walk(child, next_fmt)

    for child in el.children:
        walk(child)
    return clean_parts(parts)


def parse_html_to_book_json(html_text: str, book_code: str, title: str | None = None) -> dict:
    soup = BeautifulSoup(html_text, "html.parser")
    body = soup.body or soup

    h2_title = body.find("h2", class_="center")
    title_parts = extract_formatted_text_parts(h2_title) if h2_title else []
    h2_plain = re.sub(r"\s+", " ", h2_title.get_text(" ", strip=True)).strip() if h2_title else ""

    current_c = 1
    current_v = None
    blocks = []
    past_chrome = False
    skipped_top_h1 = False

    def make_walker():
        parts = []

        def walk(node, active_fmt: str | None = None):
            nonlocal current_c, current_v
            if isinstance(node, NavigableString):
                text = str(node).replace("\u2060", "")
                if text:
                    if active_fmt:
                        parts.append({"fmt": active_fmt, "text": text})
                    else:
                        parts.append(text)
                return

            if not isinstance(node, Tag):
                return

            if active_fmt is None and node.name == "b" and node.get_text(strip=True).isdigit():
                current_c = int(node.get_text(strip=True))
                parts.append({"c_marker": current_c})
                return

            classes = node.get("class") or []
            if "versemarker" in classes:
                m = VERSE_ID_RE.match(node.get("id", ""))
                if m:
                    current_c = int(m.group(1))
                    current_v = int(m.group(2))
                    parts.append({"c": current_c, "v": current_v})
                return

            href = node.get("href", "")
            if node.name == "a" and "BulletNotes.html#" in href:
                note_key = href.split("#", 1)[1]
                parts.append({"note": note_key})
                return

            if node.name == "a" and "fn" in classes:
                fn_id = node.get("id", "").removeprefix("ref-")
                if fn_id:
                    parts.append({"fn": fn_id})
                return

            next_fmt = detect_inline_format(node) or active_fmt
            for child in node.children:
                walk(child, next_fmt)

        return walk, parts

    for el in body.find_all(BLOCK_TAGS, recursive=True):
        if el.find_parent(BLOCK_TAGS) is not None:
            continue

        # Ignore anything inside the v1 bottom Notes section so it is not duplicated in blocks.
        if el.find_parent("section", class_="notes-section") is not None:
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
            text = el.get_text(" ", strip=True).replace("\u2060", "")
            block = {
                "type": "heading",
                "tag": el.name,
                "c": current_c,
                "text": text,
            }
            if el_id:
                block["id"] = el_id
            classes = el.get("class", [])
            if classes:
                block["classes"] = classes
            blocks.append(block)
            continue

        if el.name in ("ul", "ol"):
            items = []
            for li in el.find_all("li", recursive=False):
                walk, parts = make_walker()
                for child in li.children:
                    walk(child)
                cleaned = clean_parts(parts)
                if cleaned:
                    items.append(cleaned)
            if items:
                block = {
                    "type": "list",
                    "ordered": el.name == "ol",
                    "c": current_c,
                    "items": items,
                }
                classes = el.get("class", [])
                if classes:
                    block["classes"] = classes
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
            walk(child)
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

    footnotes = extract_footnotes(soup)

    payload = {
        "book": book_code,
        "title": resolved_title,
        "blocks": blocks,
        "footnotes": footnotes,
    }
    if title_parts:
        payload["title_parts"] = title_parts
    return payload


def main():
    args = [a for a in sys.argv[1:] if a != "--no-tag"]
    no_tag = "--no-tag" in sys.argv[1:]

    if len(args) < 3:
        print("Usage: python html2json.py <in.html> <out.json> <BOOK> [Title] [--no-tag]")
        sys.exit(1)

    in_path = Path(args[0])
    out_path = Path(args[1])
    book_code = args[2].upper()
    title = args[3] if len(args) >= 4 else None

    html_text = in_path.read_text(encoding="utf-8")
    data = parse_html_to_book_json(html_text, book_code, title)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Wrote {len(data['blocks'])} blocks and {len(data['footnotes'])} footnotes to {out_path}")

    if not no_tag:
        data_dir = out_path.parent.parent if out_path.parent.name == "books" else Path("v3/data")
        tag_book_file(out_path, data_dir / "names.json", data_dir / "lexicon.json")
        print(f"Tagged {out_path}")


if __name__ == "__main__":
    main()
