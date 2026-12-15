#!/usr/bin/env python3
"""Build an editable academic PPTX from a deck spec (pure stdlib, no deps).

Reads a deck spec (narrative line: slides with title/claim/bullets/figure/
speaker-notes, each carrying a paper source) and writes a valid, editable
.pptx (16:9 or 4:3) with real text boxes and speaker notes, plus a LibreOffice
PDF preview, PNG thumbnails, a page-level evidence map, and a manifest.

PPTX is written directly as OOXML (zipfile + XML) so the skill has no
third-party dependency and always runs where Python 3 is present.
"""
import argparse
import json
import re
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

EMU_PER_IN = 914400
SIZES = {"16:9": (13.3333333, 7.5), "4:3": (10.0, 7.5), "16:10": (10.0, 6.25)}
FONT_DEFAULT = "Arial"
RASTER_EXTS = {"png", "jpg", "jpeg", "gif", "bmp"}
EVIDENCE_VALUES = {"强", "中", "弱"}
FIXED_DATE = (2020, 1, 1, 0, 0, 0)


def _wz(z, name, data):
    """Write a zip entry with a fixed timestamp so runs are byte-identical."""
    zi = zipfile.ZipInfo(name, date_time=FIXED_DATE)
    zi.compress_type = zipfile.ZIP_DEFLATED
    zi.external_attr = 0o644 << 16
    z.writestr(zi, data)

# ---- OOXML fixed parts -----------------------------------------------------

CONTENT_TYPES = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
<Default Extension="xml" ContentType="application/xml"/>
<Default Extension="png" ContentType="image/png"/>
<Default Extension="jpg" ContentType="image/jpeg"/>
<Default Extension="jpeg" ContentType="image/jpeg"/>
<Default Extension="gif" ContentType="image/gif"/>
<Default Extension="bmp" ContentType="image/bmp"/>
<Override PartName="/ppt/presentation.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.presentation.main+xml"/>
<Override PartName="/ppt/slideMasters/slideMaster1.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.slideMaster+xml"/>
<Override PartName="/ppt/slideLayouts/slideLayout1.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.slideLayout+xml"/>
<Override PartName="/ppt/theme/theme1.xml" ContentType="application/vnd.openxmlformats-officedocument.theme+xml"/>
<Override PartName="/docProps/core.xml" ContentType="application/vnd.openxmlformats-package.core-properties+xml"/>
<Override PartName="/docProps/app.xml" ContentType="application/vnd.openxmlformats-officedocument.extended-properties+xml"/>
{slides}
{notes}
</Types>
"""

ROOT_RELS = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="ppt/presentation.xml"/>
<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/package/2006/relationships/metadata/core-properties" Target="docProps/core.xml"/>
<Relationship Id="rId3" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/extended-properties" Target="docProps/app.xml"/>
</Relationships>
"""

MASTER = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<p:sldMaster xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main">
<p:cSld name="Master"><p:bg><p:bgPr><a:solidFill><a:srgbClr val="FFFFFF"/></a:solidFill><a:effectLst/></p:bgPr></p:bg><p:spTree><p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr><p:grpSpPr/></p:spTree></p:cSld>
<p:clrMap bg1="lt1" tx1="dk1" bg2="lt2" tx2="dk2" accent1="accent1" accent2="accent2" accent3="accent3" accent4="accent4" accent5="accent5" accent6="accent6" hlink="hlink" folHlink="folHlink"/>
<p:sldLayoutIdLst><p:sldLayoutId id="2147483649" r:id="rId1"/></p:sldLayoutIdLst>
</p:sldMaster>
"""

MASTER_RELS = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideLayout" Target="../slideLayouts/slideLayout1.xml"/>
<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/theme" Target="../theme/theme1.xml"/>
</Relationships>
"""

LAYOUT = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<p:sldLayout xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" type="blank" preserve="1">
<p:cSld name="Blank"><p:spTree><p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr><p:grpSpPr/></p:spTree></p:cSld>
<p:clrMapOvr><a:overrideClrMapping bg1="lt1" tx1="dk1" bg2="lt2" tx2="dk2" accent1="accent1" accent2="accent2" accent3="accent3" accent4="accent4" accent5="accent5" accent6="accent6" hlink="hlink" folHlink="folHlink"/></p:clrMapOvr>
</p:sldLayout>
"""

LAYOUT_RELS = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideMaster" Target="../slideMasters/slideMaster1.xml"/>
</Relationships>
"""

THEME = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<a:theme xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" name="Skill">
<a:themeElements>
<a:clrScheme name="Skill"><a:dk1><a:sysClr val="windowText" lastClr="000000"/></a:dk1><a:lt1><a:sysClr val="window" lastClr="FFFFFF"/></a:lt1><a:dk2><a:srgbClr val="1F4E79"/></a:dk2><a:lt2><a:srgbClr val="EEECE1"/></a:lt2><a:accent1><a:srgbClr val="1F4E79"/></a:accent1><a:accent2><a:srgbClr val="C00000"/></a:accent2><a:accent3><a:srgbClr val="7F7F7F"/></a:accent3><a:accent4><a:srgbClr val="4472C4"/></a:accent4><a:accent5><a:srgbClr val="70AD47"/></a:accent5><a:accent6><a:srgbClr val="ED7D31"/></a:accent6><a:hlink><a:srgbClr val="0563C1"/></a:hlink><a:folHlink><a:srgbClr val="954F72"/></a:folHlink></a:clrScheme>
<a:fontScheme name="Skill"><a:majorFont><a:latin typeface="Arial"/><a:ea typeface=""/><a:cs typeface=""/></a:majorFont><a:minorFont><a:latin typeface="Arial"/><a:ea typeface=""/><a:cs typeface=""/></a:minorFont></a:fontScheme>
<a:fmtScheme name="Skill"><a:fillStyleLst><a:solidFill><a:schemeClr val="phClr"/></a:solidFill><a:solidFill><a:schemeClr val="phClr"/></a:solidFill><a:solidFill><a:schemeClr val="phClr"/></a:solidFill></a:fillStyleLst><a:lnStyleLst><a:ln w="9525" cap="flat" cmpd="sng" algn="ctr"><a:solidFill><a:schemeClr val="phClr"/></a:solidFill></a:ln><a:ln w="25400" cap="flat" cmpd="sng" algn="ctr"><a:solidFill><a:schemeClr val="phClr"/></a:solidFill></a:ln><a:ln w="38100" cap="flat" cmpd="sng" algn="ctr"><a:solidFill><a:schemeClr val="phClr"/></a:solidFill></a:ln></a:lnStyleLst><a:effectStyleLst><a:effectStyle><a:effectLst/></a:effectStyle><a:effectStyle><a:effectLst/></a:effectStyle><a:effectStyle><a:effectLst/></a:effectStyle></a:effectStyleLst><a:bgFillStyleLst><a:solidFill><a:schemeClr val="phClr"/></a:solidFill><a:solidFill><a:schemeClr val="phClr"/></a:solidFill><a:solidFill><a:schemeClr val="phClr"/></a:solidFill></a:bgFillStyleLst></a:fmtScheme>
</a:themeElements>
</a:theme>
"""

CORE_PROPS = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" xmlns:dc="http://purl.org/dc/elements/1.1/" xmlns:dcterms="http://purl.org/dc/terms/" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">
<dc:title>{title}</dc:title><dc:creator>Skill</dc:creator><cp:lastModifiedBy>Skill</cp:lastModifiedBy>
<dcterms:created xsi:type="dcterms:W3CDTF">2026-01-01T00:00:00Z</dcterms:created>
<dcterms:modified xsi:type="dcterms:W3CDTF">2026-01-01T00:00:00Z</dcterms:modified>
</cp:coreProperties>
"""

APP_PROPS = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Properties xmlns="http://schemas.openxmlformats.org/officeDocument/2006/extended-properties" xmlns:vt="http://schemas.openxmlformats.org/officeDocument/2006/docPropsVTypes">
<Application>paper-to-ppt Skill</Application>
<PresentationFormat>On-screen Show ({size})</PresentationFormat>
<Slides>{n}</Slides><Notes>{n}</Notes>
</Properties>
"""


def esc(t):
    return (str(t).replace("&", "&amp;").replace("<", "&lt;")
            .replace(">", "&gt;").replace('"', "&quot;"))


def _emu(inch):
    return int(round(inch * EMU_PER_IN))


def _bullet_props(level=0, color="1F4E79"):
    char = "•" if level == 0 else "–"
    indent = _emu(0.5 + level * 0.5)
    return (f'<a:pPr marL="{indent}" indent="{-_emu(0.4)}">'
            f'<a:buFont typeface="Arial"/><a:buChar char="{char}"/>'
            f'</a:pPr>')


def _run(text, bold=False, italic=False, size_pt=18, color="1F1F1F",
         font=None):
    f = font or FONT_DEFAULT
    return (f'<a:r><a:rPr lang="zh-CN" altLang="en-US" sz="{size_pt * 100}" '
            f'b="{"1" if bold else "0"}" i="{"1" if italic else "0"}" '
            f'dirty="0"><a:solidFill><a:srgbClr val="{color}"/></a:solidFill>'
            f'<a:latin typeface="{esc(f)}"/><a:ea typeface=""/></a:rPr>'
            f'<a:t>{esc(text)}</a:t></a:r>')


def _textbox(name, x_in, y_in, w_in, h_in, paras, anchor="t"):
    body = "".join(
        f'<a:p><a:pPr marL="0" indent="0" algn="{pa.get("align", "l")}">'
        f'{"<a:buNone/>" if not pa.get("bullet") else _bullet_props(pa.get("level", 0))}'
        f'</a:pPr>{"".join(_run(**r) for r in pa["runs"])}</a:p>' for pa in paras)
    return (f'<p:sp><p:nvSpPr><p:cNvPr id="{_next_id()}" name="{esc(name)}"/>'
            f'<p:cNvSpPr txBox="1"/><p:nvPr/></p:nvSpPr>'
            f'<p:spPr><a:xfrm><a:off x="{_emu(x_in)}" y="{_emu(y_in)}"/>'
            f'<a:ext cx="{_emu(w_in)}" cy="{_emu(h_in)}"/></a:xfrm>'
            f'<a:prstGeom prst="rect"><a:avLst/></a:prstGeom>'
            f'<a:noFill/></p:spPr>'
            f'<p:txBody><a:bodyPr wrap="square" anchor="{anchor}"/>'
            f'<a:lstStyle/>{body}</p:txBody></p:sp>')


def _picture(name, x_in, y_in, w_in, h_in, rel_id):
    return (f'<p:pic><p:nvPicPr><p:cNvPr id="{_next_id()}" name="{esc(name)}"/>'
            f'<p:cNvPicPr><a:picLocks noChangeAspect="1"/></p:cNvPicPr>'
            f'<p:nvPr/></p:nvPicPr>'
            f'<p:blipFill><a:blip r:embed="{rel_id}"/>'
            f'<a:stretch><a:fillRect/></a:stretch></p:blipFill>'
            f'<p:spPr><a:xfrm><a:off x="{_emu(x_in)}" y="{_emu(y_in)}"/>'
            f'<a:ext cx="{_emu(w_in)}" cy="{_emu(h_in)}"/></a:xfrm>'
            f'<a:prstGeom prst="rect"><a:avLst/></a:prstGeom></p:spPr></p:pic>')


_ID = 2


def _reset_id():
    global _ID
    _ID = 2


def _next_id():
    global _ID
    _ID += 1
    return _ID


def build_slide_xml(slide, sw_in, sh_in, font, idx, footer=""):
    _reset_id()
    shapes = []
    kind = slide.get("kind", "content")
    title = slide.get("title", "")
    color_primary = "1F4E79"
    color_body = "1F1F1F"
    color_accent = "C00000"

    if kind == "title":
        shapes.append(_textbox("Title", 0.5, 2.2, sw_in - 1.0, 1.6,
                               [{"align": "c", "runs": [
                                   dict(text=title, bold=True, size_pt=40,
                                        color=color_primary, font=font)]}]))
        if slide.get("subtitle"):
            shapes.append(_textbox("Subtitle", 0.5, 4.0,
                                   sw_in - 1.0, 1.0, [{"align": "c", "runs": [
                                       dict(text=slide["subtitle"], size_pt=22,
                                            color=color_body, font=font)]}]))
    elif kind == "section":
        shapes.append(_textbox("Section", 0.5, 2.9, sw_in - 1.0, 1.4,
                               [{"align": "c", "runs": [
                                   dict(text=title, bold=True, size_pt=34,
                                        color=color_primary, font=font)]}]))
    else:
        # title bar (with evidence-strength tag and backup marker)
        title_text = ("备用 · " + title) if kind == "backup" else title
        title_runs = [dict(text=title_text, bold=True, size_pt=26,
                           color=color_primary, font=font)]
        if slide.get("evidence"):
            title_runs.append(dict(text=f"　[证据：{slide['evidence']}]",
                                   size_pt=14, color="888888", font=font))
        shapes.append(_textbox("Title", 0.5, 0.35, sw_in - 1.0, 0.9,
                               [{"runs": title_runs}]))
        # accent underline
        shapes.append(
            f'<p:sp><p:nvSpPr><p:cNvPr id="{_next_id()}" name="bar"/>'
            f'<p:cNvSpPr/><p:nvPr/></p:nvSpPr><p:spPr><a:xfrm>'
            f'<a:off x="{_emu(0.5)}" y="{_emu(1.15)}"/>'
            f'<a:ext cx="{_emu(sw_in - 1.0)}" cy="{_emu(0.03)}"/></a:xfrm>'
            f'<a:prstGeom prst="rect"><a:avLst/></a:prstGeom>'
            f'<a:solidFill><a:srgbClr val="{color_accent}"/></a:solidFill>'
            f'</p:spPr></p:sp>')
        fig_ok = (kind == "figure" and slide.get("figure")
                  and bool((slide["figure"] or {}).get("rel_id")))
        text_w = (sw_in * 0.55 - 0.9) if fig_ok else (sw_in - 1.2)
        cy = 1.5
        if slide.get("claim"):
            shapes.append(_textbox("Claim", 0.6, cy, text_w, 0.7,
                                   [{"runs": [dict(text=slide["claim"],
                                                   bold=True, size_pt=18,
                                                   color=color_accent,
                                                   font=font)]}]))
            cy += 0.85
        paras = []
        for b in (slide.get("bullets") or []):
            runs = [dict(text=b.get("text", ""), size_pt=17,
                         color=color_body, font=font)]
            if b.get("emph"):
                runs[0]["bold"] = True
            paras.append({"align": "l", "bullet": True,
                          "level": b.get("level", 0), "runs": runs})
        if paras:
            shapes.append(_textbox("Bullets", 0.6, cy, text_w,
                                   sh_in - cy - 0.4, paras))
        if kind == "figure" and slide.get("figure"):
            fig = slide["figure"]
            fx, fy = sw_in * 0.55, 1.5
            fw, fh = sw_in * 0.42, sh_in - 2.4
            if fig.get("rel_id"):
                shapes.append(_picture("Figure", fx, fy, fw, fh, fig["rel_id"]))
                if fig.get("caption"):
                    shapes.append(_textbox("FigureCaption",
                                           fx, fy + fh + 0.05, fw, 0.6,
                                           [{"runs": [dict(
                                               text=fig["caption"], size_pt=13,
                                               color="555555", font=font)]}]))
    # footer + page number (template constraint)
    if kind not in ("title", "section"):
        if footer:
            shapes.append(_textbox("Footer", 0.5, sh_in - 0.42,
                                   sw_in - 1.6, 0.35, [{"runs": [dict(
                                       text=footer, size_pt=10, color="7F7F7F",
                                       font=font)]}]))
        shapes.append(_textbox("PageNumber", sw_in - 1.1,
                               sh_in - 0.42, 0.6, 0.35, [{"align": "r", "runs": [
                                   dict(text=str(idx), size_pt=10,
                                        color="7F7F7F", font=font)]}]))
    xml = (f'<p:sld xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
           f'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
           f'xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main">'
           f'<p:cSld><p:spTree><p:nvGrpSpPr><p:cNvPr id="1" name=""/>'
           f'<p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr><p:grpSpPr/>'
           f'{"".join(shapes)}</p:spTree></p:cSld></p:sld>')
    return xml


def build_notes_xml(slide, font):
    notes = slide.get("notes", "") or ""
    lines = [l for l in notes.split("\n") if l.strip()]
    paras = "".join(
        f'<a:p><a:pPr marL="0" indent="0"><a:buNone/></a:pPr>'
        f'{_run(l, size_pt=14, color="1F1F1F", font=font)}</a:p>' for l in lines)
    if not paras:
        paras = (f'<a:p><a:pPr marL="0" indent="0"><a:buNone/></a:pPr>'
                 f'{_run("", size_pt=14, color="1F1F1F", font=font)}</a:p>')
    return (f'<p:notes xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
            f'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
            f'xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main">'
            f'<p:cSld><p:spTree><p:nvGrpSpPr><p:cNvPr id="1" name=""/>'
            f'<p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr><p:grpSpPr/>'
            f'<p:sp><p:nvSpPr><p:cNvPr id="2" name="NotesPlaceholder"/>'
            f'<p:cNvSpPr/><p:nvPr><p:ph type="body" idx="1"/></p:nvPr></p:nvSpPr>'
            f'<p:spPr/><p:txBody><a:bodyPr/><a:lstStyle/>{paras}</p:txBody></p:sp>'
            f'</p:spTree></p:cSld></p:notes>')


def write_pptx(spec, out_path):
    tmpl = spec.get("template") or {}
    size_key = tmpl.get("size", "16:9")
    sw_in, sh_in = SIZES.get(size_key, SIZES["16:9"])
    font = tmpl.get("font", FONT_DEFAULT)
    slides = spec.get("slides", [])
    n = len(slides)

    ctype_slides = "".join(
        f'<Override PartName="/ppt/slides/slide{i + 1}.xml" '
        f'ContentType="application/vnd.openxmlformats-officedocument.presentationml.slide+xml"/>'
        for i in range(n))
    ctype_notes = "".join(
        f'<Override PartName="/ppt/notesSlides/notesSlide{i + 1}.xml" '
        f'ContentType="application/vnd.openxmlformats-officedocument.presentationml.notesSlide+xml"/>'
        for i in range(n))

    # presentation.xml
    sld_ids = "".join(
        f'<p:sldId id="{256 + i}" r:id="rId{2 + i}"/>' for i in range(n))
    pres_rel_entries = []
    for i in range(n):
        pres_rel_entries.append(
            f'<Relationship Id="rId{2 + i}" '
            f'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slide" '
            f'Target="slides/slide{i + 1}.xml"/>')
    pres_rels = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                 '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                 '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideMaster" Target="slideMasters/slideMaster1.xml"/>'
                 + "".join(pres_rel_entries) + '</Relationships>')

    presentation = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<p:presentation xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
        'xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" saveSubsetFonts="1">'
        f'<p:sldMasterIdLst><p:sldMasterId id="2147483648" r:id="rId1"/></p:sldMasterIdLst>'
        f'<p:sldIdLst>{sld_ids}</p:sldIdLst>'
        f'<p:sldSz cx="{_emu(sw_in)}" cy="{_emu(sh_in)}" type="screen{size_key.replace(":", "x")}"/>'
        f'<p:notesSz cx="{_emu(sh_in)}" cy="{_emu(10.0)}"/>'
        '</p:presentation>')

    with zipfile.ZipFile(out_path, "w", zipfile.ZIP_DEFLATED) as z:
        _wz(z, "[Content_Types].xml",
                   CONTENT_TYPES.format(slides=ctype_slides, notes=ctype_notes))
        _wz(z, "_rels/.rels", ROOT_RELS)
        _wz(z, "ppt/presentation.xml", presentation)
        _wz(z, "ppt/_rels/presentation.xml.rels", pres_rels)
        _wz(z, "ppt/slideMasters/slideMaster1.xml", MASTER)
        _wz(z, "ppt/slideMasters/_rels/slideMaster1.xml.rels", MASTER_RELS)
        _wz(z, "ppt/slideLayouts/slideLayout1.xml", LAYOUT)
        _wz(z, "ppt/slideLayouts/_rels/slideLayout1.xml.rels", LAYOUT_RELS)
        _wz(z, "ppt/theme/theme1.xml", THEME)
        _wz(z, "docProps/core.xml",
                   CORE_PROPS.format(title=esc(spec.get("deck_title", ""))))
        _wz(z, "docProps/app.xml",
                   APP_PROPS.format(size=size_key, n=n))
        for i, slide in enumerate(slides):
            fig = slide.get("figure") or {}
            img_ok = False
            img_path = None
            img_ext = "png"
            if fig.get("path"):
                p = Path(fig["path"])
                ext = p.suffix.lower().lstrip(".") or "png"
                if p.exists() and ext in RASTER_EXTS:
                    img_ok = True
                    img_path = p
                    img_ext = ext
                    fig["rel_id"] = "rId2"
            _wz(z, f"ppt/slides/slide{i + 1}.xml",
                       build_slide_xml(slide, sw_in, sh_in, font, i + 1,
                                       tmpl.get("footer", "")))
            img_rel = ""
            if img_ok:
                img_rel = ('<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image" Target="../media/image{i}.{ext}"/>'
                           .format(i=i + 1, ext=img_ext))
            srel = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                    '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                    '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideLayout" Target="../slideLayouts/slideLayout1.xml"/>'
                    + img_rel +
                    '<Relationship Id="rId3" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/notesSlide" Target="../notesSlides/notesSlide{i}.xml"/>'.format(i=i + 1)
                    + '</Relationships>')
            _wz(z, f"ppt/slides/_rels/slide{i + 1}.xml.rels", srel)
            _wz(z, f"ppt/notesSlides/notesSlide{i + 1}.xml",
                       build_notes_xml(slide, font))
            _wz(z, f"ppt/notesSlides/_rels/notesSlide{i + 1}.xml.rels",
                       ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slide" Target="../slides/slide{i}.xml"/></Relationships>'.format(i=i + 1)))
            if img_ok:
                z.write(str(img_path), f"ppt/media/image{i + 1}.{img_ext}")


def evidence_map(spec):
    slides = []
    for i, s in enumerate(spec.get("slides", [])):
        items = []
        if s.get("claim"):
            items.append({"kind": "claim", "text": s["claim"],
                          "evidence": s.get("evidence", ""),
                          "source": s.get("source", "")})
        for b in (s.get("bullets") or []):
            items.append({"kind": "bullet", "text": b.get("text", ""),
                          "figure_ref": b.get("figure_ref", ""),
                          "source": b.get("source", s.get("source", ""))})
        fig = s.get("figure") or {}
        if fig:
            items.append({"kind": "figure", "ref": fig.get("ref", ""),
                          "caption": fig.get("caption", ""),
                          "source": fig.get("source", s.get("source", ""))})
        slides.append({"slide": i + 1, "title": s.get("title", ""),
                       "kind": s.get("kind", "content"),
                       "evidence": s.get("evidence", ""),
                       "notes": s.get("notes", ""),
                       "source": s.get("source", ""),
                       "items": items})
    # reverse index: source -> slide numbers
    idx = {}
    for sl in slides:
        for it in sl["items"]:
            if it.get("source"):
                idx.setdefault(it["source"], []).append(sl["slide"])
    return {"goal": spec.get("goal", ""),
            "audience": spec.get("audience", ""),
            "time_min": spec.get("time_min"),
            "qna": spec.get("qna", []),
            "slides": slides, "source_index": idx}


def validate_spec(spec):
    warns = []
    slides = spec.get("slides", [])
    if not slides:
        warns.append("deck has no slides")
    kinds = {"title", "section", "content", "figure", "conclusion", "backup"}
    for i, s in enumerate(slides):
        if s.get("kind", "content") not in kinds:
            warns.append(f"slide[{i}] unknown kind '{s.get('kind')}'")
        if not s.get("title"):
            warns.append(f"slide[{i}] missing title")
        if not s.get("source"):
            warns.append(f"slide[{i}] '{s.get('title', '')}' missing source")
        if s.get("kind") in ("content", "conclusion") and not s.get("bullets"):
            warns.append(f"slide[{i}] '{s.get('title', '')}' has no bullets/claim")
        if s.get("kind") == "figure":
            fig = s.get("figure") or {}
            if not fig.get("ref"):
                warns.append(f"slide[{i}] figure slide '{s.get('title', '')}' "
                             "has no figure.ref")
            path = fig.get("path")
            if path and not Path(path).exists():
                warns.append(f"slide[{i}] figure path not found: {path}")
            elif path:
                ext = Path(path).suffix.lower().lstrip(".") or "png"
                if ext not in RASTER_EXTS:
                    warns.append(f"slide[{i}] figure format '.{ext}' unsupported "
                                 f"(use png/jpg/jpeg/gif/bmp): {path}")
            else:
                warns.append(f"slide[{i}] figure slide '{s.get('title', '')}' "
                             "has no image path (image not extracted?)")
        for b in (s.get("bullets") or []):
            if b.get("figure_ref") and not b.get("source"):
                warns.append(f"slide[{i}] bullet with figure_ref but no source")
            if len(b.get("text", "")) > 160:
                warns.append(f"slide[{i}] bullet too long ({len(b['text'])} chars, "
                             "likely overflows; split or shorten)")
        if len(s.get("title", "")) > 60:
            warns.append(f"slide[{i}] title too long ({len(s['title'])} chars, "
                         "may overflow the title box)")
        if s.get("evidence") and s["evidence"] not in EVIDENCE_VALUES:
            warns.append(f"slide[{i}] evidence '{s['evidence']}' not in "
                         f"{'/'.join(sorted(EVIDENCE_VALUES))}")
    # narrative line: require at least title + a result + a conclusion-ish
    if not any(s.get("kind") == "title" for s in slides):
        warns.append("missing a title slide (deck should open with the paper title)")
    if not any(s.get("kind") in ("content", "figure") for s in slides):
        warns.append("missing content/result slides")
    if not any(s.get("kind") == "conclusion" for s in slides):
        warns.append("missing a conclusion slide")
    max_slides = spec.get("max_slides")
    if max_slides and len(slides) > max_slides:
        warns.append(f"{len(slides)} slides exceed max_slides {max_slides}")
    # audience / duration / goal / Q&A (this task centers on these)
    if not spec.get("audience"):
        warns.append("missing 'audience' (listener prior/concerns drives "
                     "background and evidence depth)")
    if not spec.get("time_min"):
        warns.append("missing 'time_min' (talk duration drives slide count and depth)")
    if not spec.get("goal"):
        warns.append("missing 'goal' (report goal drives conclusion strength and emphasis)")
    if not spec.get("qna"):
        warns.append("missing 'qna' (anticipated questions + answer points)")
    else:
        for qi, q in enumerate(spec["qna"]):
            if not q.get("question"):
                warns.append(f"qna[{qi}] missing 'question'")
            if not q.get("answer_point"):
                warns.append(f"qna[{qi}] missing 'answer_point'")
            if not q.get("cite_slide"):
                warns.append(f"qna[{qi}] missing 'cite_slide'")
    if not any(s.get("evidence") for s in slides):
        warns.append("no slide marks evidence strength (use 'evidence': 强/中/弱)")
    return warns


def render_deck(pptx_path, out_dir, name):
    rec = {"pdf": None, "png": None}
    lo = shutil.which("libreoffice") or shutil.which("soffice")
    if lo:
        r = subprocess.run([lo, "--headless", "--convert-to", "pdf",
                            "--outdir", str(out_dir), str(pptx_path)],
                           capture_output=True, text=True, timeout=240)
        pdf = out_dir / f"{name}.pdf"
        if pdf.exists() and pdf.stat().st_size > 0:
            rec["pdf"] = {"renderer": "libreoffice", "bytes": pdf.stat().st_size}
            # first-page PNG preview via pdftoppm if present
            pp = shutil.which("pdftoppm")
            if pp:
                subprocess.run([pp, "-f", "1", "-l", "2", "-png", "-r", "90",
                                str(pdf), str(out_dir / "preview")],
                               capture_output=True, timeout=120)
                p0 = out_dir / "preview-1.png"
                if p0.exists():
                    rec["png"] = {"renderer": "pdftoppm", "bytes": p0.stat().st_size}
    return rec




def _inspect_template_pptx(path):
    """Read a template: size, theme fonts/colors, layouts + placeholder slots."""
    with zipfile.ZipFile(path) as z:
        names = set(z.namelist())
        pres = z.read("ppt/presentation.xml").decode("utf-8", "replace")
        m = re.search(r'<p:sldSz[^>]*cx="(\d+)"[^>]*cy="(\d+)"', pres)
        size = (int(m.group(1)), int(m.group(2))) if m else None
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
                mm = re.search(rf'<a:{tag}>\s*<a:srgbClr val="([0-9A-Fa-f]{{6}})"', th) \
                     or re.search(rf'<a:{tag}>\s*<a:sysClr[^>]*lastClr="([0-9A-Fa-f]{{6}})"', th)
                if mm:
                    colors[tag] = mm.group(1)
        layouts = []
        for lf in sorted([n for n in names if re.fullmatch(r"ppt/slideLayouts/slideLayout\d+\.xml", n)],
                         key=lambda n: int(re.search(r"slideLayout(\d+)", n).group(1))):
            xml = z.read(lf).decode("utf-8", "replace")
            nm = re.search(r'<p:cSld name="([^"]*)"', xml)
            phs = {}
            for sp in re.findall(r"<p:sp>(.*?)</p:sp>", xml, re.S):
                ph = re.search(r'<p:ph type="([^"]*)"(?: idx="(\d+)")?', sp)
                xf = re.search(r'<a:off x="(\d+)" y="(\d+)"/>\s*<a:ext cx="(\d+)" cy="(\d+)"', sp)
                if ph:
                    key = ph.group(1) + (f":{ph.group(2)}" if ph.group(2) else "")
                    phs[key] = ({"x": int(xf.group(1)) / EMU_PER_IN, "y": int(xf.group(2)) / EMU_PER_IN,
                                 "w": int(xf.group(3)) / EMU_PER_IN, "h": int(xf.group(4)) / EMU_PER_IN}
                                if xf else None)
            layouts.append({"file": lf, "name": nm.group(1) if nm else "", "placeholders": phs})
    return {"size": size, "fonts": fonts, "colors": colors, "layouts": layouts}


def _ph_find(phs, *prefixes):
    for pfx in prefixes:
        for k, v in phs.items():
            if k == pfx or k.startswith(pfx + ":"):
                return v
    return None


def _ph_key(phs, *prefixes):
    """Return (placeholder_key, position) for the first matching prefix."""
    for pfx in prefixes:
        for k, v in phs.items():
            if k == pfx or k.startswith(pfx + ":"):
                return k, v
    return None, None


def _pick_layout(layouts, kind):
    if not layouts:
        return None
    for l in layouts:
        phs = l["placeholders"]
        if kind == "title" and _ph_find(phs, "ctrTitle", "title"):
            return l
        if kind == "section" and _ph_find(phs, "title") and not _ph_find(phs, "body"):
            return l
        if kind in ("content", "figure", "conclusion", "backup") and \
                _ph_find(phs, "body") and _ph_find(phs, "title"):
            return l
    for l in layouts:
        if _ph_find(l["placeholders"], "body"):
            return l
    for l in layouts:
        if _ph_find(l["placeholders"], "title", "ctrTitle"):
            return l
    return layouts[0]


def _textbox_ph(name, ph_type, x, y, w, h, paras, anchor="t"):
    body = "".join(
        f'<a:p><a:pPr marL="0" indent="0" algn="{pa.get("align", "l")}">'
        f'{"<a:buNone/>" if not pa.get("bullet") else _bullet_props(pa.get("level", 0))}'
        f'</a:pPr>{"".join(_run(**r) for r in pa["runs"])}</a:p>' for pa in paras)
    ph_el = f'<p:ph type="{ph_type}"/>' if ph_type else ""
    return (f'<p:sp><p:nvSpPr><p:cNvPr id="{_next_id()}" name="{esc(name)}"/>'
            f'<p:cNvSpPr txBox="1"/><p:nvPr>{ph_el}</p:nvPr></p:nvSpPr>'
            f'<p:spPr><a:xfrm><a:off x="{_emu(x)}" y="{_emu(y)}"/>'
            f'<a:ext cx="{_emu(w)}" cy="{_emu(h)}"/></a:xfrm>'
            f'<a:prstGeom prst="rect"><a:avLst/></a:prstGeom>'
            f'<a:noFill/></p:spPr>'
            f'<p:txBody><a:bodyPr wrap="square" anchor="{anchor}"/>'
            f'<a:lstStyle/>{body}</p:txBody></p:sp>')


def _build_slide_template(slide, layout, sw_in, sh_in, idx, title_font, body_font,
                          title_color, body_color, accent_color, footer=""):
    _reset_id()
    shapes = []
    kind = slide.get("kind", "content")
    title = slide.get("title", "")
    phs = (layout or {}).get("placeholders", {})

    def _slot(prefixes, default):
        key, pos = _ph_key(phs, *prefixes)
        return (key.split(":")[0] if key else None,
                pos if pos else default)

    tph, tpos = _slot(("title", "ctrTitle"),
                      {"x": 0.5, "y": 0.35, "w": sw_in - 1.0, "h": 0.9})
    bph, bpos = _slot(("body", "subTitle"),
                      {"x": 0.6, "y": 1.5, "w": sw_in - 1.2, "h": sh_in - 2.0})

    fig = slide.get("figure") or {}
    fig_ok = kind == "figure" and bool(fig.get("rel_id"))
    if fig_ok:
        fx = bpos["x"] + bpos["w"] * 0.55
        fw = bpos["w"] * 0.42 - 0.1
        text_w = fx - bpos["x"] - 0.3
    else:
        fx = fw = 0.0
        text_w = bpos["w"]

    if kind == "title":
        shapes.append(_textbox_ph("Title", tph, tpos["x"], tpos["y"], tpos["w"], 1.6,
                                  [{"align": "c", "runs": [
                                      dict(text=title, bold=True, size_pt=40,
                                           color=title_color, font=title_font)]}]))
        if slide.get("subtitle"):
            sph, spos = _slot(("subTitle",), bpos)
            shapes.append(_textbox_ph("Subtitle", sph, spos["x"], spos["y"], spos["w"], 1.0,
                                      [{"align": "c", "runs": [
                                          dict(text=slide["subtitle"], size_pt=22,
                                               color=body_color, font=body_font)]}]))
    elif kind == "section":
        shapes.append(_textbox_ph("Section", tph, tpos["x"], tpos["y"], tpos["w"], 1.4,
                                  [{"align": "c", "runs": [
                                      dict(text=title, bold=True, size_pt=34,
                                           color=title_color, font=title_font)]}]))
    else:
        title_text = ("备用 · " + title) if kind == "backup" else title
        runs = [dict(text=title_text, bold=True, size_pt=26,
                     color=title_color, font=title_font)]
        if slide.get("evidence"):
            runs.append(dict(text=f"　[证据：{slide['evidence']}]", size_pt=14,
                             color="888888", font=body_font))
        shapes.append(_textbox_ph("Title", tph, tpos["x"], tpos["y"], tpos["w"], 0.9,
                                  [{"runs": runs}]))
        cy = bpos["y"]
        if slide.get("claim"):
            shapes.append(_textbox("Claim", bpos["x"], cy, text_w, 0.7,
                                   [{"runs": [dict(text=slide["claim"], bold=True,
                                                   size_pt=18, color=accent_color,
                                                   font=body_font)]}]))
            cy += 0.85
        paras = []
        for b in (slide.get("bullets") or []):
            r = [dict(text=b.get("text", ""), size_pt=17, color=body_color, font=body_font)]
            if b.get("emph"):
                r[0]["bold"] = True
            paras.append({"align": "l", "bullet": True,
                          "level": b.get("level", 0), "runs": r})
        if paras:
            shapes.append(_textbox_ph("Body", bph, bpos["x"], cy, text_w,
                                      sh_in - cy - 0.5, paras))
        if fig_ok:
            fh = sh_in - bpos["y"] - 0.6
            shapes.append(_picture("Figure", fx, bpos["y"], fw, fh, fig["rel_id"]))
            if fig.get("caption"):
                shapes.append(_textbox("FigureCaption", fx, bpos["y"] + fh + 0.05, fw, 0.6,
                                       [{"runs": [dict(text=fig["caption"], size_pt=13,
                                                       color="555555", font=body_font)]}]))
    if kind not in ("title", "section"):
        if footer:
            shapes.append(_textbox("Footer", 0.5, sh_in - 0.42, sw_in - 1.6, 0.35,
                                   [{"runs": [dict(text=footer, size_pt=10,
                                                   color="7F7F7F", font=body_font)]}]))
        shapes.append(_textbox("PageNumber", sw_in - 1.1, sh_in - 0.42, 0.6, 0.35,
                               [{"align": "r", "runs": [dict(text=str(idx), size_pt=10,
                                                             color="7F7F7F", font=body_font)]}]))
    return ('<p:sld xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
            'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
            'xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main">'
            '<p:cSld><p:spTree><p:nvGrpSpPr><p:cNvPr id="1" name=""/>'
            '<p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr><p:grpSpPr/>'
            + "".join(shapes) + '</p:spTree></p:cSld></p:sld>')


def write_pptx_from_template(spec, template_path, out_path):
    prof = _inspect_template_pptx(template_path)
    with zipfile.ZipFile(template_path) as zt:
        tpl_names = set(zt.namelist())
        tpl_data = {n: zt.read(n) for n in tpl_names}
    slides = spec.get("slides", [])
    n = len(slides)
    tmpl = spec.get("template") or {}
    footer = tmpl.get("footer", "")
    size = prof["size"]
    sw_in, sh_in = (size[0] / EMU_PER_IN, size[1] / EMU_PER_IN) if size else SIZES["16:9"]
    fonts, colors = prof["fonts"], prof["colors"]
    title_font = (fonts.get("majorFont") or {}).get("latin") or FONT_DEFAULT
    body_font = (fonts.get("minorFont") or {}).get("latin") or FONT_DEFAULT
    title_color = colors.get("accent1") or colors.get("dk1") or "1F4E79"
    body_color = colors.get("dk1") or "1F1F1F"
    accent_color = colors.get("accent2") or "C00000"
    layouts = prof["layouts"]

    ct = tpl_data.get("[Content_Types].xml", b"").decode("utf-8", "replace")
    slide_ov = "".join(f'<Override PartName="/ppt/slides/slide{i + 1}.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.slide+xml"/>' for i in range(n))
    notes_ov = "".join(f'<Override PartName="/ppt/notesSlides/notesSlide{i + 1}.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.notesSlide+xml"/>' for i in range(n))
    ct = ct.replace("</Types>", slide_ov + notes_ov + "</Types>")

    pres = tpl_data.get("ppt/presentation.xml", b"").decode("utf-8", "replace")
    sld_ids = "".join(f'<p:sldId id="{256 + i}" r:id="rId{900 + i}"/>' for i in range(n))
    if re.search(r"<p:sldIdLst(?:>.*?</p:sldIdLst>|/>)", pres, re.S):
        pres = re.sub(r"<p:sldIdLst(?:>.*?</p:sldIdLst>|/>)",
                      f"<p:sldIdLst>{sld_ids}</p:sldIdLst>", pres, flags=re.S)
    else:
        pres = pres.replace("</p:presentation>", f"<p:sldIdLst>{sld_ids}</p:sldIdLst></p:presentation>")

    prel = tpl_data.get("ppt/_rels/presentation.xml.rels", b"").decode("utf-8", "replace")
    slide_rels = "".join(f'<Relationship Id="rId{900 + i}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slide" Target="slides/slide{i + 1}.xml"/>' for i in range(n))
    prel = prel.replace("</Relationships>", slide_rels + "</Relationships>")

    core = CORE_PROPS.format(title=esc(spec.get("deck_title", "")))
    app = APP_PROPS.format(size=("16:9" if sh_in < sw_in else "4:3"), n=n)

    with zipfile.ZipFile(out_path, "w", zipfile.ZIP_DEFLATED) as z:
        for name in sorted(tpl_names):
            if name in ("[Content_Types].xml", "ppt/presentation.xml", "ppt/_rels/presentation.xml.rels"):
                continue
            if re.fullmatch(r"ppt/slides/slide\d+\.xml", name):
                continue
            if re.fullmatch(r"ppt/slides/_rels/slide\d+\.xml\.rels", name):
                continue
            if name.startswith("ppt/notesSlides/"):
                continue
            if name in ("docProps/core.xml", "docProps/app.xml"):
                continue
            _wz(z, name, tpl_data[name])
        _wz(z, "[Content_Types].xml", ct)
        _wz(z, "ppt/presentation.xml", pres)
        _wz(z, "ppt/_rels/presentation.xml.rels", prel)
        _wz(z, "docProps/core.xml", core)
        _wz(z, "docProps/app.xml", app)
        for i, slide in enumerate(slides):
            layout = _pick_layout(layouts, slide.get("kind", "content"))
            fig = slide.get("figure") or {}
            img_ok = False
            img_path = None
            img_ext = "png"
            if fig.get("path"):
                p = Path(fig["path"])
                ext = p.suffix.lower().lstrip(".") or "png"
                if p.exists() and ext in RASTER_EXTS:
                    img_ok = True
                    img_path = p
                    img_ext = ext
                    fig["rel_id"] = "rId2"
            _wz(z, f"ppt/slides/slide{i + 1}.xml",
                _build_slide_template(slide, layout, sw_in, sh_in, i + 1,
                                      title_font, body_font, title_color,
                                      body_color, accent_color, footer))
            layout_target = ("../" + layout["file"].replace("ppt/", "")
                             if layout else "../slideLayouts/slideLayout1.xml")
            img_rel = (f'<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image" Target="../media/fig{i + 1}.{img_ext}"/>'
                       if img_ok else "")
            srel = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                    '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                    f'<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideLayout" Target="{layout_target}"/>'
                    + img_rel +
                    f'<Relationship Id="rId3" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/notesSlide" Target="../notesSlides/notesSlide{i + 1}.xml"/>'
                    '</Relationships>')
            _wz(z, f"ppt/slides/_rels/slide{i + 1}.xml.rels", srel)
            if img_ok:
                _wz(z, f"ppt/media/fig{i + 1}.{img_ext}", img_path.read_bytes())
            _wz(z, f"ppt/notesSlides/notesSlide{i + 1}.xml", build_notes_xml(slide, body_font))
            _wz(z, f"ppt/notesSlides/_rels/notesSlide{i + 1}.xml.rels",
                ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                 '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                 f'<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slide" Target="../slides/slide{i + 1}.xml"/></Relationships>'))



def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("spec", help="deck spec JSON")
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--name", default="deck")
    ap.add_argument("--template", default=None,
                    help="apply a template .pptx (its master/layout/theme are inherited)")
    args = ap.parse_args()
    try:
        spec = json.loads(Path(args.spec).read_text())
    except Exception as e:
        print(json.dumps({"status": "error", "error": f"bad spec: {e}"}))
        sys.exit(2)
    warns = validate_spec(spec)
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    pptx_path = out_dir / f"{args.name}.pptx"
    if args.template:
        write_pptx_from_template(spec, args.template, pptx_path)
    else:
        write_pptx(spec, pptx_path)
    ev = evidence_map(spec)
    (out_dir / f"{args.name}.spec.json").write_text(
        json.dumps(spec, ensure_ascii=False, indent=2))
    (out_dir / f"{args.name}.evidence-map.json").write_text(
        json.dumps(ev, ensure_ascii=False, indent=2))
    render = render_deck(pptx_path, out_dir, args.name)
    change_record = spec.get("change_record", [])
    deck_version = spec.get("version", 1)
    (out_dir / f"{args.name}.change-log.json").write_text(
        json.dumps({"version": deck_version, "change_record": change_record},
                   ensure_ascii=False, indent=2))
    manifest = {"case_id": spec.get("case_id"),
                "goal": spec.get("goal", ""),
                "audience": spec.get("audience", ""),
                "time_min": spec.get("time_min"),
                "qna_count": len(spec.get("qna", [])),
                "slides": len(spec.get("slides", [])),
                "template": spec.get("template") or {},
                "deck_version": deck_version,
                "change_record": change_record,
                "validation_warnings": warns,
                "render": render,
                "version": "academic-talk/1.0",
                "pptx_bytes": pptx_path.stat().st_size}
    (out_dir / f"{args.name}.manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2))
    print(json.dumps(manifest, ensure_ascii=False))


if __name__ == "__main__":
    main()
