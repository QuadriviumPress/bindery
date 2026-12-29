"""Unicode mathematical alphanumerics from PDF extraction."""
import unicodedata

_GREEK_NAMES = {
    "ALPHA": "alpha", "BETA": "beta", "GAMMA": "gamma", "DELTA": "delta",
    "EPSILON": "epsilon", "ZETA": "zeta", "ETA": "eta", "THETA": "theta",
    "IOTA": "iota", "KAPPA": "kappa", "LAMDA": "lambda", "LAMBDA": "lambda",
    "MU": "mu", "NU": "nu", "XI": "xi", "OMICRON": "omicron", "PI": "pi",
    "RHO": "rho", "SIGMA": "sigma", "TAU": "tau", "UPSILON": "upsilon",
    "PHI": "phi", "CHI": "chi", "PSI": "psi", "OMEGA": "omega",
}

_CAP_GREEK = {
    "GAMMA": r"\Gamma", "DELTA": r"\Delta", "THETA": r"\Theta",
    "LAMDA": r"\Lambda", "LAMBDA": r"\Lambda", "XI": r"\Xi", "PI": r"\Pi",
    "SIGMA": r"\Sigma", "UPSILON": r"\Upsilon", "PHI": r"\Phi",
    "PSI": r"\Psi", "OMEGA": r"\Omega",
}

#: direct single-character translations (operators, relations, symbols)
_MATH_ALNUM_CACHE: dict[str, str] = {}


def math_alnum_to_latex(ch: str) -> str | None:
    """Map a Mathematical Alphanumeric Symbol to its LaTeX-in-math equivalent.

    PyMuPDF reports these glyphs truncated to sixteen bits (U+1D443 arrives as
    U+D443, which Unicode calls a Hangul syllable), so the high bit has to be
    put back before the character can be named.
    """
    if ch in _MATH_ALNUM_CACHE:
        return _MATH_ALNUM_CACHE[ch]
    cp = ord(ch)
    if 0xD400 <= cp <= 0xD7FF:
        cp += 0x10000
        ch = chr(cp)
    if not (0x1D400 <= cp <= 0x1D7FF):
        return None
    try:
        name = unicodedata.name(ch)
    except ValueError:
        return None
    if not name.startswith("MATHEMATICAL "):
        return None
    body = name[len("MATHEMATICAL "):]
    variant = body.endswith(" SYMBOL")
    if variant:
        body = body[: -len(" SYMBOL")]
    parts = body.split()
    letter = parts[-1]
    qualifiers = parts[:-1]
    small = "SMALL" in qualifiers or variant
    if variant and letter in _GREEK_NAMES:
        out = "\\var" + _GREEK_NAMES[letter]
        _MATH_ALNUM_CACHE[ch] = out
        return out
    if "GREEK" in qualifiers or letter in _GREEK_NAMES:
        if small:
            out = "\\" + _GREEK_NAMES.get(letter, letter.lower())
        else:
            out = _CAP_GREEK.get(letter, "\\" + _GREEK_NAMES.get(letter, letter.lower()).capitalize())
    elif "DIGIT" in qualifiers or letter in (
        "ZERO", "ONE", "TWO", "THREE", "FOUR", "FIVE", "SIX", "SEVEN", "EIGHT", "NINE"
    ):
        digits = {
            "ZERO": "0", "ONE": "1", "TWO": "2", "THREE": "3", "FOUR": "4",
            "FIVE": "5", "SIX": "6", "SEVEN": "7", "EIGHT": "8", "NINE": "9",
        }
        out = digits.get(letter, letter)
    elif len(letter) == 1 and letter.isalpha():
        out = letter.lower() if small else letter
    else:
        return None
    _MATH_ALNUM_CACHE[ch] = out
    return out
