import json
import re
import sys
from pathlib import Path
from bs4 import BeautifulSoup, NavigableString, Tag

VERSE_ID_RE = re.compile(r"^(\d+)-(\d+)$")
CHAPTER_ID_RE = re.compile(r"^chapter(\d+)$")


def parse_html_to_book_json(html_text: str, book_code: str, title: str) -> dict:
    soup = BeautifulSoup(html_text, "html.parser")

    current_c = 1
    current_v = None
    sections = []
    verses = []
    pending_heading = None

    for el in soup.find_all(["h4", "p"], recursive=True):
        # Skip <p> tags that are inside another <p> (defensive)
        if el.name == "p" and el.find_parent("p") is not None:
            continue

        # Section headings
        if el.name == "h4":
            m = CHAPTER_ID_RE.match(el.get("id", ""))
            if m:
                current_c = int(m.group(1))
            pending_heading = {
                "c": current_c,
                "heading": el.get_text(" ", strip=True),
                "ref_html": None,
            }
            continue

        classes = el.get("class", [])

        # Section reference line right under <h4>
        if "section-reference" in classes:
            if pending_heading is not None:
                pending_heading["ref_html"] = "".join(str(x) for x in el.contents)
                sections.append(pending_heading)
                pending_heading = None
            continue

        # Verse / poetic paragraphs
        parts = []
        verse_at_start = current_v
        stanza_break = "stanza-break" in classes

        style = "m"
        if "q2" in classes:
            style = "q2"
        elif "q1" in classes:
            style = "q1"

        def walk(node):
            nonlocal current_c, current_v
            if isinstance(node, NavigableString):
                text = str(node)
                # Strip invisible U+2060 word joiners often placed after verse markers
                text = text.replace("\u2060", "")
                if text:
                    parts.append(text)
                return

            if not isinstance(node, Tag):
                return

            # Chapter bold marker like <b>1</b>
            if node.name == "b" and node.get_text(strip=True).isdigit():
                current_c = int(node.get_text(strip=True))
                return

            # Verse marker <span class="versemarker" id="1-1">¹⁠</span>
            if "versemarker" in node.get("class", []):
                m = VERSE_ID_RE.match(node.get("id", ""))
                if m:
                    current_c = int(m.group(1))
                    current_v = int(m.group(2))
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

        for child in el.children:
            walk(child)

        # Trim leading/trailing whitespace-only noise while keeping internal spacing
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

        if cleaned:
            entry = {
                "c": current_c,
                "v": current_v if current_v is not None else verse_at_start,
                "style": style,
                "parts": cleaned,
            }
            if stanza_break:
                entry["stanza_break"] = True
            verses.append(entry)

    return {
        "book": book_code,
        "title": title,
        "sections": sections,
        "verses": verses,
    }


def main():
    if len(sys.argv) < 5:
        print("Usage: python html_to_book_json.py <in.html> <out.json> <BOOK> <Title>")
        sys.exit(1)

    in_path, out_path, book_code, title = sys.argv[1:5]
    html_text = Path(in_path).read_text(encoding="utf-8")
    data = parse_html_to_book_json(html_text, book_code, title)
    Path(out_path).parent.mkdir(parents=True, exist_ok=True)
    Path(out_path).write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Wrote {len(data['verses'])} entries to {out_path}")


if __name__ == "__main__":
    main()
