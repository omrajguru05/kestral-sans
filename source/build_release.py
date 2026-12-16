"""Build the Kestral Sans release from Inter 4.1 (SIL OFL 1.1).

Usage (from anywhere):
    pip install fonttools brotli
    python source/build_release.py

Reads  source/inter/InterVariable*.ttf
Writes fonts/variable, fonts/static, fonts/webfonts in the release folder.
"""
from pathlib import Path
from fontTools.ttLib import TTFont
from fontTools.varLib import instancer

FAMILY = "Kestral Sans"
PS_FAMILY = "KestralSans"
VERSION = "3.000"
FEATURES = ["cv11", "cv12", "cv13", "ss01"]  # single-storey a, compact f, compact t, open digits

COPYRIGHT = ("Copyright 2016 The Inter Project Authors (https://github.com/rsms/inter). "
             "Copyright 2026 Om Rajguru (https://x.com/notomrajguru).")
MANUFACTURER = "Om Rajguru"
DESIGNER = "Om Rajguru; based on Inter by Rasmus Andersson and the Inter Project Authors"
URL = "https://x.com/notomrajguru"
LICENSE = ("This Font Software is licensed under the SIL Open Font License, Version 1.1. "
           "This license is available with a FAQ at: https://openfontlicense.org")
LICENSE_URL = "https://openfontlicense.org"
WEIGHTS = {100: "Thin", 200: "ExtraLight", 300: "Light", 400: "Regular", 500: "Medium",
           600: "SemiBold", 700: "Bold", 800: "ExtraBold", 900: "Black"}

HERE = Path(__file__).resolve().parent
SRC = HERE / "inter"
ROOT = HERE.parent
FONTS = ROOT / "fonts"


# ---------- design: make chosen alternates the defaults ----------

def _single_sub_tables(gsub):
    for lookup in gsub.LookupList.Lookup:
        for sub in lookup.SubTable:
            if lookup.LookupType == 7:
                sub = sub.ExtSubTable
            if getattr(sub, "mapping", None) is not None:
                yield sub


def feature_alternates(font, tags):
    gsub = font["GSUB"].table
    ids = {i for fr in gsub.FeatureList.FeatureRecord if fr.FeatureTag in tags
           for i in fr.Feature.LookupListIndex}
    mapping = {}
    for i in sorted(ids):
        lookup = gsub.LookupList.Lookup[i]
        for sub in lookup.SubTable:
            if lookup.LookupType == 7:
                sub = sub.ExtSubTable
            mapping.update(getattr(sub, "mapping", None) or {})
    return mapping


def freeze_features(font, tags):
    alt = feature_alternates(font, tags)
    for table in font["cmap"].tables:
        if table.isUnicode():
            for cp, g in list(table.cmap.items()):
                if g in alt:
                    table.cmap[cp] = alt[g]
    gsub = font["GSUB"].table
    # other single substitutions (tnum, sups, numr, dnom...) must accept the new defaults
    for sub in _single_sub_tables(gsub):
        m = sub.mapping
        for src, dst in list(m.items()):
            n = alt.get(src)
            if n and n not in m and n != dst:
                m[n] = alt.get(dst, dst)
    # contextual rules (frac, calt...) match through coverage tables and classes
    seen = set()

    def walk(obj):
        if obj is None or id(obj) in seen:
            return
        seen.add(id(obj))
        name = type(obj).__name__
        if name == "Coverage" and getattr(obj, "glyphs", None) is not None:
            have = set(obj.glyphs)
            obj.glyphs.extend(alt[g] for g in list(obj.glyphs) if g in alt and alt[g] not in have)
            obj.glyphs = sorted(set(obj.glyphs), key=font.getGlyphID)
            return
        if name == "ClassDef" and getattr(obj, "classDefs", None) is not None:
            for g, c in list(obj.classDefs.items()):
                if g in alt and alt[g] not in obj.classDefs:
                    obj.classDefs[alt[g]] = c
            return
        if isinstance(obj, list):
            for x in obj:
                walk(x)
        elif type(obj).__module__.endswith("otTables"):
            for v in vars(obj).values():
                if isinstance(v, list) or type(v).__module__.endswith("otTables"):
                    walk(v)

    for lookup in gsub.LookupList.Lookup:
        if lookup.LookupType in (5, 6, 7):
            walk(lookup)
    return len(alt)


# ---------- naming ----------

def set_names(font, family, style, ps_name, typo_family=None, typo_style=None, var_prefix=None):
    name = font["name"]
    keep = {r.nameID for r in name.names if r.nameID >= 256}  # fvar/STAT names
    name.names = [r for r in name.names if r.nameID in keep and r.platformID == 3]
    entries = {
        0: COPYRIGHT, 1: family, 2: style,
        3: f"{VERSION};NONE;{ps_name}",
        4: f"{typo_family or family} {typo_style or style}".replace(" Regular Italic", " Italic"),
        5: f"Version {VERSION}",
        6: ps_name, 8: MANUFACTURER, 9: DESIGNER, 11: URL, 12: URL,
        13: LICENSE, 14: LICENSE_URL,
    }
    if entries[4].endswith(" Regular") and style == "Regular" and not typo_style:
        entries[4] = f"{family} Regular"
    if typo_family:
        entries[16] = typo_family
        entries[17] = typo_style
    if var_prefix:
        entries[25] = var_prefix
    for nid, s in entries.items():
        name.setName(s, nid, 3, 1, 0x409)
    font["head"].fontRevision = float(VERSION)
    font["OS/2"].achVendID = "NONE"


def save_with_woff2(font, ttf_path, woff2_dir=None):
    ttf_path.parent.mkdir(parents=True, exist_ok=True)
    font.save(ttf_path)
    if woff2_dir:
        woff2_dir.mkdir(parents=True, exist_ok=True)
        w = TTFont(ttf_path)
        w.flavor = "woff2"
        w.save(woff2_dir / ttf_path.with_suffix(".woff2").name)


def build():
    for italic in (False, True):
        src = SRC / ("InterVariable-Italic.ttf" if italic else "InterVariable.ttf")
        font = TTFont(src)
        n = freeze_features(font, FEATURES)
        style = "Italic" if italic else "Regular"
        set_names(font, FAMILY, style, f"{PS_FAMILY}-{style}",
                  var_prefix=PS_FAMILY + ("Italic" if italic else ""))
        var_name = f"{PS_FAMILY}{'-Italic' if italic else ''}[opsz,wght].ttf"
        save_with_woff2(font, FONTS / "variable" / var_name)
        w = TTFont(FONTS / "variable" / var_name)
        w.flavor = "woff2"
        (FONTS / "webfonts").mkdir(parents=True, exist_ok=True)
        w.save(FONTS / "webfonts" / f"{PS_FAMILY}{'-Italic' if italic else ''}-Variable.woff2")
        print(f"variable {var_name}: {n} alternates set as default")

        for wght, wname in WEIGHTS.items():
            var = TTFont(FONTS / "variable" / var_name)
            st = instancer.instantiateVariableFont(var, {"wght": wght, "opsz": 14})
            if italic:
                sub = "Italic" if wght == 400 else f"{wname} Italic"
            else:
                sub = wname
            ps = f"{PS_FAMILY}-{sub.replace(' ', '')}"
            ribbi = wght in (400, 700)
            if ribbi:
                style = ("Bold " if wght == 700 else "") + ("Italic" if italic else "")
                style = style.strip() or "Regular"
                set_names(st, FAMILY, style, ps)
            else:
                set_names(st, f"{FAMILY} {wname}", "Italic" if italic else "Regular", ps,
                          typo_family=FAMILY, typo_style=sub)
            os2 = st["OS/2"]
            os2.usWeightClass = wght
            sel = os2.fsSelection & ~0b1100001  # clear ITALIC, BOLD, REGULAR
            if italic:
                sel |= 0b1
            if wght == 700:
                sel |= 0b100000
            if not italic and wght != 700:
                sel |= 0b1000000
            os2.fsSelection = sel | (1 << 7)  # USE_TYPO_METRICS
            st["head"].macStyle = (1 if wght == 700 else 0) | (2 if italic else 0)
            for t in ("STAT",):
                if t in st:
                    del st[t]
            save_with_woff2(st, FONTS / "static" / f"{ps}.ttf", FONTS / "webfonts" / "static")
        print(f"static {'italic' if italic else 'upright'}: {len(WEIGHTS)} weights")


if __name__ == "__main__":
    build()
