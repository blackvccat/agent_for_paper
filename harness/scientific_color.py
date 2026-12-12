"""Offline manuscript signal extraction and print-size color roles, independent of any paper."""
from __future__ import annotations

import colorsys
from collections import Counter, defaultdict
from copy import deepcopy
import hashlib
import json
import math
from pathlib import Path
import re

import fitz
from PIL import Image

from .themes import load_theme


KINDS = ("auto", "architecture", "line", "bar", "categorical", "sequential", "diverging")
ROLES = {"ink", "structure", "focus", "focus_panel", "muted", "plain", "secondary", "neutral", "preserve"}


def digest(obj):
    return hashlib.sha256(json.dumps(obj, sort_keys=True, allow_nan=False, separators=(",", ":")).encode()).hexdigest()


def rgb(color):
    if not isinstance(color, str) or not re.fullmatch(r"#[\da-fA-F]{6}", color):
        raise ValueError(f"Expected opaque sRGB color, got {color!r}")
    return tuple(v / 255 for v in bytes.fromhex(color[1:]))


def hexcolor(values):
    return "#" + bytes(max(0, min(255, round(v * 255))) for v in values).hex().upper()


def luminance(color):
    def linear(x):
        return x / 12.92 if x <= .04045 else ((x + .055) / 1.055) ** 2.4
    return sum(linear(x) * w for x, w in zip(rgb(color), (.2126, .7152, .0722)))


def contrast(a, b):
    low, high = sorted((luminance(a), luminance(b)))
    return (high + .05) / (low + .05)


def inspect_pdf(path):
    """Count bounded page votes. Ignore linked text and single text occurrences."""
    raw = Path(path).read_bytes()
    votes, pages, kinds = Counter(), defaultdict(set), Counter()
    with fitz.open(stream=raw, filetype="pdf") as doc:
        if doc.needs_pass or not len(doc):
            raise ValueError("Need a readable PDF with pages")
        for page in doc:
            samples = defaultdict(Counter)
            links = [item["from"] * page.derotation_matrix for item in page.get_links() if "from" in item]

            def sample(kind, values, count=1):
                if values is None or len(values) != 3:
                    return
                h, l, sat = colorsys.rgb_to_hls(*values)
                if max(values) - min(values) >= .105 and .09 < l < .94 and sat >= .14:
                    samples[kind][hexcolor(values)] += count

            for row in page.get_drawings():
                if not (row["rect"] * page.rotation_matrix).intersects(page.rect) and not row["rect"].is_empty:
                    continue
                for key in ("color", "fill"):
                    if (row.get("stroke_opacity" if key == "color" else "fill_opacity") or 0) >= .85:
                        sample("vector", row.get(key))
            for block in page.get_text("dict", flags=0)["blocks"]:
                for line in block.get("lines", []):
                    for span in line["spans"]:
                        if not any(r.intersects(span["bbox"]) for r in links):
                            sample("text", tuple(v / 255 for v in fitz.sRGB_to_rgb(span["color"])))
            # Bound raster cost by physical page area, never decompress arbitrary source images into Python.
            if page.get_image_info():
                pix = page.get_pixmap(matrix=fitz.Matrix(256 / max(page.rect.width, page.rect.height), 256 / max(page.rect.width, page.rect.height)),
                                      colorspace=fitz.csRGB, alpha=False, annots=False)
                pixels = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
                for n, values in pixels.getcolors(pix.width * pix.height):
                    if n >= 12:
                        sample("raster_page", tuple(v / 255 for v in values), n)
            for kind, counts in samples.items():
                for color, count in counts.most_common(32):
                    if kind == "text" and count < 2:
                        continue
                    weight = {"vector": min(7, count), "text": min(3, count),
                              "raster_page": min(2, count / 50)}[kind]
                    votes[color] += weight
                    pages[color].add(page.number + 1)
                    kinds[kind] += 1
        num_pages = len(doc)
    candidates = [dict(rgb=c, hue=round(colorsys.rgb_to_hls(*rgb(c))[0] * 360, 2),
                       weight=round(v, 3), pages=sorted(pages[c])[:12])
                  for c, v in sorted(votes.items(), key=lambda kv: (-kv[1], kv[0]))[:24]]
    return dict(source_sha256=hashlib.sha256(raw).hexdigest(), pages=num_pages,
                sources=dict(kinds), candidates=candidates,
                weak=not candidates or candidates[0]["weight"] < 2 or not (kinds["vector"] or kinds["text"]))


def _distance(h, target):
    return abs((h - target + 180) % 360 - 180)


def select_colors(evidence, theme, mode):
    palette = load_theme(theme)["palette"]
    colors = evidence["candidates"]
    mono = mode == "mono" or (mode == "auto" and (evidence["weak"] or theme == "ieee_systems"))
    if mode not in ("auto", "mono", "color"):
        raise ValueError("Expected auto, mono or color mode")
    # Choose among the paper's repeated hues, not a fixed list of swatches.
    def choose(center, avoid=None):
        suitable = [c for c in colors if c["weight"] >= 1 and
                    (avoid is None or _distance(c["hue"], avoid) >= 70)]
        if not suitable:
            return None
        return max(suitable, key=lambda c: math.log1p(c["weight"]) * .25 - _distance(c["hue"], center) / 60)

    base = choose(211)
    cool = base["hue"] if base else colorsys.rgb_to_hls(*rgb(palette["accent"]))[0] * 360
    # A warm-only manuscript keeps its warm anchor for the focus.
    derived_base = bool(base and _distance(cool, 32) < 65)
    if derived_base:
        cool = (cool + 180) % 360
    warm = choose(32, cool)
    emphasis = warm["hue"] if warm and _distance(warm["hue"], 32) < 70 else (cool + 180) % 360
    if not mono and not colors:
        reason = "theme_fallback"
    elif mono:
        reason = "requested_monochrome" if mode == "mono" else "weak_evidence_or_print_theme"
    else:
        paired = not derived_base and warm and emphasis == warm["hue"]
        reason = "source_pair" if paired else "derived_complement"

    def paint(hue, saturation, lightness, minimum=0, backgrounds=()):
        for i in range(101):
            result = hexcolor(colorsys.hls_to_rgb((hue % 360) / 360, max(0, lightness - .01*i),
                                                  0 if mono else saturation))
            if all(contrast(result, bg) >= minimum for bg in backgrounds):
                return result
        raise ValueError("No accessible foreground")

    white = hexcolor((1, 1, 1))
    p = {"paper": white, "card": paint(cool, .18, .961),
         "surface": paint(cool, .44, .948), "tint": paint(emphasis, .62, .948)}
    backgrounds = tuple(p.values())
    p.update(ink=paint(cool, .24, .15), muted=paint(cool, .15, .37, 5, backgrounds),
             line=paint(cool, .13, .46, 3, backgrounds), boundary=paint(cool, .11, .71),
             structure=paint(cool, .32, .33, 5.3, backgrounds),
             focus=paint(emphasis, .72, .29 if not mono else .21, 5.6, backgrounds),
             rule=paint(emphasis, .78, .45, 3.25, backgrounds),
             shade=paint(cool, .23, .837), soft=paint(cool, .10, .785),
             guide=paint(cool, .10, .635))
    return p, paint, dict(mode="mono" if mono else "color", reason=reason,
                          structure_hue=round(cool, 2), focus_hue=round(emphasis, 2))


def classify(scene, intent):
    typ = intent.get("type", "auto")
    if typ not in KINDS:
        raise ValueError(f"Unknown figure type {typ!r}")
    if typ != "auto":
        return typ
    if "domain" in intent:
        return "diverging" if "center" in intent else "sequential"
    if scene.get("connectors") or any(o.get("type") in ("encoder_block","operator","tensor_stack")
                                      for o in scene["objects"]):
        return "architecture"
    line = bar = False
    for obj in scene["objects"]:
        bar |= bool(obj.get("bars") or obj.get("groups") or obj.get("group_bars"))
        line |= bool(obj.get("series") or obj.get("points"))
    if bar and not line:
        return "bar"
    if line and not bar:
        return "line"
    return "categorical" if line and bar else "architecture"


def _number(value):
    if isinstance(value, bool) or not isinstance(value, (float, int)) or not math.isfinite(value):
        raise ValueError("Numeric scale needs finite real values")
    return value

def _lock_reference(obj, original):
    """Resolve named paints before replacing the theme palette, including nested marks."""
    if isinstance(obj, list):
        for child in obj:
            _lock_reference(child, original)
    elif isinstance(obj, dict):
        for key, value in obj.items():
            if isinstance(value, (list, dict)):
                _lock_reference(value, original)
            elif key in {"color", "stroke", "fill"} or key.endswith("_color"):
                obj[key] = original.get(value, value)


def bind(scene, evidence, kind="auto", mode="auto"):
    """Map declared semantics and topology to colors. Do not infer a scientific contribution."""
    result = deepcopy(scene)
    if result.get("typography", {}).get("source_sha256", evidence["source_sha256"]) != evidence["source_sha256"]:
        raise ValueError("Color and typography refer to different source PDFs")
    intent = result.setdefault("color_intent", {})
    if kind != "auto":
        intent["type"] = kind
    if mode != "auto":
        intent["mode"] = mode
    figure_type = classify(result, intent)
    p, paint, selection = select_colors(evidence, result.get("theme", "acl_compact"), intent.get("mode", "auto"))
    mono = selection["mode"] == "mono"
    base, warm = selection["structure_hue"], selection["focus_hue"]
    objects = result["objects"]
    wires = result.get("connectors", [])
    ids = {o["id"] for o in objects + wires}
    roles = dict(intent.get("roles", {}))
    if len(ids) != len(objects) + len(wires) or set(roles) - ids or set(roles.values()) - ROLES:
        raise ValueError("Unknown color role, missing object or duplicate ID")
    original = {**load_theme(result.get("theme", "acl_compact"))["palette"], **result.get("palette", {})}
    for obj in objects + wires:
        # Resolve every explicit paint before replacing its palette, including shorthand points.
        _lock_reference(obj, original)
        if roles.get(obj["id"]) == "preserve":
            typ = obj.get("type", "connector")
            if typ in ("box", "group_panel"):
                required = ("fill", "stroke")
            elif typ in ("math", "text", "divider", "connector", "panel_label"):
                required = ("color",)
            elif typ == "image" or (typ == "mini_plot" and obj.get("plot_type", "basic") == "basic"
                                    and not obj.get("group_bars")):
                required = ()
            else:
                raise ValueError(f"Cannot preserve implicit paint in {typ}. Declare explicit primitives.")
            if any(k not in obj for k in required):
                raise ValueError("Explicit paint is required for preserve")
    lookup = {o["id"]: o for o in objects}
    focus_panels = {key for key in roles if roles[key] == "focus_panel"}
    for key in focus_panels:
        if lookup.get(key, {}).get("type") != "group_panel":
            raise ValueError("focus_panel must be a visible group_panel")

    def under_focus(key):
        seen = set()
        while key in lookup:
            if key in seen:
                raise ValueError("Cyclic panel ancestry")
            if key in focus_panels:
                return True
            seen.add(key)
            key = lookup[key].get("parent")
        return False

    def infer(wire):
        if any(under_focus(wire[end]["id"]) for end in ("from", "to")):
            return "focus"
        phase = wire.get("semantics", {}).get("phase")
        if phase == "inference":
            return "structure"
        if phase == "training" or wire.get("dashed"):
            return "secondary"
        return "ink"

    result["background"] = p["paper"]
    palette = result.setdefault("palette", {})
    palette.update(ink=p["ink"], muted=p["muted"], accent=p["structure"], secondary=p["focus"],
                   paper=p["paper"], surface_start=p["surface"], surface_end=p["surface"],
                   highlight=p["shade"], guide=p["guide"], outline=p["line"])
    warnings = []
    if evidence["weak"]:
        warnings.append("Weak document style evidence. Check the original and the chosen mode.")
    if figure_type == "architecture" and not ({"focus", "focus_panel"} & set(roles.values())):
        warnings.append("No scientific focus declared. Confirm roles manually.")
    if result.get("theme") == "ieee_systems" and not mono:
        warnings.append("Color override for a monochrome theme. Verify print legibility.")
    for o in wires:
        key = o["id"]
        role = roles.setdefault(key, infer(o))
        if role != "preserve":
            o["color"] = p[{"secondary":"muted", "neutral":"ink", "plain":"ink"}.get(role, role)]
            if "head_color" in o:
                o["head_color"] = o["color"]

    scale = {}
    continuous = figure_type in ("sequential", "diverging")
    if continuous:
        low, high = map(_number, intent.get("domain", []))
        center = _number(intent["center"]) if figure_type == "diverging" else None
        if high <= low or (center is not None and not low < center < high):
            raise ValueError("Scale requires increasing domain and interior center")
        if center is not None and mono:
            raise ValueError("A diverging scale needs explicit color mode or redundant signed encoding")
        scale = dict(domain=[low, high], center=center, cells=0)

    def cell(value):
        value = _number(value)
        if not low <= value <= high:
            raise ValueError("Out-of-domain color value")
        if center is None:
            fraction, hue = (value-low)/(high-low), base
        elif value > center:
            fraction, hue = (value-center)/(high-center), warm
        else:
            fraction, hue = (center-value)/(center-low), base
        scale["cells"] += 1
        return paint(hue, .50, .975 - .70*fraction)

    # Series identity must survive panel reordering. Legend swatches can use the same series_id.
    marks = []
    for obj in objects:
        key, typ = obj["id"], obj["type"]
        role = roles.get(key, "ink")
        if role == "preserve":
            continue
        foreground = p[{"secondary":"muted", "neutral":"ink", "plain":"ink", "focus_panel":"focus"}.get(role, role)]
        if typ in ("group_panel", "box", "operator"):
            fill, stroke = p["paper"], p["boundary"] if typ == "group_panel" else p["line"]
            if role == "focus_panel":
                stroke = p["rule"]
            elif role == "focus":
                fill, stroke = p["tint"], p["focus"]
            elif role == "structure":
                fill, stroke = p["surface"], p["structure"]
            elif role == "neutral" or (role == "ink" and typ == "box" and figure_type == "architecture"):
                fill = p["card"]
            if obj.get("fill") != "none":
                obj["fill"] = fill
            if obj.get("stroke") != "none":
                obj["stroke"] = stroke
            if typ == "operator":
                obj["symbol_color"] = p["ink"]
        elif typ in ("text", "math", "divider", "panel_label"):
            obj["color"] = foreground
        if "color_value" in obj:
            if not continuous or typ != "box":
                raise ValueError("Color values need a quantitative scale and a box or bar")
            obj["fill"] = cell(obj["color_value"])
        elif "series_id" in obj and not obj.get("points"):
            marks.append((obj, "fill" if typ == "box" else "color", None))
        if obj.get("zero_line"):
            obj["zero_color"] = p["guide"]
        if obj.get("points"):
            marks.append((obj, "color", len(obj.get("series", []))))
        for group, field in (("series","color"),("bars","fill"),("groups","color"),("group_bars","color")):
            for i, item in enumerate(obj.get(group, [])):
                if "color_value" in item:
                    if not continuous or field != "fill":
                        raise ValueError("Numeric colors must belong to a quantitative scale")
                    item[field] = cell(item["color_value"])
                else:
                    marks.append((item, field, i))
    if continuous and not scale["cells"]:
        raise ValueError("Quantitative scale has no declared values")
    if intent.get("series_order") is not None:
        order = intent["series_order"]
        if not isinstance(order, list) or not all(isinstance(k, str) and k for k in order) or len(order) != len(set(order)):
            raise ValueError("series_order must list unique nonempty names")
    else:
        order = []
    keys = set()
    for mark, field, i in marks:
        if "series_id" in mark:
            name = mark["series_id"]
            if not isinstance(name, str) or not name:
                raise ValueError("Invalid series_id")
            keys.add(name)
        elif figure_type in ("line", "bar", "categorical") and "color_role" not in mark:
            keys.add(f"index-{i}")
    if order and not keys <= set(order):
        raise ValueError("Unlisted series identity")
    order = order or sorted(keys)
    if len(order) > (4 if mono else 8):
        raise ValueError("Too many color-only series. Group bars by series_id, label or split panels.")
    if any(k.startswith("index-") for k in keys):
        warnings.append("Positional series keys. Verify order or assign series_id across panels.")
    if len(order) > 1:
        warnings.append("Verify direct labels or redundant markers in grayscale.")
    series = {}
    hints = [c["hue"] for c in evidence["candidates"]]
    used = []
    for i, key in enumerate(order):
        if i == 0:
            hue = base
        elif i == 1:
            hue = warm
        else:
            distance = lambda h: min(_distance(h, v) for v in used)
            hue = max(hints + list(range(0,360,5)), key=lambda h: distance(h) + 8*(h in hints))
        used.append(hue)
        line = figure_type == "line"
        level = (.15 + .35*i/max(1,len(order)-1)) if mono else (.32 if line else .385) + .055*(i % 2)
        series[key] = paint(hue, .47, level, 3.2, [p["paper"],p["card"]])
    if len(set(series.values())) != len(series):
        raise ValueError("Indistinguishable series colors")
    for mark, field, i in marks:
        role = mark.get("color_role")
        if role is not None:
            if "series_id" in mark or role not in {"structure","ink","focus","soft","muted","preserve"}:
                raise ValueError("Use one valid semantic role or a series identity per mark")
            if role != "preserve":
                mark[field] = p[role]
        elif "series_id" in mark or figure_type in ("line","bar","categorical"):
            mark[field] = series[mark.get("series_id", f"index-{i}")]
        # Otherwise keep author-selected local scientific mappings inside mechanism schematics.

    def background(obj):
        parent = obj.get("parent")
        seen = set()
        while parent in lookup:
            if parent in seen:
                raise ValueError("Cyclic color ancestry")
            seen.add(parent)
            panel = lookup[parent]
            fill = panel.get("fill", "none")
            if fill != "none":
                return palette.get(fill, fill)
            parent = panel.get("parent")
        return p["paper"]

    checks = []
    def check(key, fg, bg, threshold):
        fg = palette.get(fg, fg)
        ratio = contrast(fg, bg)
        if ratio < threshold:
            raise ValueError(f"Insufficient contrast for {key}: {ratio:.2f} < {threshold}")
        checks.append(dict(id=key, fg=fg, bg=bg, minimum=threshold, ratio=round(ratio, 4)))

    for obj in objects:
        typ, key = obj["type"], obj["id"]
        bg = background(obj)
        if typ in ("text","math","panel_label"):
            if continuous and "color_value" in lookup.get(obj.get("parent"), {}) and key not in roles:
                obj["color"] = max([p["ink"],p["paper"],hexcolor((0,0,0))], key=lambda c: contrast(c, bg))
            check(key, obj["color"], bg, 4.5)
        if typ == "divider" or roles.get(key) == "focus_panel":
            check(key, obj["color"] if typ == "divider" else obj["stroke"], bg, 3)
        if obj.get("points"):
            check(f"{key}/points", obj.get("color"), bg, 3)
        for j, item in enumerate(obj.get("series", [])):
            if item.get("color") is not None or figure_type != "architecture":
                check(f"{key}/series/{j}", item.get("color"), bg, 3)
        if not continuous and figure_type != "architecture":
            for j, item in enumerate(obj.get("bars", [])):
                check(f"{key}/bars/{j}", item.get("fill"), bg, 3)
    for o in wires:
        for bg in sorted({p["paper"], p["card"], p["surface"], p["tint"]}):
            check(o["id"], o["color"], bg, 3)
            if o.get("head_color") != o["color"] and "head_color" in o:
                check(o["id"]+"/head", o["head_color"], bg, 3)
    if any(r == "preserve" for r in roles.values()) or any(o["type"] == "image" for o in objects):
        warnings.append("Verify retained artwork and semantic colors in the rendered proof.")
    profile = dict(schema=1, evidence=evidence, figure_type=figure_type, selection=selection, colors=p,
                   series=series, scale=scale, roles=roles, checks=checks, warnings=warnings)
    result["color_profile"] = profile
    profile["binding_sha256"] = digest(result)
    return result


def validate(scene):
    """Check the frozen colors and the scene they were approved for without rereading the PDF."""
    if "color_profile" not in scene:
        if "color_intent" in scene:
            raise ValueError("Unbound color_intent. Run match-color before rendering.")
        return None
    copy = deepcopy(scene)
    profile = copy["color_profile"]
    if profile.pop("binding_sha256", None) != digest(copy):
        raise ValueError("Color binding changed. Re-run match-color and review the new result.")
    replay = bind(scene, profile["evidence"])
    if replay != scene:
        raise ValueError("Color decision does not reproduce")
    return summary(profile)


def summary(profile):
    rows = profile["checks"]
    return dict(type=profile["figure_type"], mode=profile["selection"]["mode"],
                checks=len(rows), min_ratio=min((r["ratio"] for r in rows),default=None),
                warnings=profile["warnings"], source_sha256=profile["evidence"]["source_sha256"])
