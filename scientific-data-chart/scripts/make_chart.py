#!/usr/bin/env python3
"""Scientific data-chart renderer for the 'scientific-data-chart' Skill.

Reads a chart spec (JSON) and renders a grouped bar / line / scatter / box /
heatmap chart (or a multi-panel composition) with matplotlib, exporting:

  *.svg   editable layered source (text as <text>, per-glyph gid)
  *.png   300 dpi raster preview
  *.pdf   vector PDF with selectable, embedded-font text
  *.spec.json        normalized spec (regenerate)
  *.data-map.json    glyph <-> source-field/row bidirectional map
  *.manifest.json    renderer, export checks and validation warnings

The spec is the single source of truth. Every glyph (bar, point, cell, box)
carries a `source` and is recorded in data-map.json, so each visual element can
be traced back to a source field/row and each source value to a glyph.

No statistical computation is performed: values, errors, quartiles, p-values
and sample sizes are plotted exactly as given in the spec.
"""

import argparse
import json
import subprocess
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import cbook, font_manager
import numpy as np

# Editable text in exports (SVG <text>, PDF embedded TrueType)
matplotlib.rcParams["svg.fonttype"] = "none"
matplotlib.rcParams["pdf.fonttype"] = 42
matplotlib.rcParams["ps.fonttype"] = 42

MM_PER_INCH = 25.4

# Reusable journal/team style presets. `style` in the spec may be a preset
# name or an inline dict overriding these keys.
STYLES = {
    "nature": {
        "font_family": "Noto Sans CJK SC, DejaVu Sans, sans-serif",
        "base_pt": 7.0, "line_pt": 0.7, "tick_pt": 0.7, "tick_len": 1.8,
        "palette": ["#4c72b0", "#dd8452", "#55a868", "#c44e52", "#8172b2",
                    "#937860", "#da8bc3", "#8c8c8c"],
        "left_mm": 16, "right_mm": 4, "top_mm": 5, "bottom_mm": 12,
        "grid": False,
    },
    "cell": {
        "font_family": "Noto Sans CJK SC, DejaVu Sans, sans-serif",
        "base_pt": 6.5, "line_pt": 0.5, "tick_pt": 0.5, "tick_len": 1.6,
        "palette": ["#0072B2", "#D55E00", "#009E73", "#CC79A7", "#56B4E9"],
        "left_mm": 15, "right_mm": 4, "top_mm": 4, "bottom_mm": 11,
        "grid": False,
    },
    "aaas": {
        "font_family": "Noto Sans CJK SC, DejaVu Sans, sans-serif",
        "base_pt": 7.5, "line_pt": 0.8, "tick_pt": 0.8, "tick_len": 2.0,
        "palette": ["#3B6FB6", "#D98880", "#76B041", "#C39BD3", "#F0B27A"],
        "left_mm": 17, "right_mm": 4, "top_mm": 5, "bottom_mm": 13,
        "grid": False,
    },
}


def which(name):
    return subprocess.run(["which", name], capture_output=True, text=True).returncode == 0


def _run(cmd, **kw):
    return subprocess.run(cmd, capture_output=True, text=True, **kw)


def find_cjk_font():
    """Return (family, file) of an installed CJK font, or (None, None)."""
    if which("fc-match"):
        try:
            fam = _run(["fc-match", "-f", "%{family}", "Noto Sans CJK SC"]).stdout
            path = _run(["fc-match", "-f", "%{file}", "Noto Sans CJK SC"]).stdout.strip()
            if path:
                return (fam.split(",")[0].strip(), path)
        except Exception:
            pass
    for name in font_manager.findSystemFonts():
        base = Path(name).name.lower()
        if "cjk" in base or "notosanssc" in base:
            return (font_manager.FontProperties(fname=name).get_name(), name)
    return (None, None)


def _setup_font(style):
    fams = [f.strip() for f in
            str(style.get("font_family", "DejaVu Sans")).split(",") if f.strip()]
    chain = list(fams)
    cjk = find_cjk_font()
    if cjk[1]:
        try:
            registered = font_manager.FontProperties(fname=cjk[1]).get_name()
        except Exception:
            registered = None
        if registered:
            aliases = {"Noto Sans CJK SC", "Noto Sans CJK JP", "Noto Sans CJK TC",
                       "Noto Sans SC", "Noto Sans TC", "Noto Sans CJK"}
            chain = [registered] + [f for f in fams if f not in aliases]
    chain = [c for c in dict.fromkeys(chain) if c]
    chain = chain + ["DejaVu Sans", "sans-serif"]
    matplotlib.rcParams["font.family"] = chain
    matplotlib.rcParams["axes.unicode_minus"] = False


def style_of(spec):
    st = spec.get("style", "nature")
    base = dict(STYLES.get(st, STYLES["nature"]))
    if isinstance(st, dict):
        base.update(st)
    return base


def _palette(style, n):
    pal = style.get("palette", STYLES["nature"]["palette"])
    return [pal[i % len(pal)] for i in range(n)]


def _series_color(s, default):
    return s.get("color", default)


def _nan(v):
    """Coerce a possibly-missing value to float, NaN for None/non-numeric."""
    if v is None:
        return np.nan
    try:
        return float(v)
    except (TypeError, ValueError):
        return np.nan


def _json_safe(obj):
    """Replace NaN/Infinity (invalid JSON) with None, recursively."""
    if isinstance(obj, float) and (obj != obj or obj in (float("inf"), float("-inf"))):
        return None
    if isinstance(obj, dict):
        return {k: _json_safe(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_json_safe(v) for v in obj]
    return obj


# --------------------------------------------------------------------------
# Per-chart renderers. Each returns (glyphs: list[dict], warnings: list[str]).
# --------------------------------------------------------------------------

def _bar(ax, chart, style, pal, base_pt):
    cats = chart.get("categories", [])
    series = [s for s in chart.get("series", []) if "values" in s]
    n_cat = max(len(cats), 1)
    n_ser = max(len(series), 1)
    x = np.arange(n_cat)
    width = 0.8 / n_ser
    glyphs, warns = [], []
    for j, s in enumerate(series):
        raw_vals = s.get("values", [])
        vals = [_nan(v) for v in raw_vals]
        errs = [_nan(v) for v in s.get("errors")] if s.get("errors") is not None else None
        if errs is not None and len(errs) != len(vals):
            errs = None  # length mismatch flagged by validate()
        color = _series_color(s, pal[j % len(pal)])
        n_show = s.get("n")
        lab = s.get("label", f"series-{j}")
        if isinstance(n_show, (int, float)):
            lab = f"{lab} (n={int(n_show)})"
        bar = ax.bar(x + (j - (n_ser - 1) / 2) * width, vals, width,
                     yerr=errs, capsize=2.0, label=lab, color=color,
                     edgecolor="none", error_kw=dict(lw=0.6, ecolor="#333333"))
        for i, r in enumerate(bar.patches):
            gid = f"bar-{j}-{i}"
            r.set_gid(gid)
            glyphs.append({"id": gid, "kind": "bar", "series": s.get("label", f"series-{j}"),
                           "category": cats[i] if i < len(cats) else i,
                           "value": raw_vals[i] if i < len(raw_vals) else None,
                           "error": (s.get("errors")[i] if s.get("errors")
                                     and i < len(s["errors"]) else None),
                           "error_kind": s.get("error_kind"),
                           "n": n_show if isinstance(n_show, (int, float)) else None,
                           "color": color,
                           "encoding": "bar height ∝ value (linear y, baseline 0)",
                           "source": s.get("source", "")})
    if cats:
        ax.set_xticks(x)
        ax.set_xticklabels([str(c) for c in cats])
    return glyphs, warns


def _line(ax, chart, style, pal, base_pt):
    series = [s for s in chart.get("series", []) if "values" in s]
    cats = chart.get("categories", [])
    xv = chart.get("x_values")
    glyphs, warns = [], []
    for j, s in enumerate(series):
        raw_vals = s.get("values", [])
        vals = [_nan(v) for v in raw_vals]
        errs = [_nan(v) for v in s.get("errors")] if s.get("errors") is not None else None
        if errs is not None and len(errs) != len(vals):
            errs = None  # length mismatch flagged by validate()
        xs = xv if xv is not None and len(xv) == len(vals) else np.arange(len(vals))
        color = _series_color(s, pal[j % len(pal)])
        n_show = s.get("n")
        lab = s.get("label", f"series-{j}")
        if isinstance(n_show, (int, float)):
            lab = f"{lab} (n={int(n_show)})"
        marker = s.get("marker", "o")
        line = ax.errorbar(xs, vals, yerr=errs, fmt=marker + "-", label=lab,
                           color=color, ms=3, lw=style.get("line_pt", 0.7),
                           capsize=2.0, elinewidth=0.6, ecolor=color)
        line[0].set_gid(f"line-{j}")
        for i, v in enumerate(raw_vals):
            glyphs.append({"id": f"point-{j}-{i}", "kind": "point",
                           "series": s.get("label", f"series-{j}"),
                           "x": xs[i], "value": v,
                           "error": (s.get("errors")[i] if s.get("errors")
                                     and i < len(s["errors"]) else None),
                           "error_kind": s.get("error_kind"),
                           "n": n_show if isinstance(n_show, (int, float)) else None,
                           "color": color,
                           "encoding": "point y position = value (linear)",
                           "source": s.get("source", "")})
    if xv is None and cats:
        ax.set_xticks(np.arange(len(cats)))
        ax.set_xticklabels([str(c) for c in cats])
    return glyphs, warns


def _scatter(ax, chart, style, pal, base_pt):
    series = [s for s in chart.get("series", []) if "x" in s and "y" in s]
    glyphs, warns = [], []
    for j, s in enumerate(series):
        raw_x = s.get("x", [])
        raw_y = s.get("y", [])
        if len(raw_x) != len(raw_y):
            warns.append(f"scatter series '{s.get('label', j)}': x/y length mismatch")
            continue
        xs = [_nan(v) for v in raw_x]
        ys = [_nan(v) for v in raw_y]
        xerr = [_nan(v) for v in s["xerr"]] if s.get("xerr") else None
        yerr = [_nan(v) for v in s["yerr"]] if s.get("yerr") else None
        color = _series_color(s, pal[j % len(pal)])
        lab = s.get("label", f"series-{j}")
        if isinstance(s.get("n"), (int, float)):
            lab = f"{lab} (n={int(s['n'])})"
        if xerr is not None or yerr is not None:
            eb = ax.errorbar(xs, ys, xerr=xerr, yerr=yerr, fmt="o", label=lab,
                             color=color, ms=3, lw=0, capsize=2.0,
                             elinewidth=0.6, ecolor=color, zorder=3)
            eb[0].set_gid(f"scatter-{j}")
        else:
            coll = ax.scatter(xs, ys, s=s.get("size", 18), label=lab, color=color,
                              edgecolors="white", linewidths=0.3, zorder=3)
            coll.set_gid(f"scatter-{j}")
        for i in range(len(raw_x)):
            glyphs.append({"id": f"point-{j}-{i}", "kind": "point",
                           "series": s.get("label", f"series-{j}"),
                           "x": raw_x[i], "value": raw_y[i],
                           "x_error": s.get("xerr", [None] * len(raw_x))[i]
                           if s.get("xerr") and i < len(s["xerr"]) else None,
                           "y_error": s.get("yerr", [None] * len(raw_x))[i]
                           if s.get("yerr") and i < len(s["yerr"]) else None,
                           "color": color,
                           "encoding": "point (x, y) position",
                           "source": s.get("source", "")})
    return glyphs, warns


def _box(ax, chart, style, pal, base_pt):
    series = [s for s in chart.get("series", [])
              if "values" in s or "stats" in s]
    glyphs, warns = [], []
    labels, bxp_data, raw_data, src_stats = [], [], [], []
    for j, s in enumerate(series):
        lab = s.get("label", f"series-{j}")
        if isinstance(s.get("n"), (int, float)):
            lab = f"{lab} (n={int(s['n'])})"
        labels.append(lab)
        st, raw, ss = None, None, None
        if s.get("values"):
            try:
                st = cbook.boxplot_stats(np.asarray(s["values"], dtype=float))[0]
            except Exception as e:
                warns.append(f"box series '{s.get('label', j)}' stat failed: {e}")
            raw = s["values"]
        elif s.get("stats") and len(s["stats"]) >= 5:
            mn, q1, med, q3, mx = (float(v) for v in s["stats"][:5])
            st = {"med": med, "q1": q1, "q3": q3, "whislo": mn, "whishi": mx,
                  "fliers": [], "mean": (q1 + med + q3) / 3.0}
            raw = s["stats"]
            ss = [mn, q1, med, q3, mx]
        else:
            warns.append(f"box series '{s.get('label', j)}' has no values/stats")
        bxp_data.append(st)
        raw_data.append(raw)
        src_stats.append(ss)
    if any(d is not None for d in bxp_data):
        bp = ax.bxp(bxp_data, showfliers=True, patch_artist=True, widths=0.55,
                    medianprops=dict(color="#333333", lw=1.0),
                    boxprops=dict(lw=0.8), whiskerprops=dict(lw=0.8),
                    capprops=dict(lw=0.8), flierprops=dict(ms=2.5))
        ax.set_xticks(np.arange(1, len(labels) + 1))
        ax.set_xticklabels(labels)
        for j, s in enumerate(series):
            color = _series_color(s, pal[j % len(pal)])
            if j < len(bp["boxes"]):
                bp["boxes"][j].set_facecolor(color)
                bp["boxes"][j].set_alpha(0.65)
                bp["boxes"][j].set_gid(f"box-{j}")
            d = bxp_data[j] if j < len(bxp_data) else None
            quartiles = None
            if src_stats[j]:
                quartiles = {"min": src_stats[j][0], "q1": src_stats[j][1],
                             "median": src_stats[j][2], "q3": src_stats[j][3],
                             "max": src_stats[j][4]}
            elif d is not None:
                quartiles = {"min": round(float(d["whislo"]), 4),
                             "q1": round(float(d["q1"]), 4),
                             "median": round(float(d["med"]), 4),
                             "q3": round(float(d["q3"]), 4),
                             "max": round(float(d["whishi"]), 4)}
            glyphs.append({"id": f"box-{j}", "kind": "box",
                           "series": s.get("label", f"series-{j}"),
                           "raw": raw_data[j], "quartiles": quartiles,
                           "n": s.get("n"), "color": color,
                           "encoding": "box-and-whisker (1.5-IQR whiskers)",
                           "source": s.get("source", "")})
    else:
        ax.set_xticks(np.arange(1, len(labels) + 1))
        ax.set_xticklabels(labels)
        for j, s in enumerate(series):
            glyphs.append({"id": f"box-{j}", "kind": "box",
                           "series": s.get("label", f"series-{j}"),
                           "raw": None, "quartiles": None, "n": s.get("n"),
                           "color": _series_color(s, pal[j % len(pal)]),
                           "encoding": "box-and-whisker (1.5-IQR whiskers)",
                           "source": s.get("source", "")})
    return glyphs, warns


def _heatmap(ax, chart, style, pal, base_pt):
    mat = chart.get("matrix")
    if mat is None:
        return [], ["heatmap missing 'matrix'"]
    try:
        mat = np.asarray([[np.nan if v is None else float(v) for v in row]
                          for row in mat], dtype=float)
    except (TypeError, ValueError) as e:
        return [], [f"heatmap matrix not numeric: {e}"]
    xl = chart.get("x_labels", [])
    yl = chart.get("y_labels", [])
    vmin = chart.get("vmin")
    vmax = chart.get("vmax")
    if vmin is None:
        vmin = float(np.nanmin(mat))
    if vmax is None:
        vmax = float(np.nanmax(mat))
    im = ax.imshow(mat, aspect="auto", cmap=chart.get("cmap", "viridis"),
                   vmin=vmin, vmax=vmax, origin="upper")
    im.set_gid("heatmap")
    if xl:
        ax.set_xticks(np.arange(len(xl)))
        ax.set_xticklabels([str(c) for c in xl])
    if yl:
        ax.set_yticks(np.arange(len(yl)))
        ax.set_yticklabels([str(c) for c in yl])
    cbar = ax.figure.colorbar(im, ax=ax, shrink=0.92, pad=0.02)
    if chart.get("color_label"):
        cbar.set_label(chart["color_label"], fontsize=base_pt * 0.9)
    glyphs, warns = [], []
    src = chart.get("source", "")
    for r in range(mat.shape[0]):
        for c in range(mat.shape[1]):
            glyphs.append({"id": f"cell-{r}-{c}", "kind": "cell",
                           "row": yl[r] if r < len(yl) else r,
                           "col": xl[c] if c < len(xl) else c,
                           "value": float(mat[r, c]),
                           "encoding": f"color = value in [{vmin:g},{vmax:g}] "
                                       f"({chart.get('cmap','viridis')})",
                           "source": src})
    return glyphs, warns


def _pie(ax, chart, style, pal, base_pt):
    """Pie/donut: sector angle encodes value/total. Each slice carries source."""
    raw = chart.get("values", [])
    labels = chart.get("labels", [])
    if not raw:
        return [], ["pie missing 'values'"]
    vals = [_nan(v) for v in raw]
    colors = _palette(style, len(vals))
    wedges, _texts, autotexts = ax.pie(
        vals, autopct=chart.get("autopct", "%1.1f%%"),
        colors=colors, startangle=chart.get("startangle", 90),
        counterclock=False, pctdistance=0.78)
    for w in wedges:
        w.set_edgecolor("white")
        w.set_linewidth(0.6)
    ax.axis("equal")
    total = sum(v for v in vals if v == v and v > 0) or 1.0
    srcs = chart.get("sources", [])
    glyphs = []
    for i, w in enumerate(wedges):
        gid = f"slice-{i}"
        w.set_gid(gid)
        glyphs.append({"id": gid, "kind": "slice",
                       "label": labels[i] if i < len(labels) else i,
                       "value": raw[i] if i < len(raw) else None,
                       "pct": round(vals[i] / total * 100, 2) if i < len(vals) else None,
                       "color": colors[i % len(colors)],
                       "encoding": "sector angle ∝ value / total",
                       "source": srcs[i] if i < len(srcs) else chart.get("source", "")})
    if labels:
        ax.legend(wedges, [str(l) for l in labels], frameon=False,
                  fontsize=base_pt * 0.85, loc=chart.get("legend_loc", "best"))
    return glyphs, []


RENDERERS = {"bar": _bar, "line": _line, "scatter": _scatter,
             "box": _box, "heatmap": _heatmap, "pie": _pie}


def _add_significance(ax, chart, glyphs, base_pt):
    """Brackets + star/p-value text above bar categories (bar charts)."""
    sig = chart.get("significance", [])
    warns = []
    if not sig:
        return warns
    ylim = ax.get_ylim()
    top = ylim[1]
    span = (ylim[1] - ylim[0]) or 1.0
    for k, s in enumerate(sig):
        try:
            i, j = int(s["between"][0]), int(s["between"][1])
        except Exception:
            warns.append(f"significance[{k}]: 'between' must be two category indices")
            continue
        h = top + span * 0.03 * (k + 1)
        txt = s.get("stars") or s.get("p") or ""
        ax.plot([i, i, j, j], [h, h + span * 0.015, h + span * 0.015, h],
                lw=0.5, color="#333333", clip_on=False)
        ax.text((i + j) / 2, h + span * 0.025, str(txt), ha="center",
                va="bottom", fontsize=base_pt * 0.9, clip_on=False)
    ax.set_ylim(top=top + span * 0.04 * (len(sig) + 0.5))
    return warns


def render_chart(ax, chart, style, base_pt):
    kind = chart.get("kind", "bar")
    fn = RENDERERS.get(kind, _bar)
    pal = _palette(style, max(len(chart.get("series", [])), len(chart.get("values", []))) + 1)
    glyphs, warns = fn(ax, chart, style, pal, base_pt)
    warns += _add_significance(ax, chart, glyphs, base_pt)
    if kind != "pie":
        ax.set_xlabel(chart.get("x_label", ""), fontsize=base_pt)
        ax.set_ylabel(chart.get("y_label", ""), fontsize=base_pt)
        if chart.get("y_scale") == "log":
            ax.set_yscale("log")
        if chart.get("x_scale") == "log":
            ax.set_xscale("log")
    ax.tick_params(labelsize=base_pt * 0.9)
    # rotate long category labels (explicit degrees or auto)
    rot = chart.get("rotate_labels")
    cats = chart.get("categories", [])
    if rot is None and kind != "pie" and any(len(str(c)) > 8 for c in cats):
        rot = 45
    if rot:
        plt.setp(ax.get_xticklabels(), rotation=rot, ha="right")
    if kind not in ("heatmap", "box", "pie"):
        if chart.get("series"):
            ax.legend(frameon=False, fontsize=base_pt * 0.85,
                      loc=chart.get("legend_loc", "best"))
    return glyphs, warns


# --------------------------------------------------------------------------
# Validation (label / unit / magnitude / legend / error / n / overflow)
# --------------------------------------------------------------------------

def validate(chart, glyphs, warns):
    """Append non-rendering validation warnings. Returns warnings list."""
    kind = chart.get("kind", "bar")
    x_label = chart.get("x_label", "")
    y_label = chart.get("y_label", "")
    if kind == "heatmap":
        if not chart.get("color_label"):
            warns.append("heatmap missing color_label (unit/meaning of the color scale)")
    elif kind == "box":
        if not y_label:
            warns.append("box chart missing y_label (with unit)")
    elif kind == "pie":
        if not chart.get("labels"):
            warns.append("pie missing 'labels'")
        if not chart.get("values"):
            warns.append("pie missing 'values'")
    else:
        if not x_label or not y_label:
            warns.append("axis label missing: provide x_label and y_label "
                         "(with unit in parentheses)")
    series = chart.get("series", [])
    for s in series:
        if s.get("errors") and not s.get("error_kind"):
            warns.append(f"series '{s.get('label')}': errors present but error_kind "
                         "(SD/SEM/CI) not declared")
        if s.get("errors") and not s.get("n"):
            warns.append(f"series '{s.get('label')}': error bars without sample size n "
                         "(journals require n for SD/SEM)")
        if not s.get("source"):
            warns.append(f"series '{s.get('label')}': missing source")
        # data-quality checks
        vals = s.get("values")
        if vals is not None:
            if len(vals) == 0:
                warns.append(f"series '{s.get('label')}': empty values")
            else:
                n_nan = sum(1 for v in vals
                            if v is None or (isinstance(v, float) and v != v))
                if n_nan:
                    warns.append(f"series '{s.get('label')}': {n_nan} missing/NaN values")
                errs = s.get("errors")
                if errs is not None and len(errs) != len(vals):
                    warns.append(f"series '{s.get('label')}': errors length "
                                 f"{len(errs)} != values length {len(vals)}")
                for i, v in enumerate(vals):
                    if (isinstance(v, (int, float)) and errs and i < len(errs)
                            and isinstance(errs[i], (int, float))
                            and abs(errs[i]) > abs(v) and v != 0):
                        warns.append(f"series '{s.get('label')}'[{i}]: error "
                                     f"{errs[i]:g} > value {v:g} — check error magnitude")
                        break
    if kind == "bar":
        neg = [v for s in series for v in s.get("values", [])
               if isinstance(v, (int, float)) and v < 0]
        if neg:
            warns.append("bar chart has negative value(s) — bar baseline is 0; "
                         "consider a different encoding")
    if chart.get("y_scale") == "log" or chart.get("x_scale") == "log":
        vals = [g["value"] for g in glyphs
                if isinstance(g.get("value"), (int, float))]
        nonpos = [v for v in vals if v <= 0]
        if nonpos:
            warns.append(f"log scale with {len(nonpos)} non-positive value(s) "
                         "— they will be dropped by matplotlib")
    for c in chart.get("categories", []):
        if len(str(c)) > 12:
            warns.append(f"long category label '{c}' may overlap — rotate or abbreviate")
            break
    pos = [g["value"] for g in glyphs
           if isinstance(g.get("value"), (int, float)) and g["value"] > 0]
    if len(pos) >= 2:
        lo, hi = min(pos), max(pos)
        if hi / lo > 1000:
            warns.append(f"positive value range spans {hi/lo:.1g}x — "
                         "consider log scale or a magnitude note")
    if chart.get("significance"):
        for s in chart.get("significance"):
            if "p" not in s and "stars" not in s:
                warns.append("significance entry has neither p nor stars")
            if not s.get("source"):
                warns.append("significance entry missing source")
    return warns


def check_exports(svg_path, png_path, pdf_path, page, record):
    """Return an export-check dict; record renderers."""
    W_mm = float(page.get("width_mm", 89))
    H_mm = float(page.get("height_mm", 70))
    dpi = int(page.get("dpi", 300))
    checks = {"expected_size_mm": [W_mm, H_mm], "svg_exists": svg_path.exists()}
    if png_path.exists():
        try:
            from PIL import Image
            with Image.open(png_path) as im:
                w, h = im.size
                checks["png"] = {"size_px": [w, h], "mode": im.mode,
                                 "effective_dpi": round(w * MM_PER_INCH / W_mm)}
        except Exception as e:
            checks["png"] = {"error": str(e)}
    else:
        checks["png"] = None
    if pdf_path.exists():
        txt = ""
        if which("pdftotext"):
            r = _run(["pdftotext", str(pdf_path), "-"])
            txt = (r.stdout or "")[:200]
        checks["pdf"] = {"exists": True, "bytes": pdf_path.stat().st_size,
                         "text_selectable": bool(txt.strip())}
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
    page = spec.get("page", {})
    style = style_of(spec)
    _setup_font(style)
    base_pt = float(style.get("base_pt", 7.0))

    charts = spec.get("panels") or [spec.get("chart")]
    charts = [c for c in charts if c]
    if not charts:
        print("error: spec has no 'chart' or 'panels'", file=sys.stderr)
        return 2

    n_panels = len(charts)
    ncols = int(spec.get("ncols", n_panels))
    nrows = int(np.ceil(n_panels / ncols))
    panel_labels = [c.get("panel_label", page.get("panel_label", ""))
                    for c in charts]
    if n_panels == 1:
        panel_labels[0] = panel_labels[0] or page.get("panel_label", "")

    # page.width_mm/height_mm are the TOTAL figure size; subplots divide it
    # equally into nrows x ncols panels.
    fig = plt.figure(figsize=(page.get("width_mm", 89) / MM_PER_INCH,
                              page.get("height_mm", 70) / MM_PER_INCH))
    axes = fig.subplots(nrows, ncols, squeeze=False) if n_panels > 1 else None
    all_glyphs, all_warns = [], []
    for idx, chart in enumerate(charts):
        if axes is not None:
            r, c = divmod(idx, ncols)
            ax = axes[r][c]
        else:
            ax = fig.add_subplot(1, 1, 1)
        glyphs, warns = render_chart(ax, chart, style, base_pt)
        all_warns += warns
        for g in glyphs:
            g["panel"] = panel_labels[idx] or str(idx + 1)
        all_glyphs += glyphs
    # per-panel labels
    if axes is not None:
        for idx in range(n_panels):
            r, c = divmod(idx, ncols)
            if panel_labels[idx]:
                axes[r][c].set_title(panel_labels[idx], loc="left",
                                     fontsize=base_pt * 1.3, fontweight="bold")
    else:
        if panel_labels[0]:
            fig.axes[0].set_title(panel_labels[0], loc="left",
                                  fontsize=base_pt * 1.3, fontweight="bold")

    # validate on the primary chart's data + all glyphs
    all_warns = validate(charts[0], all_glyphs, all_warns)

    svg_path = outdir / (args.name + ".svg")
    png_path = outdir / (args.name + ".png")
    pdf_path = outdir / (args.name + ".pdf")
    dpi = int(page.get("dpi", 300))
    record = {"svg": str(svg_path), "png": None, "pdf": None}

    try:
        fig.savefig(svg_path, format="svg")
    except Exception as e:
        all_warns.append(f"svg save failed: {e}")
    if not args.no_export:
        try:
            fig.savefig(png_path, format="png", dpi=dpi)
            record["png"] = "matplotlib"
        except Exception as e:
            all_warns.append(f"png save failed: {e}")
        try:
            fig.savefig(pdf_path, format="pdf")
            record["pdf"] = "matplotlib"
        except Exception as e:
            all_warns.append(f"pdf save failed: {e}")
    plt.close(fig)

    checks = check_exports(svg_path, png_path, pdf_path, page, record)
    (outdir / (args.name + ".spec.json")).write_text(
        json.dumps(spec, ensure_ascii=False, indent=1), encoding="utf-8")
    source_index = {}
    for g in all_glyphs:
        src = g.get("source", "")
        if src:
            source_index.setdefault(src, []).append(g["id"])
    (outdir / (args.name + ".data-map.json")).write_text(
        json.dumps(_json_safe({"chart": charts[0], "glyphs": all_glyphs,
                               "source_index": source_index,
                               "axes": {"x_label": charts[0].get("x_label", ""),
                                        "y_label": charts[0].get("y_label", "")},
                               "style": style}),
                   ensure_ascii=False, indent=1), encoding="utf-8")
    manifest = {"spec": spec, "renderers": {"png": record["png"], "pdf": record["pdf"]},
                "checks": checks, "validation_warnings": all_warns,
                "glyph_count": len(all_glyphs)}
    (outdir / (args.name + ".manifest.json")).write_text(
        json.dumps(_json_safe(manifest), ensure_ascii=False, indent=1),
        encoding="utf-8")

    print(json.dumps({"name": args.name, "svg": str(svg_path),
                      "png": str(png_path) if png_path.exists() else None,
                      "pdf": str(pdf_path) if pdf_path.exists() else None,
                      "renderers": record, "checks": checks,
                      "validation_warnings": all_warns,
                      "glyph_count": len(all_glyphs)}, ensure_ascii=False, indent=1))
    if not png_path.exists() and not pdf_path.exists():
        print("[warn] PNG/PDF export failed; editable SVG only", file=sys.stderr)
        return 3
    return 0


if __name__ == "__main__":
    sys.exit(main())
