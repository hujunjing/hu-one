#!/usr/bin/env python3
"""Biological mechanism/pathway figure: spec -> editable SVG -> PNG/PDF export.

Reads a drawing spec (JSON) describing biological entities, typed interactions
(activation/inhibition/phosphorylation/ubiquitination/binding/…), cellular
compartments and a legend, then:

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
    # stimulatory / causal — arrow
    "activation":      dict(arrow=True, bar=False, color="#0a8a3a"),
    "promotes":        dict(arrow=True, bar=False, color="#0a8a3a"),
    "upregulates":     dict(arrow=True, bar=False, color="#0a8a3a"),
    "leads_to":        dict(arrow=True, bar=False, color="#333333"),
    "causal":          dict(arrow=True, bar=False, color="#333333"),
    # inhibitory — T-bar
    "inhibition":      dict(arrow=False, bar=True, color="#c0392b"),
    "suppresses":      dict(arrow=False, bar=True, color="#c0392b"),
    "downregulates":   dict(arrow=False, bar=True, color="#c0392b"),
    # post-translational modification — arrow + covalent marker
    "phosphorylation":       dict(arrow=True, bar=False, color="#1f6fb2", marker="P"),
    "dephosphorylation":     dict(arrow=True, bar=False, color="#1f6fb2", marker="−P"),
    "ubiquitination":        dict(arrow=True, bar=False, color="#8e44ad", marker="Ub"),
    "deubiquitination":      dict(arrow=True, bar=False, color="#8e44ad", marker="−Ub"),
    "acetylation":           dict(arrow=True, bar=False, color="#b9770e", marker="Ac"),
    "methylation":           dict(arrow=True, bar=False, color="#7d6608", marker="Me"),
    "sumoylation":           dict(arrow=True, bar=False, color="#6c3483", marker="SUMO"),
    "glycosylation":         dict(arrow=True, bar=False, color="#117864", marker="Glc"),
    "modification":          dict(arrow=True, bar=False, color="#666666", marker="m"),
    # physical interaction — plain / double line
    "binding":         dict(arrow=False, bar=False, color="#666666"),
    "interaction":     dict(arrow=False, bar=False, color="#666666"),
    "undirected":      dict(arrow=False, bar=False, color="#666666"),
    "complex_formation": dict(arrow=False, bar=False, color="#666666", double=True),
    # dynamic / directional events
    "recruitment":     dict(arrow=True, bar=False, color="#d68910", dash="5,3"),
    "transport":       dict(arrow=True, bar=False, color="#17a2b8", dash="6,3", marker="⇢"),
    "translocation":   dict(arrow=True, bar=False, color="#17a2b8", dash="6,3"),
    "cleavage":        dict(arrow=True, bar=False, color="#c0392b", marker="✂"),
    "conversion":      dict(arrow=True, bar=False, color="#333333", marker="→"),
    "becomes":         dict(arrow=True, bar=False, color="#333333"),
    "temporal":        dict(arrow=True, bar=False, color="#333333", dash="3,3"),
    "sequence":        dict(arrow=True, bar=False, color="#333333", dash="3,3"),
}


def which(name):
    return shutil.which(name)


def esc(t):
    return sax.escape(str(t), {'"': "&quot;"})


def mm(v):
    return float(v) * PX_PER_MM


def pt(v):
    return float(v) * 96.0 / 72.0


def _lerp_color(c1, c2, t):
    """Linear interpolation between two '#rrggbb' colors at t in [0,1]."""
    t = max(0.0, min(1.0, t))
    a = tuple(int(c1[i:i + 2], 16) for i in (1, 3, 5))
    b = tuple(int(c2[i:i + 2], 16) for i in (1, 3, 5))
    rgb = tuple(round(a[i] + (b[i] - a[i]) * t) for i in range(3))
    return f"#{rgb[0]:02x}{rgb[1]:02x}{rgb[2]:02x}"


def rect_boundary(cx, cy, hw, hh, dx, dy):
    """Point on the rectangle boundary from (cx,cy) along direction (dx,dy)."""
    if abs(dx) < 1e-9 and abs(dy) < 1e-9:
        return cx, cy
    tx = hw / abs(dx) if abs(dx) > 1e-9 else math.inf
    ty = hh / abs(dy) if abs(dy) > 1e-9 else math.inf
    t = min(tx, ty)
    return cx + dx * t, cy + dy * t


def _mark_feedback_edges(spec):
    """Detect edges that close a cycle (feedback loops) via DFS and tag them,
    so auto-layout ignores them for ranking and build_svg draws them curved.

    A directed edge u->v is a back/feedback edge when v is still on the current
    DFS recursion stack (i.e. v is an ancestor of u), which is exactly what
    closes a cycle."""
    ents = spec.get("entities", [])
    ids = {e["id"] for e in ents}
    edges = spec.get("edges", [])
    adj = {e["id"]: [] for e in ents}
    for i, ed in enumerate(edges):
        if ed.get("from") in ids and ed.get("to") in ids and ed.get("directed", True):
            adj[ed["from"]].append((ed["to"], i))
    color = {e["id"]: 0 for e in ents}  # 0 white, 1 gray (on stack), 2 black
    back = set()

    def dfs(u):
        color[u] = 1
        for v, i in adj.get(u, []):
            if color.get(v) == 1:
                back.add(i)
            elif color.get(v) == 0:
                dfs(v)
        color[u] = 2

    for e in ents:
        if color[e["id"]] == 0:
            dfs(e["id"])
    for i in back:
        edges[i]["feedback"] = True
    return spec


def auto_layout(spec):
    """Assign coordinates to entities lacking them (layered left->right)."""
    ents = spec["entities"]
    ents_by_id = {e["id"]: e for e in ents}
    for e in ents:
        e["w_mm"] = e.get("w_mm", 30.0)
        e["h_mm"] = e.get("h_mm", 12.0)
    # ranks via longest path from sources; skip feedback edges so the cycle
    # does not collapse downstream nodes to rank 0
    adj = {e["id"]: [] for e in ents}
    indeg = {e["id"]: 0 for e in ents}
    for ed in spec.get("edges", []):
        if ed.get("feedback"):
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
            if e.get("x_mm") is None or (isinstance(e.get("x_mm"), float)
                                         and not math.isfinite(e["x_mm"])):
                e["x_mm"] = margin + k * 46.0
            if e.get("y_mm") is None or (isinstance(e.get("y_mm"), float)
                                         and not math.isfinite(e["y_mm"])):
                e["y_mm"] = y
            y += e["h_mm"] + gap_y
    width = max((e.get("x_mm", 0) + e.get("w_mm", 30) for e in ents), default=30)
    height = max((e.get("y_mm", 0) + e.get("h_mm", 12) for e in ents), default=20)
    spec.setdefault("page", {}).setdefault("width_mm", width + 10)
    spec["page"].setdefault("height_mm", height + 10)


def normalize_spec(spec):
    _mark_feedback_edges(spec)
    ents_by_id = {e["id"]: e for e in spec.get("entities", [])}
    # data encoding: value -> node size (scale box dims before auto-layout so
    # the layout accounts for the enlarged/shrunken nodes)
    for e in ents_by_id.values():
        val = e.get("value")
        ss = e.get("size_scale")
        if isinstance(val, (int, float)) and isinstance(ss, dict) \
                and "min" in ss and "max" in ss:
            span = (ss["max"] - ss["min"]) or 1.0
            t = (val - ss["min"]) / span
            lo = ss.get("min_scale", 0.7)
            hi = ss.get("max_scale", 1.5)
            f = lo + t * (hi - lo)
            e["w_mm"] = round(e.get("w_mm", 30) * f, 2)
            e["h_mm"] = round(e.get("h_mm", 12) * f, 2)

    def _bad(v):
        return v is None or (isinstance(v, float) and not math.isfinite(v))

    if any(_bad(e.get("x_mm")) or _bad(e.get("y_mm"))
           for e in ents_by_id.values()):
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
        kind = g.get("kind", "compartment")
        if kind == "nucleus":
            A(f'    <ellipse cx="{x0 + w/2:.1f}" cy="{y0 + h/2:.1f}" '
              f'rx="{w/2:.1f}" ry="{h/2:.1f}" fill="#fdf3e3" '
              f'stroke="#8a6d3b" stroke-width="1" stroke-dasharray="2,2" '
              f'data-source="{src}" data-kind="{esc(kind)}"/>')
            A(f'    <ellipse cx="{x0 + w/2:.1f}" cy="{y0 + h/2:.1f}" '
              f'rx="{w/2 - 3:.1f}" ry="{h/2 - 3:.1f}" fill="none" '
              f'stroke="#8a6d3b" stroke-width="0.6" data-source="{src}"/>')
        elif kind == "membrane":
            A(f'    <rect x="{x0:.1f}" y="{y0:.1f}" width="{w:.1f}" height="{h:.1f}" '
              f'fill="#eef4fb" stroke="#4a6fa5" stroke-width="1.2" '
              f'data-source="{src}" data-kind="{esc(kind)}"/>')
            A(f'    <line x1="{x0:.1f}" y1="{y0 + h/2:.1f}" x2="{x0 + w:.1f}" '
              f'y2="{y0 + h/2:.1f}" stroke="#4a6fa5" stroke-width="0.6" '
              f'data-source="{src}"/>')
        elif kind == "extracellular":
            A(f'    <rect x="{x0:.1f}" y="{y0:.1f}" width="{w:.1f}" height="{h:.1f}" '
              f'fill="#f2f7f2" stroke="#6a8f6a" stroke-width="1" '
              f'stroke-dasharray="5,3" data-source="{src}" data-kind="{esc(kind)}"/>')
        elif kind == "organelle":
            A(f'    <ellipse cx="{x0 + w/2:.1f}" cy="{y0 + h/2:.1f}" '
              f'rx="{w/2:.1f}" ry="{h/2:.1f}" fill="#f7f0fa" '
              f'stroke="#7d6a9f" stroke-width="1" data-source="{src}" '
              f'data-kind="{esc(kind)}"/>')
        else:
            A(f'    <rect x="{x0:.1f}" y="{y0:.1f}" width="{w:.1f}" height="{h:.1f}" '
              f'rx="{mm(2):.1f}" fill="none" stroke="#888" stroke-width="1" '
              f'stroke-dasharray="4,3" data-source="{src}" data-kind="{esc(kind)}"/>')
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
        # data encoding: value -> stroke width via a width scale (strength/
        # confidence/evidence)
        val = ed.get("value")
        ws = ed.get("width_scale")
        if isinstance(val, (int, float)) and isinstance(ws, dict) \
                and "min" in ws and "max" in ws:
            span = (ws["max"] - ws["min"]) or 1.0
            t = (val - ws["min"]) / span
            wmin = ws.get("min_w", 0.6)
            wmax = ws.get("max_w", 3.0)
            sw = round(wmin + t * (wmax - wmin), 2)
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
        # evidence strength: uncertain edges render gray + dotted (still keep
        # the arrow/T-bar/marker shape so the interaction type stays legible)
        if ed.get("confidence") == "uncertain":
            if ed.get("color") is None:
                color = "#999999"
            dash = dash or "2,3"
            dashattr = f' stroke-dasharray="{esc(dash)}"'
        src = esc(ed.get("source", ""))
        # approach direction at the target (straight line or curve tangent)
        if ed.get("feedback"):
            k = mm(16)
            cx0 = (sx + tx) / 2 - uy * k
            cy0 = (sy + ty) / 2 + ux * k
            A(f'    <path d="M {sx:.1f} {sy:.1f} Q {cx0:.1f} {cy0:.1f} '
              f'{tx:.1f} {ty:.1f}" fill="none" stroke="{esc(color)}" '
              f'stroke-width="{sw}"{dashattr} data-source="{src}" '
              f'data-type="{esc(ed.get("type",""))}" data-feedback="true"/>')
            hx, hy = tx - cx0, ty - cy0
            hn = math.hypot(hx, hy) or 1.0
            hx, hy = hx / hn, hy / hn
        else:
            A(f'    <line x1="{sx:.1f}" y1="{sy:.1f}" x2="{tx:.1f}" y2="{ty:.1f}" '
              f'stroke="{esc(color)}" stroke-width="{sw}"{dashattr} '
              f'data-source="{src}" data-type="{esc(ed.get("type",""))}"/>')
            hx, hy = ux, uy
        if sty.get("double"):
            ox, oy = -hy * 2.5, hx * 2.5
            A(f'    <line x1="{sx+ox:.1f}" y1="{sy+oy:.1f}" x2="{tx+ox:.1f}" '
              f'y2="{ty+oy:.1f}" stroke="{esc(color)}" stroke-width="{sw*0.8:.1f}" '
              f'{dashattr} data-source="{src}"/>')
        if sty.get("arrow"):
            # arrowhead just before the target boundary
            px, py = tx - hx * 7, ty - hy * 7
            bx1, by1 = px - hy * 3.2 - hx * 7, py + hx * 3.2 - hy * 7
            bx2, by2 = px + hy * 3.2 - hx * 7, py - hx * 3.2 - hy * 7
            A(f'    <polygon points="{tx:.1f},{ty:.1f} {bx1:.1f},{by1:.1f} '
              f'{bx2:.1f},{by2:.1f}" fill="{esc(color)}" data-source="{src}"/>')
        elif sty.get("bar"):
            # inhibition T-bar at the target boundary
            px, py = tx - hx * 1, ty - hy * 1
            bx1, by1 = px - hy * 4, py + hx * 4
            bx2, by2 = px + hy * 4, py - hx * 4
            A(f'    <line x1="{bx1:.1f}" y1="{by1:.1f}" x2="{bx2:.1f}" y2="{by2:.1f}" '
              f'stroke="{esc(color)}" stroke-width="{sw}" data-source="{src}"/>')
        if sty.get("marker"):
            # covalent-modification marker (P / Ub / Ac / …) near the arrowhead
            mx, my = tx - hx * 14, ty - hy * 14
            ox, oy = -hy * 5, hx * 5
            A(f'    <circle cx="{mx+ox:.1f}" cy="{my+oy:.1f}" r="{mm(1.9):.1f}" '
              f'fill="white" stroke="{esc(color)}" stroke-width="0.7"/>')
            A(f'    <text x="{mx+ox:.1f}" y="{my+oy+2.0:.1f}" text-anchor="middle" '
              f'font-size="{base*0.72:.1f}" fill="{esc(color)}" data-source="{src}">'
              f'{esc(sty["marker"])}</text>')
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
        w, h = mm(e.get("w_mm", 30)), mm(e.get("h_mm", 12))
        fill = e.get("fill", "#dbeafe")
        stroke = e.get("stroke", "#1e3a8a")
        src = esc(e.get("source", ""))
        shape = e.get("shape", "rounded_rect")
        kind = e.get("kind", e.get("role", "protein"))
        # data encoding: value -> fill color via a color scale (expression/
        # significance/confidence heat)
        val = e.get("value")
        cs = e.get("color_scale")
        if isinstance(val, (int, float)) and isinstance(cs, dict) \
                and "min" in cs and "max" in cs:
            span = (cs["max"] - cs["min"]) or 1.0
            t = (val - cs["min"]) / span
            fill = _lerp_color(cs.get("low", "#ffffff"),
                               cs.get("high", "#d62728"), t)
        # genes/RNA conventionally italic; proteins upright (naming rule)
        italic = bool(e.get("italic", kind in ("gene", "rna", "mrna")))
        fstyle = ' font-style="italic"' if italic else ""
        if shape in ("circle", "ellipse"):
            A(f'    <ellipse cx="{x + w/2:.1f}" cy="{y + h/2:.1f}" '
              f'rx="{w/2:.1f}" ry="{h/2:.1f}" fill="{esc(fill)}" '
              f'stroke="{esc(stroke)}" stroke-width="1.1" data-source="{src}" '
              f'data-role="{esc(e.get("role",""))}" data-kind="{esc(kind)}"/>')
        else:
            rx = mm(e.get("corner_r_mm", 2.5)) if shape == "rounded_rect" else 0
            bdash = ' stroke-dasharray="2,2"' if kind == "family" else ""
            A(f'    <rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" '
              f'rx="{rx:.1f}" fill="{esc(fill)}" stroke="{esc(stroke)}" '
              f'stroke-width="1.1"{bdash} data-source="{src}" '
              f'data-role="{esc(e.get("role",""))}" data-kind="{esc(kind)}"/>')
            # complex = double border (distinct group shape), family = dashed
            if kind == "complex":
                A(f'    <rect x="{x+2:.1f}" y="{y+2:.1f}" width="{w-4:.1f}" '
                  f'height="{h-4:.1f}" rx="{max(rx-1,0):.1f}" fill="none" '
                  f'stroke="{esc(stroke)}" stroke-width="0.6" '
                  f'data-source="{src}" data-kind="{esc(kind)}"/>')
        A(f'    <text x="{x + w/2:.1f}" y="{y + h/2 + base*0.32:.1f}" '
          f'text-anchor="middle" dominant-baseline="middle"{fstyle} '
          f'data-source="{src}">'
          f'{esc(e.get("label", e["id"]))}</text>')
        # synonyms / old names: render a small "aka:" line below the label
        aliases = e.get("aliases", []) or []
        if aliases:
            aka = ", ".join(str(a) for a in aliases)
            A(f'    <text x="{x + w/2:.1f}" y="{y + h/2 + base*1.28:.1f}" '
              f'text-anchor="middle" font-size="{base*0.68:.1f}" fill="#666" '
              f'data-source="{src}">aka: {esc(aka)}</text>')
    A('  </g>')

    # legend
    if legend:
        lx, ly = mm(legend.get("x_mm", 5)), mm(legend.get("y_mm", 5))
        items = legend.get("items", [])
        lw = mm(legend.get("w_mm", 34))
        edges_all = spec.get("edges", [])
        color_scales = [e for e in ents
                        if isinstance(e.get("value"), (int, float))
                        and isinstance(e.get("color_scale"), dict)]
        size_scales = [e for e in ents
                       if isinstance(e.get("value"), (int, float))
                       and isinstance(e.get("size_scale"), dict)]
        width_scales = [ed for ed in edges_all
                        if isinstance(ed.get("value"), (int, float))
                        and isinstance(ed.get("width_scale"), dict)]
        uncertain_edges = [ed for ed in edges_all
                           if ed.get("confidence") == "uncertain"]
        n_scale = (1 if (color_scales or size_scales or width_scales
                         or uncertain_edges) else 0)
        if color_scales:
            n_scale += 1
        if size_scales:
            n_scale += 1
        if width_scales:
            n_scale += 1
        if uncertain_edges:
            n_scale += 1
        lh = mm(6 + 7 * len(items) + 4.8 * n_scale)
        A('  <g id="layer-legend">')
        A(f'    <rect x="{lx:.1f}" y="{ly:.1f}" width="{lw:.1f}" height="{lh:.1f}" '
          f'fill="white" stroke="#bbb" stroke-width="0.6"/>')
        iy = ly + mm(4)
        for it in items:
            sty = EDGE_STYLES.get(it.get("type", "activation"),
                                  EDGE_STYLES["activation"])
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
            if sty.get("double"):
                A(f'    <line x1="{lx + 3:.1f}" y1="{iy + 2.6:.1f}" '
                  f'x2="{lx + 11:.1f}" y2="{iy + 2.6:.1f}" stroke="{esc(color)}" '
                  f'stroke-width="1.1"{dashattr}/>')
            if sty.get("marker"):
                A(f'    <text x="{lx+8:.1f}" y="{iy-2:.1f}" text-anchor="middle" '
                  f'font-size="{base*0.7:.1f}" fill="{esc(color)}">'
                  f'{esc(sty["marker"])}</text>')
            A(f'    <text x="{lx + 14:.1f}" y="{iy + 2.5:.1f}" '
              f'font-size="{base*0.85:.1f}" fill="#333">{esc(it.get("label",""))}</text>')
            iy += mm(7)
        # data-encoding scale annotation: keep the legend consistent with the
        # actual fill color / node size / line width used in the figure
        if color_scales or size_scales or width_scales:
            iy += mm(2)
            A(f'    <text x="{lx + 3:.1f}" y="{iy:.1f}" font-size="{base*0.72:.1f}" '
              f'font-weight="bold" fill="#555">数据编码</text>')
            iy += mm(3.8)
        if color_scales:
            cs = color_scales[0]["color_scale"]
            A(f'    <defs><linearGradient id="scaleGrad" x1="0" y1="0" x2="1" y2="0">'
              f'<stop offset="0" stop-color="{esc(cs.get("low", "#ffffff"))}"/>'
              f'<stop offset="1" stop-color="{esc(cs.get("high", "#d62728"))}"/>'
              f'</linearGradient></defs>')
            A(f'    <rect x="{lx + 3:.1f}" y="{iy - 2:.1f}" width="{mm(16):.1f}" '
              f'height="{mm(2.4):.1f}" fill="url(#scaleGrad)" stroke="#999" '
              f'stroke-width="0.4"/>')
            A(f'    <text x="{lx + 22:.1f}" y="{iy:.1f}" '
              f'font-size="{base*0.72:.1f}" fill="#555">填充色 '
              f'{cs.get("min", "")}→{cs.get("max", "")}</text>')
            iy += mm(4)
        if size_scales:
            A(f'    <text x="{lx + 3:.1f}" y="{iy:.1f}" '
              f'font-size="{base*0.72:.1f}" fill="#555">节点大小 ∝ value（data-map）</text>')
            iy += mm(3.6)
        if width_scales:
            A(f'    <text x="{lx + 3:.1f}" y="{iy:.1f}" '
              f'font-size="{base*0.72:.1f}" fill="#555">线宽 ∝ value（data-map）</text>')
            iy += mm(3.6)
        if uncertain_edges:
            A(f'    <line x1="{lx + 3:.1f}" y1="{iy - 1:.1f}" x2="{lx + 11:.1f}" '
              f'y2="{iy - 1:.1f}" stroke="#999999" stroke-width="1.4" '
              f'stroke-dasharray="2,3"/>')
            A(f'    <text x="{lx + 14:.1f}" y="{iy:.1f}" '
              f'font-size="{base*0.72:.1f}" fill="#555">不确定（灰虚线）</text>')
            iy += mm(3.6)
        A('  </g>')

    A('</svg>')
    return "\n".join(parts) + "\n"


def _run(cmd, **kw):
    return subprocess.run(cmd, capture_output=True, text=True, **kw)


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
        if not ed.get("source"):
            warns.append(f"edge[{i}] missing 'source'")
        if isinstance(ed.get("value"), (int, float)) and not ed.get("width_scale"):
            warns.append(f"edge[{i}] has 'value' but no 'width_scale' "
                         "(value won't encode into linewidth)")
    for i, e in enumerate(ents):
        if not e.get("label"):
            warns.append(f"entity[{i}] '{e.get('id')}' missing 'label'")
        if not e.get("source"):
            warns.append(f"entity[{i}] '{e.get('id')}' missing 'source'")
        if isinstance(e.get("value"), (int, float)) \
                and not (e.get("color_scale") or e.get("size_scale")):
            warns.append(f"entity[{i}] '{e.get('id')}' has 'value' but no "
                         "'color_scale'/'size_scale' (value won't encode)")
        kind = e.get("kind", e.get("role", ""))
        if kind and kind not in ("gene", "protein", "complex", "family",
                                 "cell", "compartment", "rna", "mrna",
                                 "metabolite", "ligand", "receptor",
                                 "transcription_factor", "kinase", "enzyme", ""):
            warns.append(f"entity[{i}] '{e.get('id')}' has unusual kind "
                         f"'{kind}' — use gene/protein/complex/cell/compartment")
        if kind in ("gene", "rna", "mrna") and e.get("italic") is False:
            warns.append(f"entity[{i}] '{e.get('id')}' is a {kind} but "
                         "italic:false — genes/RNA should be italic")
    # compartment placement: receptors on membrane, ligands extracellular,
    # genes/transcription factors in the nucleus (only if those compartments exist)
    groups = spec.get("groups", []) or []
    group_kinds = {g["kind"]: set(g.get("members", [])) for g in groups
                   if g.get("kind")}
    entity_group = {}
    for g in groups:
        for m in (g.get("members") or []):
            entity_group.setdefault(m, g.get("kind"))
    for i, e in enumerate(ents):
        kind = e.get("kind", "")
        eid = e["id"]
        if kind == "receptor" and "membrane" in group_kinds \
                and eid not in group_kinds["membrane"]:
            warns.append(f"receptor '{eid}' is not inside a 'membrane' "
                         "compartment — check cross-membrane placement")
        if kind == "ligand" and "extracellular" in group_kinds \
                and eid not in group_kinds["extracellular"]:
            warns.append(f"ligand '{eid}' is not inside the 'extracellular' "
                         "compartment")
        if kind in ("gene", "rna", "mrna") \
                and "nucleus" in group_kinds and eid not in group_kinds["nucleus"]:
            warns.append(f"{kind} '{eid}' is not inside the 'nucleus' compartment")
        if kind == "transcription_factor":
            gk = entity_group.get(eid)
            if gk and gk not in ("nucleus", "cytoplasm"):
                warns.append(f"transcription_factor '{eid}' is in '{gk}' — "
                             "should be cytoplasm (inactive) or nucleus (active)")
    # legend consistency: every distinct edge type used should appear in legend,
    # and any custom edge color/dash must match the legend's entry for that type
    used_types = {ed.get("type") for ed in edges if ed.get("type")}
    legend_items = (spec.get("legend") or {}).get("items", [])
    legend_types = {it.get("type") for it in legend_items}
    missing = used_types - legend_types
    if missing and len(used_types) > 1:
        warns.append(f"legend missing interaction type(s): {sorted(missing)}")
    legend_by_type = {it.get("type"): it for it in legend_items if it.get("type")}
    for i, ed in enumerate(edges):
        t = ed.get("type")
        if not t or ed.get("confidence") == "uncertain":
            continue
        sty = EDGE_STYLES.get(t, EDGE_STYLES["undirected"])
        e_color = ed.get("color") or sty.get("color", "#666666")
        e_dash = ed.get("dash") or sty.get("dash")
        it = legend_by_type.get(t)
        if it is not None:
            l_color = it.get("color") or sty.get("color", "#666666")
            l_dash = it.get("dash") or sty.get("dash")
            if e_color != l_color:
                warns.append(f"edge[{i}] type '{t}' uses color {e_color} but "
                             f"the legend shows {l_color}")
            if e_dash != l_dash:
                warns.append(f"edge[{i}] type '{t}' uses dash '{e_dash}' but "
                             f"the legend shows '{l_dash}'")
    if not ents and not edges:
        warns.append("spec has no entities/edges")
    return warns


def build_data_map(spec):
    """Entity/edge/group records with source + encoding, plus a reverse
    source -> glyph-id index (bidirectional traceability)."""
    ents = spec.get("entities", [])
    glyphs = []
    for e in ents:
        kind = e.get("kind", e.get("role", "protein"))
        italic = bool(e.get("italic", kind in ("gene", "rna", "mrna")))
        enc = "node box; italic gene/RNA name" if italic \
            else ("double-border complex" if kind == "complex"
                  else "dashed family box" if kind == "family"
                  else "node box (protein/cell)")
        if isinstance(e.get("value"), (int, float)):
            if e.get("color_scale"):
                enc += f"; fill encodes value {e['value']:g}"
            if e.get("size_scale"):
                enc += f"; size encodes value {e['value']:g}"
        glyphs.append({"id": f"entity-{e['id']}", "kind": "entity",
                       "label": e.get("label", e["id"]),
                       "aliases": e.get("aliases", []),
                       "entity_kind": kind,
                       "role": e.get("role", ""),
                       "shape": e.get("shape", "rounded_rect"),
                       "italic": italic,
                       "value": e.get("value"),
                       "value_source": e.get("value_source", e.get("source", "")),
                       "encoding": enc,
                       "source": e.get("source", "")})
    ents_by_id = {e["id"]: e for e in ents}
    for i, ed in enumerate(spec.get("edges", [])):
        sty = EDGE_STYLES.get(ed.get("type", "undirected"), EDGE_STYLES["undirected"])
        if sty.get("marker"):
            enc = f"arrow + '{sty['marker']}' marker ({ed.get('type')})"
        elif sty.get("double"):
            enc = "double line (complex formation)"
        elif sty.get("bar"):
            enc = "T-bar (inhibition)"
        elif sty.get("arrow"):
            enc = "arrow (activation/causal)"
        else:
            enc = "plain line (binding/interaction)"
        if ed.get("feedback"):
            enc = "curved feedback " + enc
        if ed.get("confidence") == "uncertain":
            enc += " (gray dotted = uncertain)"
        if isinstance(ed.get("value"), (int, float)) and ed.get("width_scale"):
            enc += f"; width encodes value {ed['value']:g}"
        glyphs.append({"id": f"edge-{i}", "kind": "edge",
                       "from": ed.get("from"), "to": ed.get("to"),
                       "type": ed.get("type", "undirected"),
                       "label": ed.get("label", ""),
                       "confidence": ed.get("confidence", "certain"),
                       "feedback": bool(ed.get("feedback")),
                       "value": ed.get("value"),
                       "value_source": ed.get("value_source", ed.get("source", "")),
                       "encoding": enc,
                       "source": ed.get("source", "")})
    for i, g in enumerate(spec.get("groups", [])):
        glyphs.append({"id": f"group-{i}", "kind": "group",
                       "label": g.get("label", g.get("id", "")),
                       "compartment_kind": g.get("kind", "compartment"),
                       "members": g.get("members", []),
                       "encoding": f"cellular compartment ({g.get('kind', 'compartment')})",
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
    spec_warnings = validate_spec(spec)
    svg_text = build_svg(spec)
    layout_warnings = layout_check(spec)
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
