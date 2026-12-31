#!/usr/bin/env python3
"""Rewrite print TeX that pandoc rejects before the Word conversion."""
from pathlib import Path
import re
import sys

HREF_IMAGE = re.compile(
    r"\\href\{[^}]*\}\{\\includegraphics(?:\[[^\]]*\])?\{[^}]+\}\s*\}",
    re.S,
)


def rewrite_href_images(tex: str) -> str:
    def repl(match: re.Match) -> str:
        image = re.search(r"\\includegraphics(?:\[[^\]]*\])?\{[^}]+\}", match.group(0))
        return image.group(0) if image else match.group(0)

    return HREF_IMAGE.sub(repl, tex)


def rewrite_bf(tex: str) -> str:
    token = "{\\bf"
    out = []
    i = 0
    while True:
        start = tex.find(token, i)
        if start < 0:
            out.append(tex[i:])
            break
        j = start + 1
        depth = 1
        while j < len(tex) and depth:
            if tex[j] == "{":
                depth += 1
            elif tex[j] == "}":
                depth -= 1
            j += 1
        inner = tex[start + len(token) : j - 1].lstrip()
        out.append(tex[i:start])
        out.append("\\boldsymbol{" + inner + "}")
        i = j
    return "".join(out)


def rewrite_complex_tags(tex: str) -> str:
    token = "\\tag{"
    out = []
    i = 0
    while True:
        start = tex.find(token, i)
        if start < 0:
            out.append(tex[i:])
            break
        j = start + len(token)
        depth = 1
        while j < len(tex) and depth:
            if tex[j] == "{":
                depth += 1
            elif tex[j] == "}":
                depth -= 1
            j += 1
        inner = tex[start + len(token) : j - 1]
        out.append(tex[i:start])
        if "\\" in inner or "$" in inner:
            out.append("\\tag{}")
        else:
            out.append(tex[start:j])
        i = j
    return "".join(out)


def flatten_captions(tex: str) -> str:
    out = []
    i = 0
    while True:
        start = tex.find("\\caption", i)
        if start < 0:
            out.append(tex[i:])
            break
        j = start + len("\\caption")
        if j < len(tex) and tex[j] == "*":
            j += 1
        if j < len(tex) and tex[j] == "[":
            end = tex.find("]", j)
            if end < 0:
                out.append(tex[i:])
                break
            j = end + 1
        if j >= len(tex) or tex[j] != "{":
            out.append(tex[i : start + 8])
            i = start + 8
            continue
        k = j + 1
        depth = 1
        while k < len(tex) and depth:
            if tex[k] == "{":
                depth += 1
            elif tex[k] == "}":
                depth -= 1
            k += 1
        out.append(tex[i:start])
        out.append(tex[start:k].replace("\n", " "))
        i = k
    return "".join(out)


def rewrite(tex: str) -> str:
    tex = rewrite_href_images(tex.replace("\\printglossaries", ""))
    tex = rewrite_bf(tex)
    tex = rewrite_complex_tags(tex)
    tex = flatten_captions(tex)
    tex = tex.replace('^{"}', r"^{\prime\prime}")
    tex = tex.replace(r"\ (", " (").replace(r"\(", "(")
    tex = tex.replace(r"\notag", "")
    tex = tex.replace(r"\space", " ")
    tex = tex.replace(r"\atop", r"\\")
    tex = tex.replace(r"\omegat", r"\omega t")
    tex = tex.replace(r"\gammax", r"\gamma x")
    tex = tex.replace(r"\pmi", r"\pm i")
    tex = re.sub(
        r"\\(alpha|beta|gamma|delta|epsilon|zeta|eta|theta|iota|kappa|lambda|mu|nu|xi|pi|rho|sigma|tau|upsilon|phi|chi|psi|omega)(?=[A-Za-z])",
        r"\\\1 ",
        tex,
    )
    tex = tex.replace('" K "', "K")
    tex = tex.replace(r"{\small \ }", "")
    tex = tex.replace(r"{\large = -}", "=")
    tex = re.sub(r"\\hspace\{(\d+)\s+(cm|mm|in|pt|em)\}", r"\\hspace{\1\2}", tex)
    tex = re.sub(r"\\tag\{\$([^$]+)\$\}", r"\\tag{\1}", tex)
    tex = re.sub(r"(\\mathbf\{[^}]+\})\"", r"\1^{\\prime\\prime}", tex)
    tex = re.sub(
        r"\$([^$]*?\\mathrm\{[^}]+\})\s+\(([^$]+)\)\$",
        r"$\1$, \2",
        tex,
    )
    tex = re.sub(
        r"\$([^$]+)\$\s+\(\$([^$]+)\$\)",
        r"$\1$, $\2$",
        tex,
    )
    tex = tex.replace(r"\big (", r"\big(").replace(r"\big )", r"\big)")
    tex = re.sub(r"\\(cos|sin|tan|log|ln|exp)([^\x00-\x7F])", r"\\\1 \2", tex)
    tex = re.sub(r"\\\\(?:\[[^\]]*\])", r"\\\\", tex)
    tex = re.sub(r'\$([^$]*?)\.\s*"\$', r'$\1$."', tex)
    tex = re.sub(
        r"\\begin\{equation\}.*?\\end\{equation\}",
        lambda m: m.group(0).replace("\\\\", " ") if "\\\\" in m.group(0) else m.group(0),
        tex,
        flags=re.S,
    )
    return tex


def main(directory: Path) -> None:
    changed = 0
    for path in directory.glob("*.tex"):
        text = path.read_text()
        new = rewrite(text)
        if new != text:
            path.write_text(new)
            changed += 1
    print(f"sanitized {changed} TeX files for Word")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
