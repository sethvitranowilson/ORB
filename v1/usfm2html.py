BULLET_CHARS = "•∙◦▪"
_BULLET_ANY = f"[{BULLET_CHARS}]"

# Double bullet before a target word -> strip both bullets, keep word.
DOUBLE_BULLET_PATTERN = re.compile(
    rf"{_BULLET_ANY}{{2}}(?=(?:<[^>]+>|[\s\u00a0\u200b\"“'‘(])*?(?:{_BULLET_WORDS_ALT})\b)"
)

# Single bullet before a target word -> capture bullet and word separately.
SINGLE_BULLET_PATTERN = re.compile(
    rf"({_BULLET_ANY})(?=(?:<[^>]+>|[\s\u00a0\u200b\"“'‘(])*?(?:{_BULLET_WORDS_ALT})\b)"
)


def linkify_bullet_notes(text: str) -> str:
    # Normalize bullet variants to • for consistent output.
    normalized_bullets = re.sub(_BULLET_ANY, "•", text)

    # 1. Strip double bullet notes (••word -> word).
    without_double = _replace_outside_tags(
        normalized_bullets, DOUBLE_BULLET_PATTERN, lambda _m: ""
    )

    # 2. Wrap only the single bullet (•) in <a href="BulletNotes.html#<anchor>">•</a>
    #    before any mapped word, leaving the word outside the <a> tag.
    word_lookup_re = re.compile(rf"\b({_BULLET_WORDS_ALT})\b")

    def _repl_single(m: re.Match) -> str:
        after_bullet = without_double[m.end():]
        after_plain = re.sub(r"<[^>]+>", "", after_bullet).lstrip(" \t\u00a0\u200b\"“'‘(")
        w_match = word_lookup_re.match(after_plain)
        if not w_match:
            return m.group(1)
        anchor = BULLET_WORD_TO_ANCHOR.get(w_match.group(1))
        if not anchor:
            return m.group(1)
        return f'<a href="BulletNotes.html#{anchor}">•</a>'

    return _replace_outside_tags(without_double, SINGLE_BULLET_PATTERN, _repl_single)
