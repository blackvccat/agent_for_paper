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
from PIL import Image, ImageDraw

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


def inspect_pdf(path, regions=None, *, sample_images=True):
    """Keep raster hints separate from repeated, unlinked page marks."""
    raw = Path(path).read_bytes()
    votes, pages, kinds = Counter(), defaultdict(set), Counter()
    direct, excluded = Counter(), Counter()
    from matplotlib.colors import TABLEAU_COLORS
    cycle = set(x.upper() for x in TABLEAU_COLORS.values())
    records = []
    if regions is None:
        regions = []
    if not isinstance(regions,list):
        raise ValueError("regions must be a list of page and rect_pt references")
    clips = defaultdict(list)
    with fitz.open(stream=raw, filetype="pdf") as doc:
        if doc.needs_pass or not len(doc):
            raise ValueError("Need a readable PDF with pages")
        for region in regions:
            if not isinstance(region,dict) or set(region)!={"page","rect_pt"}:
                raise ValueError("Expected page and rect_pt")
            number, rect = region["page"], region["rect_pt"]
            if type(number) is not int or not 1<=number<=len(doc):
                raise ValueError("Unknown reference page")
            if (not isinstance(rect,list) or len(rect)!=4 or
                    not all(type(v) in (float,int) and math.isfinite(v) for v in rect)):
                raise ValueError("Expected four finite coordinates in pt")
            area=fitz.Rect(rect)
            if area.is_empty or not doc[number-1].rect.contains(area):
                raise ValueError("Reference rectangle outside visible page")
            clips[number].append(area)
        for page in doc:
            number=page.number+1
            if clips and number not in clips:
                continue
            frames, widths = Counter(), Counter()
            samples = defaultdict(Counter)
            from .pdf_patcher import visible_rotation
            rotation = visible_rotation(page)
            unrotate = ~rotation
            bounds = page.rect * unrotate
            links = [(item["from"] * unrotate) + (-2, -2, 2, 2)
                     for item in page.get_links() if "from" in item]

            selected=[region*unrotate for region in clips.get(number,[])]
            def relevant(rect):
                return not selected or any(region.contains(rect) for region in selected)

            def sample(kind, values, count=1):
                if values is None or len(values) != 3:
                    return
                h, l, sat = colorsys.rgb_to_hls(*values)
                if max(values) - min(values) >= .105 and .09 < l < .94 and sat >= .14:
                    color=hexcolor(values)
                    samples[kind][color] += count
                    return color

            for row in page.get_drawings():
                # Hairlines commonly have zero-height/width bounding boxes.
                rect = row["rect"] + (-.25, -.25, .25, .25)
                if not rect.intersects(bounds) or not relevant(row["rect"]):
                    continue
                if any(link.contains(rect) for link in links):
                    excluded["linked_vector"] += 1
                    continue
                seen = set()
                for key in ("color", "fill"):
                    if (row.get("stroke_opacity" if key == "color" else "fill_opacity") or 0) >= .85:
                        values = row.get(key)
                        if values and tuple(values) not in seen:
                            color=sample("vector", values)
                            if color and key=="color":
                                widths[color]=max(widths[color], row.get("width") or 0)
                            if color and min(rect.width,rect.height)>6 and any(
                                    item[0] in ("re","qu") for item in row["items"]):
                                frames[color]+=1
                            seen.add(tuple(values))
            for block in page.get_text("dict", flags=0)["blocks"]:
                for line in block.get("lines", []):
                    for span in line["spans"]:
                        if not relevant(fitz.Rect(span["bbox"])) or not span.get("alpha", 255) or not (span.get("char_flags", 16) & 24):
                            continue
                        if any(r.intersects(span["bbox"]) for r in links):
                            excluded["linked_text"] += 1
                        elif span.get("alpha", 255) >= 217 and span["text"].strip():
                            sample("text", tuple(v / 255 for v in fitz.sRGB_to_rgb(span["color"])))
            # Limit the thumbnail to actual image footprints. A logo elsewhere on the page
            # must not turn blue reference text or antialiasing into raster evidence.
            images = page.get_image_info() if sample_images else []
            if images:
                factor = 256 / max(page.rect.width, page.rect.height)
                matrix = fitz.Matrix(factor, factor)
                pix = page.get_pixmap(matrix=matrix, colorspace=fitz.csRGB, alpha=False, annots=False)
                pixels = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
                mask = Image.new("L", pixels.size)
                draw = ImageDraw.Draw(mask)
                transform = rotation * matrix
                for rect, value in ([(fitz.Rect(i["bbox"]), 255) for i in images] +
                                    [(link, 0) for link in links]):
                    clipped = (rect * transform).irect & pix.irect
                    if not clipped.is_empty:
                        draw.rectangle(tuple(clipped), fill=value)
                if selected:
                    from PIL import ImageChops
                    keep = Image.new("L",pixels.size)
                    for region in selected:
                        crop=(region*transform).irect & pix.irect
                        if not crop.is_empty:
                            ImageDraw.Draw(keep).rectangle((crop.x0,crop.y0,crop.x1-1,crop.y1-1),fill=255)
                    mask=ImageChops.multiply(mask,keep)
                for n, values in Image.composite(pixels, Image.new("RGB", pixels.size), mask).getcolors(pix.width * pix.height):
                    if n >= 12:
                        sample("raster_page", tuple(v / 255 for v in values), n)
            for color,_ in (samples["vector"]+samples["text"]+samples["raster_page"]).most_common(64):
                records.append(dict(page=number,rgb=color,frames=frames[color],cycle=color in cycle,
                                    direct=samples["vector"][color]+samples["text"][color],
                                    raster=samples["raster_page"][color],max_width_pt=round(widths[color],3)))
            for kind, counts in samples.items():
                for color, count in counts.most_common(32):
                    if kind == "text" and count < 2:
                        continue
                    weight = {"vector": min(7, count), "text": min(3, count),
                              "raster_page": min(2, count / 50)}[kind]
                    votes[color] += weight
                    if kind != "raster_page":
                        direct[color] += weight
                    pages[color].add(page.number + 1)
                    kinds[kind] += 1
        num_pages = len(doc)
    candidates = [dict(rgb=c, hue=round(colorsys.rgb_to_hls(*rgb(c))[0] * 360, 2),
                       weight=round(v, 3), direct_weight=direct[c], pages=sorted(pages[c])[:12])
                  for c, v in sorted(votes.items(), key=lambda kv: (-direct[kv[0]], -kv[1], kv[0]))[:24]]
    return dict(source_sha256=hashlib.sha256(raw).hexdigest(), pages=num_pages,
                sources=dict(kinds), excluded=dict(excluded), candidates=candidates,
                samples=records, regions=deepcopy(regions),
                weak=not candidates or candidates[0]["direct_weight"] < 2)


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


def _scene_objects(scene):
    """Follow Scene.register, keeping references to the copied scene's actual records."""
    def walk(container, parent=None):
        for field in ("groups", "objects"):
            for obj in container.get(field, []):
                if field == "groups":
                    obj["type"] = "group_panel"
                if parent is not None and obj.setdefault("parent", parent) != parent:
                    raise ValueError(f"Nested object has conflicting parent: {obj['id']}")
                yield obj
                if obj["type"] in ("box", "group_panel"):
                    yield from walk(obj, obj["id"])
    return list(walk(scene))


def _classification_scene(scene, objects):
    """Use the same auto-detection for unbound audits and production scenes."""
    # Only mini_plot groups hold data. Box/panel groups are layout containers.
    return dict(scene, objects=[o if o["type"] == "mini_plot" else {"type": o["type"]}
                                for o in objects])


def _lightness(color):
    y = luminance(color)
    return 116 * y ** (1 / 3) - 16 if y > (6 / 29) ** 3 else (29 / 3) ** 3 * y


def _series_color(hue, index, count, mono):
    # Give the first two series different print lightness even with isoluminant hues.
    # A shared series_order must survive a change from line to bar or a partial panel.
    target = (16 + 37 * index / max(1, count - 1)) if mono else (32, 48, 20, 54, 39, 26, 44, 35)[index]
    low, high = 0., 1.
    for _ in range(12):
        mid = (low + high) / 2
        color = hexcolor(colorsys.hls_to_rgb(hue / 360, mid, 0 if mono else .47))
        if _lightness(color) < target:
            low = mid
        else:
            high = mid
    return color


def _opaque(value):
    """Canonical comparison for all opaque literals supported by Scene.color."""
    value = {"white": "#FFFFFF", "black": "#000000"}.get(value, value)
    if isinstance(value, str) and re.fullmatch(r"#[0-9a-fA-F]{3}", value):
        value = "#" + "".join(ch * 2 for ch in value[1:])
    return hexcolor(rgb(value))


def _plot_audit(obj, bg, palette, check, grayscale, identities, *, schematic=False):
    """Compare actual mark paints after resolving role overrides and preserved colors."""
    key = obj["id"]
    colors = {}

    def record(name, item, field, default, *, line=False, opacity=1):
        if field not in item and not schematic:
            raise ValueError(f"{name}: missing explicit {field} on a quantitative mark")
        value = item.get(field, default)
        color = _opaque(palette.get(value, value))
        identity = item.get("series_id")
        if "series_id" in item:
            if not isinstance(identity, str) or not identity.strip():
                raise ValueError(f"{name}: invalid series_id")
            if identities.setdefault(identity, color) != color:
                raise ValueError(f"{name}: conflicting paint for series {identity}")
        if opacity != 1:
            color = hexcolor(a * opacity + b * (1 - opacity) for a, b in zip(rgb(color), rgb(bg)))
        elif line or not schematic or "series_id" in item:
            check(name, color, bg, 3)
        previous = colors.get(color)
        if previous:
            other, other_id, other_line = previous
            # Repeated bars or segments of the same identified series are intentional.
            if identity != other_id or (identity is None and (line or other_line)):
                if schematic and identity is other_id is None:
                    grayscale.append(dict(marks=[other, name], colors=[color, color],
                                          delta_lstar=0., review=True))
                    return color
                raise ValueError(f"Indistinguishable mark colors: {other} and {name} use {color}")
        else:
            colors[color] = (name, identity, line)
        return color

    if obj.get("points"):
        record(f"{key}/points", obj, "color", "#2f776f", line=True)
    for i, item in enumerate(obj.get("series", [])):
        default = f"series_{i+1}" if obj.get("plot_type") == "dual_curve" else "#2f776f"
        record(f"{key}/series/{i}", item, "color", default, line=True)
    for i, item in enumerate(obj.get("bars", [])):
        record(f"{key}/bars/{i}", item, "fill", "#5f82bd")
    # Mirror rich_canvas.group_bars: compare the main band, excluding its lower accent.
    cumulative = 0
    for i, item in enumerate(obj.get("groups", obj.get("group_bars", []))):
        chosen = obj.get("threshold") is None or cumulative < obj["threshold"]
        name = f"{key}/groups/{i}"
        band = record(name, item, "color", f"series_{1+i%5}", opacity=.56 if chosen else .16)
        if "label" in item:
            check(name + "/label", palette["ink"], band, 4.5)
        cumulative += _number(item["value"])
    shades = sorted((_lightness(color), name, color) for color, (name, _, _) in colors.items())
    for (a, left, first), (b, right, second) in zip(shades, shades[1:]):
        grayscale.append(dict(marks=[left, right], colors=[first, second],
                              delta_lstar=round(b - a, 3), review=b - a < 10))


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


def validate_plot_data(obj):
    """Reject any data that the selected renderer would silently omit."""
    kind = obj.get("plot_type", "group_bars" if "group_bars" in obj else "basic")
    grouped = {"groups", "group_bars"}
    standard = {"series", "points", "bars", "vectors", "shades"}
    allowed = (grouped if kind == "group_bars" else standard
               if kind in {"basic", "dual_curve", "vectors"} else set())
    unsupported = [key for key in sorted((grouped | standard) - allowed) if obj.get(key)]
    if unsupported or grouped <= obj.keys():
        raise ValueError(f"{obj['id']}: plot type would ignore declared marks {unsupported or sorted(grouped)}")
    curves = list(obj.get("series", []))
    if obj.get("points"):
        curves.append({"points":obj["points"]})
    for i, curve in enumerate(curves):
        points = curve.get("points", [])
        if not points or not any(tuple(p) != tuple(points[0]) for p in points[1:]):
            raise ValueError(f"{obj['id']}: curve {i} needs at least two distinct points")


def bind(scene, evidence, kind="auto", mode="auto"):
    """Map declared semantics and topology to colors. Do not infer a scientific contribution."""
    return _bind(scene, evidence, kind, mode, schema=3)


def _bind(scene, evidence, kind="auto", mode="auto", *, schema):
    # Replay v3.7 decisions from their original evidence and mapping rules.
    editorial = schema == 3
    modern = schema >= 2
    result = deepcopy(scene)
    if result.get("typography", {}).get("source_sha256", evidence["source_sha256"]) != evidence["source_sha256"]:
        raise ValueError("Color and typography refer to different source PDFs")
    intent = result.setdefault("color_intent", {})
    if kind != "auto":
        intent["type"] = kind
    if mode != "auto":
        intent["mode"] = mode
    objects = _scene_objects(result) if modern else result["objects"]
    classification = result
    signals = evidence
    if modern:
        for obj in objects:
            if obj["type"] == "mini_plot":
                validate_plot_data(obj)
        classification = _classification_scene(result, objects)
        signals = dict(evidence, candidates=[c for c in evidence["candidates"]
                                             if c.get("direct_weight", c["weight"]) >= 2])
    figure_type = classify(classification, intent)
    options = result.get("theme", "acl_compact"), intent.get("mode", "auto")
    if editorial:
        from .editorial_color import choose, series_swatch, _polar
        p, paint, selection = choose(signals, intent, figure_type, *options)
    else:
        p, paint, selection = select_colors(signals, *options)
    mono = selection["mode"] == "mono"
    base, warm = selection["structure_hue"], selection["focus_hue"]
    wires = result.get("connectors", [])
    ids = {o["id"] for o in objects + wires}
    roles = dict(intent.get("roles", {}))
    if len(ids) != len(objects) + len(wires) or set(roles) - ids or set(roles.values()) - ROLES:
        raise ValueError("Unknown color role, missing object or duplicate ID")
    theme_palette = load_theme(result.get("theme", "acl_compact"))["palette"]
    original = {**theme_palette, **result.get("palette", {})}
    for obj in objects + wires:
        # Resolve every explicit paint before replacing its palette, including shorthand points.
        _lock_reference(obj, original)
        if modern:
            typ = obj.get("type", "connector")
            if "series_id" in obj and (typ not in {"box", "divider", "text", "math", "panel_label"}
                                       and not (typ == "mini_plot" and obj.get("points"))):
                raise ValueError(f"{obj['id']}: declare series_id on a rendered mark or legend")
            if "series_id" in obj and ("color_value" in obj or obj["id"] in roles):
                raise ValueError(f"{obj['id']}: conflicting color role, value or series identity")
            if (typ in {"box", "group_panel"} and (obj.get("gradient") or obj.get("opacity", 1) != 1)
                    or typ == "divider" and obj.get("style") == "gradient"):
                raise ValueError(f"{obj['id']}: color binding requires opaque solid frames and dividers")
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
        if not editorial and any(under_focus(wire[end]["id"]) for end in ("from", "to")):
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
    render_palette = {**theme_palette, **palette}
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
    if modern and (("domain" in intent and not continuous) or ("center" in intent and figure_type != "diverging")):
        raise ValueError("Declared scale conflicts with the figure type")
    if continuous:
        if not isinstance(intent.get("domain"), (list, tuple)) or len(intent["domain"]) != 2:
            raise ValueError("Numeric scale needs a two-value domain")
        low, high = map(_number, intent["domain"])
        center = _number(intent.get("center")) if figure_type == "diverging" else None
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
                fill, stroke = p["paper" if figure_type == "architecture" else "tint"], p["focus"]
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
        if modern and typ != "mini_plot":
            continue
        for group, field in (("series","color"),("bars","fill"),("groups","color"),("group_bars","color")):
            for i, item in enumerate(obj.get(group, [])):
                if "color_value" in item:
                    if not continuous or field != "fill" or (modern and ("series_id" in item or "color_role" in item)):
                        raise ValueError("Numeric colors must belong to a quantitative scale")
                    item[field] = cell(item["color_value"])
                else:
                    if modern and group == "bars":
                        i += len(obj.get("series", [])) + bool(obj.get("points"))
                    marks.append((item, field, i))
    if continuous and not scale["cells"]:
        raise ValueError("Quantitative scale has no declared values")
    if intent.get("series_order") is not None:
        order = intent["series_order"]
        if not isinstance(order, list) or not all(isinstance(k, str) and k for k in order) or len(order) != len(set(order)):
            raise ValueError("series_order must list unique nonempty names")
    else:
        order = []
    keys, positional = set(), set()
    for mark, field, i in marks:
        if "series_id" in mark:
            name = mark["series_id"]
            if not isinstance(name, str) or not name:
                raise ValueError("Invalid series_id")
            keys.add(name)
        elif figure_type in ("line", "bar", "categorical") and "color_role" not in mark:
            positional.add(f"index-{i}")
    if modern and keys & positional:
        raise ValueError("Positional index overlaps a named series. Assign explicit series_id values.")
    keys.update(positional)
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
    hints = ([_polar(c["rgb"])[1] for c in signals["candidates"]] if editorial
             else [c["hue"] for c in signals["candidates"]])
    used = []
    for i, key in enumerate(order):
        if i == 0:
            hue = base
        elif i == 1:
            hue = (base+137.508)%360 if editorial and base==warm else warm
        else:
            distance = lambda h: min(_distance(h, v) for v in used)
            hue = max(hints + list(range(0,360,5)), key=lambda h: distance(h) + 8*(h in hints))
        used.append(hue)
        line = figure_type == "line"
        level = (.15 + .35*i/max(1,len(order)-1)) if mono else (.32 if line else .385) + .055*(i % 2)
        if editorial:
            series[key] = series_swatch(hue, i, len(order), mono)
            continue
        series[key] = (_series_color(hue, i, len(order), mono) if modern else
                       paint(hue, .47, level, 3.2, [p["paper"],p["card"]]))
    if len(set(series.values())) != len(series):
        raise ValueError("Indistinguishable series colors")
    for mark, field, i in marks:
        role = mark.get("color_role")
        if role is not None:
            if "series_id" in mark or role not in {"structure","ink","focus","soft","muted","preserve"}:
                raise ValueError("Use one valid semantic role or a series identity per mark")
            if role != "preserve":
                mark[field] = p[role]
            elif modern and field not in mark:
                raise ValueError(f"Preserved mark needs explicit {field}")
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

    checks, grayscale, identities = [], [], dict(series)
    def check(key, fg, bg, threshold):
        fg = palette.get(fg, fg)
        if modern:
            fg, bg = _opaque(fg), _opaque(bg)
        ratio = contrast(fg, bg)
        if ratio < threshold:
            raise ValueError(f"Insufficient contrast for {key}: {ratio:.2f} < {threshold}")
        checks.append(dict(id=key, fg=fg, bg=bg, minimum=threshold, ratio=round(ratio, 4)))

    for obj in objects:
        typ, key = obj["type"], obj["id"]
        bg = background(obj)
        if modern:
            if typ == "panel_label" and obj.get("fill", "none") != "none":
                bg = obj["fill"]
            bg = _opaque(bg)
            if typ == "mini_plot" and not continuous:
                _plot_audit(obj, bg, render_palette, check, grayscale, identities,
                            schematic=figure_type == "architecture" and roles.get(key) != "preserve")
                continue
            if typ == "box" and "series_id" in obj:
                check(key, obj["fill"], bg, 3)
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
    profile = dict(schema=schema, evidence=evidence, figure_type=figure_type, selection=selection, colors=p,
                   series=series, scale=scale, roles=roles, checks=checks, warnings=warnings)
    if modern:
        profile["grayscale"] = grayscale
        risks = [row for row in grayscale if row["review"]]
        if risks:
            first = " and ".join(risks[0]["marks"])
            warnings.append(f"{len(risks)} close grayscale pair(s), including {first}. Verify labels or add redundant encoding.")
    result["color_profile"] = profile
    if editorial:
        from .signal_audit import audit_signals
        profile["signals"]=audit_signals(result)
        if profile["signals"]["review_count"]:
            warnings.append("Inspect signal separation on the final print proof and legend.")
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
    if not isinstance(profile, dict) or type(profile.get("schema")) is not int or profile["schema"] not in (1, 2, 3):
        raise ValueError("Invalid or unsupported color profile schema")
    if profile.pop("binding_sha256", None) != digest(copy):
        raise ValueError("Color binding changed. Re-run match-color and review the new result.")
    replay = _bind(scene, profile["evidence"], schema=profile["schema"])
    if replay != scene:
        raise ValueError("Color decision does not reproduce")
    return summary(profile)


def summary(profile):
    rows = profile["checks"]
    return dict(type=profile["figure_type"], mode=profile["selection"]["mode"],
                checks=len(rows), min_ratio=min((r["ratio"] for r in rows),default=None),
                warnings=profile["warnings"], source_sha256=profile["evidence"]["source_sha256"])
