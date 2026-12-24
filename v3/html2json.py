import json
import re
import sys
from pathlib import Path
from bs4 import BeautifulSoup, NavigableString, Tag

VERSE_ID_RE = re.compile(r"^(\d+)-(\d+)$")
CHAPTER_ID_RE = re.compile(r"^chapter(\d+)$")
HEADING_TAGS = {"h1", "h2", "h3", "h4", "h5", "h6"}
BLOCK_TAGS = ["h1", "h2", "h3", "h4", "h5", "h6", "p", "ul", "ol", "blockquote"]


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


def parse_html_to_book_json(html_text: str, book_code: str, title: str | None = None) -> dict:
    soup = BeautifulSoup(html_text, "html.parser")
    body = soup.body or soup

    current_c = 1
    current_v = None
    blocks = []
    past_chrome = False
    skipped_top_h1 = False

    def make_walker():
        parts = []

        def walk(node):
            nonlocal current_c, current_v
            if isinstance(node, NavigableString):
                text = str(node).replace("\u2060", "")
                if text:
                    parts.append(text)
                return

            if not isinstance(node, Tag):
                return

            # Chapter bold marker like <b>1</b>
            if node.name == "b" and node.get_text(strip=True).isdigit():
                current_c = int(node.get_text(strip=True))
                parts.append({"c_marker": current_c})
                return

            # Verse marker <span class="versemarker" id="1-1">¹⁠</span>
            if "versemarker" in node.get("class", []):
                m = VERSE_ID_RE.match(node.get("id", ""))
                if m:
                    current_c = int(m.group(1))
                    current_v = int(m.group(2))
                    parts.append({"c": current_c, "v": current_v})
                return

            # Bullet note link
            href = node.get("href", "")
            if node.name == "a" and "BulletNotes.html#" in href:
                note_key = href.split("#", 1)[1]
                parts.append({"note": note_key})
                return

            # Footnote link
            if node.name == "a" and "fn" in node.get("class", []):
                fn_id = node.get("id", "").removeprefix("ref-")
                if fn_id:
                    parts.append({"fn": fn_id})
                return

            for child in node.children:
                walk(child)

        return walk, parts

    for el in body.find_all(BLOCK_TAGS, recursive=True):
        if el.find_parent(BLOCK_TAGS) is not None:
            continue

        if not past_chrome:
            if el.name == "h1" and not skipped_top_h1:
                skipped_top_h1 = True
                continue
            if is_header_chrome(el):
                if el.find(id="chapter-select") is not None or el.find(id="book-select") is not None:
                    past_chrome = True
                continue
            # If a book has no selector bar, start once real content appears.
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

        # <p> or <blockquote>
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

    resolved_title = title
    if not resolved_title:
        first_heading = next((b["text"] for b in blocks if b.get("type") == "heading" and b.get("text")), None)
        resolved_title = first_heading or book_code

    return {
        "book": book_code,
        "title": resolved_title,
        "blocks": blocks,
    }


def main():
    if len(sys.argv) < 4:
        print("Usage: python html2json.py <in.html> <out.json> <BOOK> [Title]")
        sys.exit(1)

    in_path = sys.argv[1]
    out_path = sys.argv[2]
    book_code = sys.argv[3].upper()
    title = sys.argv[4] if len(sys.argv) >= 5 else None

    html_text = Path(in_path).read_text(encoding="utf-8")
    data = parse_html_to_book_json(html_text, book_code, title)
    Path(out_path).parent.mkdir(parents=True, exist_ok=True)
    Path(out_path).write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Wrote {len(data['blocks'])} blocks to {out_path}")


if __name__ == "__main__":
    main()
