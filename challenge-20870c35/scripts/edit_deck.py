#!/usr/bin/env python3
"""Apply content edits to an existing PPTX in place (preserves master/layout).

Supports: exact text replacement on slides and speaker notes, and inserting an
image onto a slide (figure insertion). Everything else in the deck (slide
master, layouts, theme, untouched slides) is copied byte-for-byte, so editing
one page does not break the template. Pure stdlib.
"""
import argparse
import json
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

FIXED_DATE = (2020, 1, 1, 0, 0, 0)
IMAGE_CONTENT_TYPES = {
    "png": "image/png", "jpg": "image/jpeg", "jpeg": "image/jpeg",
    "gif": "image/gif", "bmp": "image/bmp",
}


def _esc(t):
    return (str(t).replace("&", "&amp;").replace("<", "&lt;")
            .replace(">", "&gt;").replace('"', "&quot;"))


def _emu(inch):
    return int(round(float(inch) * 914400))


def _replace_text(xml, find, replace):
    ef, er = _esc(find), _esc(replace)
    if f"<a:t>{ef}</a:t>" in xml:
        return xml.replace(f"<a:t>{ef}</a:t>", f"<a:t>{er}</a:t>")
    if find in xml:  # plain substring (single-run, no special chars)
        return xml.replace(find, er)
    return xml


def _picture_xml(shape_id, rel_id, x_in, y_in, w_in, h_in, name="Figure"):
    return (f'<p:pic><p:nvPicPr><p:cNvPr id="{shape_id}" name="{_esc(name)}"/>'
            f'<p:cNvPicPr><a:picLocks noChangeAspect="1"/></p:cNvPicPr>'
            f'<p:nvPr/></p:nvPicPr>'
            f'<p:blipFill><a:blip r:embed="{rel_id}"/>'
            f'<a:stretch><a:fillRect/></a:stretch></p:blipFill>'
            f'<p:spPr><a:xfrm><a:off x="{_emu(x_in)}" y="{_emu(y_in)}"/>'
            f'<a:ext cx="{_emu(w_in)}" cy="{_emu(h_in)}"/></a:xfrm>'
            f'<a:prstGeom prst="rect"><a:avLst/></a:prstGeom></p:spPr></p:pic>')


def edit_pptx(src_path, edit_spec, out_path):
    with zipfile.ZipFile(src_path) as zin:
        entries = {info.filename: zin.read(info.filename) for info in zin.infolist()}
    change_log = []

    for edit in edit_spec.get("edits", []):
        slide = int(edit.get("slide", 0))
        # 1) exact text replacement on the slide
        for r in edit.get("replace", []):
            sn = f"ppt/slides/slide{slide}.xml"
            if sn not in entries:
                change_log.append({"slide": slide, "find": r.get("find"),
                                   "status": "no_such_slide"})
                continue
            xml = entries[sn].decode("utf-8", "replace")
            new_xml = _replace_text(xml, r.get("find", ""), r.get("replace", ""))
            if new_xml == xml:
                change_log.append({"slide": slide, "find": r.get("find"),
                                   "status": "not_found"})
            else:
                entries[sn] = new_xml.encode("utf-8")
                change_log.append({"slide": slide, "find": r.get("find"),
                                   "replace": r.get("replace"), "status": "ok"})
        # 2) speaker notes replacement
        for r in edit.get("notes_replace", []):
            nn = f"ppt/notesSlides/notesSlide{slide}.xml"
            if nn in entries:
                xml = entries[nn].decode("utf-8", "replace")
                new_xml = _replace_text(xml, r.get("find", ""), r.get("replace", ""))
                if new_xml != xml:
                    entries[nn] = new_xml.encode("utf-8")
                    change_log.append({"slide": slide, "notes_find": r.get("find"),
                                       "notes_replace": r.get("replace"),
                                       "status": "ok"})
                else:
                    change_log.append({"slide": slide, "notes_find": r.get("find"),
                                       "status": "not_found"})
        # 3) figure insertion
        fig = edit.get("insert_figure")
        if fig:
            img_path = Path(fig.get("path", ""))
            if not img_path.exists():
                change_log.append({"slide": slide, "figure": fig.get("path"),
                                   "status": "image_not_found"})
                continue
            ext = img_path.suffix.lower().lstrip(".") or "png"
            if ext not in IMAGE_CONTENT_TYPES:
                change_log.append({"slide": slide, "figure": fig.get("path"),
                                   "status": f"unsupported_format:{ext}"})
                continue
            media_idx = 1
            while f"ppt/media/image{media_idx}.{ext}" in entries:
                media_idx += 1
            media_name = f"ppt/media/image{media_idx}.{ext}"
            entries[media_name] = img_path.read_bytes()
            # ensure the package declares the image content type
            ct_name = "[Content_Types].xml"
            ct = entries.get(ct_name, b"").decode("utf-8", "replace")
            decl = f'<Default Extension="{ext}" ContentType="{IMAGE_CONTENT_TYPES[ext]}"/>'
            if decl not in ct:
                ct = ct.replace("</Types>", decl + "</Types>")
                entries[ct_name] = ct.encode("utf-8")
            rel_id = "rIdImg"
            sn = f"ppt/slides/slide{slide}.xml"
            xml = entries[sn].decode("utf-8", "replace")
            shape_id = 9000 + slide
            pic = _picture_xml(shape_id, rel_id,
                               fig.get("x_in", 7.0), fig.get("y_in", 1.5),
                               fig.get("w_in", 5.5), fig.get("h_in", 4.0))
            xml = xml.replace("</p:spTree>", pic + "</p:spTree>")
            entries[sn] = xml.encode("utf-8")
            # add relationship
            rel_name = f"ppt/slides/_rels/slide{slide}.xml.rels"
            rel = entries.get(rel_name, b"").decode("utf-8", "replace")
            if "rIdImg" not in rel:
                ins = (f'<Relationship Id="rIdImg" '
                       f'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image" '
                       f'Target="../media/image{media_idx}.{ext}"/>')
                rel = rel.replace("</Relationships>", ins + "</Relationships>")
                entries[rel_name] = rel.encode("utf-8")
            change_log.append({"slide": slide, "figure": str(img_path),
                               "media": media_name, "status": "ok"})

    # write out with fixed timestamps (deterministic for the changed entries)
    with zipfile.ZipFile(out_path, "w", zipfile.ZIP_DEFLATED) as zout:
        for name, data in entries.items():
            zi = zipfile.ZipInfo(name, date_time=FIXED_DATE)
            zi.compress_type = zipfile.ZIP_DEFLATED
            zi.external_attr = 0o644 << 16
            zout.writestr(zi, data)
    return change_log


def render_deck(pptx_path, out_dir, name):
    rec = {"pdf": None, "png": None}
    lo = shutil.which("libreoffice") or shutil.which("soffice")
    if lo:
        subprocess.run([lo, "--headless", "--convert-to", "pdf",
                        "--outdir", str(out_dir), str(pptx_path)],
                       capture_output=True, text=True, timeout=240)
        pdf = out_dir / f"{name}.pdf"
        if pdf.exists() and pdf.stat().st_size > 0:
            rec["pdf"] = {"renderer": "libreoffice", "bytes": pdf.stat().st_size}
            pp = shutil.which("pdftoppm")
            if pp:
                subprocess.run([pp, "-f", "1", "-l", "2", "-png", "-r", "90",
                                str(pdf), str(out_dir / "preview")],
                               capture_output=True, timeout=120)
                p0 = out_dir / "preview-1.png"
                if p0.exists():
                    rec["png"] = {"renderer": "pdftoppm", "bytes": p0.stat().st_size}
    return rec


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("src_pptx", help="starting .pptx")
    ap.add_argument("edit_spec", help="edit spec JSON")
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--name", default="deck")
    args = ap.parse_args()
    try:
        spec = json.loads(Path(args.edit_spec).read_text())
    except Exception as e:
        print(json.dumps({"status": "error", "error": f"bad edit spec: {e}"}))
        sys.exit(2)
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    out_pptx = out_dir / f"{args.name}.pptx"
    try:
        change_log = edit_pptx(args.src_pptx, spec, out_pptx)
    except Exception as e:
        print(json.dumps({"status": "error", "error": f"edit failed: {e}"}))
        sys.exit(2)
    render = render_deck(out_pptx, out_dir, args.name)
    (out_dir / f"{args.name}.edit-log.json").write_text(
        json.dumps({"version": spec.get("version", 1),
                    "change_record": spec.get("change_record", []),
                    "applied": change_log, "render": render},
                   ensure_ascii=False, indent=2))
    print(json.dumps({"status": "ok",
                      "change_record": spec.get("change_record", []),
                      "applied": change_log,
                      "render": render}, ensure_ascii=False))


if __name__ == "__main__":
    main()
