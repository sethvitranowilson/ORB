import argparse
import json
import re
from pathlib import Path


def clean_parts(parts: list) -> list:
    cleaned = []
    for p in parts or []:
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


def build_tag_rules(names_path: Path | None, lexicon_path: Path | None) -> list:
    rules = []

    if names_path and names_path.exists():
        names_data = json.loads(names_path.read_text(encoding="utf-8"))
        for key, entry in (names_data.get("names") or {}).items():
            variants = {v for v in entry.values() if isinstance(v, str) and v.strip()}
            for variant in variants:
                rules.append((re.compile(rf"\b{re.escape(variant)}\b"), {"name": key}))

    if lexicon_path and lexicon_path.exists():
        lexicon_data = json.loads(lexicon_path.read_text(encoding="utf-8"))
        for slot_key, slot_def in (lexicon_data.get("slots") or {}).items():
            for opt_val in (slot_def.get("options") or {}).values():
                if isinstance(opt_val, str):
                    forms = [("base", opt_val)]
                elif isinstance(opt_val, dict):
                    forms = list(opt_val.items())
                else:
                    continue
                for form_name, phrase in forms:
                    if isinstance(phrase, str) and phrase.strip():
                        rules.append((
                            re.compile(rf"\b{re.escape(phrase)}\b"),
                            {"slot": slot_key, "form": form_name},
                        ))

    # Longest patterns first so multi-word phrases win before single words
    rules.sort(key=lambda r: len(r[0].pattern), reverse=True)
    return rules


def tag_parts(parts: list, rules: list) -> list:
    if not rules:
        return parts

    out = []
    for part in parts or []:
        if not isinstance(part, str):
            out.append(part)
            continue

        segments = [part]
        for pattern, token in rules:
            next_segments = []
            for seg in segments:
                if not isinstance(seg, str):
                    next_segments.append(seg)
                    continue
                pos = 0
                for match in pattern.finditer(seg):
                    if match.start() > pos:
                        next_segments.append(seg[pos:match.start()])
                    next_segments.append(dict(token))
                    pos = match.end()
                if pos < len(seg):
                    next_segments.append(seg[pos:])
            segments = next_segments
        out.extend(segments)

    return clean_parts(out)


def tag_book_data(data: dict, rules: list) -> dict:
    for block in data.get("blocks", []):
        if "parts" in block:
            block["parts"] = tag_parts(block["parts"], rules)
        if block.get("type") == "list":
            block["items"] = [tag_parts(item, rules) for item in block.get("items", [])]
    return data


def tag_book_file(book_path: Path, names_path: Path, lexicon_path: Path) -> dict:
    rules = build_tag_rules(names_path, lexicon_path)
    data = json.loads(book_path.read_text(encoding="utf-8"))
    tagged = tag_book_data(data, rules)
    book_path.write_text(json.dumps(tagged, ensure_ascii=False, indent=2), encoding="utf-8")
    return tagged


def main():
    parser = argparse.ArgumentParser(description="Tag v3 Bible book JSON files using names.json and lexicon.json.")
    parser.add_argument(
        "targets",
        nargs="*",
        type=Path,
        help="Optional book JSON file(s) to tag. Defaults to all *.json in data-dir/books.",
    )
    parser.add_argument(
        "--data-dir",
        type=Path,
        default=Path("v3/data"),
        help="Directory containing names.json, lexicon.json, and books/ (default: v3/data).",
    )
    args = parser.parse_args()

    names_path = args.data_dir / "names.json"
    lexicon_path = args.data_dir / "lexicon.json"
    rules = build_tag_rules(names_path, lexicon_path)

    if args.targets:
        files = args.targets
    else:
        files = sorted((args.data_dir / "books").glob("*.json"))

    for book_path in files:
        data = json.loads(book_path.read_text(encoding="utf-8"))
        tagged = tag_book_data(data, rules)
        book_path.write_text(json.dumps(tagged, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"Tagged {book_path}")


if __name__ == "__main__":
    main()
