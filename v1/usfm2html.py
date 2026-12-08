def _split_trailing_period(reading: str, delimiter: str, rest: str) -> tuple[str, str, str]:
    if (
        delimiter == "."
        and not rest.strip()
        and not reading.endswith(('"', "”", "'", "’", ":", "?", "!"))
        and not re.search(r"\b(?:v|vv|cf|e\.g|i\.e|etc)\.$", reading, re.IGNORECASE)
    ):
        return reading, ".", rest
    return f"{reading}{delimiter}" if delimiter else reading, "", rest


def _fqa_after_last_ot_witness(text: str) -> str:
    matches = list(OT_WITNESS_PATTERN.finditer(text))
    if not matches:
        return text

    last_match = matches[-1]
    after_witness = text[last_match.end():]
    reading_match = re.match(r"^(\s+)([^;.(]+?)([;.(]|$)", after_witness)
    if not reading_match:
        return text

    sep_space = reading_match.group(1)
    raw_reading = reading_match.group(2).strip()
    delimiter = reading_match.group(3)
    rest = after_witness[reading_match.end():]

    if not raw_reading or raw_reading.startswith("<") or 'class="fqa"' in raw_reading or "</span>" in raw_reading:
        return text

    wrapped_inner, outer_delim, remaining = _split_trailing_period(raw_reading, delimiter, rest)
    return (
        f'{text[:last_match.end()]}{sep_space}'
        f'<span class="fqa">{wrapped_inner}</span>{outer_delim}{remaining}'
    )
