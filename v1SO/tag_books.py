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


def _is_usable_variant(value: str) -> bool:
    cleaned = value.strip()
    if not cleaned:
        return False
    if cleaned.lower() in {"(blank)", "blank", "n/a", "none", "-"}:
        return False
    return True


def build_tag_rules(names_path: Path | None, lexicon_path: Path | None) -> list:
    name_rules = []
    slot_rules = []

    if names_path and names_path.exists():
        names_data = json.loads(names_path.read_text(encoding="utf-8"))
        names_map = names_data.get("names") or {}
        all_keys_lower = {k.lower() for k in names_map}

        for key, entry in names_map.items():
            entry_variants = set()
            if isinstance(entry, dict):
                for v in entry.values():
                    if isinstance(v, str) and _is_usable_variant(v):
                        entry_variants.add(v.strip())

            # Always allow the key itself to match its own entry
            candidates = [(key, 2)]
            for variant in entry_variants:
                # Avoid a suffixed key like Joseph2 hijacking bare "Joseph"
                if (
                    re.search(r"\d+$", key)
                    and variant.lower() in all_keys_lower
                    and variant.lower() != key.lower()
                ):
                    continue
                candidates.append((variant, 1 if variant.lower() == key.lower() else 0))

            for variant, priority in candidates:
                if not _is_usable_variant(variant):
                    continue
                pattern = re.compile(rf"\b{re.escape(variant)}\b", re.IGNORECASE)
                name_rules.append((len(variant), priority, pattern, {"name": key}))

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
                    if isinstance(phrase, str) and _is_usable_variant(phrase):
                        p = phrase.strip()
                        pattern = re.compile(rf"\b{re.escape(p)}\b", re.IGNORECASE)
                        slot_rules.append((len(p), 0, pattern, {"slot": slot_key, "form": form_name}))

    # Longer phrases first, then higher key-priority, then slots before broad names
    name_rules.sort(key=lambda r: (r[0], r[1]), reverse=True)
    slot_rules.sort(key=lambda r: (r[0], r[1]), reverse=True)

    return [(r[2], r[3]) for r in slot_rules] + [(r[2], r[3]) for r in name_rules]


def _tag_string_with_rules(text: str, rules: list) -> list:
    segments = [text]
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
    return segments


def tag_parts(parts: list, rules: list) -> list:
    if not rules:
        return parts

    out = []
    for part in parts or []:
        if isinstance(part, str):
            out.extend(_tag_string_with_rules(part, rules))
            continue

        if isinstance(part, dict) and "fmt" in part and isinstance(part.get("text"), str):
            tagged_inner = _tag_string_with_rules(part["text"], rules)
            # Only unwrap into formatted spans if a tag was actually inserted
            if any(isinstance(x, dict) for x in tagged_inner):
                for item in tagged_inner:
                    if isinstance(item, str):
                        out.append({"fmt": part["fmt"], "text": item})
                    else:
                        out.append(item)
                continue

        out.append(part)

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


def resolve_default_data_dir() -> Path:
    if Path("data").exists():
        return Path("data")
    if Path("v3/data").exists():
        return Path("v3/data")
    return Path("data")


def main():
    parser = argparse.ArgumentParser(description="Tag Bible book JSON files using names.json and lexicon.json.")
    parser.add_argument(
        "targets",
        nargs="*",
        type=Path,
        help="Optional book JSON file(s) to tag. Defaults to all *.json in data-dir/books.",
    )
    parser.add_argument(
        "--data-dir",
        type=Path,
        default=None,
        help="Directory containing names.json, lexicon.json, and books/ (default: data).",
    )
    args = parser.parse_args()

    data_dir = args.data_dir or resolve_default_data_dir()
    names_path = data_dir / "names.json"
    lexicon_path = data_dir / "lexicon.json"
    rules = build_tag_rules(names_path, lexicon_path)

    if args.targets:
        files = args.targets
    else:
        files = sorted((data_dir / "books").glob("*.json"))

    for book_path in files:
        data = json.loads(book_path.read_text(encoding="utf-8"))
        tagged = tag_book_data(data, rules)
        book_path.write_text(json.dumps(tagged, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"Tagged {book_path}")


if __name__ == "__main__":
    main()
