"""Compile a validated SVG into native, locally editable DrawingML shapes."""

from __future__ import annotations

import base64
from dataclasses import dataclass, replace
from functools import lru_cache
from hashlib import sha256
from io import BytesIO
import math
import os
from pathlib import Path
import re
from tempfile import NamedTemporaryFile
from xml.etree import ElementTree
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from fontTools.misc.bezierTools import segmentSegmentIntersections
from fontTools.misc.transform import Identity, Transform
from fontTools.pens.areaPen import AreaPen
from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.pointInsidePen import PointInsidePen
from fontTools.pens.recordingPen import RecordingPen, replayRecording
from fontTools.pens.reverseContourPen import ReverseContourPen
from fontTools.pens.transformPen import TransformPen
from fontTools.svgLib.path import parse_path
from PIL import ImageColor
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE, MSO_SHAPE_TYPE
from pptx.enum.text import MSO_ANCHOR, MSO_AUTO_SIZE, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.oxml.xmlchemy import OxmlElement
from pptx.util import Pt


_NUMBER = r"[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?"
_NUMBERS = re.compile(_NUMBER)
_LENGTH = re.compile(rf"({_NUMBER})(px|pt|pc|in|cm|mm|q)?", re.IGNORECASE)
_TRANSFORM = re.compile(r"([A-Za-z]+)\s*\(([^()]*)\)")
_URL = re.compile(r"""url\(\s*['"]?#([^()'"\s]+)['"]?\s*\)""")
_PT_PER_UNIT = {"px": .75, "pt": 1, "pc": 12, "in": 72, "cm": 72 / 2.54,
                "mm": 72 / 25.4, "q": 72 / 101.6}
_GEOMETRY = {"path", "rect", "circle", "ellipse", "line", "polyline", "polygon"}
_INHERITED = {
    "color": "black", "fill": "black", "fill-opacity": "1", "fill-rule": "nonzero",
    "stroke": "none", "stroke-opacity": "1", "stroke-width": "1", "stroke-linecap": "butt",
    "stroke-linejoin": "miter", "stroke-miterlimit": "4", "stroke-dasharray": "none",
    "stroke-dashoffset": "0", "visibility": "visible", "font-size": "16",
    "font-family": "sans-serif", "font-weight": "normal", "font-style": "normal",
    "text-anchor": "start", "dominant-baseline": "alphabetic",
    "letter-spacing": "normal", "text-decoration": "none",
}
_STYLE = set(_INHERITED) | {
    "display", "opacity", "stop-color", "stop-opacity", "clip-path", "mask",
    "filter", "vector-effect", "marker-start", "marker-mid", "marker-end",
    "paint-order", "letter-spacing", "text-decoration",
}
_EPS = 1e-10


@dataclass(frozen=True)
class Vector:
    name: str
    commands: tuple
    fill: tuple | None
    stroke: tuple | None
    line_width: float
    cap: str
    join: str
    miter_limit: float
    dash: tuple
    rule: str
    gradient: bool
    preset: tuple = ()
    head: tuple = ()
    tail: tuple = ()

    def opaque_signature(self):
        paint = [c for c in (self.fill, self.stroke) if c is not None]
        if self.gradient or not all(c[3] == 1 for c in paint):
            return None
        return (self.commands, self.fill, self.stroke, self.line_width, self.cap,
                self.join, self.miter_limit, self.dash, self.rule)


@dataclass(frozen=True)
class RasterImage:
    name: str
    data: bytes
    rect_pt: tuple
    media_type: str


@dataclass(frozen=True)
class LiveText:
    name: str
    text: str
    position: tuple
    width: float
    height: float
    size_pt: float
    rotation: float
    anchor: str
    family: str
    bold: bool
    italic: bool
    color: tuple


def _local(tag):
    return tag.rsplit("}", 1)[-1]


def _values(value):
    if _NUMBERS.sub("", value).strip(" \t\r\n,"):
        raise ValueError(f"Invalid SVG numeric list: {value!r}")
    numbers = [float(item) for item in _NUMBERS.findall(value)]
    if not all(map(math.isfinite, numbers)):
        raise ValueError("SVG numbers must be finite")
    return numbers


def _length(value, *, viewport=False):
    match = _LENGTH.fullmatch(str(value).strip())
    if not match:
        raise ValueError(f"Unsupported SVG length: {value!r}")
    amount, unit = float(match[1]), match[2]
    if not math.isfinite(amount):
        raise ValueError("SVG lengths must be finite")
    if not unit and not viewport:
        return amount
    factor = _PT_PER_UNIT[(unit or "px").lower()]
    return amount * factor * (1 if viewport else 96 / 72)


def _transform(value):
    result = Identity
    position = 0
    for match in _TRANSFORM.finditer(value):
        if value[position:match.start()].strip(" \t\r\n,"):
            raise ValueError(f"Invalid SVG transform: {value!r}")
        name, args = match[1], _values(match[2])
        if name == "matrix" and len(args) == 6:
            local = Transform(*args)
        elif name == "translate" and len(args) in (1, 2):
            local = Identity.translate(args[0], args[1] if len(args) == 2 else 0)
        elif name == "scale" and len(args) in (1, 2):
            local = Identity.scale(args[0], args[1] if len(args) == 2 else args[0])
        elif name == "rotate" and len(args) in (1, 3):
            if len(args) == 1:
                local = Identity.rotate(math.radians(args[0]))
            else:
                x, y = args[1:]
                local = Identity.translate(x, y).rotate(math.radians(args[0])).translate(-x, -y)
        elif name in {"skewX", "skewY"} and len(args) == 1:
            angle = math.radians(args[0])
            local = Identity.skew(angle, 0) if name == "skewX" else Identity.skew(0, angle)
        else:
            raise ValueError(f"Unsupported SVG transform: {match[0]}")
        result = result.transform(local)
        position = match.end()
    if value[position:].strip(" \t\r\n,"):
        raise ValueError(f"Invalid SVG transform: {value!r}")
    return result


def _viewport(root):
    x, y, width, height = _values(root.attrib["viewBox"])
    size = (_length(root.get("width", str(width)), viewport=True),
            _length(root.get("height", str(height)), viewport=True))
    sx, sy = size[0] / width, size[1] / height
    mode = root.get("preserveAspectRatio", "xMidYMid meet").split()
    if mode != ["none"]:
        alignment = re.fullmatch(r"x(Min|Mid|Max)Y(Min|Mid|Max)", mode[0]) if mode else None
        if not alignment or len(mode) > 2 or (len(mode) == 2 and mode[1] not in {"meet", "slice"}):
            raise ValueError("Unsupported SVG preserveAspectRatio setting")
        scale = max(sx, sy) if mode[-1] == "slice" else min(sx, sy)
        offsets = {"Min": 0, "Mid": .5, "Max": 1}
        tx = (size[0] - width * scale) * offsets[alignment[1]]
        ty = (size[1] - height * scale) * offsets[alignment[2]]
        sx = sy = scale
    else:
        tx = ty = 0
    return size, Transform(sx, 0, 0, sy, tx - x * sx, ty - y * sy)


def _properties(node):
    props = {name: value.strip() for name, value in node.attrib.items() if name in _STYLE}
    for item in node.get("style", "").split(";"):
        if not item.strip():
            continue
        key, separator, value = item.partition(":")
        if not separator or not value.strip():
            raise ValueError(f"Invalid inline SVG style: {item!r}")
        key = key.strip()
        if key not in _STYLE:
            raise ValueError(f"Unsupported inline SVG style in PPTX: {key}")
        props[key] = value.strip()
    return props


def _opacity(value):
    opacity = float(value[:-1]) / 100 if value.endswith("%") else float(value)
    if not math.isfinite(opacity) or not 0 <= opacity <= 1:
        raise ValueError(f"SVG opacity must be between 0 and 1: {value!r}")
    return opacity


def _color(value):
    value = value.strip()
    if value.lower() == "transparent":
        return 0, 0, 0, 0
    match = re.fullmatch(r"(rgba?)\((.*)\)", value, re.I)
    if match:
        parts = re.split(r"[,/\s]+", match[2].strip())
        channels = 4 if match[1].lower() == "rgba" else 3
        if len(parts) not in {channels, 4}:
            raise ValueError(f"Invalid SVG color: {value!r}")
        rgb = tuple(round(float(x[:-1]) * 255 / 100 if x.endswith("%") else float(x)) for x in parts[:3])
        if any(x < 0 or x > 255 for x in rgb):
            raise ValueError(f"SVG RGB channels must be between 0 and 255: {value!r}")
        return (*rgb, _opacity(parts[3]) if len(parts) == 4 else 1)
    r, g, b, a = ImageColor.getcolor(value, "RGBA")
    return r, g, b, a / 255


def _coordinates(node, names):
    return [_length(node.get(k, "0")) for k in names]


def _geometry(node, tag):
    if tag == "path":
        return node.attrib["d"]
    if tag in {"polygon", "polyline"}:
        xy = _values(node.get("points", ""))
        if len(xy) < 4 or len(xy) % 2:
            raise ValueError(f"Invalid native {tag} coordinates")
        return "M" + " ".join(f"{x} {y}" for x, y in zip(xy[::2], xy[1::2])) + ("Z" if tag == "polygon" else "")
    if tag == "line":
        a, b, c, d = _coordinates(node, ("x1", "y1", "x2", "y2"))
        return f"M{a} {b} L{c} {d}"
    if tag in {"circle", "ellipse"}:
        x, y = _coordinates(node, ("cx", "cy"))
        rx, ry = _coordinates(node, ("rx", "ry")) if tag == "ellipse" else _coordinates(node, ("r", "r"))
        if rx <= 0 or ry <= 0:
            return ""
        return (f"M{x-rx} {y} A{rx} {ry} 0 0 1 {x+rx} {y} "
                f"A{rx} {ry} 0 0 1 {x-rx} {y} Z")
    x, y, w, h = _coordinates(node, ("x", "y", "width", "height"))
    if w <= 0 or h <= 0:
        return ""
    rx = min(w / 2, _length(node.get("rx", node.get("ry", "0"))))
    ry = min(h / 2, _length(node.get("ry", node.get("rx", "0"))))
    if rx <= 0 or ry <= 0:
        return f"M{x} {y} H{x+w} V{y+h} H{x} Z"
    return (f"M{x+rx} {y} H{x+w-rx} A{rx} {ry} 0 0 1 {x+w} {y+ry} "
            f"V{y+h-ry} A{rx} {ry} 0 0 1 {x+w-rx} {y+h} "
            f"H{x+rx} A{rx} {ry} 0 0 1 {x} {y+h-ry} "
            f"V{y+ry} A{rx} {ry} 0 0 1 {x+rx} {y} Z")


def _recording(path, transform):
    pen = RecordingPen()
    parse_path(path, TransformPen(pen, transform))
    if not all(math.isfinite(value) for _, points in pen.value for point in points for value in point):
        raise ValueError("Transformed SVG path coordinates are non-finite")
    return tuple(pen.value)


def _contours(commands):
    contours = []
    for kind, points in commands:
        if kind == "moveTo":
            contours.append([])
        contours[-1].append((kind, points))
    return contours


def _closed(contour):
    return contour[:-1] + [("closePath", ())] if contour[-1][0] == "endPath" else contour


def _segment_list(contour):
    start = last = contour[0][1][0]
    parts = []
    for op, points in contour[1:]:
        if op == "closePath":
            if last != start:
                parts.append((last, start))
        elif op != "endPath":
            parts.append((last, *points))
            last = points[-1]
    return parts


def _segments_intersect(first, second):
    for axis in (0, 1):
        a0, a1 = min(p[axis] for p in first), max(p[axis] for p in first)
        b0, b1 = min(p[axis] for p in second), max(p[axis] for p in second)
        if a1 < b0 or b1 < a0:
            return False
    # fontTools may report intersections of the supporting infinite lines.
    # An intersection must be on both finite segments to change their winding.
    if (first[0] in (second[0], second[-1]) or first[-1] in (second[0], second[-1])
            or any(-_EPS <= hit.t1 <= 1+_EPS and -_EPS <= hit.t2 <= 1+_EPS
                   for hit in segmentSegmentIntersections(first, second))):
        return True
    if len(first) == len(second) == 2:
        dx, dy = (first[1][k] - first[0][k] for k in (0, 1))
        return all(abs(dx * (p[1]-first[0][1]) - dy * (p[0]-first[0][0])) <= _EPS for p in second)
    return False


def _winding(commands, fill_rule):
    contours = [_closed(c) for c in _contours(commands)]
    if fill_rule == "nonzero":
        return tuple(item for contour in contours for item in contour)
    if fill_rule != "evenodd":
        raise ValueError(f"Unsupported fill rule: {fill_rule}")
    segments = [_segment_list(c) for c in contours]
    for i, items in enumerate(segments):
        for n, first in enumerate(items):
            # Consecutive sides touch by construction.
            for second in items[n+2:(-1 if n == 0 else None)]:
                if _segments_intersect(first, second):
                    raise ValueError("Self-intersecting even-odd contour cannot be converted to native winding")
            for other in segments[:i]:
                if any(_segments_intersect(first, second) for second in other):
                    raise ValueError("Intersecting even-odd contours cannot be converted to native winding")
    result = []
    for i, contour in enumerate(contours):
        area = AreaPen()
        replayRecording(contour, area)
        if abs(area.value) <= _EPS:
            continue
        depth = 0
        for j, candidate in enumerate(contours):
            if j != i:
                inside = PointInsidePen(None, contour[0][1][0])
                replayRecording(candidate, inside)
                depth += inside.getResult()
        if (area.value > 0) != (depth % 2 == 0):
            reversed_contour = RecordingPen()
            replayRecording(contour, ReverseContourPen(reversed_contour))
            contour = reversed_contour.value
        result.extend(contour)
    return tuple(result)


def _scale(t):
    return math.hypot(t.xx, t.xy), math.hypot(t.yx, t.yy)


def _primitive(node, tag, transform):
    """Only choose a preset when it reproduces the transformed SVG outline."""
    if abs(transform.xy) > _EPS or abs(transform.yx) > _EPS:
        return ()
    if tag in ("ellipse", "circle"):
        return (MSO_SHAPE.OVAL,)
    if tag == "rect":
        width, height = _coordinates(node, ("width", "height"))
        rx = min(width/2, _length(node.get("rx", node.get("ry", "0"))))
        ry = min(height/2, _length(node.get("ry", node.get("rx", "0"))))
        if min(rx, ry) <= 0:
            return (MSO_SHAPE.RECTANGLE,)
        sx, sy = _scale(transform)
        short = min(width*sx, height*sy)
        if short > _EPS and math.isclose(rx*sx, ry*sy, rel_tol=1e-7):
            return (MSO_SHAPE.ROUNDED_RECTANGLE, round(100000*rx*sx/short))
    return ()


@lru_cache(maxsize=32)
def _font(family, bold, italic):
    import fitz

    lookup = family.lower()
    base = ("co" if lookup in {"monospace", "courier", "courier new"} else
            "ti" if lookup in {"serif", "times", "times new roman"} else "he")
    faces = {"co": ("cour", "cobo", "coit", "cobi"), "ti": ("tiro", "tibo", "tiit", "tibi"),
             "he": ("helv", "hebo", "heit", "hebi")}
    return fitz.Font(fontname=faces[base][int(bold) + 2 * int(italic)])


def _font_details(style):
    font_size = _length(style["font-size"])
    family = style["font-family"].split(",")[0].strip("\'\" ")
    family = {"sans-serif": "Arial", "serif": "Times New Roman", "monospace": "Courier New"}.get(family, family)
    bold = style["font-weight"] in {"bold", "bolder", "600", "700", "800", "900"}
    italic = style["font-style"] in {"italic", "oblique"}
    return font_size, family, bold, italic


class _Compiler:
    def __init__(self, root):
        self.root = root
        self.by_id = {node.attrib["id"]: node for node in root.iter() if "id" in node.attrib}
        self.warnings = []
        self.gradients = []
        self.deduplicated = []
        self.hidden = 0
        self.geometry_cache = {}
        self.geometry_hits = 0
        self.atoms = []
        self.ordinal = 0

    def _gradient(self, gradient_id, seen=()):
        node = self.by_id.get(gradient_id)
        if node is None or _local(node.tag) not in {"linearGradient", "radialGradient"}:
            raise ValueError(f"Unsupported SVG paint server: #{gradient_id}")
        if gradient_id in seen:
            raise ValueError("Recursive SVG gradient")
        stops = []
        for child in node:
            if _local(child.tag) != "stop":
                continue
            props = _properties(child)
            offset = _opacity(child.get("offset", "0"))
            offset = max(offset, stops[-1][0]) if stops else offset
            stops.append((offset, _color(props.get("stop-color", "black")),
                          _opacity(props.get("stop-opacity", "1"))))
        if stops:
            return min(stops, key=lambda s: abs(s[0] - .5))
        href = node.get("href", node.get("{http://www.w3.org/1999/xlink}href", ""))
        if not href.startswith("#"):
            raise ValueError(f"SVG gradient #{gradient_id} has no valid stops")
        return self._gradient(href[1:], seen + (gradient_id,))

    def _paint(self, name, kind, style, opacity):
        value = style[kind]
        if value == "none":
            return None, False
        if value.lower() == "currentcolor":
            value = style["color"]
        gradient = _URL.fullmatch(value)
        stop_opacity = 1
        if gradient:
            offset, color, stop_opacity = self._gradient(gradient[1])
            self.gradients.append({"object": name, "property": kind, "gradient": gradient[1],
                                   "offset": offset, "color": "#{:02X}{:02X}{:02X}".format(*color[:3]),
                                   "reason": "Editable solid fill uses the SVG stop nearest the midpoint"})
        else:
            color = _color(value)
        alpha = color[3] * _opacity(style[f"{kind}-opacity"]) * opacity * stop_opacity
        return (*color[:3], alpha) if alpha else None, bool(gradient)

    def _vector(self, node, tag, name, style, props, transform, opacity):
        path = _geometry(node, tag)
        if not path:
            self.hidden += 1
            return
        key = path, transform
        if key in self.geometry_cache:
            self.geometry_hits += 1
        else:
            self.geometry_cache[key] = _recording(path, transform)
        commands = self.geometry_cache[key]
        straight = len(commands) == 3 and commands[1][0] == "lineTo" and commands[-1][0] == "endPath"
        fill, grad_fill = (None, False) if straight or tag == "line" else self._paint(name, "fill", style, opacity)
        stroke, grad_stroke = self._paint(name, "stroke", style, opacity)
        width = _length(style["stroke-width"])
        if width <= 0:
            stroke = None
        if fill is None and stroke is None:
            self.hidden += 1
            return
        sx, sy = _scale(transform)
        scale = math.sqrt(abs(transform.xx * transform.yy - transform.xy * transform.yx))
        if stroke and props.get("vector-effect") == "non-scaling-stroke":
            scale = .75
        elif stroke and (not math.isclose(sx, sy, rel_tol=1e-7) or
                         abs(transform.xx * transform.yx + transform.xy * transform.yy) > _EPS):
            self.warnings.append({"object": name, "reason": "Anisotropic SVG stroke uses area-equivalent weight"})
        dash_values = () if style["stroke-dasharray"] == "none" else tuple(
            _length(item) for item in re.split(r"[,\s]+", style["stroke-dasharray"].strip()))
        if dash_values and (any(d <= 0 for d in dash_values) or len(dash_values) > 64):
            raise ValueError("Native PPTX dash arrays require one to 64 positive dash lengths")
        if stroke and _length(style["stroke-dashoffset"]) != 0:
            self.warnings.append({"object": name, "reason": "SVG dash phase uses zero offset in native PPTX"})
        replacement = Vector(name, commands, fill, stroke, width * scale, style["stroke-linecap"],
                             style["stroke-linejoin"], float(style["stroke-miterlimit"]),
                             tuple(d * scale for d in dash_values), style["fill-rule"], grad_fill or grad_stroke,
                             _primitive(node, tag, transform))
        previous = self.atoms[-1] if self.atoms else None
        match = replacement.opaque_signature()
        if match is not None and isinstance(previous, Vector) and previous.opaque_signature() == match:
            self.deduplicated.append({"removed": name, "retained": previous.name})
        else:
            self.atoms.append(replacement)

    def _text(self, node, name, style, transform, opacity):
        texts = []
        cursor_x, cursor_y = _coordinates(node, ("x", "y"))
        cursor_x += _length(node.get("dx", "0"))
        cursor_y += _length(node.get("dy", "0"))

        def collect(text, x, y, current, local_opacity, segment):
            if not text:
                return x
            if node.get("{http://www.w3.org/XML/1998/namespace}space") != "preserve":
                text = re.sub(r"\s+", " ", text)
            if not text.strip():
                return x
            size, family, bold, italic = _font_details(current)
            font = _font(family, bold, italic)
            advance = font.text_length(text, fontsize=size)
            text_id = name if not texts else f"{name}:{len(texts)+1}"
            texts.append((text_id, text, x, y, advance, current, local_opacity, segment))
            return x + advance

        segment = 0
        cursor_x = collect(node.text, cursor_x, cursor_y, style, opacity, segment)
        for child in node:
            if _local(child.tag) != "tspan" or len(child) or child.get("transform"):
                raise ValueError("Native SVG text only supports unnested tspan elements")
            if any(key in child.attrib for key in ("rotate", "textLength", "lengthAdjust")):
                raise ValueError("SVG per-glyph text transforms are not natively editable in PPTX")
            props = _properties(child)
            current = {**style, **{k: v for k, v in props.items() if k in _INHERITED}}
            if "x" in child.attrib or "y" in child.attrib:
                segment += 1
            cursor_x = _length(child.get("x", str(cursor_x))) + _length(child.get("dx", "0"))
            cursor_y = _length(child.get("y", str(cursor_y))) + _length(child.get("dy", "0"))
            local_opacity = opacity * _opacity(props.get("opacity", "1"))
            if props.get("display") != "none" and current["visibility"] == "visible":
                cursor_x = collect(child.text, cursor_x, cursor_y, current, local_opacity, segment)
            cursor_x = collect(child.tail, cursor_x, cursor_y, style, opacity, segment)

        if any(key in node.attrib for key in ("rotate", "textLength", "lengthAdjust")):
            raise ValueError("SVG per-glyph text transforms are not natively editable in PPTX")
        sx, sy = _scale(transform)
        if (min(sx, sy) <= _EPS or transform.xx * transform.yy - transform.xy * transform.yx <= 0
                or abs(transform.xx * transform.yx + transform.xy * transform.yy) > _EPS):
            raise ValueError("PPTX live SVG text requires a non-reflected, non-skewed transform")
        if not math.isclose(sx, sy, rel_tol=1e-7):
            self.warnings.append({"object": name, "reason": "Anisotropic text sizing keeps editable glyphs at vertical scale"})
        anchor_widths = {}
        anchor_origins = {}
        for _, _, x, _, advance, _, _, segment in texts:
            anchor_origins.setdefault(segment, x)
            anchor_widths[segment] = x + advance - anchor_origins[segment]
        for seg_id, text, x, y, advance, current, local_opacity, segment in texts:
            if (current["stroke"] != "none" or current["letter-spacing"] not in {"normal", "0"}
                    or current["text-decoration"] != "none"):
                raise ValueError("Outlined, decorated or individually spaced SVG text is outside the native subset")
            color, _ = self._paint(seg_id, "fill", current, local_opacity)
            if color is None:
                continue
            size, family, bold, italic = _font_details(current)
            font = _font(family, bold, italic)
            anchor = current["text-anchor"]
            factors = {"start": 0, "middle": .5, "end": 1}
            if anchor not in factors:
                raise ValueError(f"Unsupported SVG text anchor: {anchor}")
            anchor_factor = factors[anchor]
            x -= anchor_widths[segment] * anchor_factor
            yshift = {"auto": 0, "alphabetic": 0, "middle": .25, "central": .35,
                      "hanging": .75, "text-before-edge": font.ascender}
            if current["dominant-baseline"] not in yshift:
                raise ValueError(f"Unsupported SVG text baseline: {current['dominant-baseline']}")
            y += size * yshift[current["dominant-baseline"]]
            angle = math.atan2(transform.xy, transform.xx)
            asc = max(0, font.ascender) * size
            height = max(1.22, font.ascender - font.descender) * size * sy
            width = max(.5, advance * sx + 1)
            top_left = transform.transformPoint((x - anchor_factor / sx, y - asc))
            cosine, sine = math.cos(angle), math.sin(angle)
            center = (top_left[0] + (cosine * width - sine * height) / 2,
                      top_left[1] + (sine * width + cosine * height) / 2)
            position = center[0] - width / 2, center[1] - height / 2
            self.atoms.append(LiveText(seg_id, text, position, width, height, size * sy,
                                       math.degrees(angle), anchor, family, bold, italic, color))

    def visit(self, node, inherited, transform, opacity=1, parent="", used=()):
        tag = _local(node.tag)
        if tag in {"defs", "linearGradient", "radialGradient", "clipPath", "title", "desc", "metadata"}:
            return
        props = _properties(node)
        inherited = {**inherited, **{k: v for k, v in props.items() if k in _INHERITED}}
        local_opacity = _opacity(props.get("opacity", "1"))
        opacity *= local_opacity
        if props.get("display") == "none" or not opacity:
            self.hidden += 1
            return
        for effect in ("clip-path", "mask", "filter", "marker-start", "marker-mid", "marker-end"):
            if props.get(effect, "none") != "none":
                raise ValueError(f"SVG {effect} cannot be exported as lossless editable native shapes")
        if props.get("paint-order", "normal") not in {"normal", "fill stroke", "fill stroke markers"}:
            raise ValueError("Custom SVG fill/stroke paint order is outside the native PPTX subset")
        self.ordinal += 1
        own_id = node.get("id", "")
        name = f"{parent}/{own_id}" if parent and own_id else own_id or f"{parent or 'svg'}:{tag}-{self.ordinal}"
        transform = transform.transform(_transform(node.get("transform", "")))
        if tag == "svg" and node is not self.root:
            raise ValueError("Nested SVG viewports are not in the native PPTX subset")
        if tag in {"g", "svg"}:
            if local_opacity < 1 and len(node) > 1:
                raise ValueError("SVG group opacity with multiple children is not representable as independent native shapes")
            for child in node:
                self.visit(child, inherited, transform, opacity, parent if node is self.root else name, used)
        elif tag == "use":
            href = node.get("href", node.get("{http://www.w3.org/1999/xlink}href", ""))
            ref = href[1:] if href.startswith("#") else None
            if ref not in self.by_id or ref in used:
                raise ValueError(f"Invalid or cyclic local SVG reference: {href!r}")
            self.visit(self.by_id[ref], inherited, transform.translate(*_coordinates(node, ("x", "y"))),
                       opacity, name, used + (ref,))
        elif inherited["visibility"] in {"hidden", "collapse"}:
            self.hidden += 1
        elif tag in _GEOMETRY:
            self._vector(node, tag, name, inherited, props, transform, opacity)
        elif tag == "text":
            self._text(node, name, inherited, transform, opacity)
        elif tag == "image":
            self._image(node, name, transform)
        else:
            raise ValueError(f"Unsupported editable SVG element: {tag}")

    def _image(self, node, name, transform):
        href = node.get("href", node.get("{http://www.w3.org/1999/xlink}href", ""))
        match = re.fullmatch(r"data:image/(png|jpeg|webp|gif);base64,([A-Za-z0-9+/=]+)", href.strip(), re.I)
        if not match:
            raise ValueError(f"PPTX image element requires an embedded raster data URI: {name}")
        media_type, encoded = match.groups()
        raw_bytes = base64.b64decode(encoded, validate=True)
        x, y = _coordinates(node, ("x", "y"))
        w, h = _coordinates(node, ("width", "height"))
        if w <= 0 or h <= 0:
            self.hidden += 1
            return
        corners = [transform.transformPoint(pt) for pt in ((x, y), (x + w, y), (x + w, y + h), (x, y + h))]
        xs = [pt[0] for pt in corners]
        ys = [pt[1] for pt in corners]
        rx, ry = min(xs), min(ys)
        rw, rh = max(xs) - rx, max(ys) - ry
        if rw <= 0 or rh <= 0:
            self.hidden += 1
            return
        self.atoms.append(RasterImage(name, raw_bytes, (rx, ry, rw, rh), media_type.lower()))


def _xml(tag, **attrs):
    node = OxmlElement(f"a:{tag}")
    for key, value in attrs.items():
        node.set(key, str(value))
    return node


def _set_color(fill, color):
    if color is None:
        fill.background()
        return
    fill.solid()
    fill.fore_color.rgb = RGBColor(*color[:3])
    if color[3] < 1:
        fill.fore_color._color._xClr.append(_xml("alpha", val=round(color[3] * 100000)))


def _emu(value):
    scaled = value * 12700
    if not math.isfinite(scaled) or abs(scaled) >= 2 ** 47:
        raise ValueError("SVG coordinates exceed the native DrawingML coordinate range")
    return round(scaled)


def _drawing_path(commands, rect, fill, stroke):
    x, y, w, h = rect
    path = _xml("path", w=w, h=h, fill=fill, stroke="true" if stroke else "false", extrusionOk="false")
    ops = {"moveTo": "moveTo", "lineTo": "lnTo", "curveTo": "cubicBezTo", "qCurveTo": "quadBezTo",
           "closePath": "close"}
    for name, points in commands:
        if name == "endPath":
            continue
        element = _xml(ops[name])
        for px, py in points:
            element.append(_xml("pt", x=_emu(px) - x, y=_emu(py) - y))
        path.append(element)
    return path


def _arrow_attrs(kind, length, width, weight):
    # DrawingML offers three relative dimensions for each end of a line.
    def size(value):
        ratio = value / weight
        return "sm" if ratio < 2.5 else "med" if ratio < 4 else "lg"

    return kind, size(length), size(width)


def _straight_runs(commands):
    if (len(commands) < 3 or commands[0][0] != "moveTo" or commands[-1][0] != "endPath"
            or any(op != "lineTo" for op, _ in commands[1:-1])):
        return ()
    return tuple(points[0] for _, points in commands[:-1])


def _as_stroke(vector):
    """Recover a single editable line from the studio's open V-tip or physical dashes."""
    if vector.fill or not vector.stroke or vector.dash:
        return vector
    contours = _contours(vector.commands)
    if len(contours) < 2:
        return vector
    runs = [_straight_runs(c) for c in contours]
    if len(runs) == 2 and len(runs[0]) == 3 and len(runs[1]) == 2:
        (a, tip, b), (joint, c) = runs
        mid = ((b[0] + c[0])/2, (b[1] + c[1])/2)
        length, width = math.dist(mid, tip), math.dist(b, c)
        if (min(length, width) > _EPS and math.dist(joint, tip) < _EPS
                and math.isclose(math.dist(a, mid) + length, math.dist(a, tip), abs_tol=1e-5)
                and math.isclose(math.dist(b, tip), math.dist(c, tip), abs_tol=1e-5)):
            return replace(vector, commands=tuple(contours[0][:2] + [("endPath", ())]),
                           tail=_arrow_attrs("arrow", length, width, vector.line_width))
    # Only fold regular, collinear, equally spaced physical dashes; never join
    # independent data marks or guess the extent of a gap at a corner.
    if len(runs) >= 3 and all(len(run) == 2 for run in runs):
        start, end = runs[0][0], runs[-1][1]
        lengths = [math.dist(*run) for run in runs]
        gaps = [math.dist(a[1], b[0]) for a, b in zip(runs, runs[1:])]
        if (min(lengths + gaps) > _EPS
                and math.isclose(math.dist(start, end), sum(lengths) + sum(gaps), abs_tol=1e-6)
                and max(gaps) - min(gaps) < 1e-6 and lengths[-1] <= lengths[0] + 1e-6
                and max(lengths[:-1]) - min(lengths[:-1]) < 1e-6):
            return replace(vector, dash=(lengths[0], gaps[0]),
                           commands=(("moveTo", (start,)), ("lineTo", (end,)), ("endPath", ())))
    return vector


def _fuse_tip(shaft, candidate):
    """Match the adjacent triangle only at the actual centerline, pointing outwards."""
    if (not isinstance(candidate, Vector) or candidate.stroke or candidate.fill != shaft.stroke
            or candidate.gradient or len(candidate.commands) != 5
            or [k for k, _ in candidate.commands] != ["moveTo", "lineTo", "lineTo", "lineTo", "closePath"]):
        return None
    corners = [p[0] for _, p in candidate.commands[:3]]
    for n, tip in enumerate(corners):
        b, c = corners[n-1], corners[n-2]
        mid = ((b[0]+c[0])/2, (b[1]+c[1])/2)
        length, width = math.dist(tip, mid), math.dist(b, c)
        if (length < 1e-5 or not .25 <= width/length <= 2
                or abs(math.dist(b, tip) - math.dist(c, tip)) > .002):
            continue
        for side in ("tail", "head"):
            if getattr(shaft, side):
                continue
            at_end = side == "tail"
            idx = -2 if at_end else 0
            op, pts = shaft.commands[idx]
            here = pts[-1]
            prev = ((pts[-2] if len(pts) > 1 else shaft.commands[-3][1][-1])
                    if at_end else shaft.commands[1][1][0])
            distance = math.dist(prev, here)
            if not distance or math.dist(tip, here) + math.dist(mid, here) > length + .002:
                continue
            if sum((here[d]-prev[d])*(tip[d]-mid[d]) for d in (0, 1)) < .998 * distance * length:
                continue
            commands = list(shaft.commands)
            commands[idx] = op, (*pts[:-1], tip)
            marker = _arrow_attrs("triangle", length, width, shaft.line_width)
            return replace(shaft, commands=tuple(commands), **{side: marker})
    return None


def _native_strokes(atoms):
    items = [_as_stroke(atom) if isinstance(atom, Vector) else atom for atom in atoms]
    consumed, merged = set(), []
    for i, shaft in enumerate(items):
        if (not isinstance(shaft, Vector) or not shaft.stroke or shaft.fill or shaft.gradient
                or len(shaft.commands) < 3 or shaft.commands[-1][0] != "endPath"
                or len(_contours(shaft.commands)) != 1):
            continue
        # Studio writes the tip first, the scene renderer writes it last and
        # may add a second tip for bidirectional links.
        for j in (i-1, i+1, i+2):
            if j < 0 or j >= len(items) or j in consumed or (j == i+2 and j-1 not in consumed):
                continue
            result = _fuse_tip(shaft, items[j])
            if result is not None:
                merged.append({"head": items[j].name, "shaft": shaft.name})
                consumed.add(j)
                items[i] = shaft = result
    return [atom for i, atom in enumerate(items) if i not in consumed], merged


def _split_turnbacks(atoms):
    """A U-turn cannot express its excursion as a fraction of a zero-size axis.

    Some viewers omit a connector with custom geometry altogether. Split a
    same-edge arrow in the middle of its return lane into two preset elbows,
    preserving the tip on the final piece. The caller can group both names.
    """
    result, splits = [], []
    for vector in atoms:
        if not isinstance(vector, Vector) or not (vector.head or vector.tail):
            result.append(vector)
            continue
        points = _straight_runs(vector.commands)
        if len(points) != 4:
            result.append(vector)
            continue
        a, b, c, d = points
        axis = 0 if abs(b[0]-a[0]) > 1e-5 else 1
        if (abs(a[axis]-d[axis]) > 1e-5 or abs(b[axis]-c[axis]) > 1e-5 or
                abs(a[1-axis]-b[1-axis]) > 1e-5 or abs(c[1-axis]-d[1-axis]) > 1e-5):
            result.append(vector)
            continue
        mid = tuple((u+v)/2 for u,v in zip(b,c))
        names = [vector.name + "--route-1", vector.name + "--route-2"]
        for i, (start, corner, end) in enumerate(((a,b,mid), (mid,c,d))):
            result.append(replace(vector, name=names[i], head=() if i else vector.head,
                                  tail=vector.tail if i else (),
                                  commands=(("moveTo", (start,)), ("lineTo", (corner,)),
                                            ("lineTo", (end,)), ("endPath", ()))))
        splits.append({"shaft": vector.name, "parts": names})
    return result, splits


def _elbow(slide, points):
    """Map user-space bends to DrawingML guides in the preset's local axes."""
    if not 3 <= len(points) <= 6:
        return None
    vertical = abs(points[1][0] - points[0][0]) < 1e-5
    if vertical:
        # All bentConnectorN presets start horizontally. Invert the final
        # 90 degree rotation around the endpoint midpoint BEFORE computing flips.
        cx, cy = ((a+b)/2 for a, b in zip(points[0], points[-1]))
        points = [(cx+y-cy, cy+cx-x) for x, y in points]
    for i, (a, b) in enumerate(zip(points, points[1:])):
        if abs(a[1-i%2] - b[1-i%2]) > 1e-5:
            return None
    start, end = points[0], points[-1]
    guides = []
    for i, bend in enumerate(points[1:-2]):
        axis = i % 2
        extent = end[axis] - start[axis]
        if abs(extent) < 1e-5:
            return None  # Same-edge U-turn has a zero-size preset axis.
        adj = round(100000*(bend[axis]-start[axis])/extent)
        if abs(adj) > 2147483647:
            return None
        guides.append(adj)
    shape = slide.shapes.add_connector(MSO_CONNECTOR.ELBOW, *map(_emu, (*start, *end)))
    geom = shape._element.spPr.prstGeom
    geom.set("prst", f"bentConnector{len(points)-1}")
    for i, val in enumerate(guides, 1):
        geom.find(qn("a:avLst")).append(_xml("gd", name=f"adj{i}", fmla=f"val {val}"))
    if vertical:
        shape.rotation = 90
    return shape


def _native_geometry(slide, vector, rect):
    if vector.preset:
        shape = slide.shapes.add_shape(vector.preset[0], *rect)
        if len(vector.preset) > 1:
            geom = shape._element.spPr.prstGeom
            geom.find(qn("a:avLst")).append(_xml("gd", name="adj", fmla=f"val {vector.preset[1]}"))
        return shape
    if vector.stroke and not vector.fill:
        points = _straight_runs(vector.commands)
        if len(points) == 2 and math.dist(*points) > _EPS:
            return slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, *map(_emu, (*points[0], *points[1])))
        elbow = _elbow(slide, points)
        if elbow is not None:
            return elbow
    # A custom curve with an arrow uses a freeform plus a native line end,
    # not a custom p:cxnSp, which some viewers silently omit altogether.
    shape = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, *rect)
    sp = shape._element.spPr
    a = _xml("custGeom")
    sp.replace(sp.prstGeom, a)
    for tag in ("avLst", "gdLst", "ahLst", "cxnLst"):
        a.append(_xml(tag))
    a.append(_xml("rect", l="l", t="t", r="r", b="b"))
    paths = _xml("pathLst")
    if vector.fill:
        fill_commands = _winding(vector.commands, vector.rule)
        if fill_commands:
            paths.append(_drawing_path(fill_commands, rect, "norm", False))
    if vector.stroke:
        paths.append(_drawing_path(vector.commands, rect, "none", True))
    if not len(paths):
        shape._element.getparent().remove(shape._element)
        return None
    a.append(paths)
    return shape


def _add_vector(slide, vector):
    bounds = BoundsPen(None)
    replayRecording(vector.commands, bounds)
    if bounds.bounds is None:
        return None
    left, top, right, bottom = map(_emu, bounds.bounds)
    rect = left, top, max(1, right - left), max(1, bottom - top)
    shape = _native_geometry(slide, vector, rect)
    if shape is None:
        return None
    shape.name = vector.name
    shape_el = shape._element
    for tag in ("p:style", "p:txBody"):
        element = shape_el.find(qn(tag))
        if element is not None:
            shape_el.remove(element)
    sp = shape_el.spPr
    if shape.shape_type != MSO_SHAPE_TYPE.LINE:
        _set_color(shape.fill, vector.fill)
    _set_color(shape.line.fill, vector.stroke)
    if vector.stroke:
        shape.line.width = max(1, _emu(vector.line_width))
        ln = sp.ln
        ln.set("cap", {"round": "rnd", "square": "sq", "butt": "flat"}[vector.cap])
        if vector.dash:
            dash = vector.dash if len(vector.dash) % 2 == 0 else vector.dash * 2
            custom = _xml("custDash")
            for on, off in zip(dash[::2], dash[1::2]):
                custom.append(_xml("ds", d=round(on / vector.line_width * 100000),
                                   sp=round(off / vector.line_width * 100000)))
            # A native preset survives viewers that ignore custom dash arrays.
            # Keep other ratios, multiple segments and offsets as authored.
            if len(custom)==1 and custom[0].get('d')=='400000' and custom[0].get('sp')=='300000':
                ln.append(_xml('prstDash', val='dash'))
            else:
                ln.append(custom)
        join = {"round": "round", "bevel": "bevel", "miter": "miter"}[vector.join]
        ln.append(_xml(join, **({"lim": round(vector.miter_limit * 100000)} if join == "miter" else {})))
        for tag, marker in (("headEnd", vector.head), ("tailEnd", vector.tail)):
            if marker:
                ln.append(_xml(tag, type=marker[0], len=marker[1], w=marker[2]))
    return shape


def _add_text(slide, text):
    x, y = text.position
    shape = slide.shapes.add_textbox(*map(_emu, (x, y, text.width, text.height)))
    shape.name = text.name
    shape.rotation = text.rotation % 360
    frame = shape.text_frame
    frame.margin_top = frame.margin_bottom = frame.margin_left = frame.margin_right = 0
    frame.vertical_anchor = MSO_ANCHOR.TOP
    frame.word_wrap = False
    frame.auto_size = MSO_AUTO_SIZE.NONE
    paragraph = frame.paragraphs[0]
    paragraph.alignment = {"start": PP_ALIGN.LEFT, "middle": PP_ALIGN.CENTER, "end": PP_ALIGN.RIGHT}[text.anchor]
    paragraph.space_before = paragraph.space_after = Pt(0)
    paragraph.line_spacing = 1.0
    run = paragraph.add_run()
    run.text = text.text
    run.font.name, run.font.size = text.family, Pt(text.size_pt)
    run.font.bold, run.font.italic = text.bold, text.italic
    _set_color(run.font.fill, text.color)
    return shape


def _add_image(slide, image):
    x, y, w, h = image.rect_pt
    shape = slide.shapes.add_picture(BytesIO(image.data), _emu(x), _emu(y), width=_emu(w), height=_emu(h))
    shape.name = image.name
    return shape


def _package(slide_deck):
    initial = BytesIO()
    result = BytesIO()
    slide_deck.save(initial)
    # Remove creation-time drift from the ZIP members. The core metadata and
    # shape order supplied by the default document are stable.
    with ZipFile(initial) as src, ZipFile(result, "w", compression=ZIP_DEFLATED) as dst:
        for name in src.namelist():
            info = ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            info.create_system = 0
            dst.writestr(info, src.read(name), compress_type=ZIP_DEFLATED)
    return result.getvalue()


def export_pptx(svg_path, output_path, allow_raster=False):
    """Atomically emit and reopen a single native editable PPTX slide."""
    from .svg_validator import validate_svg_bytes

    source = Path(svg_path).resolve(strict=True)
    requested = Path(output_path).absolute()
    if requested.resolve() == source or (requested.exists() and requested.samefile(source)):
        raise ValueError("PPTX output aliases the source SVG")
    if requested.suffix.lower() != ".pptx":
        raise ValueError("Native output must be a .pptx file")
    data = source.read_bytes()
    validated = validate_svg_bytes(data, allow_raster=allow_raster)
    if validated["status"] != "pass":
        raise ValueError(f"SVG validation failed before native export: {validated.get('errors', validated.get('checks', []))}")
    root = ElementTree.fromstring(data)
    size, transform = _viewport(root)
    if not all(72 <= side <= 4032 for side in size):
        raise ValueError("A native PowerPoint slide requires 72–4032 pt per axis")
    compiler = _Compiler(root)
    compiler.visit(root, _INHERITED, transform)
    deck = Presentation()
    deck.slide_width, deck.slide_height = map(_emu, size)
    slide = deck.slides.add_slide(deck.slide_layouts[6])
    expected = []
    atoms, merged = _native_strokes(compiler.atoms)
    atoms, splits = _split_turnbacks(atoms)
    for atom in atoms:
        if isinstance(atom, LiveText):
            shape = _add_text(slide, atom)
            kind, txt = "text", atom.text
        elif isinstance(atom, RasterImage):
            shape = _add_image(slide, atom)
            kind, txt = "picture", None
        else:
            shape = _add_vector(slide, atom)
            kind, txt = "vector", None
        if shape is not None:
            expected.append((atom.name, kind, txt))
    if not expected:
        raise ValueError("SVG contains no visible editable objects")

    has_expected_pictures = any(kind == "picture" for _, kind, _ in expected)
    payload = _package(deck)
    with ZipFile(BytesIO(payload)) as archive:
        has_media = any(name.startswith("ppt/media/") for name in archive.namelist())
        if archive.testzip() or (has_media and not (allow_raster and has_expected_pictures)):
            raise ValueError("Native PPTX package validation failed")
    reopened = Presentation(BytesIO(payload))
    if len(reopened.slides) != 1 or (reopened.slide_width, reopened.slide_height) != tuple(map(_emu, size)):
        raise ValueError("Reopened PPTX changed the requested slide dimensions")
    actual = []
    connectors = arrows = elbows = custom = presets = freeforms = freeform_arrows = 0
    for shape in reopened.slides[0].shapes:
        if shape.shape_type == MSO_SHAPE_TYPE.FREEFORM and shape._element.spPr.custGeom is not None:
            freeforms += 1
            sp = shape._element.spPr
            freeform_arrows += int(sp.ln is not None and any(
                sp.ln.find(qn(tag)) is not None for tag in ("a:tailEnd", "a:headEnd")))
            actual.append((shape.name, "vector", None))
        elif shape.shape_type == MSO_SHAPE_TYPE.AUTO_SHAPE:
            presets += 1
            actual.append((shape.name, "vector", None))
        elif shape.shape_type == MSO_SHAPE_TYPE.LINE:
            sp = shape._element.spPr
            connectors += 1
            custom += int(sp.custGeom is not None)
            elbows += int(sp.prstGeom is not None and sp.prstGeom.get("prst", "").startswith("bentConnector"))
            arrows += int(any(sp.ln.find(qn(tag)) is not None for tag in ("a:tailEnd", "a:headEnd")))
            actual.append((shape.name, "vector", None))
        elif shape.shape_type == MSO_SHAPE_TYPE.TEXT_BOX:
            actual.append((shape.name, "text", shape.text_frame.text))
        elif allow_raster and shape.shape_type == MSO_SHAPE_TYPE.PICTURE:
            actual.append((shape.name, "picture", None))
        else:
            raise ValueError(f"Unexpected non-native PPTX object: {shape.shape_type}")
    if actual != expected:
        raise ValueError("Reopened PPTX changed the native object identity, paint order or live text")

    requested.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=requested.parent, prefix=".pptx-export-", delete=False) as handle:
        stage = Path(handle.name)
        try:
            handle.write(payload)
            handle.close()
            os.replace(stage, requested)
        finally:
            stage.unlink(missing_ok=True)
    counts = {kind: sum(t == kind for _, t, _ in actual) for kind in ("vector", "text", "picture")}
    return {"status": "pass", "backend": "pptx-ooxml", "output": str(requested),
            "slide_size_pt": list(size), "native_shape_count": len(actual), "shape_count": len(actual),
            "vector_shapes": counts["vector"], "text_shapes": counts["text"],
            "image_shapes": counts["picture"], "allow_raster": bool(allow_raster), "reopened": True,
            "connector_shapes": connectors, "arrow_shapes": arrows + freeform_arrows, "elbow_shapes": elbows,
            "freeform_arrows": freeform_arrows,
            "custom_connectors": custom, "preset_shapes": presets, "freeform_shapes": freeforms,
            "merged_arrowheads": merged, "split_routes": splits,
            "gradient_downgrades": compiler.gradients, "deduplicated_shapes": compiler.deduplicated,
            "geometry_cache": {"unique_paths": len(compiler.geometry_cache), "hits": compiler.geometry_hits},
            "hidden_or_empty": compiler.hidden, "warnings": compiler.warnings,
            "z_order": [name for name, _, _ in actual],
            "source_sha256": sha256(data).hexdigest(), "sha256": sha256(payload).hexdigest()}
