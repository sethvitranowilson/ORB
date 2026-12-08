OT_WITNESS_PATTERN = re.compile(
    r"\b(?:(?:Most|Many|Some|A\s+few|All)\s+)?(?:"
    r"Hebrew\s+manuscripts?|Hebrew|SP|Samaritan(?:\s+Pentateuch)?|"
    r"LXX|Vulgate|Syriac|Masoretic(?:\s+Text)?|"
    r"Dead\s+Sea\s+Scrolls?|Targum|Peshitta|"
    r"Aquila|Symmachus|Theodotion|Old\s+Latin|manuscripts?|MSS?"
    r")\b",
    re.IGNORECASE,
)


def _split_trailing_period(reading: str, delimiter: str, rest: str) -> tuple[str, str, str]:
    """
    Keep trailing periods outside </span> when a reading ends a sentence cleanly,
    while preserving closing quotes/colons inside </span> (e.g., “Very well!” or “Therefore:”).
    """
    if (
        delimiter == "."
        and not rest.strip()
        and not reading.endswith(('"', "”", "'", "’", ":", "?", "!"))
        and not re.search(r"\b(?:v|vv|cf|e\.g|i\.e|etc)\.$", reading, re.IGNORECASE)
    ):
        return reading, ".", rest
    return f"{reading}{delimiter}" if delimiter else reading, "", rest


def _fqa_after_last_ot_witness(text: str) -> str:
    """
    Find the very last OT text-critical source in `text` and wrap the reading
    immediately after it in <span class="fqa">...</span> up to ';', '.', '(',
    or end of string.
    """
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
