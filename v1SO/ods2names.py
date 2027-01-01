import argparse
import json
import re
from pathlib import Path

import pandas as pd

DEFAULT_EXCLUDED_CODED = {"HWHI"}
DEFAULT_ALLOWED_TYPES = ("personal", "transliterated")


def normalize_header(col: str) -> str:
    return re.sub(r"\s+", " ", str(col).strip().lower())


def clean_cell(val) -> str:
    if val is None or pd.isna(val):
        return "(blank)"
    text = re.sub(r"\s+", " ", str(val).strip())
    return text if text else "(blank)"


def build_names_from_ods(
    ods_path: Path,
    sheet_name: str | int | None = 0,
    exclude_coded: set[str] | None = None,
    allowed_types: tuple[str, ...] = DEFAULT_ALLOWED_TYPES,
) -> tuple[dict[str, dict[str, str]], dict[str, dict[str, dict[str, str]]]]:
    excluded = {c.strip().upper() for c in (exclude_coded or set())}
    allowed = [t.strip().lower() for t in allowed_types if t.strip()]
    allowed_set = set(allowed)

    df = pd.read_excel(ods_path, sheet_name=sheet_name, engine="odf")
    if isinstance(df, dict):
        # If sheet_name=None was passed, take the first sheet.
        df = next(iter(df.values()))

    col_map = {normalize_header(c): c for c in df.columns}

    required = {
        "coded": "Coded",
        "type": "Type",
        "transliterated": "Transliterated",
        "hypertransliterated": "Hypertransliterated",
        "traditional": "Traditional",
        "ot/nt consistent": "OT/NT Consistent",
    }
    missing = [label for key, label in required.items() if key not in col_map]
    if missing:
        raise ValueError(f"Missing expected ODS columns: {', '.join(missing)}")

    optional = {
        "transliterated_yahu_cons": "transliterated yahu cons",
        "hypertransliterated_yahu_cons": "hypertransliterated yahu cons",
    }

    categories: dict[str, dict[str, dict[str, str]]] = {t: {} for t in allowed}
    names: dict[str, dict[str, str]] = {}

    for _, row in df.iterrows():
        row_type = str(row[col_map["type"]] if pd.notna(row[col_map["type"]]) else "").strip().lower()
        if row_type not in allowed_set:
            continue

        coded = str(row[col_map["coded"]] if pd.notna(row[col_map["coded"]]) else "").strip()
        if not coded or coded.upper() in excluded:
            continue

        translit_yahu_cons = (
            clean_cell(row[col_map[optional["transliterated_yahu_cons"]]])
            if optional["transliterated_yahu_cons"] in col_map
            else "(blank)"
        )
        hyper_yahu_cons = (
            clean_cell(row[col_map[optional["hypertransliterated_yahu_cons"]]])
            if optional["hypertransliterated_yahu_cons"] in col_map
            else "(blank)"
        )

        entry = {
            "category": row_type,
            "transliterated": clean_cell(row[col_map["transliterated"]]),
            "hyper": clean_cell(row[col_map["hypertransliterated"]]),
            "transliterated_yahu_cons": translit_yahu_cons,
            "hyper_yahu_cons": hyper_yahu_cons,
            "traditional": clean_cell(row[col_map["traditional"]]),
            "ot_aligned": clean_cell(row[col_map["ot/nt consistent"]]),
        }

        categories.setdefault(row_type, {})[coded] = entry

        if coded not in names:
            names[coded] = entry
        else:
            # Avoid silently clobbering an existing entry (e.g., personal) if both types share a key.
            names[f"{row_type}:{coded}"] = entry

    return names, categories


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Populate names.json entries from an .ods file for selected Type categories."
    )
    parser.add_argument("ods_file", type=Path, help="Path to input .ods spreadsheet")
    parser.add_argument(
        "-o",
        "--output",
        type=Path,
        default=Path("data/names.json"),
        help="Path to output names.json (default: data/names.json)",
    )
    parser.add_argument(
        "--sheet",
        default="0",
        help="Sheet name or 0-based index (default: 0)",
    )
    parser.add_argument(
        "--types",
        nargs="+",
        default=list(DEFAULT_ALLOWED_TYPES),
        help="ODS Type values to include (default: personal transliterated)",
    )
    parser.add_argument(
        "--exclude",
        nargs="*",
        default=[],
        help="Additional Coded keys to exclude from names.json (in addition to HWHI)",
    )
    args = parser.parse_args()

    sheet: str | int = int(args.sheet) if args.sheet.isdigit() else args.sheet
    excluded = set(DEFAULT_EXCLUDED_CODED) | {c.strip().upper() for c in args.exclude if c.strip()}
    names, categories = build_names_from_ods(
        args.ods_file,
        sheet_name=sheet,
        exclude_coded=excluded,
        allowed_types=tuple(args.types),
    )

    existing: dict = {}
    if args.output.exists():
        try:
            existing = json.loads(args.output.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            existing = {}

    styles = existing.get("styles")
    if not isinstance(styles, list) or not styles:
        styles = [
            {"key": "transliterated", "label": "Transliterated"},
            {"key": "hyper", "label": "Hypertransliterated"},
            {"key": "traditional", "label": "Traditional"},
            {"key": "ot_aligned", "label": "OT/NT Consistent"},
        ]
    elif not any(isinstance(s, dict) and s.get("key") == "hyper" for s in styles):
        styles.append({"key": "hyper", "label": "Hypertransliterated"})

    payload = {
        "defaultStyle": existing.get("defaultStyle") or "transliterated",
        "styles": styles,
        "categories": categories,
        "names": names,
    }

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    counts = ", ".join(f"{k}={len(v)}" for k, v in categories.items())
    print(f"Wrote {len(names)} total entries ({counts}) to {args.output}")


if __name__ == "__main__":
    main()
