import argparse
import json
import re
from pathlib import Path
from bs4 import BeautifulSoup, NavigableString, Tag

INLINE_CLASSES = {
    "add", "addpn", "bd", "bdit", "bk", "dc", "em", "fk", "fl", "fp", "fq",
    "fqa", "fr", "ft", "fv", "it", "k", "lik", "lit", "litl", "nd", "ndx",
    "no", "ord", "pn", "png", "pro", "qt", "rb", "rq", "sc", "sig", "sls",
    "sup", "tl", "wj", "youpl",
}
TAG_MAP = {"i": "it", "em": "it", "b": "bd", "strong": "bd", "u": "u", "sup": "sup", "sub": "sub"}


def clean_parts(parts: list) -> list:
    out = []
    for p in parts:
        if isinstance(p, str):
            if not p and not out:
                continue
            if out and isinstance(out[-1], str):
                out[-1] += p
            else:
                out.append(p)
        elif (
            isinstance(p, dict)
            and set(p.keys()) == {"fmt", "text"}
            and out
            and isinstance(out[-1], dict)
            and set(out[-1].keys()) == {"fmt", "text"}
            and out[-1]["fmt"] == p["fmt"]
        ):
            out[-1]["text"] += p["text"]
        else:
            out.append(p)
    return out


def normalize_usfm_tl(text: str) -> str:
    return re.sub(r"\\tl\s+(.*?)\\tl\*", r'<span class="tl">\1</span>', text)


def node_to_parts(node, active_fmt: str | None = None) -> list:
    if isinstance(node, NavigableString):
        txt = normalize_usfm_tl(str(node).replace("\u2060", ""))
        if not txt:
            return []
        return [{"fmt": active_fmt, "text": txt}] if active_fmt else [txt]

    if not isinstance(node, Tag):
        return []

    if node.name == "a":
        href = (node.get("href") or "").strip()
        if href.startswith("#"):
            return [{"note": href[1:]}]
        if href:
            return [{"html": str(node)}]

    if node.name == "br":
        return [{"fmt": "br", "text": ""}]

    next_fmt = active_fmt
    for cls in node.get("class") or []:
        if cls in INLINE_CLASSES:
            next_fmt = cls
            break
    if next_fmt == active_fmt and node.name in TAG_MAP:
        next_fmt = TAG_MAP[node.name]

    parts = []
    for child in node.children:
        parts.extend(node_to_parts(child, next_fmt))
    return parts


def parse_bullet_notes_html(html_text: str) -> dict:
    soup = BeautifulSoup(html_text, "html.parser")
    body = soup.body or soup
    entries = []
    current = None

    for el in body.find_all(["p"], recursive=True):
        classes = set(el.get("class") or [])
        anchor = el.find("a", attrs={"name": True})
        b_tag = el.find("b")

        if "section-break" in classes and b_tag:
            if current:
                entries.append(current)

            raw_id = (anchor.get("name") if anchor else b_tag.get_text(" ", strip=True)).strip()
            entry_id = raw_id.lstrip("•").rstrip(":").strip()

            title_parts = []
            for child in b_tag.children:
                title_parts.extend(node_to_parts(child))
            title_parts = clean_parts(title_parts)

            full_text = re.sub(r"\s+", " ", el.get_text(" ", strip=True)).strip()
            after_colon = full_text.split(":", 1)[1].strip() if ":" in full_text else ""
            is_redirect = after_colon.lower().startswith("see ")

            current = {
                "id": entry_id,
                "title_parts": title_parts,
                "paragraphs": [],
            }
            if is_redirect:
                redirect_parts = []
                passed_colon = False
                for child in el.children:
                    if child == anchor:
                        continue
                    if child == b_tag:
                        passed_colon = True
                        continue
                    if passed_colon:
                        redirect_parts.extend(node_to_parts(child))
                redirect_parts = clean_parts(redirect_parts)
                if redirect_parts and isinstance(redirect_parts[0], str):
                    redirect_parts[0] = redirect_parts[0].lstrip(": ").lstrip()
                current["paragraphs"].append(redirect_parts)
                entries.append(current)
                current = None
            continue

        if current is not None:
            p_parts = []
            for child in el.children:
                p_parts.extend(node_to_parts(child))
            p_parts = clean_parts(p_parts)
            if p_parts:
                current["paragraphs"].append(p_parts)

    if current:
        entries.append(current)

    return {"entries": entries}


def _build_heading_parts(entry_id: str, heading_name: str, existing_title_parts: list) -> list:
    # Preserve any leading bullet/note token if present; otherwise keep bullet as static chrome in JS
    leading = []
    for p in existing_title_parts or []:
        if isinstance(p, dict) and "note" in p:
            leading.append(p)
            break
        if isinstance(p, str) and p.lstrip().startswith("•"):
            leading.append("•")
            break
    return clean_parts(leading + [{"name": heading_name, "note": entry_id}])


def apply_overrides(data: dict, overrides_path: Path) -> dict:
    if not overrides_path.exists():
        return data

    raw = json.loads(overrides_path.read_text(encoding="utf-8"))
    rules = raw.get("entries", raw) if isinstance(raw, dict) else {}
    if not isinstance(rules, dict):
        return data

    for entry in data.get("entries", []):
        if not isinstance(entry, dict):
            continue
        entry_id = entry.get("id")
        rule = rules.get(entry_id)
        if not isinstance(rule, dict):
            continue

        heading_name = rule.get("heading_name")
        if heading_name:
            entry["heading_parts"] = _build_heading_parts(
                entry_id=entry_id,
                heading_name=heading_name,
                existing_title_parts=entry.get("title_parts") or [],
            )

        # Optional: allow explicit heading_parts override directly
        if isinstance(rule.get("heading_parts"), list):
            entry["heading_parts"] = rule["heading_parts"]

        # Intentionally do NOT mutate entry["paragraphs"] so fixed phrases stay untouched

    return data


def main() -> None:
    parser = argparse.ArgumentParser(description="Convert BulletNotes.html to bullet_notes.json")
    parser.add_argument("--input", type=Path, default=Path("v1/BulletNotes.html"))
    parser.add_argument("--output", type=Path, default=Path("v1SO/data/bullet_notes.json"))
    parser.add_argument(
        "--overrides",
        type=Path,
        default=Path("v1SO/data/bulletnotes_overrides.json"),
    )
    args = parser.parse_args()

    data = parse_bullet_notes_html(args.input.read_text(encoding="utf-8"))
    data = apply_overrides(data, args.overrides)

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Wrote {len(data['entries'])} entries to {args.output}")


if __name__ == "__main__":
    main()
