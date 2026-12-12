#!/usr/bin/env python3
"""Experimental apparatus / technical route: spec -> editable SVG -> PNG/PDF.

Reads a drawing spec (JSON) describing apparatus components, typed flows
(material/energy/information + reflux + waste), numbered steps, stages and
milestones, then:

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


def _lerp_color(c1, c2, t):
    """Linear interpolation between two '#rrggbb' colors at t in [0,1]."""
    t = max(0.0, min(1.0, t))
    a = tuple(int(c1[i:i + 2], 16) for i in (1, 3, 5))
    b = tuple(int(c2[i:i + 2], 16) for i in (1, 3, 5))
    rgb = tuple(round(a[i] + (b[i] - a[i]) * t) for i in range(3))
    return f"#{rgb[0]:02x}{rgb[1]:02x}{rgb[2]:02x}"


def _port_position(x, y, w, h, side, idx, n):
    """Anchor point of a port on a rectangle boundary. side in t/b/l/r."""
    if n <= 0:
        n = 1
    frac = (idx + 1) / (n + 1)
    if side == "top":
        return x + w * frac, y
    if side == "bottom":
        return x + w * frac, y + h
    if side == "left":
        return x, y + h * frac
    return x + w, y + h * frac


_SIDES = {"t": "top", "b": "bottom", "l": "left", "r": "right"}


def _port_anchor(e, port_ref):
    """Return the (px,py) anchor of a named port on entity e, else None."""
    if not port_ref:
        return None
    x, y = mm(e.get("x_mm")), mm(e.get("y_mm"))
    w, h = mm(e.get("w_mm", 30)), mm(e.get("h_mm", 12))
    ports = e.get("ports", []) or []
    by_side = {}
    order = []
    for p in ports:
        side = _SIDES.get((p.get("side") if isinstance(p, dict)
                           else str(p))[:1], "right")
        pid = p.get("id", "") if isinstance(p, dict) else ""
        by_side.setdefault(side, []).append(pid)
        if side not in order:
            order.append(side)
    for side in order:
        plist = by_side[side]
        for i, pid in enumerate(plist):
            if pid == port_ref:
                return _port_position(x, y, w, h, side, i, len(plist))
    side = _SIDES.get(str(port_ref)[:1], port_ref)
    if side in ("top", "bottom", "left", "right"):
        return _port_position(x, y, w, h, side, 0, 1)
    return None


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
    ents_by_id = {e["id"]: e for e in spec.get("entities", [])}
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
    # sort so parent containers render before their nested children
    gmap = {g.get("id"): g for g in groups if g.get("id")}

    def _depth(gid, _seen=None):
        _seen = _seen or set()
        if gid in _seen or gid not in gmap:
            return 0
        _seen.add(gid)
        parent = gmap[gid].get("parent")
        if not parent:
            return 0
        return 1 + _depth(parent, _seen)

    groups = sorted(groups, key=lambda g: _depth(g.get("id")))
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
            ty = y0 + base * 2 + 1.5
            if g.get("goal"):
                A(f'    <text x="{x0 + 3:.1f}" y="{ty:.1f}" '
                  f'font-size="{base*0.72:.1f}" fill="#666" data-source="{src}">'
                  f'{esc(g["goal"])}</text>')
                ty += base * 1.2
            for key in ("inputs", "outputs", "methods"):
                vals = g.get(key, [])
                if vals:
                    txt = f'{key}: ' + ", ".join(str(v) for v in vals)
                    A(f'    <text x="{x0 + 3:.1f}" y="{ty:.1f}" '
                      f'font-size="{base*0.68:.1f}" fill="#777" data-source="{src}">'
                      f'{esc(txt)}</text>')
                    ty += base * 1.1
            if g.get("depends_on"):
                dep = g.get("depends_on")
                dep = dep if isinstance(dep, list) else [dep]
                txt = "depends_on: " + ", ".join(str(v) for v in dep)
                A(f'    <text x="{x0 + 3:.1f}" y="{ty:.1f}" '
                  f'font-size="{base*0.68:.1f}" fill="#777" data-source="{src}">'
                  f'{esc(txt)}</text>')
        elif kind in ("assembly", "unit"):
            A(f'    <rect x="{x0:.1f}" y="{y0:.1f}" width="{w:.1f}" height="{h:.1f}" '
              f'rx="{mm(3):.1f}" fill="#eef3f9" stroke="#3a5f8a" stroke-width="1.1" '
              f'data-source="{src}" data-kind="{esc(kind)}"/>')
            A(f'    <text x="{x0 + 3:.1f}" y="{y0 + base + 1:.1f}" '
              f'font-size="{base*0.9:.1f}" font-weight="bold" fill="#2a4a6a" '
              f'data-source="{src}">{esc(g.get("label", g.get("id","")))}</text>')
        else:
            A(f'    <rect x="{x0:.1f}" y="{y0:.1f}" width="{w:.1f}" height="{h:.1f}" '
              f'rx="{mm(2):.1f}" fill="none" stroke="#888" stroke-width="1" '
              f'stroke-dasharray="4,3" data-source="{src}" data-kind="{esc(kind)}"/>')
        if kind != "stage" and kind not in ("assembly", "unit"):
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
        # uncertain connection: gray + dashed to signal unverified direction
        if ed.get("confidence") == "uncertain":
            color = "#999999"
            dash = dash or "2,3"
        sw = ed.get("stroke_width", sty.get("stroke_width", 1.6))
        # data encoding: value -> stroke width via a width scale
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
        pa = _port_anchor(a, ed.get("from_port"))
        pb = _port_anchor(b, ed.get("to_port"))
        if pa and pb:
            sx, sy = pa
            tx, ty = pb
        else:
            dx, dy = bx - ax, by - ay
            n = math.hypot(dx, dy) or 1.0
            ux, uy = dx / n, dy / n
            bh = mm(b.get("h_mm", 12)) / 2
            bw = mm(b.get("w_mm", 30)) / 2
            tx, ty = rect_boundary(bx, by, bw, bh, ux, uy)
            ah = mm(a.get("h_mm", 12)) / 2
            aw = mm(a.get("w_mm", 30)) / 2
            sx, sy = rect_boundary(ax, ay, aw, ah, -ux, -uy)
        # direction at the target (used for arrowhead)
        dx, dy = tx - sx, ty - sy
        n = math.hypot(dx, dy) or 1.0
        ux, uy = dx / n, dy / n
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
        if kind == "decision" and "shape" not in e:
            shape = "diamond"
        step_no = e.get("step_number")
        step_suffix = e.get("step_suffix", "")
        label = e.get("label", e["id"])
        disp_no = f"{step_no}{step_suffix}" if step_no else ""
        display = f"{disp_no}. {label}" if disp_no else label
        bar_node = kind in ("fork", "join")
        params = e.get("params", [])
        # data encoding: value -> fill color via a color scale
        val = e.get("value")
        cs = e.get("color_scale")
        if isinstance(val, (int, float)) and isinstance(cs, dict) \
                and "min" in cs and "max" in cs:
            span = (cs["max"] - cs["min"]) or 1.0
            t = (val - cs["min"]) / span
            fill = _lerp_color(cs.get("low", "#ffffff"),
                               cs.get("high", "#d62728"), t)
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
        elif kind in ("end", "termination", "start"):
            rx = mm(e.get("corner_r_mm", 5))
            A(f'    <rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" '
              f'rx="{rx:.1f}" fill="{esc(fill)}" stroke="{esc(stroke)}" '
              f'stroke-width="1.1" data-source="{src}" data-kind="{esc(kind)}"/>')
            A(f'    <rect x="{x+2:.1f}" y="{y+2:.1f}" width="{w-4:.1f}" '
              f'height="{h-4:.1f}" rx="{max(rx-1,0):.1f}" fill="none" '
              f'stroke="{esc(stroke)}" stroke-width="0.6" data-source="{src}"/>')
        elif bar_node:
            A(f'    <rect x="{x:.1f}" y="{y + h/2 - mm(1.4):.1f}" width="{w:.1f}" '
              f'height="{mm(2.8):.1f}" fill="#334155" stroke="none" '
              f'data-source="{src}" data-kind="{esc(kind)}"/>')
        else:
            rx = mm(e.get("corner_r_mm", 2.5)) if shape == "rounded_rect" else 0
            A(f'    <rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" '
              f'rx="{rx:.1f}" fill="{esc(fill)}" stroke="{esc(stroke)}" '
              f'stroke-width="1.1" data-source="{src}" '
              f'data-role="{esc(e.get("role",""))}" data-kind="{esc(kind)}"/>')
        # fork/join: label below the bar, no step badge / params / ports
        if bar_node:
            if label and label != e["id"]:
                A(f'    <text x="{x + w/2:.1f}" y="{y + h/2 + base + 1:.1f}" '
                  f'text-anchor="middle" font-size="{base*0.72:.1f}" '
                  f'fill="#334155" data-source="{src}">{esc(label)}</text>')
            continue
        # ports (interfaces) — labeled circles on the boundary
        ports = e.get("ports", []) or []
        if ports:
            by_side = {}
            for p in ports:
                side = _SIDES.get((p.get("side") if isinstance(p, dict)
                                   else str(p))[:1], "right")
                pid = p.get("id", "") if isinstance(p, dict) else ""
                plabel = p.get("label", "") if isinstance(p, dict) else ""
                by_side.setdefault(side, []).append((pid, plabel))
            for side, plist in by_side.items():
                n = len(plist)
                for i, (pid, plabel) in enumerate(plist):
                    px, py = _port_position(x, y, w, h, side, i, n)
                    A(f'    <circle cx="{px:.1f}" cy="{py:.1f}" r="{mm(1.5):.1f}" '
                      f'fill="white" stroke="{esc(stroke)}" stroke-width="0.8" '
                      f'data-source="{src}" data-port="{esc(pid)}"/>')
                    if plabel:
                        ox = mm(2.5) if side == "left" else (-mm(2.5) if side == "right" else 0)
                        oy = (-mm(2.5) if side == "top" else mm(2.5) if side == "bottom" else 0)
                        A(f'    <text x="{px+ox:.1f}" y="{py+oy:.1f}" '
                          f'font-size="{base*0.62:.1f}" fill="#555" '
                          f'data-source="{src}">{esc(plabel)}</text>')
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
    ports_by_entity = {}
    for e in ents:
        pids = {p.get("id") for p in (e.get("ports") or []) if isinstance(p, dict)}
        ports_by_entity[e["id"]] = pids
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
        for key in ("from_port", "to_port"):
            ref = ed.get(key)
            if ref:
                host = ed.get("from" if key == "from_port" else "to")
                if ref not in ports_by_entity.get(host, set()):
                    warns.append(f"edge[{i}] {key} '{ref}' not found on "
                                 f"entity '{host}'")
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
        if not e.get("label") and e.get("kind") not in ("fork", "join"):
            warns.append(f"entity[{i}] '{e.get('id')}' missing 'label'")
        if not e.get("source"):
            warns.append(f"entity[{i}] '{e.get('id')}' missing 'source'")
        if e.get("kind") == "step" and not e.get("step_number"):
            warns.append(f"entity[{i}] '{e.get('id')}' is a step without "
                         "'step_number'")
        if e.get("step_number") is not None:
            key = (e["step_number"], e.get("step_suffix", ""))
            if key in steps:
                warns.append(f"duplicate step_number "
                             f"{key[0]}{key[1] or ''}: entities "
                             f"'{steps[key]}' and '{e.get('id')}'")
            else:
                steps[key] = e.get("id")
        if isinstance(e.get("value"), (int, float)) and not e.get("color_scale"):
            warns.append(f"entity '{e['id']}' has 'value' but no 'color_scale' "
                         "(value won't encode into color)")
    # flow semantics: decision needs branches, end/termination has no outflow,
    # fork/join need >=2 branches, waste must end at a waste/end sink
    outdeg = {}
    indeg = {}
    for ed in edges:
        if ed.get("from"):
            outdeg[ed["from"]] = outdeg.get(ed["from"], 0) + 1
        if ed.get("to"):
            indeg[ed["to"]] = indeg.get(ed["to"], 0) + 1
    for e in ents:
        k = e.get("kind")
        if k == "decision" and outdeg.get(e["id"], 0) < 2:
            warns.append(f"decision '{e['id']}' has fewer than 2 outgoing "
                         "branches")
        if k in ("end", "termination") and outdeg.get(e["id"], 0) > 0:
            warns.append(f"{k} node '{e['id']}' should have no outgoing flow")
        if k == "fork" and outdeg.get(e["id"], 0) < 2:
            warns.append(f"fork '{e['id']}' should have >=2 outgoing branches")
        if k == "join" and indeg.get(e["id"], 0) < 2:
            warns.append(f"join '{e['id']}' should have >=2 incoming branches")
    for i, ed in enumerate(edges):
        if ed.get("type") in ("waste", "discharge"):
            t = ents_by_id.get(ed.get("to"))
            if t and t.get("kind") not in ("waste", "end", "termination"):
                warns.append(f"edge[{i}] {ed['type']} should point to a "
                             "waste/end sink, not a regular component")
    # group validation: assembly hierarchy + stage dependency
    groups = spec.get("groups", [])
    gids = {g.get("id") for g in groups if g.get("id")}
    gby_id = {g["id"]: g for g in groups if g.get("id")}
    for i, g in enumerate(groups):
        gid = g.get("id")
        if gid is None:
            warns.append(f"group[{i}] missing 'id'")
            continue
        for m in (g.get("members") or []):
            if m not in idset and m not in gids:
                warns.append(f"group '{gid}' member '{m}' is neither an entity "
                             "nor a group")
        par = g.get("parent")
        if par:
            if par not in gids:
                warns.append(f"group '{gid}' parent '{par}' not found")
            else:
                seen = {gid}
                cur = par
                while cur in gby_id and cur not in seen:
                    seen.add(cur)
                    cur = gby_id[cur].get("parent")
                if cur in seen:
                    warns.append(f"group '{gid}' has a parent cycle")
        if g.get("kind") == "stage":
            for d in (g.get("depends_on") or []):
                if d not in gids:
                    warns.append(f"stage '{gid}' depends_on unknown stage '{d}'")
    # stage depends_on cycle detection (DFS)
    dep_edges = {gid: [d for d in g.get("depends_on") or [] if d in gids]
                 for gid, g in gby_id.items()}
    color = {}

    def _dep_dfs(u):
        color[u] = 1
        for v in dep_edges.get(u, []):
            if color.get(v, 0) == 1:
                return [u, v]
            if color.get(v, 0) == 0:
                cyc = _dep_dfs(v)
                if cyc:
                    return cyc
        color[u] = 2
        return None

    for u in gids:
        if color.get(u, 0) == 0:
            cyc = _dep_dfs(u)
            if cyc:
                warns.append(f"stage depends_on cycle: {cyc[0]} -> {cyc[1]}")
                break
    # legend consistency: every distinct edge type used should appear in legend
    used_types = {ed.get("type") for ed in edges if ed.get("type")}
    legend_types = {it.get("type") for it in (spec.get("legend") or {}).get("items", [])}
    missing = used_types - legend_types
    if missing and len(used_types) > 1:
        warns.append(f"legend missing flow type(s): {sorted(missing)}")
    if not ents and not edges:
        warns.append("spec has no entities/edges")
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
            if e.get("step_suffix"):
                enc += e["step_suffix"]
        if kind in ("fork", "join"):
            enc = f"parallel {kind} bar"
        if isinstance(e.get("value"), (int, float)) and e.get("color_scale"):
            enc += f"; fill encodes value {e['value']:g}"
        glyphs.append({"id": f"entity-{e['id']}", "kind": "entity",
                       "label": e.get("label", e["id"]),
                       "entity_kind": kind,
                       "shape": shape,
                       "step_number": e.get("step_number"),
                       "step_suffix": e.get("step_suffix", ""),
                       "params": e.get("params", []),
                       "ports": [p.get("id") if isinstance(p, dict) else str(p)
                                 for p in (e.get("ports") or [])],
                       "value": e.get("value"),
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
        if isinstance(ed.get("value"), (int, float)) and ed.get("width_scale"):
            enc += f"; width encodes value {ed['value']:g}"
        if ed.get("confidence") == "uncertain":
            enc += "; uncertain (gray dashed)"
        glyphs.append({"id": f"edge-{i}", "kind": "edge",
                       "from": ed.get("from"), "to": ed.get("to"),
                       "from_port": ed.get("from_port"),
                       "to_port": ed.get("to_port"),
                       "type": ed.get("type", "undirected"),
                       "label": ed.get("label", ""),
                       "confidence": ed.get("confidence", "certain"),
                       "value": ed.get("value"),
                       "encoding": enc,
                       "source": ed.get("source", "")})
    for i, g in enumerate(spec.get("groups", [])):
        gkind = g.get("kind", "stage")
        enc = {"stage": "stage/container (technical route)",
               "assembly": "assembly unit (part containment)",
               "unit": "assembly unit (part containment)"}.get(
            gkind, f"container ({gkind})")
        glyphs.append({"id": f"group-{i}", "kind": "group",
                       "label": g.get("label", g.get("id", "")),
                       "group_kind": gkind,
                       "goal": g.get("goal", ""),
                       "inputs": g.get("inputs", []),
                       "outputs": g.get("outputs", []),
                       "methods": g.get("methods", []),
                       "depends_on": g.get("depends_on", []),
                       "parent": g.get("parent", ""),
                       "members": g.get("members", []),
                       "encoding": enc,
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
