#!/usr/bin/env python3
"""Inspect a PowerPoint TEMPLATE and emit a machine-readable template profile.

Extracts the slide size, theme fonts (latin/ea major/minor), theme colors
(dk1/lt1/accent1..6), and each slide layout's placeholder slots (type + index +
position/size in inches). This profile drives template-aware deck generation so
the master/layout/theme are REALLY inherited instead of rebuilt. Pure stdlib.
"""
import argparse
import json
import re
import sys
import zipfile
from pathlib import Path

EMU = 914400


def _in(v):
    return round(int(v) / EMU, 3) if v is not None else None


def _srgb(xml, tag):
    m = re.search(rf"<a:{tag}>\s*<a:srgbClr val=\"([0-9A-Fa-f]{{6}})\"", xml)
    return m.group(1) if m else None


def _sys_last(xml, tag):
    m = re.search(rf"<a:{tag}>\s*<a:sysClr[^>]*lastClr=\"([0-9A-Fa-f]{{6}})\"", xml)
    return m.group(1) if m else None


def inspect_template(path):
    with zipfile.ZipFile(path) as z:
        names = set(z.namelist())

        # slide size + master reference
        pres = z.read("ppt/presentation.xml").decode("utf-8", "replace")
        m = re.search(r'<p:sldSz[^>]*cx="(\d+)"[^>]*cy="(\d+)"', pres)
        size = {"cx": int(m.group(1)), "cy": int(m.group(2)),
                "w_in": _in(int(m.group(1))), "h_in": _in(int(m.group(2)))} if m else None

        # theme fonts + colors
        theme_name = next((n for n in names if re.fullmatch(r"ppt/theme/theme\d+\.xml", n)), None)
        fonts, colors = {}, {}
        if theme_name:
            th = z.read(theme_name).decode("utf-8", "replace")
            for role in ("majorFont", "minorFont"):
                b = re.search(rf"<a:{role}>(.*?)</a:{role}>", th, re.S)
                if b:
                    lat = re.search(r'<a:latin typeface="([^"]*)"', b.group(1))
                    ea = re.search(r'<a:ea typeface="([^"]*)"', b.group(1))
                    fonts[role] = {"latin": lat.group(1) if lat else "",
                                   "ea": ea.group(1) if ea else ""}
            for tag in ("dk1", "lt1", "dk2", "lt2", "accent1", "accent2",
                        "accent3", "accent4", "accent5", "accent6"):
                colors[tag] = _srgb(th, tag) or _sys_last(th, tag)

        # layouts + placeholders
        layouts = []
        lay_files = sorted(
            [n for n in names if re.fullmatch(r"ppt/slideLayouts/slideLayout\d+\.xml", n)],
            key=lambda n: int(re.search(r"slideLayout(\d+)", n).group(1)))
        for lf in lay_files:
            xml = z.read(lf).decode("utf-8", "replace")
            nm = re.search(r'<p:cSld name="([^"]*)"', xml)
            phs = {}
            for sp in re.findall(r"<p:sp>(.*?)</p:sp>", xml, re.S):
                ph = re.search(r'<p:ph type="([^"]*)"(?: idx="(\d+)")?', sp)
                xf = re.search(r'<a:off x="(\d+)" y="(\d+)"/>\s*<a:ext cx="(\d+)" cy="(\d+)"', sp)
                if ph:
                    key = ph.group(1) + (f":{ph.group(2)}" if ph.group(2) else "")
                    phs[key] = ({"x": _in(xf.group(1)), "y": _in(xf.group(2)),
                                 "w": _in(xf.group(3)), "h": _in(xf.group(4))}
                                if xf else None)
            layouts.append({"file": lf, "name": nm.group(1) if nm else "",
                            "placeholders": phs})
    return {"size": size, "fonts": fonts, "colors": colors, "layouts": layouts}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("template", help="path to .pptx template")
    ap.add_argument("--out", default="-")
    args = ap.parse_args()
    try:
        prof = inspect_template(args.template)
    except Exception as e:
        print(json.dumps({"status": "error", "error": f"cannot read template: {e}"}))
        sys.exit(2)
    out = json.dumps(prof, ensure_ascii=False, indent=2)
    if args.out == "-":
        print(out)
    else:
        Path(args.out).write_text(out)


if __name__ == "__main__":
    main()
