"""Profile-selected media assets shared by the books and the sync planner."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "packages/myst-media"
START = "/* Bindery media styles */"
END = "/* End Bindery media styles */"


def assets(profile):
    shared = ROOT.parents[1] / "config/myst/shared"
    caps = profile.get("capabilities", [])
    modules = []
    if "notation" in caps:
        modules.append("notation-engine.mjs")
    if profile.get("quizGenerator"):
        if "h5p" not in caps:
            raise ValueError("quizGenerator requires H5P")
        modules.extend(["quiz-engine.mjs", "quiz-runtime.mjs"])
    if source := profile.get("sourceFormat"):
        modules.extend({
            "html-index": ["source_archive.py", "source_checks.py", "indexed_html.py", "svg_shapes.py", "web_images.py"],
            "html-archive": ["source_archive.py", "indexed_html.py", "web_images.py"],
            "libretexts": ["crawl_libretexts.py", "libretexts_sections.py"],
            "pdf-glyphs": ["math_glyphs.py", "pdf_math.py"],
            "pdf-blocks": ["math_glyphs.py", "pdf_math.py", "pdf_equations.py",
                           "pdf_layout.py", "pdf_blocks.py", "pdf_text.py", "pdf_figures.py"],
        }[source])
    paths = {"scripts/" + name: shared / name for name in modules}
    if profile.get("legacyChapters"):
        paths["scripts/chapter_pdfs.py"] = ROOT.parent / "myst-tools/chapter_pdfs.py"
    if profile.get("chapterValidation"):
        directory = shared / "chapter-validation"
        for source in sorted(directory.rglob("*.js")):
            paths["scripts/" + source.relative_to(directory).as_posix()] = source
    if profile.get("printBackend") == "typst":
        paths["scripts/build/check-downloads.js"] = shared / "check-downloads.js"
        paths["scripts/tests/check-downloads.test.js"] = shared / "check-downloads.test.js"
    if "figures" in caps:
        paths["scripts/figures/figure_output.py"] = shared / "figure_output.py"
    if source == "libretexts":
        # Preserve the books' import path without reserving this generic name
        # for unrelated converters such as Introductory Chemistry.
        paths["scripts/html_to_myst.py"] = shared / "libretexts_html.py"
    media = profile.get("media", [])
    if "audio" in media:
        paths["audio-player.html"] = ROOT / "runtime/audio-player.html"
    if "h5p" in media:
        for name in ("embed.html", "overrides.css"):
            paths[f"h5p/{name}"] = ROOT / "h5p" / name
    if "animation" in media:
        paths["animations/lib/animlib.js"] = ROOT / "runtime/entry.js"
        paths["animations/lib/core/animlib.js"] = ROOT / "runtime/animlib.js"
    if profile.get("docxNavigation"):
        paths["plugins/reader-navigation.mjs"] = ROOT / "reader-navigation.mjs"
    if media_reader(profile):
        paths["scripts/media-reader.mjs"] = shared / "media-reader.mjs"
    return paths


def media_reader(profile):
    """Books embedding both animations and H5P share reader preparation and checks."""
    return {"animation", "h5p"} <= set(profile.get("media", []))


REVIEW_START = "/* Bindery quick review */"
REVIEW_END = "/* End Bindery quick review */"


def styles(profile, text):
    # Review questions also work in books without a media plugin.
    if REVIEW_START in text or REVIEW_END in text:
        if (text.count(REVIEW_START) != 1 or text.count(REVIEW_END) != 1
                or text.index(REVIEW_START) > text.index(REVIEW_END)):
            raise ValueError("Expected one Bindery quick review block")
        review = (ROOT.parents[1] / "config/myst/shared/review.css").read_text().rstrip()
        text = text.partition(REVIEW_START)[0] + review + text.partition(REVIEW_END)[2]
    if not profile.get("media"):
        return text
    if text.count(START) != 1 or text.count(END) != 1 or text.index(START) > text.index(END):
        raise ValueError("Expected one Bindery media styles block")
    parts = [START]
    for name in profile["media"]:
        if name != "export":
            parts.append((ROOT / "styles" / f"{name}.css").read_text().rstrip())
    parts.append(END)
    return text.partition(START)[0] + "\n\n".join(parts) + text.partition(END)[2]


YAML_START = "  # Bindery media configuration"
YAML_END = "  # End Bindery media configuration"


def configuration(profile):
    media = profile.get("media", [])
    plugins = [f"node_modules/@quadriviumpress/myst-media/{key}.mjs" for key in media if key != "export"]
    if profile.get("docxNavigation"):
        plugins.append("plugins/reader-navigation.mjs")
    if "export" in media:
        plugins.append("node_modules/@quadriviumpress/myst-media/export.mjs")
    static = list(profile.get("localStatic", []))
    if "audio" in media:
        static.extend(["audio", "audio-player.html"])
    for key, path in (("animation", "animations"), ("h5p", ".generated/h5p")):
        if key in media:
            static.append(path)
    return plugins, static


def render_yaml(profile, text):
    if text.count(YAML_START) != 1 or text.count(YAML_END) != 1 or text.index(YAML_START) > text.index(YAML_END):
        raise ValueError("Expected one Bindery media configuration block")
    plugins, static = configuration(profile)
    lines = [YAML_START, "  plugins:", *["    - " + item for item in plugins]]
    if static:
        lines.extend(["  static_files:", *["    - " + item for item in static]])
    lines.append(YAML_END)
    return text.partition(YAML_START)[0] + "\n".join(lines) + text.partition(YAML_END)[2]


def preparation(profile):
    if "h5p" not in profile.get("media", []):
        return {}
    scripts = {"h5p:prepare": "myst-prepare-h5p", "check:toolchain": "myst-tools check-toolchain"}
    if profile.get("quizGenerator"):
        scripts["h5p:prepare"] = "node scripts/quiz-runtime.mjs"
    for key in ("prestart", "prebuild"):
        scripts[key] = "npm run check:toolchain && npm run h5p:prepare"
    scripts["precheck"] = "npm run check:toolchain"
    if media_reader(profile):
        scripts["posth5p:prepare"] = "node scripts/media-reader.mjs prepare"
        for key in ("postbuild", "postcheck", "postdeploy"):
            scripts[key] = "node scripts/media-reader.mjs check"
    return scripts


def media_plan(book, profile, base):
    """Regenerate owned configuration, retaining the installed release until rollout."""
    import json
    from .myst_package import MEDIA, MEDIA_VERSION
    from .myst_sync import upgrade

    style = "css/custom.css"
    old = {name: (book / name).read_bytes() for name in ("myst.yml", style, "package.json", "package-lock.json")}
    new = {"myst.yml": render_yaml(profile, old["myst.yml"].decode()).encode(),
           style: styles(profile, old[style].decode()).encode()}
    package = json.loads(old["package.json"])
    dev = package["devDependencies"]
    version = dev.get(MEDIA, MEDIA_VERSION)
    pins = {MEDIA: version}
    if "h5p" in profile["media"] or profile.get("printBackend") == "typst":
        pins["fflate"] = base["pins"]["fflate"]
    if "h5p" in profile["media"]:
        pins["h5p-standalone"] = base["pins"]["h5p-standalone"]
    scripts = package["scripts"]
    scripts.update(preparation(profile))
    changed = any(dev.get(key) != value for key, value in pins.items())
    dev.update(pins)
    order = ["mystmd", "sharp", "yaml", *sorted(dev)]
    package["devDependencies"] = {key: dev[key] for key in order if key in dev}
    manifest = (json.dumps(package, ensure_ascii=False, indent=2) + "\n").encode()
    if changed:
        new.update(upgrade({**old, "package.json": manifest}, pins, {}))
    elif package != json.loads(old["package.json"]):
        new["package.json"] = manifest
    return {(book, key): (old[key], value) for key, value in new.items() if old[key] != value}
