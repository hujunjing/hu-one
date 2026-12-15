#!/usr/bin/env python3
"""Extract the content of an existing PPTX into a readable JSON summary.

Used by the edit/iterate workflow: understand a starting deck before editing it.
Parses slide text (<a:t> runs, grouped per paragraph), speaker notes, presence
of images, and the slide size. Pure stdlib.
"""
import argparse
import json
import re
import sys
import zipfile
from pathlib import Path


def _unescape(s):
    return (s.replace("&lt;", "<").replace("&gt;", ">").replace("&amp;", "&")
            .replace("&quot;", '"').replace("&apos;", "'"))


def _paragraph_texts(xml):
    out = []
    for p in re.findall(r"<a:p\b[^>]*>(.*?)</a:p>", xml, re.S):
        runs = re.findall(r"<a:t>(.*?)</a:t>", p, re.S)
        if runs:
            txt = _unescape("".join(runs))
            if txt.strip():
                out.append(txt)
    return out


def read_pptx(path):
    slides = []
    with zipfile.ZipFile(path) as z:
        names = z.namelist()
        slide_names = sorted(
            [n for n in names if re.fullmatch(r"ppt/slides/slide\d+\.xml", n)],
            key=lambda n: int(re.search(r"slide(\d+)", n).group(1)))
        for sn in slide_names:
            xml = z.read(sn).decode("utf-8", "replace")
            paras = _paragraph_texts(xml)
            has_image = ("<p:pic>" in xml) or ("<a:blip" in xml)
            notes = ""
            nnum = re.search(r"slide(\d+)", sn).group(1)
            nname = f"ppt/notesSlides/notesSlide{nnum}.xml"
            if nname in names:
                nxml = z.read(nname).decode("utf-8", "replace")
                notes = "\n".join(_paragraph_texts(nxml))
            slides.append({
                "slide": int(nnum),
                "title": paras[0] if paras else "",
                "body": paras[1:] if len(paras) > 1 else [],
                "all_text": paras,
                "notes": notes,
                "has_image": has_image,
            })
        size = None
        pres_name = "ppt/presentation.xml"
        if pres_name in names:
            pres = z.read(pres_name).decode("utf-8", "replace")
            m = re.search(r'<p:sldSz[^>]*cx="(\d+)"[^>]*cy="(\d+)"', pres)
            if m:
                cx, cy = int(m.group(1)), int(m.group(2))
                size = {"cx_emu": cx, "cy_emu": cy,
                        "width_in": round(cx / 914400, 2),
                        "height_in": round(cy / 914400, 2)}
    return {"slides": slides, "size": size}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("pptx", help="path to .pptx")
    ap.add_argument("--out", default="-", help="output JSON path (default stdout)")
    args = ap.parse_args()
    try:
        summary = read_pptx(args.pptx)
    except Exception as e:
        print(json.dumps({"status": "error", "error": f"cannot read pptx: {e}"}))
        sys.exit(2)
    out = json.dumps(summary, ensure_ascii=False, indent=2)
    if args.out == "-":
        print(out)
    else:
        Path(args.out).write_text(out)


if __name__ == "__main__":
    main()
