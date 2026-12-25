#!/usr/bin/env python3
"""Build the localized landing pages.

    python3 i18n/build.py

Reads i18n/template.html and i18n/strings/<code>.json and writes:
  index.html          English (stays at the original URL)
  <code>/index.html   every other language
  sitemap.xml         all pages with hreflang alternates

Edit texts in the JSON files and layout in the template, then re-run.
Never edit the generated index.html files by hand: they are overwritten.
"""
import html
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
I18N = ROOT / "i18n"
SITE = "https://quiettranslator.com/"

# code, native name, text direction, hreflang, og:locale, font override
# Font override: Google Fonts family that replaces the Latin-only display/mono
# fonts (and optionally body font) for scripts they don't cover. An optional third
# item lists the weights to load when the family has no 900 (default "400;700;900").
LANGS = [
    ("en", "English", "ltr", "en", "en_US", None),
    ("es", "Español", "ltr", "es", "es_ES", None),
    ("fr", "Français", "ltr", "fr", "fr_FR", None),
    ("de", "Deutsch", "ltr", "de", "de_DE", None),
    ("pt", "Português", "ltr", "pt", "pt_BR", None),
    ("pl", "Polski", "ltr", "pl", "pl_PL", ("Exo 2", False)),
    ("tr", "Türkçe", "ltr", "tr", "tr_TR", ("Exo 2", False)),
    ("ro", "Română", "ltr", "ro", "ro_RO", ("Exo 2", False)),
    ("id", "Bahasa Indonesia", "ltr", "id", "id_ID", None),
    ("el", "Ελληνικά", "ltr", "el", "el_GR", ("Noto Sans", True)),
    ("ru", "Русский", "ltr", "ru", "ru_RU", ("Exo 2", True)),
    ("uk", "Українська", "ltr", "uk", "uk_UA", ("Exo 2", True)),
    ("vi", "Tiếng Việt", "ltr", "vi", "vi_VN", ("Exo 2", True)),
    ("th", "ไทย", "ltr", "th", "th_TH", ("Kanit", True)),
    ("zh", "简体中文", "ltr", "zh-Hans", "zh_CN", ("Noto Sans SC", True)),
    ("ko", "한국어", "ltr", "ko", "ko_KR", ("Noto Sans KR", True)),
    ("ar", "العربية", "rtl", "ar", "ar_AR", ("Noto Kufi Arabic", True)),
    ("he", "עברית", "rtl", "he", "he_IL", ("Noto Sans Hebrew", True)),
    ("fa", "فارسی", "rtl", "fa", "fa_IR", ("Vazirmatn", True)),
    ("ur", "اردو", "rtl", "ur", "ur_PK", ("Noto Nastaliq Urdu", True, "400;700")),
    ("hi", "हिन्दी", "ltr", "hi", "hi_IN", ("Noto Sans Devanagari", True)),
    ("bn", "বাংলা", "ltr", "bn", "bn_BD", ("Noto Sans Bengali", True)),
    ("ml", "മലയാളം", "ltr", "ml", "ml_IN", ("Noto Sans Malayalam", True)),
    ("tl", "Tagalog", "ltr", "tl", "tl_PH", ("Exo 2", False)),
]

# Keys a language may define only when it has its own promo video (video/promo_<code>.mp4).
OPTIONAL_KEYS = {"video0_title", "video0_desc", "video0_aria", "image1_alt", "image2_alt"}

# Scripts where wide letter-spacing hurts readability (or breaks Arabic joining).
NO_TRACKING = {"ar", "he", "th", "zh", "ko", "fa", "ur", "hi", "bn", "ml"}
# Scripts with stacked marks above/below letters that collide at the tight hero line-height.
TALL_MARKS = {"ar", "th", "vi", "fa", "hi", "bn", "ml"}
# Nastaliq script (Urdu) hangs far below the baseline and needs much more line height.
NASTALIQ = {"ur"}
# Indic scripts: glyphs are wider than the "0" that ch counts, and the hyphenation
# dictionaries split words badly, so the hero title gets more room and no auto hyphens.
INDIC = {"hi", "bn", "ml"}


def url_for(code):
    return SITE if code == "en" else f"{SITE}{code}/"


def rel_link(from_code, to_code):
    up = "" if from_code == "en" else "../"
    if to_code == "en":
        return up or "./"
    return f"{up}{to_code}/"


def load_strings():
    data = {}
    for code, *_ in LANGS:
        path = I18N / "strings" / f"{code}.json"
        data[code] = json.loads(path.read_text(encoding="utf-8"))
    ref = set(data["en"]) - OPTIONAL_KEYS
    ok = True
    for code, d in data.items():
        missing, extra = ref - set(d), set(d) - ref - OPTIONAL_KEYS
        if missing or extra:
            ok = False
            print(f"[{code}] missing: {sorted(missing)} extra: {sorted(extra)}", file=sys.stderr)
        for k, v in d.items():
            if isinstance(v, str) and not v.strip() and k != "legal_note":
                ok = False
                print(f"[{code}] empty: {k}", file=sys.stderr)
    if not ok:
        sys.exit(1)
    return data


def build_page(template, code, strings):
    lang = {l[0]: l for l in LANGS}
    _, native, direction, _, og_locale, font = lang[code]
    esc = lambda v: html.escape(v, quote=False).replace('"', "&quot;")

    hreflang = "\n".join(
        f'<link rel="alternate" hreflang="{l[3]}" href="{url_for(l[0])}">' for l in LANGS
    ) + f'\n<link rel="alternate" hreflang="x-default" href="{url_for("en")}">'

    og_locales = f'<meta property="og:locale" content="{og_locale}">\n' + "\n".join(
        f'<meta property="og:locale:alternate" content="{l[4]}">' for l in LANGS if l[0] != code
    )

    items = "\n".join(
        f'        <li><a href="{rel_link(code, l[0])}" hreflang="{l[3]}" lang="{l[3]}"'
        + (' aria-current="true"' if l[0] == code else "")
        + f">{esc(l[1])}</a></li>"
        for l in LANGS
    )
    switcher = (
        '    <details class="lang-switch">\n'
        f'      <summary aria-label="{esc(strings["lang_label"])}">🌐 {esc(native)}</summary>\n'
        f"      <ul>\n{items}\n      </ul>\n"
        "    </details>"
    )
    footer_langs = '<div class="footer-langs" role="navigation" aria-label="{}">\n{}\n</div>'.format(
        esc(strings["lang_label"]),
        "\n".join(
            f'  <a href="{rel_link(code, l[0])}" hreflang="{l[3]}" lang="{l[3]}"'
            + (' aria-current="true"' if l[0] == code else "")
            + f">{esc(l[1])}</a>"
            for l in LANGS
        ),
    )

    font_link, lang_css = "", ""
    if font:
        family, body_too, *weights = font
        q = family.replace(" ", "+")
        wght = weights[0] if weights else "400;700;900"
        font_link = (
            f'<link href="https://fonts.googleapis.com/css2?family={q}:wght@{wght}'
            '&display=swap" rel="stylesheet">'
        )
        stack = f"'{family}', sans-serif"
        lang_css = f"  :root {{ --f-display: {stack}; --f-mono: {stack};"
        if body_too:
            lang_css += f" --f-body: {stack};"
        lang_css += " }\n"
    if code in TALL_MARKS:
        lang_css += "  .hero-title { line-height: 1.35; }\n"
    if code in NO_TRACKING:
        lang_css += "  *, *::before, *::after { letter-spacing: 0 !important; }\n"
        lang_css += "  body { line-height: 1.5; }\n"
    if code in NASTALIQ:
        lang_css += "  .hero-title { line-height: 1.9; }\n  body { line-height: 2; }\n"
        lang_css += "  p, li, h3, .feature-desc { line-height: 2.1 !important; }\n"
    if code in INDIC:
        lang_css += "  .hero-title { max-width: 22ch; hyphens: manual; font-size: clamp(26px, 5vw, 54px); }\n"

    # Modes as named in the app: quick chat, long talk, lecture (strings mode_names / mode_lines).
    modes = strings["mode_lines"]
    mode_json = json.dumps([[esc(x) for x in m] for m in modes], ensure_ascii=False).replace("</", "<\\/")

    base = "" if code == "en" else "../"
    # Store preview video (light design): video/preview_<code>.mp4, English if the language has none.
    vcode = code if (ROOT / "video" / f"preview_{code}.mp4").exists() else "en"
    strip_class = " video-strip"
    promo_card = (
        '      <div class="video-card">\n'
        f'        <video style="object-fit:cover" src="{base}video/preview_{vcode}.mp4" poster="{base}video/preview_{vcode}.jpg" controls autoplay muted loop playsinline '
        f'preload="metadata" aria-label="{esc(strings["meta_title"])}"></video>\n'
        "      </div>\n"
    )

    # Ad images (img/hero/listen_<code>.jpg, bus_<code>.jpg) go first in the strip.
    image_cards = ""
    for i, name in enumerate(("listen", "bus"), 1):
        if (ROOT / "img" / "hero" / f"{name}_{code}.jpg").exists():
            image_cards += (
                '      <div class="video-card">\n'
                f'        <img src="{base}img/hero/{name}_{code}.jpg" width="540" height="960" '
                f'alt="{esc(strings[f"image{i}_alt"])}"{"" if i == 1 else " loading=\"lazy\""}>\n'
                "      </div>\n"
            )
    if image_cards:
        promo_card = image_cards + promo_card
        strip_class = " video-strip"

    legal = strings["legal_note"]
    values = {
        "lang": code if code != "zh" else "zh-Hans",
        "dir": direction,
        "base": base,
        "canonical": url_for(code),
        "hreflang_links": hreflang,
        "og_locales": og_locales,
        "lang_switcher": switcher,
        "footer_langs": footer_langs,
        "font_link": font_link,
        "lang_css": lang_css,
        "mode_data_json": mode_json,
        "mode0_html": "<br>\n      ".join(esc(x) for x in modes[0]),
        "mode_chips": "\n".join(
            f'    <div class="mode-chip{" active" if i == 0 else ""}" data-mode="{i}">{esc(n)}</div>'
            for i, n in enumerate(strings["mode_names"])
        ),
        "promo_card": promo_card,
        # First screenshot: localized store screenshot img/screens/shot1_<code>.jpg, English if missing.
        "app_shots": "".join(
            f'    <div class="screenshot-frame shot-hero"><img src="{base}img/screens/app{n}_{code if (ROOT / "img" / "screens" / f"app{n}_{code}.jpg").exists() else "en"}.jpg" alt="{esc(strings["screen_alt"])} {n}" width="402" height="874" loading="lazy"></div>\n'
            for n in range(2, 7)),
        "shot1": f"img/screens/shot1_{code if (ROOT / 'img' / 'screens' / f'shot1_{code}.jpg').exists() else 'en'}.jpg",
        "video_strip_class": strip_class,
        "legal_note": f'<p class="legal-note">{esc(legal)}</p>' if legal else "",
    }
    for k, v in strings.items():
        if k not in values and isinstance(v, str):
            values[k] = esc(v)

    def sub(m):
        key = m.group(1)
        if key not in values:
            sys.exit(f"[{code}] template key without value: {key}")
        return values[key]

    out = re.sub(r"\{\{(\w+)\}\}", sub, template)
    banner = "<!-- GENERATED by i18n/build.py from i18n/template.html + i18n/strings/{}.json. Do not edit by hand. -->\n".format(code)
    return out.replace("<!DOCTYPE html>\n", "<!DOCTYPE html>\n" + banner, 1)


def build_sitemap():
    alts = "\n".join(
        f'    <xhtml:link rel="alternate" hreflang="{l[3]}" href="{url_for(l[0])}"/>' for l in LANGS
    ) + f'\n    <xhtml:link rel="alternate" hreflang="x-default" href="{url_for("en")}"/>'
    urls = "\n".join(f"  <url>\n    <loc>{url_for(l[0])}</loc>\n{alts}\n  </url>" for l in LANGS)
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" '
        'xmlns:xhtml="http://www.w3.org/1999/xhtml">\n'
        f"{urls}\n</urlset>\n"
    )


def main():
    template = (I18N / "template.html").read_text(encoding="utf-8")
    data = load_strings()
    for code, *_ in LANGS:
        out = ROOT / "index.html" if code == "en" else ROOT / code / "index.html"
        out.parent.mkdir(exist_ok=True)
        out.write_text(build_page(template, code, data[code]), encoding="utf-8")
        print("wrote", out.relative_to(ROOT))
    (ROOT / "sitemap.xml").write_text(build_sitemap(), encoding="utf-8")
    print("wrote sitemap.xml")


if __name__ == "__main__":
    main()
