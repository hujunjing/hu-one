#!/usr/bin/env python3
"""Scientific relationship schematic: spec -> editable SVG -> PNG/PDF export.

Reads a drawing spec (JSON) describing entities, directed/typed relationships,
containment groups and a legend, then:

  1. writes a layered, editable SVG (text as <text>, semantic <g> layers,
     data-source attributes on every element) — the editable source;
  2. exports PNG (300 dpi) and PDF (vector) through the first available
     renderer (cairosvg -> rsvg-convert -> inkscape -> chromium -> libreoffice
     -> ImageMagick), with a matplotlib fallback drawn from the same spec;
  3. runs journal-oriented export checks (size, resolution, text presence) and
     writes an export record.

No third-party dependencies are required to build the SVG; export needs at
least one renderer and will degrade honestly (still deliver the SVG) if none
is available.

Usage:
  python3 make_diagram.py spec.json --out-dir out/ [--name fig]
"""

import argparse
import json
import math
import shutil
import subprocess
import sys
import xml.sax.saxutils as sax
from collections import deque
from pathlib import Path

PX_PER_MM = 96.0 / 25.4          # SVG user units are treated as CSS px
# Chain covers Latin/Greek (DejaVu) and CJK (Noto Sans CJK SC) in one family
DEFAULT_FONT = "Noto Sans CJK SC, DejaVu Sans, Arial, sans-serif"

EDGE_STYLES = {
    # material / primary flow
    "material_flow":     dict(arrow=True, bar=False, color="#1f4e79"),
    "flow":              dict(arrow=True, bar=False, color="#1f4e79"),
    "sequence":          dict(arrow=True, bar=False, color="#333333"),
    "next":              dict(arrow=True, bar=False, color="#333333"),
    # energy flow
    "energy_flow":       dict(arrow=True, bar=False, color="#d68910", dash="5,3"),
    "heat_flow":         dict(arrow=True, bar=False, color="#d68910", dash="5,3"),
    # information / control signal
    "information_flow":  dict(arrow=True, bar=False, color="#1f6fb2", dash="2,2"),
    "control":           dict(arrow=True, bar=False, color="#1f6fb2", dash="2,2"),
    "signal":            dict(arrow=True, bar=False, color="#1f6fb2", dash="2,2"),
    # reflux / recycle — rendered as a curved back arrow
    "reflux":            dict(arrow=True, bar=False, color="#117864", dash="6,3", curve="back"),
    "recycle":           dict(arrow=True, bar=False, color="#117864", dash="6,3", curve="back"),
    # split / merge junctions
    "split":             dict(arrow=True, bar=False, color="#1f4e79"),
    "merge":             dict(arrow=True, bar=False, color="#1f4e79"),
    # waste / discharge outlet
    "waste":             dict(arrow=True, bar=False, color="#c0392b", dash="4,3"),
    "discharge":         dict(arrow=True, bar=False, color="#c0392b", dash="4,3"),
    # generic
    "causal":            dict(arrow=True, bar=False, color="#333333"),
    "leads_to":          dict(arrow=True, bar=False, color="#333333"),
    "undirected":        dict(arrow=False, bar=False, color="#666666"),
}


def which(name):
    return shutil.which(name)


def esc(t):
    return sax.escape(str(t), {'"': "&quot;"})


def mm(v):
    return float(v) * PX_PER_MM


def pt(v):
    return float(v) * 96.0 / 72.0


def rect_boundary(cx, cy, hw, hh, dx, dy):
    """Point on the rectangle boundary from (cx,cy) along direction (dx,dy)."""
    if abs(dx) < 1e-9 and abs(dy) < 1e-9:
        return cx, cy
    tx = hw / abs(dx) if abs(dx) > 1e-9 else math.inf
    ty = hh / abs(dy) if abs(dy) > 1e-9 else math.inf
    t = min(tx, ty)
    return cx + dx * t, cy + dy * t


def auto_layout(spec):
    """Assign coordinates to entities lacking them (layered left->right)."""
    ents = spec["entities"]
    ents_by_id = {e["id"]: e for e in ents}
    for e in ents:
        e["w_mm"] = e.get("w_mm", 30.0)
        e["h_mm"] = e.get("h_mm", 12.0)
    # ranks via longest path from sources; skip reflux/recycle/undirected
    # back-edges so the main flow stays linear and feedback curves over it
    _back_types = {"reflux", "recycle", "undirected"}
    adj = {e["id"]: [] for e in ents}
    indeg = {e["id"]: 0 for e in ents}
    for ed in spec.get("edges", []):
        if ed.get("type") in _back_types:
            continue
        if ed.get("directed", True) and ed["from"] in adj and ed["to"] in adj:
            adj[ed["from"]].append(ed["to"])
            indeg[ed["to"]] += 1
    rank = {e["id"]: 0 for e in ents}
    q = deque(n for n, d in indeg.items() if d == 0)
    order = []
    while q:
        n = q.popleft()
        order.append(n)
        for m in adj[n]:
            rank[m] = max(rank[m], rank[n] + 1)
            indeg[m] -= 1
            if indeg[m] == 0:
                q.append(m)
    layers = {}
    for e in ents:
        if e["id"] not in rank or e["id"] not in order:
            rank[e["id"]] = rank.get(e["id"], 0)
        layers.setdefault(rank[e["id"]], []).append(e["id"])
    gap_x, gap_y = 16.0, 14.0
    margin = 10.0
    for k in sorted(layers):
        members = layers[k]
        total_h = sum(ents_by_id[eid]["h_mm"] for eid in members) \
            + gap_y * (len(members) - 1)
        y = margin
        for eid in members:
            e = ents_by_id[eid]
            e.setdefault("x_mm", margin + k * 46.0)
            e.setdefault("y_mm", y)
            y += e["h_mm"] + gap_y
    width = max((e.get("x_mm", 0) + e.get("w_mm", 30) for e in ents), default=30)
    height = max((e.get("y_mm", 0) + e.get("h_mm", 12) for e in ents), default=20)
    spec.setdefault("page", {}).setdefault("width_mm", width + 10)
    spec["page"].setdefault("height_mm", height + 10)


def normalize_spec(spec):
    ents_by_id = {e["id"]: e for e in spec.get("entities", [])}
    if any(("x_mm" not in e) or ("y_mm" not in e) for e in ents_by_id.values()):
        auto_layout(spec)


def build_svg(spec):
    page = spec.get("page", {})
    W_mm = page.get("width_mm", 174)
    H_mm = page.get("height_mm", 90)
    W = mm(W_mm)
    H = mm(H_mm)
    font = page.get("font_family", DEFAULT_FONT)
    base = pt(page.get("base_font_pt", 8))
    ents = spec.get("entities", [])
    ents_by_id = {e["id"]: e for e in ents}
    groups = spec.get("groups", [])
    legend = spec.get("legend")
    parts = []
    A = parts.append

    A('<?xml version="1.0" encoding="UTF-8"?>')
    A(f'<svg xmlns="http://www.w3.org/2000/svg" width="{W_mm}mm" height="{H_mm}mm" '
      f'viewBox="0 0 {W:.1f} {H:.1f}" font-family="{esc(font)}">')
    A(f'  <metadata>{esc(json.dumps({"case_id": spec.get("case_id"),
                                    "note": spec.get("notes", "")},
                                   ensure_ascii=False))}</metadata>')
    A('  <style>')
    A(f'    text {{ font-size:{base:.1f}px; font-family:{font}; }}')
    A('    .edge-label { font-size:' + f'{base * 0.82:.1f}' + 'px; }')
    A('  </style>')

    # panel label (subfigure id, e.g. "A")
    if page.get("panel_label"):
        A(f'  <g id="layer-panel"><text x="{mm(2):.1f}" y="{mm(6):.1f}" '
          f'font-size="{base*1.3:.1f}" font-weight="bold">'
          f'{esc(page["panel_label"])}</text></g>')

    # containment groups / cellular compartments (behind everything)
    A('  <g id="layer-groups">')
    for g in groups:
        x0, y0 = mm(g.get("x_mm", 0)), mm(g.get("y_mm", 0))
        w, h = mm(g.get("w_mm", 40)), mm(g.get("h_mm", 30))
        src = esc(g.get("source", ""))
        kind = g.get("kind", "stage")
        if kind == "stage":
            A(f'    <rect x="{x0:.1f}" y="{y0:.1f}" width="{w:.1f}" height="{h:.1f}" '
              f'rx="{mm(3):.1f}" fill="#fbfbf7" stroke="#555" stroke-width="1.1" '
              f'data-source="{src}" data-kind="{esc(kind)}"/>')
            A(f'    <text x="{x0 + 3:.1f}" y="{y0 + base + 1:.1f}" '
              f'font-size="{base*0.92:.1f}" font-weight="bold" fill="#333" '
              f'data-source="{src}">{esc(g.get("label", g.get("id","")))}</text>')
            if g.get("goal"):
                A(f'    <text x="{x0 + 3:.1f}" y="{y0 + base*2 + 1.5:.1f}" '
                  f'font-size="{base*0.72:.1f}" fill="#666" data-source="{src}">'
                  f'{esc(g["goal"])}</text>')
        else:
            A(f'    <rect x="{x0:.1f}" y="{y0:.1f}" width="{w:.1f}" height="{h:.1f}" '
              f'rx="{mm(2):.1f}" fill="none" stroke="#888" stroke-width="1" '
              f'stroke-dasharray="4,3" data-source="{src}" data-kind="{esc(kind)}"/>')
        if kind != "stage":
            A(f'    <text x="{x0 + 3:.1f}" y="{y0 + base + 1:.1f}" font-size="{base*0.9:.1f}" '
              f'fill="#555" data-source="{src}">{esc(g.get("label", g.get("id","")))}</text>')
    A('  </g>')

    # edges (under entities)
    A('  <g id="layer-edges">')
    for ed in spec.get("edges", []):
        a, b = ents_by_id.get(ed["from"]), ents_by_id.get(ed["to"])
        if not a or not b:
            continue
        sty = EDGE_STYLES.get(ed.get("type", "undirected"),
                              EDGE_STYLES["undirected"])
        color = ed.get("color", sty.get("color", "#666666"))
        dash = ed.get("dash", sty.get("dash"))
        sw = ed.get("stroke_width", sty.get("stroke_width", 1.6))
        ax = mm(a.get("x_mm")) + mm(a.get("w_mm", 30)) / 2
        ay = mm(a.get("y_mm")) + mm(a.get("h_mm", 12)) / 2
        bx = mm(b.get("x_mm")) + mm(b.get("w_mm", 30)) / 2
        by = mm(b.get("y_mm")) + mm(b.get("h_mm", 12)) / 2
        dx, dy = bx - ax, by - ay
        n = math.hypot(dx, dy) or 1.0
        ux, uy = dx / n, dy / n
        bh = mm(b.get("h_mm", 12)) / 2
        bw = mm(b.get("w_mm", 30)) / 2
        tx, ty = rect_boundary(bx, by, bw, bh, ux, uy)
        ah = mm(a.get("h_mm", 12)) / 2
        aw = mm(a.get("w_mm", 30)) / 2
        sx, sy = rect_boundary(ax, ay, aw, ah, -ux, -uy)
        dashattr = f' stroke-dasharray="{esc(dash)}"' if dash else ""
        src = esc(ed.get("source", ""))
        if sty.get("curve") == "back":
            # reflux/recycle: curved back arrow bows to one side of the axis
            k = mm(14)
            cx0 = (sx + tx) / 2 - uy * k
            cy0 = (sy + ty) / 2 + ux * k
            A(f'    <path d="M {sx:.1f} {sy:.1f} Q {cx0:.1f} {cy0:.1f} '
              f'{tx:.1f} {ty:.1f}" fill="none" stroke="{esc(color)}" '
              f'stroke-width="{sw}"{dashattr} data-source="{src}" '
              f'data-type="{esc(ed.get("type",""))}"/>')
        else:
            A(f'    <line x1="{sx:.1f}" y1="{sy:.1f}" x2="{tx:.1f}" y2="{ty:.1f}" '
              f'stroke="{esc(color)}" stroke-width="{sw}"{dashattr} '
              f'data-source="{src}" data-type="{esc(ed.get("type",""))}"/>')
        if sty.get("arrow"):
            # arrowhead just before the target boundary
            px, py = tx - ux * 7, ty - uy * 7
            bx1, by1 = px - uy * 3.2 - ux * 7, py + ux * 3.2 - uy * 7
            bx2, by2 = px + uy * 3.2 - ux * 7, py - ux * 3.2 - uy * 7
            A(f'    <polygon points="{tx:.1f},{ty:.1f} {bx1:.1f},{by1:.1f} '
              f'{bx2:.1f},{by2:.1f}" fill="{esc(color)}" data-source="{src}"/>')
        if ed.get("label"):
            mx, my = (sx + tx) / 2, (sy + ty) / 2
            A(f'    <text x="{mx:.1f}" y="{my - 2:.1f}" class="edge-label" '
              f'text-anchor="middle" fill="#333" data-source="{src}">'
              f'{esc(ed["label"])}</text>')
    A('  </g>')

    # entities (apparatus components / steps / milestones)
    A('  <g id="layer-entities">')
    for e in ents:
        x, y = mm(e.get("x_mm")), mm(e.get("y_mm"))
        w, h = mm(e.get("w_mm", 30)), mm(e.get("h_mm", 12))
        fill = e.get("fill", "#dbeafe")
        stroke = e.get("stroke", "#1e3a8a")
        src = esc(e.get("source", ""))
        shape = e.get("shape", "rounded_rect")
        kind = e.get("kind", e.get("role", "component"))
        step_no = e.get("step_number")
        label = e.get("label", e["id"])
        display = f"{step_no}. {label}" if step_no else label
        params = e.get("params", [])
        # main body
        if shape in ("circle", "ellipse"):
            A(f'    <ellipse cx="{x + w/2:.1f}" cy="{y + h/2:.1f}" '
              f'rx="{w/2:.1f}" ry="{h/2:.1f}" fill="{esc(fill)}" '
              f'stroke="{esc(stroke)}" stroke-width="1.1" data-source="{src}" '
              f'data-role="{esc(e.get("role",""))}" data-kind="{esc(kind)}"/>')
        elif shape == "cylinder":
            top = y + mm(3)
            A(f'    <rect x="{x:.1f}" y="{top:.1f}" width="{w:.1f}" '
              f'height="{h - mm(3):.1f}" fill="{esc(fill)}" stroke="none"/>')
            A(f'    <path d="M {x:.1f} {top:.1f} L {x:.1f} {y + h:.1f} '
              f'A {w/2:.1f} {mm(3):.1f} 0 0 0 {x + w:.1f} {y + h:.1f} '
              f'L {x + w:.1f} {top:.1f}" fill="none" stroke="{esc(stroke)}" '
              f'stroke-width="1.1" data-source="{src}"/>')
            A(f'    <ellipse cx="{x + w/2:.1f}" cy="{top:.1f}" rx="{w/2:.1f}" '
              f'ry="{mm(3):.1f}" fill="{esc(fill)}" stroke="{esc(stroke)}" '
              f'stroke-width="1.1" data-source="{src}" data-kind="{esc(kind)}"/>')
        elif shape == "diamond":
            pts = f"{x+w/2:.1f},{y:.1f} {x+w:.1f},{y+h/2:.1f} {x+w/2:.1f},{y+h:.1f} {x:.1f},{y+h/2:.1f}"
            A(f'    <polygon points="{pts}" fill="{esc(fill)}" '
              f'stroke="{esc(stroke)}" stroke-width="1.1" data-source="{src}" '
              f'data-kind="{esc(kind)}"/>')
        else:
            rx = mm(e.get("corner_r_mm", 2.5)) if shape == "rounded_rect" else 0
            A(f'    <rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" '
              f'rx="{rx:.1f}" fill="{esc(fill)}" stroke="{esc(stroke)}" '
              f'stroke-width="1.1" data-source="{src}" '
              f'data-role="{esc(e.get("role",""))}" data-kind="{esc(kind)}"/>')
        # step-number badge (flowchart)
        if step_no:
            bx, by = x + mm(2.6), y + h / 2
            A(f'    <circle cx="{bx:.1f}" cy="{by:.1f}" r="{mm(3.4):.1f}" '
              f'fill="white" stroke="{esc(stroke)}" stroke-width="1"/>')
            A(f'    <text x="{bx:.1f}" y="{by + 1.4:.1f}" text-anchor="middle" '
              f'font-size="{base*0.78:.1f}" font-weight="bold" fill="#333">'
              f'{esc(str(step_no))}</text>')
            tx0 = x + mm(7.5)
        else:
            tx0 = x + w / 2
        anchor = "start" if step_no else "middle"
        fstyle = ' font-style="italic"' if e.get("italic") else ""
        # label + params (params sit under the label, small font)
        if params:
            ty0 = y + h / 2 - mm(1.6)
            A(f'    <text x="{tx0:.1f}" y="{ty0:.1f}" text-anchor="{anchor}" '
              f'dominant-baseline="middle"{fstyle} data-source="{src}">'
              f'{esc(display)}</text>')
            py = ty0 + mm(3.2)
            for p in params:
                pkey = esc(p.get("key", ""))
                pval = esc(str(p.get("value", p.get("label", ""))))
                A(f'    <text x="{x + 2:.1f}" y="{py:.1f}" '
                  f'font-size="{base*0.62:.1f}" fill="#555" data-source="{src}">'
                  f'{pkey} {pval}</text>')
                py += mm(2.6)
        else:
            A(f'    <text x="{tx0:.1f}" y="{y + h/2 + base*0.32:.1f}" '
              f'text-anchor="{anchor}" dominant-baseline="middle"{fstyle} '
              f'data-source="{src}">{esc(display)}</text>')
    A('  </g>')

    # legend
    if legend:
        lx, ly = mm(legend.get("x_mm", 5)), mm(legend.get("y_mm", 5))
        items = legend.get("items", [])
        lw = mm(legend.get("w_mm", 34))
        lh = mm(6 + 7 * len(items))
        A('  <g id="layer-legend">')
        A(f'    <rect x="{lx:.1f}" y="{ly:.1f}" width="{lw:.1f}" height="{lh:.1f}" '
          f'fill="white" stroke="#bbb" stroke-width="0.6"/>')
        iy = ly + mm(4)
        for it in items:
            sty = EDGE_STYLES.get(it.get("type", "material_flow"),
                                  EDGE_STYLES["material_flow"])
            color = it.get("color", sty.get("color", "#666666"))
            dash = it.get("dash", sty.get("dash"))
            dashattr = f' stroke-dasharray="{esc(dash)}"' if dash else ""
            A(f'    <line x1="{lx + 3:.1f}" y1="{iy:.1f}" x2="{lx + 11:.1f}" '
              f'y2="{iy:.1f}" stroke="{esc(color)}" stroke-width="1.4"{dashattr}/>')
            if sty.get("arrow"):
                A(f'    <polygon points="{lx+11:.1f},{iy:.1f} {lx+8.5:.1f},{iy-2:.1f} '
                  f'{lx+8.5:.1f},{iy+2:.1f}" fill="{esc(color)}"/>')
            A(f'    <text x="{lx + 14:.1f}" y="{iy + 2.5:.1f}" '
              f'font-size="{base*0.85:.1f}" fill="#333">{esc(it.get("label",""))}</text>')
            iy += mm(7)
        A('  </g>')

    A('</svg>')
    return "\n".join(parts) + "\n"


def _run(cmd, **kw):
    return subprocess.run(cmd, capture_output=True, text=True, **kw)


def build_chart(spec):
    """Render a grouped bar chart from spec['chart'].

    Each bar carries its series' source and value; the Y axis title carries
    the unit; the legend maps series -> color one-to-one. Data values are
    plotted as given (no statistical computation).
    """
    page = spec.get("page", {})
    W_mm = page.get("width_mm", 174)
    H_mm = page.get("height_mm", 90)
    W, H = mm(W_mm), mm(H_mm)
    font = page.get("font_family", DEFAULT_FONT)
    base = pt(page.get("base_font_pt", 8))
    chart = spec.get("chart", {})
    series = [s for s in chart.get("series", []) if s.get("values")]
    cats = chart.get("categories", [])
    if not cats and series:
        cats = list(range(len(series[0]["values"])))
    x_label = chart.get("x_label", "")
    y_label = chart.get("y_label", "")

    ml, mr, mt, mb = mm(14), mm(6), mm(12), mm(18)
    plot_w = W - ml - mr
    plot_h = H - mt - mb

    vals = [v for s in series for v in s["values"]]
    ymax = max(vals) if vals else 1.0
    ymin = min(vals + [0.0])
    if ymin > 0:
        ymin = 0.0
    yrange = (ymax - ymin) or 1.0

    def y_of(v):
        return mt + plot_h * (1 - (v - ymin) / yrange)

    parts = []
    A = parts.append
    A('<?xml version="1.0" encoding="UTF-8"?>')
    A(f'<svg xmlns="http://www.w3.org/2000/svg" width="{W_mm}mm" height="{H_mm}mm" '
      f'viewBox="0 0 {W:.1f} {H:.1f}" font-family="{esc(font)}">')
    A(f'  <metadata>{esc(json.dumps({"case_id": spec.get("case_id"),
                                    "chart": chart.get("source", "")},
                                   ensure_ascii=False))}</metadata>')

    A('  <g id="layer-axes">')
    A(f'    <line x1="{ml:.1f}" y1="{mt:.1f}" x2="{ml:.1f}" y2="{mt+plot_h:.1f}" '
      f'stroke="#333" stroke-width="1"/>')
    A(f'    <line x1="{ml:.1f}" y1="{mt+plot_h:.1f}" x2="{ml+plot_w:.1f}" '
      f'y2="{mt+plot_h:.1f}" stroke="#333" stroke-width="1"/>')
    for i in range(5):
        v = ymin + yrange * i / 4
        yy = y_of(v)
        A(f'    <line x1="{ml-2:.1f}" y1="{yy:.1f}" x2="{ml:.1f}" y2="{yy:.1f}" '
          f'stroke="#333"/>')
        A(f'    <text x="{ml-3:.1f}" y="{yy+3:.1f}" text-anchor="end" '
          f'font-size="{base*0.85:.1f}" fill="#333">{esc(f"{v:g}")}</text>')
    A('  </g>')

    A('  <g id="layer-axis-titles">')
    if x_label:
        A(f'    <text x="{ml+plot_w/2:.1f}" y="{H-2:.1f}" text-anchor="middle" '
          f'font-size="{base:.1f}">{esc(x_label)}</text>')
    if y_label:
        cx, cy = mm(3), mt + plot_h / 2
        A(f'    <text x="{cx:.1f}" y="{cy:.1f}" text-anchor="middle" '
          f'font-size="{base:.1f}" transform="rotate(-90 {cx:.1f} {cy:.1f})">'
          f'{esc(y_label)}</text>')
    A('  </g>')

    n_cats = max(len(cats), 1)
    n_ser = max(len(series), 1)
    group_w = plot_w / n_cats
    bar_w = group_w * 0.8 / n_ser
    A('  <g id="layer-bars">')
    for i, cat in enumerate(cats):
        gx = ml + i * group_w
        A(f'    <text x="{gx+group_w/2:.1f}" y="{mt+plot_h+mm(3.5):.1f}" '
          f'text-anchor="middle" font-size="{base*0.85:.1f}" fill="#333">'
          f'{esc(str(cat))}</text>')
        for j, s in enumerate(series):
            v = s["values"][i] if i < len(s["values"]) else 0.0
            err = (s["errors"][i] if s.get("errors") and i < len(s["errors"])
                   else None)
            bx = gx + group_w * 0.1 + j * bar_w
            by = y_of(v)
            bh = (mt + plot_h) - by
            color = s.get("color", "#0a8a3a")
            src = esc(s.get("source", ""))
            A(f'    <rect x="{bx:.1f}" y="{by:.1f}" width="{bar_w:.1f}" '
              f'height="{bh:.1f}" fill="{esc(color)}" data-source="{src}" '
              f'data-series="{esc(s.get("label",""))}" data-value="{v:g}" '
              f'data-error="{"" if err is None else f"{err:g}"}" '
              f'data-error-kind="{esc(s.get("error_kind",""))}" '
              f'data-n="{s.get("n","")}"/>')
            A(f'    <text x="{bx+bar_w/2:.1f}" y="{by-2:.1f}" text-anchor="middle" '
              f'font-size="{base*0.8:.1f}" fill="#333">{esc(f"{v:g}")}</text>')
            if err is not None:
                ey = max(y_of(v + err), mm(2))
                cx = bx + bar_w / 2
                A(f'    <line x1="{cx:.1f}" y1="{by:.1f}" x2="{cx:.1f}" y2="{ey:.1f}" '
                  f'stroke="#333" stroke-width="0.6"/>')
                A(f'    <line x1="{cx-2:.1f}" y1="{ey:.1f}" x2="{cx+2:.1f}" y2="{ey:.1f}" '
                  f'stroke="#333" stroke-width="0.6"/>')
    A('  </g>')

    if n_ser > 1:
        lx, ly = ml + plot_w - mm(30), mt - mm(1)
        A('  <g id="layer-legend">')
        for j, s in enumerate(series):
            color = s.get("color", "#0a8a3a")
            iy = ly + j * mm(5)
            lab = s.get("label", "")
            if isinstance(s.get("n"), (int, float)):
                lab = f"{lab} (n={int(s['n'])})"
            A(f'    <rect x="{lx:.1f}" y="{iy:.1f}" width="{mm(3):.1f}" '
              f'height="{mm(3):.1f}" fill="{esc(color)}"/>')
            A(f'    <text x="{lx+mm(4.5):.1f}" y="{iy+mm(2.5):.1f}" '
              f'font-size="{base*0.85:.1f}">{esc(lab)}</text>')
        A('  </g>')

    if page.get("panel_label"):
        A(f'  <g id="layer-panel"><text x="{mm(2):.1f}" y="{mm(6):.1f}" '
          f'font-size="{base*1.3:.1f}" font-weight="bold">'
          f'{esc(page["panel_label"])}</text></g>')

    A('</svg>')
    return "\n".join(parts) + "\n"


def layout_check(spec):
    """Heuristic layout warnings: entity-box overlap and out-of-canvas."""
    warnings = []
    W = spec.get("page", {}).get("width_mm", 174)
    H = spec.get("page", {}).get("height_mm", 90)
    rects = []
    for e in spec.get("entities", []):
        x0 = e.get("x_mm", 0)
        y0 = e.get("y_mm", 0)
        w = e.get("w_mm", 30)
        h = e.get("h_mm", 12)
        x1, y1 = x0 + w, y0 + h
        if x0 < 0 or y0 < 0 or x1 > W or y1 > H:
            warnings.append(f"entity '{e['id']}' exceeds canvas "
                            f"({x0:g},{y0:g},{x1:g},{y1:g}) vs {W:g}x{H:g}")
        rects.append((e["id"], x0, y0, x1, y1))
    for i in range(len(rects)):
        for j in range(i + 1, len(rects)):
            a, b = rects[i], rects[j]
            if a[1] < b[3] and b[1] < a[3] and a[2] < b[4] and b[2] < a[4]:
                warnings.append(f"entities '{a[0]}' and '{b[0]}' overlap")
    return warnings


def validate_spec(spec):
    """Schema/consistency warnings: dangling edges, duplicate ids, missing
    source/label, empty figure."""
    warns = []
    ents = spec.get("entities", [])
    edges = spec.get("edges", [])
    ents_by_id = {e["id"]: e for e in ents}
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
            warns.append(f"edge[{i}] is a self-loop ('{ed.get('from')}') "
                         "— check the flow direction")
        if (ed.get("type") in ("sequence", "next")):
            fa, ta = ents_by_id.get(ed["from"]), ents_by_id.get(ed["to"])
            if fa and ta and fa.get("step_number") and ta.get("step_number") \
               and ta["step_number"] <= fa["step_number"]:
                warns.append(f"edge[{i}] sequence {fa['step_number']}->"
                             f"{ta['step_number']} is not forward (numbering "
                             "may not match text)")
        if not ed.get("source"):
            warns.append(f"edge[{i}] missing 'source'")
    steps = {}
    for i, e in enumerate(ents):
        if not e.get("label"):
            warns.append(f"entity[{i}] '{e.get('id')}' missing 'label'")
        if not e.get("source"):
            warns.append(f"entity[{i}] '{e.get('id')}' missing 'source'")
        if e.get("kind") == "step" and not e.get("step_number"):
            warns.append(f"entity[{i}] '{e.get('id')}' is a step without "
                         "'step_number'")
        if e.get("step_number"):
            n = e["step_number"]
            if n in steps:
                warns.append(f"duplicate step_number {n}: entities "
                             f"'{steps[n]}' and '{e.get('id')}'")
            else:
                steps[n] = e.get("id")
    # legend consistency: every distinct edge type used should appear in legend
    used_types = {ed.get("type") for ed in edges if ed.get("type")}
    legend_types = {it.get("type") for it in (spec.get("legend") or {}).get("items", [])}
    missing = used_types - legend_types
    if missing and len(used_types) > 1:
        warns.append(f"legend missing flow type(s): {sorted(missing)}")
    if not ents and not edges and not spec.get("chart"):
        warns.append("spec has no entities/edges and no chart")
    return warns


def build_data_map(spec):
    """Entity/edge/group records with source + encoding, plus a reverse
    source -> glyph-id index (bidirectional traceability)."""
    ents = spec.get("entities", [])
    glyphs = []
    for e in ents:
        kind = e.get("kind", e.get("role", "component"))
        shape = e.get("shape", "rounded_rect")
        enc = {"cylinder": "tank/vessel (cylinder)",
               "diamond": "milestone (diamond)",
               "circle": "node (circle)",
               "ellipse": "node (ellipse)"}.get(shape, "component box")
        if e.get("step_number"):
            enc = f"numbered step {e['step_number']}"
        glyphs.append({"id": f"entity-{e['id']}", "kind": "entity",
                       "label": e.get("label", e["id"]),
                       "entity_kind": kind,
                       "shape": shape,
                       "step_number": e.get("step_number"),
                       "params": e.get("params", []),
                       "encoding": enc,
                       "source": e.get("source", "")})
    ents_by_id = {e["id"]: e for e in ents}
    for i, ed in enumerate(spec.get("edges", [])):
        sty = EDGE_STYLES.get(ed.get("type", "undirected"), EDGE_STYLES["undirected"])
        if sty.get("curve") == "back":
            enc = "curved back arrow (reflux/recycle)"
        elif sty.get("dash"):
            enc = "dashed arrow (energy/waste flow)" if sty.get("arrow") else "dashed line"
        elif sty.get("arrow"):
            enc = "solid arrow (material/sequence flow)"
        else:
            enc = "plain line (undirected)"
        glyphs.append({"id": f"edge-{i}", "kind": "edge",
                       "from": ed.get("from"), "to": ed.get("to"),
                       "type": ed.get("type", "undirected"),
                       "label": ed.get("label", ""),
                       "encoding": enc,
                       "source": ed.get("source", "")})
    for i, g in enumerate(spec.get("groups", [])):
        glyphs.append({"id": f"group-{i}", "kind": "group",
                       "label": g.get("label", g.get("id", "")),
                       "stage_kind": g.get("kind", "stage"),
                       "members": g.get("members", []),
                       "encoding": f"stage/container ({g.get('kind', 'stage')})",
                       "source": g.get("source", "")})
    source_index = {}
    for g in glyphs:
        if g.get("source"):
            source_index.setdefault(g["source"], []).append(g["id"])
    return {"glyphs": glyphs, "source_index": source_index}


def export_svg(svg_path, out_png, out_pdf, png_w, png_h, dpi):
    """Return a record of which renderer produced PNG and PDF.

    png_w/png_h are the target pixel dimensions at the requested dpi.
    """
    record = {"png": None, "pdf": None}
    svg = str(svg_path)

    # PNG renderers, in preference order
    try:
        import cairosvg  # noqa
        cairosvg.svg2png(url=svg, write_to=str(out_png),
                         output_width=int(png_w), output_height=int(png_h))
        record["png"] = "cairosvg"
    except Exception:
        done = False
        for tool, args in (
            ("rsvg-convert", ["rsvg-convert", "-o", str(out_png),
                              "-w", str(int(png_w)), "-h", str(int(png_h)), svg]),
            ("inkscape", ["inkscape", svg, "--export-type=png",
                          "--export-filename", str(out_png),
                          "-w", str(int(png_w)), "-h", str(int(png_h))]),
            ("chromium", None),  # handled below (needs --screenshot)
        ):
            if tool == "chromium":
                continue
            if which(tool) and _run(args).returncode == 0 and out_png.exists():
                record["png"] = tool
                done = True
                break
        if not done and not record["png"]:
            # chromium headless screenshot (rasterizes at window size, not dpi)
            for exe in ("chromium", "chromium-browser", "google-chrome",
                        "google-chrome-stable"):
                if which(exe):
                    r = _run([exe, "--headless", "--disable-gpu",
                              "--screenshot=" + str(out_png),
                              f"--window-size={int(png_w)},{int(png_h)}", svg])
                    if r.returncode == 0 and out_png.exists():
                        record["png"] = exe
                        break
        if not record["png"] and which("convert"):
            r = _run(["convert", "-density", str(dpi), svg, str(out_png)])
            if r.returncode == 0 and out_png.exists():
                record["png"] = "imagemagick"
        # fallback: PDF -> PNG via poppler/gs
        if not record["png"]:
            for exe, args in (
                ("pdftocairo", ["pdftocairo", "-png", "-r", str(dpi),
                                str(out_pdf), str(out_png)]),
                ("gs", ["gs", "-sDEVICE=png16m", "-r" + str(dpi),
                        "-o", str(out_png), str(out_pdf)]),
            ):
                if which(exe) and out_pdf.exists() and _run(args).returncode == 0:
                    # pdftocairo appends -1.png; detect and rename
                    stem = str(out_png).rsplit(".", 1)[0]
                    cand = Path(stem + "-1.png")
                    if cand.exists() and not out_png.exists():
                        cand.rename(out_png)
                    if out_png.exists():
                        record["png"] = exe
                        break

    # PDF renderers
    try:
        import cairosvg  # noqa
        cairosvg.svg2pdf(url=svg, write_to=str(out_pdf))
        record["pdf"] = "cairosvg"
    except Exception:
        for tool, args in (
            ("rsvg-convert", ["rsvg-convert", "-f", "pdf", "-o", str(out_pdf), svg]),
            ("inkscape", ["inkscape", svg, "--export-type=pdf",
                          "--export-filename", str(out_pdf)]),
        ):
            if which(tool) and _run(args).returncode == 0 and out_pdf.exists():
                record["pdf"] = tool
                break
        if not record["pdf"] and which("soffice"):
            outdir = out_pdf.parent
            r = _run(["soffice", "--headless", "--convert-to", "pdf",
                      "--outdir", str(outdir), svg])
            conv = outdir / (svg_path.stem + ".pdf")
            if r.returncode == 0 and conv.exists():
                if conv != out_pdf:
                    conv.rename(out_pdf)
                record["pdf"] = "libreoffice"

    return record


def _find_cjk_font():
    """Return (family, file) of an installed CJK font for matplotlib, or None."""
    if which("fc-match"):
        try:
            fam = _run(["fc-match", "-f", "%{family}", "Noto Sans CJK SC"]).stdout
            file = _run(["fc-match", "-f", "%{file}", "Noto Sans CJK SC"]).stdout.strip()
            return (fam.split(",")[0].strip(), file) if file else None
        except Exception:
            return None
    return None


def matplotlib_fallback(spec, out_png, out_pdf, dpi):
    """Guaranteed raster/vector export drawn from the same spec."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import FancyBboxPatch, FancyArrowPatch, Rectangle
    from matplotlib import font_manager

    cjk = _find_cjk_font()
    if cjk and cjk[1]:
        try:
            font_manager.fontManager.addfont(cjk[1])
            # .ttc collections register under their first face name (e.g. JP),
            # which still covers the CJK unified ideographs needed for Chinese
            fam = font_manager.FontProperties(fname=cjk[1]).get_name()
            matplotlib.rcParams["font.family"] = [fam, "DejaVu Sans",
                                                  "sans-serif"]
        except Exception:
            pass
    Path(out_png).parent.mkdir(parents=True, exist_ok=True)
    Path(out_pdf).parent.mkdir(parents=True, exist_ok=True)

    page = spec.get("page", {})
    Wm = page.get("width_mm", 174) / 25.4
    Hm = page.get("height_mm", 90) / 25.4
    fig, ax = plt.subplots(figsize=(Wm, Hm), dpi=dpi)
    ax.set_xlim(0, mm(page.get("width_mm", 174)))
    ax.set_ylim(0, mm(page.get("height_mm", 90)))
    ax.invert_yaxis()
    ax.axis("off")
    ents = {e["id"]: e for e in spec.get("entities", [])}
    for g in spec.get("groups", []):
        ax.add_patch(Rectangle((mm(g.get("x_mm", 0)), mm(g.get("y_mm", 0))),
                               mm(g.get("w_mm", 40)), mm(g.get("h_mm", 30)),
                               fill=False, edgecolor="#888", linestyle="--"))
    for ed in spec.get("edges", []):
        a, b = ents.get(ed["from"]), ents.get(ed["to"])
        if not a or not b:
            continue
        sty = EDGE_STYLES.get(ed.get("type", "undirected"), EDGE_STYLES["undirected"])
        color = ed.get("color", sty["color"])
        ax0 = mm(a.get("x_mm")) + mm(a.get("w_mm", 30)) / 2
        ay0 = mm(a.get("y_mm")) + mm(a.get("h_mm", 12)) / 2
        bx0 = mm(b.get("x_mm")) + mm(b.get("w_mm", 30)) / 2
        by0 = mm(b.get("y_mm")) + mm(b.get("h_mm", 12)) / 2
        ax.add_patch(FancyArrowPatch(
            (ax0, ay0), (bx0, by0),
            arrowstyle="->" if sty["arrow"] else
            "-|>" if sty["bar"] else "-",
            mutation_scale=12, color=color, lw=1.6))
        if ed.get("label"):
            ax.text((ax0 + bx0) / 2, (ay0 + by0) / 2 - 3, ed["label"],
                    ha="center", va="center", fontsize=7,
                    bbox=dict(fc="white", ec="none", alpha=0.7))
    for e in spec["entities"]:
        x, y = mm(e.get("x_mm")), mm(e.get("y_mm"))
        w, h = mm(e.get("w_mm", 30)), mm(e.get("h_mm", 12))
        ax.add_patch(FancyBboxPatch((x, y), w, h,
                                    boxstyle="round,pad=0,rounding_size=2",
                                    fc=e.get("fill", "#dbeafe"),
                                    ec=e.get("stroke", "#1e3a8a")))
        ax.text(x + w / 2, y + h / 2, e.get("label", e["id"]),
                ha="center", va="center", fontsize=8)
    fig.savefig(out_png, dpi=dpi, bbox_inches="tight")
    fig.savefig(out_pdf, bbox_inches="tight")
    plt.close(fig)


def check_exports(svg_path, png_path, pdf_path, page):
    checks = {}
    W_mm = page.get("width_mm", 174)
    H_mm = page.get("height_mm", 90)
    checks["expected_size_mm"] = [W_mm, H_mm]
    checks["svg_exists"] = svg_path.exists()
    if png_path.exists():
        try:
            from PIL import Image
            im = Image.open(png_path)
            w, h = im.size
            dpi = 25.4 * w / W_mm
            checks["png"] = {"size_px": [w, h], "effective_dpi": round(dpi),
                             "mode": im.mode}
            checks["png_min_300dpi"] = dpi >= 300
        except Exception as e:
            checks["png"] = {"error": str(e)}
    else:
        checks["png"] = None
    if pdf_path.exists():
        # text presence via poppler (selectable text requirement)
        txt = ""
        if which("pdftotext"):
            r = _run(["pdftotext", str(pdf_path), "-"])
            txt = r.stdout or ""
        checks["pdf"] = {"exists": True, "text_selectable": bool(txt.strip()),
                         "bytes": pdf_path.stat().st_size}
    else:
        checks["pdf"] = None
    return checks


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("spec")
    ap.add_argument("--out-dir", default=".")
    ap.add_argument("--name", default="figure")
    ap.add_argument("--no-export", action="store_true")
    args = ap.parse_args()

    spec_path = Path(args.spec)
    if not spec_path.exists():
        print(f"error: {spec_path} not found", file=sys.stderr)
        return 2
    spec = json.loads(spec_path.read_text(encoding="utf-8"))
    outdir = Path(args.out_dir)
    outdir.mkdir(parents=True, exist_ok=True)

    normalize_spec(spec)
    is_chart = bool(spec.get("chart", {}).get("series"))
    spec_warnings = validate_spec(spec)
    svg_text = build_chart(spec) if is_chart else build_svg(spec)
    layout_warnings = layout_check(spec) if not is_chart else []
    svg_path = outdir / (args.name + ".svg")
    svg_path.write_text(svg_text, encoding="utf-8")
    (outdir / (args.name + ".spec.json")).write_text(
        json.dumps(spec, ensure_ascii=False, indent=1), encoding="utf-8")
    data_map = build_data_map(spec)
    (outdir / (args.name + ".data-map.json")).write_text(
        json.dumps(data_map, ensure_ascii=False, indent=1), encoding="utf-8")
    page = spec.get("page", {})
    W_mm = page.get("width_mm", 174)
    H_mm = page.get("height_mm", 90)
    dpi = int(page.get("dpi", 300))
    png_w = int(round(W_mm / 25.4 * dpi))
    png_h = int(round(H_mm / 25.4 * dpi))
    png_path = outdir / (args.name + ".png")
    pdf_path = outdir / (args.name + ".pdf")

    record = {"svg": str(svg_path), "png": None, "pdf": None}
    if not args.no_export:
        rec = export_svg(svg_path, png_path, pdf_path, png_w, png_h, dpi)
        record.update(rec)
        if not png_path.exists() or not pdf_path.exists():
            try:
                matplotlib_fallback(spec, png_path, pdf_path, dpi)
                if png_path.exists() and not record["png"]:
                    record["png"] = "matplotlib-fallback"
                if pdf_path.exists() and not record["pdf"]:
                    record["pdf"] = "matplotlib-fallback"
            except Exception as e:
                record["fallback_error"] = str(e)

    checks = check_exports(svg_path, png_path, pdf_path, page)
    record["export_checks"] = checks
    all_warns = spec_warnings + layout_warnings
    record["validation_warnings"] = all_warns
    manifest = {"spec": spec, "renderers": {k: record.get(k)
                                            for k in ("png", "pdf")},
                "checks": checks, "validation_warnings": all_warns,
                "layout_warnings": layout_warnings,
                "glyph_count": len(data_map.get("glyphs", []))}
    (outdir / (args.name + ".manifest.json")).write_text(
        json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")

    print(json.dumps({"name": args.name,
                      "svg": str(svg_path),
                      "png": str(png_path) if png_path.exists() else None,
                      "pdf": str(pdf_path) if pdf_path.exists() else None,
                      "renderers": record,
                      "checks": checks,
                      "validation_warnings": all_warns},
                     ensure_ascii=False, indent=1))
    if not png_path.exists() and not pdf_path.exists():
        print("[warn] no SVG renderer available; editable SVG only "
              "(PNG/PDF export failed)", file=sys.stderr)
        return 3
    return 0


if __name__ == "__main__":
    sys.exit(main())
