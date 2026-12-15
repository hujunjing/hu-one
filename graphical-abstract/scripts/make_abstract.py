#!/usr/bin/env python3
"""Build an editable, traceable Graphical Abstract from a JSON spec.

Reads a spec (single-page 问题->方法->结果->结论 layout: panels with key points,
entities with kind/value encoding, typed edges, legend + colorbar) and renders a
layered editable SVG + 300-dpi PNG + vector PDF, plus spec.json / data-map.json
(glyph <-> source + encoding) and manifest.json (validation + export checks).

No third-party dependencies to build the SVG. PNG/PDF export uses the first
available renderer (cairosvg -> rsvg-convert -> inkscape -> chromium ->
libreoffice -> ImageMagick) with a matplotlib fallback.
"""
import argparse
import json
import math
import shutil
import subprocess
import sys
import xml.sax.saxutils as sax
from pathlib import Path

PX_PER_MM = 96.0 / 25.4
DEFAULT_FONT = "Noto Sans CJK SC, DejaVu Sans, sans-serif"

# data-encoding palettes (direction 3: color-vision + grayscale safety)
PALETTES = {
    "sequential":       ("#fff5f0", "#cb181d"),  # red heat
    "colorblind_safe":  ("#f7fbff", "#08519c"),  # blue sequential (safe)
    "grayscale":        ("#ffffff", "#252525"),  # grayscale-print safe
}

# entity kind -> default shape + colors + special flag
KIND_STYLE = {
    "molecule": {"shape": "circle",       "fill": "#d6e9f8", "stroke": "#1f6fb2"},
    "cell":     {"shape": "ellipse",      "fill": "#e3f3e0", "stroke": "#2e7d32"},
    "tissue":   {"shape": "rounded_rect", "fill": "#fde8d7", "stroke": "#c05621"},
    "material": {"shape": "rect",         "fill": "#eadcf2", "stroke": "#6a3d9a"},
    "device":   {"shape": "rect",         "fill": "#f2f2f2", "stroke": "#444444",
                 "double": True},
    "sample":   {"shape": "rounded_rect", "fill": "#fdf6d8", "stroke": "#8a6d1a"},
}

EDGE_STYLES = {
    "leads_to":   dict(arrow=True,  bar=False, color="#333333"),
    "causal":     dict(arrow=True,  bar=False, color="#333333"),
    "flow":       dict(arrow=True,  bar=False, color="#1f6fb2"),
    "inhibits":   dict(arrow=False, bar=True,  color="#c0392b"),
    "undirected": dict(arrow=False, bar=False, color="#666666"),
    "temporal":   dict(arrow=True,  bar=False, color="#333333", dash="4,3"),
}

PANEL_PHASES = ("question", "method", "result", "conclusion")
PANEL_TITLES = {"question": "研究问题", "method": "方法", "result": "结果",
                "conclusion": "结论"}


def which(name):
    return shutil.which(name)


def esc(t):
    return sax.escape(str(t), {'"': "&quot;"})


def mm(v):
    return float(v) * PX_PER_MM


def pt(v):
    return float(v) * 96.0 / 72.0


def _lerp_color(c1, c2, t):
    t = max(0.0, min(1.0, t))
    a = tuple(int(c1[i:i + 2], 16) for i in (1, 3, 5))
    b = tuple(int(c2[i:i + 2], 16) for i in (1, 3, 5))
    rgb = tuple(round(a[i] + (b[i] - a[i]) * t) for i in range(3))
    return f"#{rgb[0]:02x}{rgb[1]:02x}{rgb[2]:02x}"


def rect_boundary(cx, cy, hw, hh, dx, dy):
    if abs(dx) < 1e-9 and abs(dy) < 1e-9:
        return cx, cy
    tx = hw / abs(dx) if abs(dx) > 1e-9 else math.inf
    ty = hh / abs(dy) if abs(dy) > 1e-9 else math.inf
    t = min(tx, ty)
    return cx + dx * t, cy + dy * t


def _palette_low_high(spec):
    enc = spec.get("encoding") or {}
    pal = enc.get("palette", "colorblind_safe")
    return PALETTES.get(pal, PALETTES["colorblind_safe"])


def _entity_style(e):
    kind = e.get("kind", "sample")
    st = KIND_STYLE.get(kind, KIND_STYLE["sample"])
    shape = e.get("shape", st["shape"])
    fill = e.get("fill", st["fill"])
    stroke = e.get("stroke", st["stroke"])
    return shape, fill, stroke, st.get("double", False)


def auto_layout_panels(spec):
    """Arrange panels left->right in reading order (by 'order')."""
    panels = spec.get("panels", [])
    if not panels:
        return
    ordered = sorted(panels, key=lambda p: p.get("order", 1e9))
    page_w = spec.get("page", {}).get("width_mm", 174)
    margin = 3.0
    gap = 3.0
    n = len(ordered)
    total_gap = gap * (n - 1)
    w = (page_w - 2 * margin - total_gap) / n
    h = spec.get("page", {}).get("height_mm", 110) - 2 * margin - 8.0
    x = margin
    for p in ordered:
        p["x_mm"] = round(p.get("x_mm", x), 2)
        p["y_mm"] = round(p.get("y_mm", margin + 8.0), 2)
        p["w_mm"] = round(p.get("w_mm", w), 2)
        p["h_mm"] = round(p.get("h_mm", h), 2)
        x += w + gap


def auto_layout_entities(spec):
    """Place panel members in a row below the panel title + key points."""
    panels = spec.get("panels", [])
    ents = {e["id"]: e for e in spec.get("entities", [])}
    for p in panels:
        members = [ents[m] for m in (p.get("members") or []) if m in ents]
        unplaced = [m for m in members if m.get("x_mm") is None]
        if not unplaced:
            continue
        px, py = p.get("x_mm", 0), p.get("y_mm", 0)
        pw, ph = p.get("w_mm", 40), p.get("h_mm", 30)
        # interior below the title/points block
        interior_y = py + 14.0
        interior_h = ph - 16.0
        n = len(unplaced)
        cw = pw / max(n, 1)
        for i, e in enumerate(unplaced):
            w = e.get("w_mm", 14)
            h = e.get("h_mm", 9)
            cx = px + cw * (i + 0.5)
            e["x_mm"] = round(cx - w / 2, 2)
            e["y_mm"] = round(interior_y + (interior_h - h) / 2, 2)


def _finite(v):
    return isinstance(v, (int, float)) and math.isfinite(v)


def normalize_spec(spec):
    spec.setdefault("page", {})
    # sanitize non-finite values so they never flow into JSON or the figure
    for e in spec.get("entities", []):
        if "value" in e and not _finite(e.get("value")):
            e["value"] = None
    for ed in spec.get("edges", []):
        if "value" in ed and not _finite(ed.get("value")):
            ed["value"] = None
    spec["page"].setdefault("width_mm", 174)
    spec["page"].setdefault("height_mm", 110)
    spec["page"].setdefault("dpi", 300)
    # data encoding: value -> node size (scale before layout)
    for e in spec.get("entities", []):
        val = e.get("value")
        ss = e.get("size_scale")
        if isinstance(val, (int, float)) and isinstance(ss, dict) \
                and "min" in ss and "max" in ss:
            span = (ss["max"] - ss["min"]) or 1.0
            t = (val - ss["min"]) / span
            lo = ss.get("min_scale", 0.7)
            hi = ss.get("max_scale", 1.5)
            f = lo + t * (hi - lo)
            e["w_mm"] = round(e.get("w_mm", 14) * f, 2)
            e["h_mm"] = round(e.get("h_mm", 9) * f, 2)
    auto_layout_panels(spec)
    auto_layout_entities(spec)
    # fill remaining unplaced entities left->right at the page bottom
    ents = spec.get("entities", [])
    unplaced = [e for e in ents if e.get("x_mm") is None or e.get("y_mm") is None]
    if unplaced:
        W = spec["page"]["width_mm"]
        H = spec["page"]["height_mm"]
        n = len(unplaced)
        cw = W / max(n, 1)
        y = H - 16.0
        for i, e in enumerate(unplaced):
            w = e.get("w_mm", 14)
            h = e.get("h_mm", 9)
            e["x_mm"] = round(cw * (i + 0.5) - w / 2, 2)
            e["y_mm"] = round(y, 2)


def build_svg(spec):
    page = spec.get("page", {})
    W_mm = page.get("width_mm", 174)
    H_mm = page.get("height_mm", 110)
    W, H = mm(W_mm), mm(H_mm)
    font = page.get("font_family", DEFAULT_FONT)
    base = pt(page.get("base_font_pt", 8))
    enc = spec.get("encoding") or {}
    pal_low, pal_high = _palette_low_high(spec)
    panels = spec.get("panels", [])
    ents = spec.get("entities", [])
    ents_by_id = {e["id"]: e for e in ents}
    edges = spec.get("edges", [])
    legend = spec.get("legend")
    parts = []
    A = parts.append

    A('<?xml version="1.0" encoding="UTF-8"?>')
    A(f'<svg xmlns="http://www.w3.org/2000/svg" width="{W_mm}mm" height="{H_mm}mm" '
      f'viewBox="0 0 {W:.1f} {H:.1f}" font-family="{esc(font)}">')
    A(f'  <metadata>{esc(json.dumps({"case_id": spec.get("case_id"),
                                     "palette": enc.get("palette", "colorblind_safe"),
                                     "note": spec.get("notes", "")},
                                    ensure_ascii=False))}</metadata>')
    A('  <style>')
    A(f'    text {{ font-size:{base:.1f}px; font-family:{font}; }}')
    A(f'    .edge-label {{ font-size:{base * 0.82:.1f}px; }}')
    A('  </style>')

    # main title
    if spec.get("title") or page.get("title"):
        title = spec.get("title") or page.get("title")
        A(f'  <g id="layer-title"><text x="{mm(W_mm/2):.1f}" y="{mm(5):.1f}" '
          f'text-anchor="middle" font-size="{base*1.5:.1f}" font-weight="bold" '
          f'fill="#111">{esc(title)}</text></g>')
        if spec.get("subtitle"):
            A(f'  <g id="layer-subtitle"><text x="{mm(W_mm/2):.1f}" y="{mm(9):.1f}" '
              f'text-anchor="middle" font-size="{base*0.9:.1f}" fill="#555">'
              f'{esc(spec["subtitle"])}</text></g>')

    # panels (question -> method -> result -> conclusion)
    A('  <g id="layer-panels">')
    for p in panels:
        x0, y0 = mm(p.get("x_mm", 0)), mm(p.get("y_mm", 0))
        w, h = mm(p.get("w_mm", 40)), mm(p.get("h_mm", 30))
        src = esc(p.get("source", ""))
        pkind = p.get("kind", "panel")
        plabel = p.get("label") or PANEL_TITLES.get(pkind) \
            or p.get("title", p.get("id", ""))
        order = p.get("order", "")
        focus = bool(p.get("focus"))
        pfill = "#fff9f2" if focus else "#fbfbf7"
        pstroke = "#c0392b" if focus else "#555"
        psw = 2 if focus else 1
        A(f'    <rect x="{x0:.1f}" y="{y0:.1f}" width="{w:.1f}" height="{h:.1f}" '
          f'rx="{mm(2):.1f}" fill="{pfill}" stroke="{pstroke}" stroke-width="{psw}" '
          f'data-source="{src}" data-panel="{esc(pkind)}" data-order="{esc(str(order))}" '
          f'data-focus="{str(focus).lower()}"/>')
        # reading-order badge (① ② ③ ④ …)
        badge_r = mm(3.2)
        bx, by = x0 + badge_r + 2, y0 + badge_r + 2
        A(f'    <circle cx="{bx:.1f}" cy="{by:.1f}" r="{badge_r:.1f}" '
          f'fill="{pstroke}" data-source="{src}"/>')
        A(f'    <text x="{bx:.1f}" y="{by + base*0.32:.1f}" text-anchor="middle" '
          f'dominant-baseline="middle" font-size="{base*0.72:.1f}" '
          f'font-weight="bold" fill="#fff" data-source="{src}">{esc(str(order))}</text>')
        A(f'    <text x="{x0 + badge_r*2 + 6:.1f}" y="{y0 + base + 2:.1f}" '
          f'font-size="{base*0.95:.1f}" font-weight="bold" fill="#333" '
          f'data-source="{src}">{esc(plabel)}</text>')
        ty = y0 + base * 2 + 4.0
        for ptxt in (p.get("points") or []):
            A(f'    <text x="{x0 + 4:.1f}" y="{ty:.1f}" '
              f'font-size="{base*0.75:.1f}" fill="#444" data-source="{src}">'
              f'• {esc(ptxt)}</text>')
            ty += base * 1.15
    # optional inter-panel reading-flow arrows
    if page.get("reading_flow") and len(panels) > 1:
        ordered = sorted(panels, key=lambda p: p.get("order", 1e9))
        for i in range(len(ordered) - 1):
            a, b = ordered[i], ordered[i + 1]
            ax = mm(a.get("x_mm", 0)) + mm(a.get("w_mm", 40))
            ay = mm(a.get("y_mm", 0)) + mm(a.get("h_mm", 30)) / 2
            bx = mm(b.get("x_mm", 0))
            by = mm(b.get("y_mm", 0)) + mm(b.get("h_mm", 30)) / 2
            A(f'    <line x1="{ax + 1:.1f}" y1="{ay:.1f}" x2="{bx - 1:.1f}" '
              f'y2="{by:.1f}" stroke="#999" stroke-width="1" stroke-dasharray="3,3"/>')
            A(f'    <polygon points="{bx-1:.1f},{by:.1f} {bx-4:.1f},{by-2.5:.1f} '
              f'{bx-4:.1f},{by+2.5:.1f}" fill="#999"/>')
    A('  </g>')

    # edges (under entities)
    A('  <g id="layer-edges">')
    for ed in edges:
        a, b = ents_by_id.get(ed.get("from")), ents_by_id.get(ed.get("to"))
        if not a or not b:
            continue
        sty = EDGE_STYLES.get(ed.get("type", "undirected"),
                              EDGE_STYLES["undirected"])
        color = ed.get("color", sty.get("color", "#666666"))
        dash = ed.get("dash", sty.get("dash"))
        sw = ed.get("stroke_width", 1.6)
        val = ed.get("value")
        ws = ed.get("width_scale")
        if isinstance(val, (int, float)) and isinstance(ws, dict) \
                and "min" in ws and "max" in ws:
            span = (ws["max"] - ws["min"]) or 1.0
            t = (val - ws["min"]) / span
            sw = round(ws.get("min_w", 0.6)
                       + t * (ws.get("max_w", 3.0) - ws.get("min_w", 0.6)), 2)
        ax = mm(a.get("x_mm")) + mm(a.get("w_mm", 14)) / 2
        ay = mm(a.get("y_mm")) + mm(a.get("h_mm", 9)) / 2
        bx = mm(b.get("x_mm")) + mm(b.get("w_mm", 14)) / 2
        by = mm(b.get("y_mm")) + mm(b.get("h_mm", 9)) / 2
        dx, dy = bx - ax, by - ay
        n = math.hypot(dx, dy) or 1.0
        ux, uy = dx / n, dy / n
        bh = mm(b.get("h_mm", 9)) / 2
        bw = mm(b.get("w_mm", 14)) / 2
        tx, ty = rect_boundary(bx, by, bw, bh, ux, uy)
        ah = mm(a.get("h_mm", 9)) / 2
        aw = mm(a.get("w_mm", 14)) / 2
        sx, sy = rect_boundary(ax, ay, aw, ah, -ux, -uy)
        dashattr = f' stroke-dasharray="{esc(dash)}"' if dash else ""
        src = esc(ed.get("source", ""))
        A(f'    <line x1="{sx:.1f}" y1="{sy:.1f}" x2="{tx:.1f}" y2="{ty:.1f}" '
          f'stroke="{esc(color)}" stroke-width="{sw}"{dashattr} '
          f'data-source="{src}" data-type="{esc(ed.get("type", ""))}"/>')
        if sty.get("arrow"):
            px, py = tx - ux * 7, ty - uy * 7
            A(f'    <polygon points="{tx:.1f},{ty:.1f} {px - uy*3.2 - ux*7:.1f},'
              f'{py + ux*3.2 - uy*7:.1f} {px + uy*3.2 - ux*7:.1f},'
              f'{py - ux*3.2 - uy*7:.1f}" fill="{esc(color)}" data-source="{src}"/>')
        elif sty.get("bar"):
            A(f'    <line x1="{tx - uy*4:.1f}" y1="{ty + ux*4:.1f}" '
              f'x2="{tx + uy*4:.1f}" y2="{ty - ux*4:.1f}" stroke="{esc(color)}" '
              f'stroke-width="2" data-source="{src}"/>')
        if ed.get("label"):
            mx, my = (sx + tx) / 2, (sy + ty) / 2
            A(f'    <text x="{mx:.1f}" y="{my - 2:.1f}" class="edge-label" '
              f'text-anchor="middle" fill="#333" data-source="{src}">'
              f'{esc(ed["label"])}</text>')
    A('  </g>')

    # entities
    A('  <g id="layer-entities">')
    for e in ents:
        x, y = mm(e.get("x_mm")), mm(e.get("y_mm"))
        w, h = mm(e.get("w_mm", 14)), mm(e.get("h_mm", 9))
        shape, fill, stroke, double = _entity_style(e)
        src = esc(e.get("source", ""))
        kind = e.get("kind", "sample")
        # data encoding: value -> fill color via color scale (or palette)
        val = e.get("value")
        cs = e.get("color_scale")
        if isinstance(val, (int, float)):
            if isinstance(cs, dict) and "min" in cs and "max" in cs:
                span = (cs["max"] - cs["min"]) or 1.0
                t = (val - cs["min"]) / span
                fill = _lerp_color(cs.get("low", pal_low), cs.get("high", pal_high), t)
        if shape == "circle":
            r = min(w, h) / 2
            A(f'    <circle cx="{x + w/2:.1f}" cy="{y + h/2:.1f}" r="{r:.1f}" '
              f'fill="{esc(fill)}" stroke="{esc(stroke)}" stroke-width="1.1" '
              f'data-source="{src}" data-kind="{esc(kind)}"/>')
        elif shape == "ellipse":
            A(f'    <ellipse cx="{x + w/2:.1f}" cy="{y + h/2:.1f}" rx="{w/2:.1f}" '
              f'ry="{h/2:.1f}" fill="{esc(fill)}" stroke="{esc(stroke)}" '
              f'stroke-width="1.1" data-source="{src}" data-kind="{esc(kind)}"/>')
        else:
            rx = mm(2.5) if shape == "rounded_rect" else 0
            A(f'    <rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" '
              f'rx="{rx:.1f}" fill="{esc(fill)}" stroke="{esc(stroke)}" '
              f'stroke-width="1.1" data-source="{src}" data-kind="{esc(kind)}"/>')
            if double:
                A(f'    <rect x="{x+2:.1f}" y="{y+2:.1f}" width="{w-4:.1f}" '
                  f'height="{h-4:.1f}" rx="{max(rx-1,0):.1f}" fill="none" '
                  f'stroke="{esc(stroke)}" stroke-width="0.6" data-source="{src}"/>')
        A(f'    <text x="{x + w/2:.1f}" y="{y + h/2 + base*0.32:.1f}" '
          f'text-anchor="middle" dominant-baseline="middle" data-source="{src}">'
          f'{esc(e.get("label", e["id"]))}</text>')
    A('  </g>')

    # legend (interaction types + colorbar)
    if legend:
        lx, ly = mm(legend.get("x_mm", 4)), mm(legend.get("y_mm", 4))
        items = legend.get("items", [])
        cb = legend.get("colorbar")
        n_cb = 1 if cb else 0
        lw = mm(legend.get("w_mm", 40))
        lh = mm(6 + 6.5 * len(items) + (10 if cb else 0))
        A('  <g id="layer-legend">')
        A(f'    <rect x="{lx:.1f}" y="{ly:.1f}" width="{lw:.1f}" height="{lh:.1f}" '
          f'fill="white" stroke="#bbb" stroke-width="0.6"/>')
        iy = ly + mm(4)
        for it in items:
            sty = EDGE_STYLES.get(it.get("type", "undirected"),
                                  EDGE_STYLES["undirected"])
            color = it.get("color", sty.get("color", "#666666"))
            dash = it.get("dash", sty.get("dash"))
            dashattr = f' stroke-dasharray="{esc(dash)}"' if dash else ""
            A(f'    <line x1="{lx + 3:.1f}" y1="{iy:.1f}" x2="{lx + 11:.1f}" '
              f'y2="{iy:.1f}" stroke="{esc(color)}" stroke-width="1.4"{dashattr}/>')
            if sty.get("arrow"):
                A(f'    <polygon points="{lx+11:.1f},{iy:.1f} {lx+8.5:.1f},{iy-2:.1f} '
                  f'{lx+8.5:.1f},{iy+2:.1f}" fill="{esc(color)}"/>')
            elif sty.get("bar"):
                A(f'    <line x1="{lx+11:.1f}" y1="{iy-2.2:.1f}" x2="{lx+11:.1f}" '
                  f'y2="{iy+2.2:.1f}" stroke="{esc(color)}" stroke-width="1.4"/>')
            A(f'    <text x="{lx + 14:.1f}" y="{iy + 2.5:.1f}" '
              f'font-size="{base*0.8:.1f}" fill="#333">{esc(it.get("label", ""))}</text>')
            iy += mm(6.5)
        if cb:
            lo = cb.get("low", pal_low)
            hi = cb.get("high", pal_high)
            lo_v = cb.get("min", 0)
            hi_v = cb.get("max", 1)
            unit = cb.get("unit", "")
            A(f'    <defs><linearGradient id="cbar" x1="0" y1="0" x2="1" y2="0">'
              f'<stop offset="0" stop-color="{esc(lo)}"/>'
              f'<stop offset="1" stop-color="{esc(hi)}"/>'
              f'</linearGradient></defs>')
            A(f'    <rect x="{lx + 3:.1f}" y="{iy + 2:.1f}" width="{mm(22):.1f}" '
              f'height="{mm(2.6):.1f}" fill="url(#cbar)" stroke="#999" '
              f'stroke-width="0.4"/>')
            A(f'    <text x="{lx + 3:.1f}" y="{iy - 1:.1f}" '
              f'font-size="{base*0.72:.1f}" fill="#555">{esc(cb.get("label", ""))}</text>')
            A(f'    <text x="{lx + 3:.1f}" y="{iy + 7:.1f}" '
              f'font-size="{base*0.68:.1f}" fill="#555">'
              f'{lo_v} {esc(unit)} → {hi_v} {esc(unit)}</text>')
            iy += mm(10)
        A('  </g>')

    # caption (figure note: what belongs in the caption, not on the figure)
    cap = spec.get("caption")
    if cap:
        caps = cap if isinstance(cap, list) else [cap]
        A('  <g id="layer-caption">')
        cy = mm(H_mm - 2)
        for c in caps:
            A(f'    <text x="{mm(3):.1f}" y="{cy:.1f}" '
              f'font-size="{base*0.72:.1f}" fill="#555" data-source="caption">'
              f'{esc(c)}</text>')
            cy -= base * 1.15
        A('  </g>')

    A('</svg>')
    return "\n".join(parts) + "\n"


def validate_spec(spec):
    warns = []
    panels = spec.get("panels", [])
    ents = spec.get("entities", [])
    edges = spec.get("edges", [])
    ids = [e.get("id") for e in ents]
    dup = {i for i in ids if i is not None and ids.count(i) > 1}
    if dup:
        warns.append(f"duplicate entity ids: {sorted(dup)}")
    idset = set(i for i in ids if i is not None)
    for i, ed in enumerate(edges):
        if ed.get("from") not in idset or ed.get("to") not in idset:
            warns.append(f"edge[{i}] references unknown entity "
                         f"'{ed.get('from')}' or '{ed.get('to')}'")
        if not ed.get("type"):
            warns.append(f"edge[{i}] missing 'type'")
        elif ed["type"] not in EDGE_STYLES:
            warns.append(f"edge[{i}] unknown type '{ed['type']}' "
                         "(will render as undirected)")
        if ed.get("from") == ed.get("to"):
            warns.append(f"edge[{i}] is a self-loop ('{ed.get('from')}')")
        if not ed.get("source"):
            warns.append(f"edge[{i}] missing 'source'")
        if "value" in ed and not _finite(ed.get("value")):
            warns.append(f"edge[{i}] has non-finite value (NaN/Inf; will be ignored)")
        if _finite(ed.get("value")) and not ed.get("width_scale"):
            warns.append(f"edge[{i}] has 'value' but no 'width_scale'")
    for i, e in enumerate(ents):
        if not e.get("label"):
            warns.append(f"entity[{i}] '{e.get('id')}' missing 'label'")
        if not e.get("source"):
            warns.append(f"entity[{i}] '{e.get('id')}' missing 'source'")
        if "value" in e and not _finite(e.get("value")):
            warns.append(f"entity[{i}] '{e.get('id')}' has non-finite value "
                         "(NaN/Inf; will be ignored)")
        if e.get("parent") and e["parent"] not in idset:
            warns.append(f"entity[{i}] '{e.get('id')}' parent '{e['parent']}' "
                         "is not an entity")
        if e.get("kind") not in KIND_STYLE:
            warns.append(f"entity[{i}] '{e.get('id')}' has unknown kind "
                         f"'{e.get('kind')}' (molecule/cell/tissue/material/device/sample)")
        if _finite(e.get("value")) and not e.get("color_scale"):
            warns.append(f"entity[{i}] '{e.get('id')}' has 'value' but no "
                         "'color_scale' (value won't encode into color)")
    # panels: reading order + members
    orders = [p.get("order") for p in panels if p.get("order") is not None]
    if orders and sorted(orders) != list(range(min(orders), min(orders) + len(orders))):
        warns.append(f"panel orders are not contiguous: {orders}")
    if len(set(orders)) != len(orders) and orders:
        warns.append(f"duplicate panel order values: {orders}")
    for i, p in enumerate(panels):
        if not p.get("title") and not p.get("label") and p.get("kind") not in PANEL_PHASES:
            warns.append(f"panel[{i}] '{p.get('id')}' missing title/label/kind")
        if p.get("kind") and p["kind"] not in PANEL_PHASES:
            warns.append(f"panel '{p.get('id')}' has unknown kind '{p['kind']}' "
                         "(question/method/result/conclusion)")
        for m in (p.get("members") or []):
            if m not in idset:
                warns.append(f"panel '{p.get('id')}' member '{m}' is not an entity")
    # four phases (question/method/result/conclusion) completeness
    pkinds = [p.get("kind") for p in panels if p.get("kind") in PANEL_PHASES]
    if panels and set(pkinds) != set(PANEL_PHASES):
        missing = [k for k in PANEL_PHASES if k not in pkinds]
        warns.append(f"missing panel phases: {missing} "
                     "(need question/method/result/conclusion)")
    # legend colorbar <-> entity color_scale consistency (direction 3)
    legend = spec.get("legend") or {}
    cb = legend.get("colorbar")
    pal_low, pal_high = _palette_low_high(spec)
    color_ents = [e for e in ents
                  if _finite(e.get("value"))
                  and isinstance(e.get("color_scale"), dict)]
    if color_ents:
        if not cb:
            warns.append(f"{len(color_ents)} entity value(s) use color_scale "
                         "but legend.colorbar is missing (color encoding "
                         "is not documented)")
        else:
            cb_low = cb.get("low", pal_low)
            cb_high = cb.get("high", pal_high)
            cb_min = cb.get("min", 0)
            cb_max = cb.get("max", 1)
            bad = []
            for e in color_ents:
                cs = e["color_scale"]
                if (cs.get("low", pal_low) != cb_low
                        or cs.get("high", pal_high) != cb_high
                        or cs.get("min") != cb_min or cs.get("max") != cb_max):
                    bad.append(e["id"])
            if bad:
                warns.append(f"legend.colorbar (min {cb_min}→max {cb_max}, "
                             f"{cb_low}→{cb_high}) does not match color_scale "
                             f"of {bad}")
    # color-vision / grayscale safety hint (direction 3)
    enc = spec.get("encoding") or {}
    pal = enc.get("palette", "colorblind_safe")
    if pal == "sequential":
        warns.append("encoding.palette 'sequential' (red) may not be "
                     "colorblind/grayscale safe — prefer 'colorblind_safe'")
    # font-size guard (direction 4): smallest rendered text is base * 0.68
    base_pt = spec.get("page", {}).get("base_font_pt", 8)
    if base_pt < 7:
        warns.append(f"base_font_pt {base_pt:g} is small (smallest text "
                     f"~{base_pt * 0.68:.1f}pt for colorbar labels); "
                     "consider >= 8pt for print readability")
    if not panels:
        warns.append("no panels: a graphical abstract should have question/"
                     "method/result/conclusion panels")
    if not ents and not edges:
        warns.append("spec has no entities/edges")
    return warns


def build_data_map(spec):
    glyphs = []
    ents = spec.get("entities", [])
    for e in ents:
        kind = e.get("kind", "sample")
        st = KIND_STYLE.get(kind, KIND_STYLE["sample"])
        enc_s = f"node {st['shape']} ({kind})"
        if st.get("double"):
            enc_s = f"double-border node ({kind})"
        if isinstance(e.get("value"), (int, float)) and e.get("color_scale"):
            enc_s += f"; fill encodes value {e['value']:g}"
        if isinstance(e.get("value"), (int, float)) and e.get("size_scale"):
            enc_s += f"; size encodes value {e['value']:g}"
        glyphs.append({"id": f"entity-{e['id']}", "kind": "entity",
                       "label": e.get("label", e["id"]),
                       "entity_kind": kind,
                       "parent": e.get("parent", ""),
                       "value": e.get("value"),
                       "value_source": e.get("value_source", e.get("source", "")),
                       "encoding": enc_s,
                       "source": e.get("source", "")})
    for i, ed in enumerate(spec.get("edges", [])):
        sty = EDGE_STYLES.get(ed.get("type", "undirected"), EDGE_STYLES["undirected"])
        enc_s = ("T-bar (inhibits)" if sty.get("bar")
                 else "arrow (causal/flow)" if sty.get("arrow")
                 else "plain line (undirected)")
        if isinstance(ed.get("value"), (int, float)) and ed.get("width_scale"):
            enc_s += f"; width encodes value {ed['value']:g}"
        glyphs.append({"id": f"edge-{i}", "kind": "edge",
                       "from": ed.get("from"), "to": ed.get("to"),
                       "type": ed.get("type", "undirected"),
                       "label": ed.get("label", ""),
                       "value": ed.get("value"),
                       "value_source": ed.get("value_source", ed.get("source", "")),
                       "encoding": enc_s,
                       "source": ed.get("source", "")})
    for i, p in enumerate(spec.get("panels", [])):
        glyphs.append({"id": f"panel-{i}", "kind": "panel",
                       "label": p.get("label", p.get("title", p.get("id", ""))),
                       "phase": p.get("kind", ""),
                       "order": p.get("order", ""),
                       "focus": bool(p.get("focus")),
                       "points": p.get("points", []),
                       "members": p.get("members", []),
                       "encoding": "panel container (question/method/result/conclusion)",
                       "source": p.get("source", "")})
    source_index = {}
    for g in glyphs:
        if g.get("source"):
            source_index.setdefault(g["source"], []).append(g["id"])
    return {"glyphs": glyphs, "source_index": source_index}


def _run(cmd, **kw):
    return subprocess.run(cmd, capture_output=True, text=True, **kw)


def layout_check(spec):
    warnings = []
    W = spec.get("page", {}).get("width_mm", 174)
    H = spec.get("page", {}).get("height_mm", 110)
    for e in spec.get("entities", []):
        x0, y0 = e.get("x_mm", 0), e.get("y_mm", 0)
        w, h = e.get("w_mm", 14), e.get("h_mm", 9)
        if x0 < 0 or y0 < 0 or x0 + w > W or y0 + h > H:
            warnings.append(f"entity '{e['id']}' exceeds canvas "
                            f"({x0:g},{y0:g},{x0+w:g},{y0+h:g}) vs {W:g}x{H:g}")
    for p in spec.get("panels", []):
        x0, y0 = p.get("x_mm", 0), p.get("y_mm", 0)
        w, h = p.get("w_mm", 40), p.get("h_mm", 30)
        if x0 < 0 or y0 < 0 or x0 + w > W or y0 + h > H:
            warnings.append(f"panel '{p.get('id')}' exceeds canvas")
    return warnings


def _libreoffice_svg_to_pdf(svg_path, out_pdf):
    """Convert SVG to PDF with LibreOffice (keeps text selectable + fonts embedded)."""
    outdir = str(Path(out_pdf).parent)
    r = _run(["libreoffice", "--headless", "--convert-to", "pdf",
              "--outdir", outdir, svg_path])
    if r.returncode != 0:
        return False
    produced = Path(outdir) / (Path(svg_path).stem + ".pdf")
    if produced.exists() and produced != Path(out_pdf):
        try:
            shutil.move(str(produced), str(out_pdf))
        except Exception:
            return False
    return Path(out_pdf).exists() and Path(out_pdf).stat().st_size > 0


def _strip_png_meta(path):
    """Drop timestamp/text metadata chunks so the PNG is byte-deterministic."""
    data = Path(path).read_bytes()
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        return
    out = bytearray(data[:8])
    i = 8
    while i + 12 <= len(data):
        length = int.from_bytes(data[i:i + 4], "big")
        ctype = data[i + 4:i + 8]
        if ctype in (b"tIME", b"tEXt", b"zTXt", b"iTXt"):
            i += 12 + length
            continue
        end = i + 12 + length
        out += data[i:end] if end <= len(data) else data[i:]
        i = end
    Path(path).write_bytes(bytes(out))


def export_svg(svg_path, out_png, out_pdf, png_w, png_h, dpi):
    """Return a record of which renderer produced PNG and PDF."""
    renderers = [("cairosvg", ["python3", "-m", "cairosvg", svg_path, "-o", out_png,
                              "--output-width", str(png_w), "--output-height", str(png_h)]),
                 ("rsvg-convert", ["rsvg-convert", "-w", str(png_w), "-h", str(png_h),
                                   "-o", out_png, svg_path]),
                 ("inkscape", ["inkscape", svg_path, "--export-type=png",
                               "--export-filename", out_png,
                               "--export-width", str(png_w), "--export-height", str(png_h)]),
                 ("chromium", None),
                 ("libreoffice", None),
                 ("imagemagick", ["convert", "-density", str(dpi), "-resize",
                                  f"{png_w}x{png_h}", svg_path, out_png])]
    png_rec = None
    for name, cmd in renderers:
        if cmd is None:
            continue
        if not which(cmd[0]):
            continue
        r = _run(cmd)
        if r.returncode == 0 and Path(out_png).exists() and Path(out_png).stat().st_size > 0:
            png_rec = {"renderer": name, "effective_dpi": dpi,
                       "width_px": png_w, "height_px": png_h}
            break
    if png_rec is None:
        png_rec = matplotlib_fallback(svg_path, out_png, png_w, png_h, dpi)
    if Path(out_png).exists():
        _strip_png_meta(out_png)
    # PDF: prefer a vector converter that keeps text selectable + fonts embedded
    pdf_rec = None
    if which("libreoffice") and _libreoffice_svg_to_pdf(svg_path, out_pdf):
        pdf_rec = {"renderer": "libreoffice"}
    if pdf_rec is None:
        for name, cmd in [("cairosvg", ["python3", "-m", "cairosvg", svg_path, "-o", out_pdf]),
                          ("rsvg-convert", ["rsvg-convert", "-f", "pdf", "-o", out_pdf, svg_path]),
                          ("inkscape", ["inkscape", svg_path, "--export-type=pdf",
                                        "--export-filename", out_pdf]),
                          ("imagemagick", ["convert", svg_path, out_pdf])]:
            if not which(cmd[0]):
                continue
            r = _run(cmd)
            if r.returncode == 0 and Path(out_pdf).exists() \
                    and Path(out_pdf).stat().st_size > 0:
                pdf_rec = {"renderer": name}
                break
    return {"png": png_rec, "pdf": pdf_rec}


def _find_cjk_font():
    import matplotlib  # noqa: F401
    from matplotlib import font_manager
    for cand in ["Noto Sans CJK SC", "Noto Sans CJK JP", "Source Han Sans SC",
                 "WenQuanYi Zen Hei", "SimHei"]:
        try:
            fp = font_manager.findfont(cand, fallback_to_default=False)
            return cand, fp
        except Exception:
            continue
    return None, None


def matplotlib_fallback(svg_path, out_png, png_w, png_h, dpi):
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        fam, fp = _find_cjk_font()
        if fp:
            from matplotlib import font_manager
            font_manager.fontManager.addfont(fp)
            matplotlib.rcParams["font.family"] = [fam, "DejaVu Sans"]
        import matplotlib.image as mpimg
        img = mpimg.imread(svg_path)
        fig = plt.figure(figsize=(png_w / dpi, png_h / dpi), dpi=dpi)
        ax = fig.add_axes([0, 0, 1, 1])
        ax.imshow(img)
        ax.axis("off")
        fig.savefig(out_png, dpi=dpi)
        plt.close(fig)
        return {"renderer": "matplotlib", "effective_dpi": dpi,
                "width_px": png_w, "height_px": png_h}
    except Exception:
        return None


def _pdf_fonts(pdf_path):
    exe = which("pdffonts")
    if not exe:
        return None
    r = _run([exe, str(pdf_path)])
    if r.returncode != 0:
        return None
    fonts = []
    for ln in r.stdout.splitlines()[2:]:
        parts = ln.split()
        if not parts:
            continue
        # 'emb' is the first yes/no token (type/encoding columns never are)
        emb = next((p for p in parts if p in ("yes", "no")), "?")
        fonts.append({"name": parts[0], "embedded": emb})
    return fonts


def check_exports(manifest_dir, name, dpi, png_w, png_h):
    checks = {"dpi": None, "pdf_text_selectable": False, "files": {}}
    png = Path(manifest_dir) / f"{name}.png"
    if png.exists():
        checks["files"]["png"] = png.stat().st_size
    pdf = Path(manifest_dir) / f"{name}.pdf"
    if pdf.exists():
        checks["files"]["pdf"] = pdf.stat().st_size
        try:
            out = _run(["pdftotext", str(pdf), "-"])
            if out.returncode == 0 and out.stdout.strip():
                checks["pdf_text_selectable"] = True
        except Exception:
            pass
        fonts = _pdf_fonts(pdf)
        if fonts:
            checks["pdf_fonts"] = fonts
            checks["pdf_fonts_all_embedded"] = all(
                f.get("embedded") in ("yes", "subset") for f in fonts)
    return checks


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("spec", help="path to spec JSON")
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--name", default="figure")
    args = ap.parse_args()
    try:
        spec = json.loads(Path(args.spec).read_text())
    except Exception as e:
        print(json.dumps({"status": "error", "error": f"bad/missing spec: {e}"}))
        sys.exit(2)
    warns = validate_spec(spec)          # raw spec: can flag NaN/Inf before sanitize
    normalize_spec(spec)                 # sanitize non-finite values + auto-layout
    warns += layout_check(spec)
    svg = build_svg(spec)
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    svg_path = out_dir / f"{args.name}.svg"
    svg_path.write_text(svg)
    dpi = int(spec.get("page", {}).get("dpi", 300))
    W_mm = spec.get("page", {}).get("width_mm", 174)
    H_mm = spec.get("page", {}).get("height_mm", 110)
    png_w = int(round(W_mm / 25.4 * dpi))
    png_h = int(round(H_mm / 25.4 * dpi))
    png_path = out_dir / f"{args.name}.png"
    pdf_path = out_dir / f"{args.name}.pdf"
    export = export_svg(str(svg_path), str(png_path), str(pdf_path),
                        png_w, png_h, dpi)
    checks = check_exports(str(out_dir), args.name, dpi, png_w, png_h)
    if checks.get("pdf_fonts_all_embedded") is False:
        warns.append("PDF has non-embedded fonts (pdffonts): "
                     + ", ".join(f["name"] for f in checks.get("pdf_fonts", [])
                                 if f.get("embedded") not in ("yes", "subset")))
    data_map = build_data_map(spec)
    (out_dir / f"{args.name}.spec.json").write_text(
        json.dumps(spec, ensure_ascii=False, indent=2))
    (out_dir / f"{args.name}.data-map.json").write_text(
        json.dumps(data_map, ensure_ascii=False, indent=2))
    manifest = {"case_id": spec.get("case_id"),
                "validation_warnings": warns,
                "renderers": export,
                "checks": checks,
                "version": "graphical-abstract/1.1",
                "palette": (spec.get("encoding") or {}).get("palette", "colorblind_safe")}
    (out_dir / f"{args.name}.manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2))
    print(json.dumps(manifest, ensure_ascii=False))


if __name__ == "__main__":
    main()
