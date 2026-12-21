"""The palette in formats other programs understand."""

import json

from iumkit.palette import KEYS

FORMATS = {"css": ("CSS", "css"), "scss": ("SCSS", "scss"), "json": ("JSON", "json"), "terminal": ("Windows Terminal", "json"), "gpl": ("GIMP / Inkscape", "gpl")}


def _mix(a: str, b: str, amount: float) -> str:
    pairs = zip(bytes.fromhex(a[1:]), bytes.fromhex(b[1:]), strict=True)
    return "#{:02x}{:02x}{:02x}".format(*(round(x + (y - x) * amount) for x, y in pairs))


def _terminal(colors: dict[str, str], name: str) -> str:
    # The eight base colours keep their meaning (red stays red) and lean towards the accent
    base = {"red": "#e86671", "green": "#8cc570", "yellow": "#e5c07b", "blue": "#61a8ef", "purple": "#c678dd", "cyan": "#56b6c2"}
    scheme = {"name": name, "background": colors["base"], "foreground": colors["text"], "cursorColor": colors["accent"],
              "selectionBackground": colors["border"], "black": colors["surface"], "brightBlack": _mix(colors["border"], colors["muted"], 0.5),
              "white": colors["muted"], "brightWhite": colors["text"]}
    for key, value in base.items():
        tinted = _mix(value, colors["accent"], 0.25)
        scheme[key] = tinted
        scheme["bright" + key.capitalize()] = _mix(tinted, colors["text"], 0.3)
    return json.dumps(scheme, ensure_ascii=False, indent=2) + "\n"


def render(colors: dict[str, str], kind: str, name: str) -> str:
    name = " ".join(name.split()) or "Tapetium"
    if kind == "css":
        safe = name.replace("*/", "* /")
        rgb = {key: ", ".join(str(v) for v in bytes.fromhex(colors[key][1:])) for key in KEYS}
        return f"/* {safe} - Tapetium */\n:root {{\n" + "".join(f"  --{k}: {colors[k]};\n  --{k}-rgb: {rgb[k]};\n" for k in KEYS) + "}\n"
    if kind == "scss":
        return f"// {name} - Tapetium\n" + "".join(f"${k}: {colors[k]};\n" for k in KEYS)
    if kind == "json":
        return json.dumps({"name": name, "colors": {k: colors[k] for k in KEYS}}, ensure_ascii=False, indent=2) + "\n"
    if kind == "terminal":
        return _terminal(colors, name)
    if kind == "gpl":
        rows = "".join("{:3d} {:3d} {:3d}\t{}\n".format(*bytes.fromhex(colors[k][1:]), k) for k in KEYS)
        return f"GIMP Palette\nName: {name}\nColumns: {len(KEYS)}\n#\n{rows}"
    raise KeyError(kind)
