"""Render a point-based, editable scene and audit the actual exported PDF."""

from __future__ import annotations

import base64
import hashlib
import io
import json
import math
from pathlib import Path
import re
from tempfile import TemporaryDirectory
from xml.etree import ElementTree as XML

import fitz

from .canvas_geometry import (EPS, Paint, audit, boundary_at_port, contains, debug_overlay,
                              measure, micro_crops_sheet)
from .icons import ICONS
from .rich_canvas import (RichDrawing, inject_pdf_dashes, inject_pdf_shading,
                          marked_dashes, marked_gradients, orthogonal_path, route_crossing)
from .themes import load_theme

OUTPUT_NAMES = ("figure.svg", "figure.pdf", "figure.png", "debug_overlay.png", "color_profile.json",
                "micro_crops.png", "svg_validation.json", "geometry_audit.json")
BACKENDS = ("auto", "rich-svg-pymupdf", "chrome-html")
KINDS = {"group_panel", "box", "text", "math", "mini_plot", "icon", "image",
         "badge", "divider", "tensor_stack", "encoder_block", "operator", "panel_label"}
SVG = "http://www.w3.org/2000/svg"


def finite(value, name):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError(f"{name} must be a finite number")
    return float(value)


def positive(value, name):
    value = finite(value, name)
    if value <= 0:
        raise ValueError(f"{name} must be positive")
    return value


def bbox(value, label):
    if not isinstance(value, (list, tuple)) or len(value) != 4:
        raise ValueError(f"{label} requires [x0, y0, x1, y1]")
    x0, y0, x1, y1 = (finite(v, label) for v in value)
    if x1 <= x0 or y1 <= y0:
        raise ValueError(f"{label} needs positive width and height")
    return (x0, y0, x1, y1)


def dimensions(rect):
    return (rect[2] - rect[0], rect[3] - rect[1])


def inset(rect, amount):
    return bbox((rect[0] + amount, rect[1] + amount, rect[2] - amount, rect[3] - amount),
                "padded bbox")


def number(value):
    return f"{value:.9f}".rstrip("0").rstrip(".") or "0"


def point(value, label):
    if not isinstance(value, (list, tuple)) or len(value) != 2:
        raise ValueError(f"{label} must be [x, y]")
    return tuple(finite(v, label) for v in value)


def add(node, tag, **kwargs):
    attrs = {}
    for key, value in kwargs.items():
        if value is not None:
            attrs[key.replace("_", "-")] = number(value) if isinstance(value, (int, float)) else str(value)
    return XML.SubElement(node, tag, attrs)


def pdf_from_svg(xml):
    with fitz.open(stream=xml, filetype="svg") as document:
        return document.convert_to_pdf()


class Scene(RichDrawing):
    def __init__(self, spec, folder):
        from .scientific_color import validate as validate_color
        self.color_audit = validate_color(spec)
        self.color_profile = spec.get("color_profile")
        self.folder = folder
        self.assets = set()
        self.use_theme = "theme" in spec
        self.theme = spec.get("theme", "acl_compact")
        self.style = load_theme(self.theme)
        self.style_policy = spec.get("style_policy", self.style.get("style_policy", "legacy") if self.use_theme else "legacy")
        if self.style_policy not in {"publication_flat", "legacy"}:
            raise ValueError(f"Unknown style_policy: {self.style_policy!r}")
        self.style_rules = {
            "policy": self.style_policy,
            "max_group_radius_pt": finite(spec.get("max_group_radius_pt", self.style.get("max_group_radius_pt", 2.5)), "max_group_radius_pt"),
            "max_box_radius_pt": finite(spec.get("max_box_radius_pt", self.style.get("max_box_radius_pt", 3.0)), "max_box_radius_pt"),
            "max_connector_bends": int(spec.get("max_connector_bends", 2)),
            "min_bend_segment_pt": finite(spec.get("min_bend_segment_pt", 8.0), "min_bend_segment_pt"),
            "min_staircase_offset_pt": finite(spec.get("min_staircase_offset_pt", 18.0), "min_staircase_offset_pt"),
            "min_connector_length_pt": finite(spec.get("min_connector_length_pt", 12.0), "min_connector_length_pt"),
            "min_arrowhead_pt": finite(spec.get("min_arrowhead_pt", 2.5), "min_arrowhead_pt"),
            "max_head_ratio": finite(spec.get("max_head_ratio", 0.35), "max_head_ratio"),
            "max_bidirectional_head_ratio": finite(spec.get("max_bidirectional_head_ratio", 0.48), "max_bidirectional_head_ratio"),
            "min_parallel_gap_pt": finite(spec.get("min_parallel_gap_pt", 6.0), "min_parallel_gap_pt"),
            "enforce_stage_envelope": bool(spec.get("enforce_stage_envelope", True)),
            "max_connector_backtrack_pt": finite(spec.get("max_connector_backtrack_pt", 12.0), "max_connector_backtrack_pt"),
            "max_crossings_per_connector": int(spec.get("max_crossings_per_connector", 4)),
        }
        self.palette = {**self.style["palette"], **spec.get("palette", {})}
        self.gradients = {}
        self.frame_fills = {}
        self.frame_style_records = []
        size = spec["canvas_pt"]
        if isinstance(size, dict):
            size = [size["width_pt"], size["height_pt"]]
        width, height = point(size, "canvas_pt")
        self.size = (positive(width, "canvas width"), positive(height, "canvas height"))
        margins = spec.get("safe_margin_pt", 6)
        if not isinstance(margins, list):
            margins = [margins] * 4
        if len(margins) != 4 or any(finite(v, "safe margin") < 0 for v in margins):
            raise ValueError("safe_margin_pt requires a nonnegative number or four margins")
        left, top, right, bottom = margins
        self.safe = bbox((left, top, width - right, height - bottom), "safe area")
        self.minima = {"text": positive(spec.get("min_text_pt", 8), "min_text_pt"),
                       "math": positive(spec.get("min_math_pt", 6), "min_math_pt")}
        self.entries = {}
        self.lanes = {}
        self.routes = {}
        self.route_paths = []
        self.auto_bridge = spec.get("auto_bridge", False)
        self.paints = []
        self.connectors = spec.get("connectors", [])
        for lane in spec.get("lanes", []):
            id_ = self.valid_id(lane["id"])
            if id_ in self.lanes or lane.get("axis", "x") not in {"x", "y"}:
                raise ValueError(f"Invalid or duplicate routing lane: {id_}")
            self.lanes[id_] = {**lane, "bbox": bbox(lane["bbox"], id_)}
        for group in spec.get("groups", []):
            self.register(group, "group_panel")
        for obj in spec.get("objects", []):
            self.register(obj)
        for id_ in self.entries:
            self.ancestors(id_)
        for constraint in spec.get("constraints", []):
            self.apply_constraint(constraint)
        self.typesetter = None
        if 'typography' in spec:
            from .scientific_typesetting import Typesetter
            self.typesetter = Typesetter(spec['typography'], self.entries.values())
        self.root = XML.Element("svg", {"xmlns": SVG, "width": number(width) + "pt",
                                        "height": number(height) + "pt",
                                        "viewBox": f"0 0 {number(width)} {number(height)}"})
        self.defs = add(self.root, "defs")

    def valid_id(self, value):
        if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_.-]*", value):
            raise ValueError(f"Invalid scene ID: {value!r}")
        return value

    def register(self, source, kind=None, parent=None):
        id_ = self.valid_id(source["id"])
        kind = kind or source["type"]
        if id_ in self.entries or kind not in KINDS:
            raise ValueError(f"Duplicate ID or unsupported object type: {id_}/{kind}")
        if parent and source.get("parent", parent) != parent:
            raise ValueError(f"Nested object has conflicting parent: {id_}")
        self.entries[id_] = {**source, "type": kind, "parent": source.get("parent", parent),
                             "bbox": bbox(source["bbox"], id_)}
        if kind in {"box", "group_panel"}:
            for child in source.get("groups", []):
                self.register(child, "group_panel", id_)
            for child in source.get("objects", []):
                self.register(child, parent=id_)

    def ancestors(self, id_):
        result = set()
        parent = self.entries[id_]["parent"]
        while parent is not None:
            if parent in result or parent == id_:
                raise ValueError(f"Cyclic object nesting: {id_}")
            if parent not in self.entries or self.entries[parent]["type"] not in {"box", "group_panel"}:
                raise ValueError(f"Unknown or non-container parent: {id_}/{parent}")
            result.add(parent)
            parent = self.entries[parent]["parent"]
        return result

    def move(self, id_, axis, delta):
        for name, obj in self.entries.items():
            if name == id_ or id_ in self.ancestors(name):
                obj["bbox"] = tuple(coord + delta if offset % 2 == axis else coord
                                    for offset, coord in enumerate(obj["bbox"]))

    def apply_constraint(self, rule):
        ids = rule["ids"]
        if not ids or len(ids) != len(set(ids)) or any(id_ not in self.entries for id_ in ids):
            raise ValueError(f"Invalid constraint members: {ids}")
        if any(self.ancestors(id_) & set(ids) for id_ in ids):
            raise ValueError("A layout constraint must use peers, not an object and its ancestor")
        kind = rule["type"]
        if kind == "align_top":
            target = rule.get("y_pt", min(self.entries[id_]["bbox"][1] for id_ in ids))
            for id_ in ids:
                self.move(id_, 1, finite(target, "target y") - self.entries[id_]["bbox"][1])
            return
        if kind not in {"distribute_x", "compact_y"}:
            raise ValueError(f"Unknown layout constraint: {kind}")
        axis = 0 if kind == "distribute_x" else 1
        ids = sorted(ids, key=lambda id_: self.entries[id_]["bbox"][axis])
        if len(ids) == 1:
            return
        length = [dimensions(self.entries[id_]["bbox"])[axis] for id_ in ids]
        position = self.entries[ids[0]]["bbox"][axis]
        span = self.entries[ids[-1]]["bbox"][axis + 2] - position
        default = (span - sum(length)) / (len(ids) - 1) if axis == 0 else 8
        gap = finite(rule.get("gap_pt", default), "layout gap")
        for id_, extent in zip(ids, length):
            self.move(id_, axis, position - self.entries[id_]["bbox"][axis])
            position += extent + gap

    def color(self, value):
        value = self.palette.get(value, value)
        if value not in {"none", "black", "white"} and (
                not isinstance(value, str) or not re.fullmatch(r"#[0-9A-Fa-f]{3}(?:[0-9A-Fa-f]{3})?", value)):
            raise ValueError(f"Invalid color or unknown palette key: {value!r}")
        return value

    def shape(self, node, owner, tag, *, fill="none", stroke="none", stroke_width=1,
              opacity=1, role="graphic", reference_bbox=(), reference_size=0, character="", **attrs):
        gradient = self.gradients.get(fill[5:-1]) if isinstance(fill, str) and fill.startswith("url(#") else None
        fill, stroke = (fill if gradient else self.color(fill)), self.color(stroke)
        if fill == stroke == "none":
            return
        if not 0 < finite(opacity, "paint opacity") <= 1:
            raise ValueError("Paint opacity must be in (0, 1]")
        if stroke != "none":
            positive(stroke_width, "stroke width")
        if tag == "polygon" and "points" in attrs:
            # MuPDF closes polygon fills but can omit the closing stroke. Make
            # the final edge explicit so the visible contour survives export.
            vertices = attrs["points"].split()
            if vertices and vertices[-1] != vertices[0]:
                attrs["points"] += " " + vertices[0]
        add(node, tag, fill=fill, stroke=stroke, stroke_width=stroke_width,
            stroke_linecap="round", stroke_linejoin="round", fill_opacity=opacity, **attrs)
        fill_operation = "fill-shade" if gradient else "fill-path"
        events = tuple(event for color, event in [(fill, fill_operation), (stroke, "stroke-path")]
                       if color != "none")
        if gradient:
            reference_bbox = gradient["bbox"]
        if role == "frame" and fill != "none":
            self.frame_fills[owner] = fill
        self.paints.append(Paint(owner, events, role, reference_bbox, reference_size, character))

    def rect(self, node, owner, rect, **style):
        x, y = rect[:2]
        w, h = dimensions(rect)
        self.shape(node, owner, "rect", x=x, y=y, width=w, height=h, **style)

    def line(self, node, owner, values, stroke, **style):
        if all(p == values[0] for p in values[1:]):
            return
        points = " ".join(",".join(map(number, p)) for p in values)
        self.shape(node, owner, "polyline", points=points, stroke=stroke, **style)

    def frame(self, node, obj):
        if self.use_theme:
            default_r = self.style.get("group_radius_pt", self.style["radius_pt"]) if obj["type"] == "group_panel" else self.style["radius_pt"]
        else:
            default_r = 7
        radius = finite(obj.get("radius", default_r), "corner radius")
        if radius < 0:
            raise ValueError("Corner radius cannot be negative")
        self.rich_frame(node, obj, radius)

    def typography(self, obj):
        size = positive(obj.get("font_size", 10), "font_size")
        if self.typesetter:
            face = self.typesetter.lettering(obj)
            return size, face.name, obj.get('weight') in ('bold',700), lambda text: face.width(text,size)
        family = obj.get("font_family", "Helvetica")
        weight = obj.get("weight", "normal")
        families = {"sans-serif": ("helv", "hebo"), "Helvetica": ("helv", "hebo"),
                    "serif": ("tiro", "tibo"), "Times": ("tiro", "tibo"),
                    "Courier": ("cour", "cobo"), "monospace": ("cour", "cobo")}
        if family not in families or weight not in {"normal", "bold", 400, 700}:
            raise ValueError("Use Helvetica, Times, Courier, or a generic SVG family and normal/bold weight")
        bold = weight in {"bold", 700}
        font = fitz.Font(fontname=families[family][int(bold)])
        return size, family, bold, lambda s: font.text_length(s, fontsize=size)

    def text_layout(self, obj):
        content = obj["text"]
        if not isinstance(content, str) or not content.strip():
            raise ValueError(f"Text requires visible characters: {obj['id']}")
        obj["content_bbox"] = rect = inset(obj["bbox"], finite(obj.get("padding", 0), "text padding"))
        size, family, bold, width = self.typography(obj)
        line_height = positive(obj.get("line_height_pt", size * 1.2), "line height")
        lines = []
        for paragraph in content.splitlines():
            if not obj.get("wrap", True):
                lines.append(paragraph)
                continue
            line = ""
            for word in paragraph.split():
                trial = f"{line} {word}" if line else word
                if line and width(trial) > dimensions(rect)[0]:
                    lines.append(line)
                    line = word
                else:
                    line = trial
            lines.append(line)
        align = obj.get("align", "left")
        x = {"left": rect[0], "center": (rect[0]+rect[2])/2, "right": rect[2]}.get(align)
        anchor = {"left": "start", "center": "middle", "right": "end"}.get(align)
        if x is None:
            raise ValueError(f"Unsupported text alignment: {align}")
        baseline = rect[1] + size * 0.8
        if obj.get("valign", "center") == "center":
            baseline = (rect[1] + rect[3] - line_height * (len(lines)-1)) / 2 + size * .32
        return rect, size, family, bold, lines, width, line_height, x, anchor, baseline

    def text(self, node, obj):
        rect, size, family, bold, lines, _, line_height, x, anchor, baseline = self.text_layout(obj)
        for i, line in enumerate(lines):
            if line.strip():
                element = add(node, "text", x=x, y=baseline + i * line_height, text_anchor=anchor,
                              font_family=family, font_size=size, font_weight="bold" if bold else "normal",
                              fill=self.color(obj.get("color", "ink" if self.use_theme else "#203542")))
                element.text = line
                if self.typesetter:
                    node.remove(element)
                    group = add(node, "g")
                    self.typesetter.native.append((node,group,element))
                    self.typesetter.lettering(obj).paint(self,group,obj['id'],line,size,x,
                        baseline + i*line_height,anchor,element.get('fill'))
                    continue
                self.paints.append(Paint(obj["id"], ("fill-text",), "text", rect,
                                         expected_text=line))

    def mathtext_layout(self, obj):
        from matplotlib.font_manager import FontProperties
        from matplotlib.mathtext import MathTextParser

        if self.typesetter and "text" in obj and "latex" in obj and obj["text"] != obj["latex"]:
            raise ValueError(f"Conflicting formula fields in {obj['id']}")
        expression = obj.get("text", obj.get("latex"))
        if not isinstance(expression, str) or not expression.strip():
            raise ValueError(f"Formula requires MathText: {obj['id']}")
        if not expression.startswith("$"):
            expression = "$" + expression + "$"
        size = positive(obj.get("font_size", 12), "math font size")
        parsed = MathTextParser("path").parse(expression, dpi=72, prop=FontProperties(size=size))
        # MathText may warn and silently replace a missing glyph with a currency sign.
        if not parsed.glyphs or any((code == 0xA4 and "¤" not in expression) or not font.get_char_index(code)
                                    for font, _, code, _, _ in parsed.glyphs):
            raise ValueError(f"Missing MathText glyphs in {obj['id']}")
        return parsed, size

    def math(self, node, obj):
        if self.typesetter and self.typesetter.style['engine']=='lualatex':
            obj['content_bbox'] = rect = inset(obj['bbox'], finite(obj.get('padding',0),'math padding'))
            return self.typesetter.equation(self,node,obj,rect)
        from matplotlib import ft2font
        from matplotlib.path import Path as MplPath

        parsed, size = self.mathtext_layout(obj)
        rect = inset(obj["bbox"], finite(obj.get("padding", 0), "math padding"))
        obj["content_bbox"] = rect
        alignment = obj.get("align", "center")
        position = {"left": rect[0], "center": (rect[0]+rect[2]-parsed.width)/2,
                    "right": rect[2]-parsed.width}.get(alignment)
        if position is None:
            raise ValueError(f"Unsupported formula alignment: {alignment}")
        baseline = (rect[1] + rect[3] + parsed.height) / 2 - parsed.depth
        fill = obj.get("color", "#203542")
        flags = (ft2font.LoadFlags.NO_HINTING if hasattr(ft2font, "LoadFlags") else ft2font.LOAD_NO_HINTING)
        for font, glyph_size, codepoint, ox, oy in parsed.glyphs:
            font.set_size(glyph_size, 72)
            font.load_char(codepoint, flags=flags)
            vertices, codes = font.get_path()
            if len(vertices) == 0:
                continue
            vertices[:, 0] += position + ox
            vertices[:, 1] = baseline - oy - vertices[:, 1]
            path = MplPath(vertices, codes)
            operations = []
            for vertices, code in path.iter_segments(simplify=False):
                command = {MplPath.MOVETO:"M", MplPath.LINETO:"L", MplPath.CURVE3:"Q",
                           MplPath.CURVE4:"C", MplPath.CLOSEPOLY:"Z"}[code]
                operations.append(command + (" ".join(map(number, vertices)) if command != "Z" else ""))
            reference = tuple(path.get_extents().extents)
            self.shape(node, obj["id"], "path", d=" ".join(operations), fill=fill, role="math",
                       reference_bbox=reference, reference_size=float(glyph_size), character=chr(codepoint))
        for x, y, w, h in parsed.rects:
            self.rect(node, obj["id"], (position + x, baseline - y - h, position + x + w, baseline - y),
                      fill=fill, role="math_rule")

    def arrow(self, node, owner, shaft, color, head_color, width=1.2, head=5, connector=False,
              path=None, modern=False, dash_array=None, bidirectional=False, start_head_path=None):
        def _head_points(tail, tip):
            dx, dy = (tip[0] - tail[0], tip[1] - tail[1])
            distance = math.hypot(dx, dy)
            if not distance:
                return None
            dx, dy = dx / distance, dy / distance
            h = min(head, distance)
            base = (tip[0] - dx * h, tip[1] - dy * h)
            half = h * (0.39 if modern else 0.52)
            sides = [(base[0] + sign * dy * half, base[1] - sign * dx * half) for sign in (1, -1)]
            return " ".join(",".join(map(number, p)) for p in [tip, *sides])

        end_pts = _head_points(shaft[-2], shaft[-1])
        if not end_pts:
            return
        dash_attrs = {"stroke_dasharray": dash_array} if dash_array else {}
        if path:
            self.shape(node, owner, "path", d=path, stroke=color, stroke_width=width,
                       role="route" if connector else "graphic", **dash_attrs)
        else:
            self.line(node, owner, shaft, color, stroke_width=width, role="route" if connector else "graphic", **dash_attrs)
        self.shape(node, owner, "polygon", points=end_pts, fill=head_color,
                   role="head" if connector else "graphic")
        if bidirectional:
            rev = start_head_path if start_head_path else [shaft[1], shaft[0]]
            start_pts = _head_points(rev[0], rev[1])
            if start_pts:
                self.shape(node, owner, "polygon", points=start_pts, fill=head_color,
                           role="head" if connector else "graphic")

    def operator(self, node, obj):
        """Render a first-class mathematical/logical junction operator node (add, mul, concat, avg, split, merge, gate)."""
        owner = obj["id"]
        x0, y0, x1, y1 = obj["bbox"]
        w, h = x1 - x0, y1 - y0
        cx, cy = (x0 + x1) / 2.0, (y0 + y1) / 2.0
        r = min(w, h) / 2.0
        op = str(obj.get("op", "add")).lower()
        shape_kind = obj.get("shape", "circle")
        fill = obj.get("fill", "#FFFFFF")
        stroke = obj.get("stroke", "accent" if self.use_theme else "#203542")
        glyph_color = obj.get("symbol_color", stroke)
        sw = positive(obj.get("stroke_width", 0.85), "operator stroke_width")
        if shape_kind == "circle":
            self.shape(node, owner, "circle", cx=cx, cy=cy, r=r, fill=fill, stroke=stroke,
                       stroke_width=sw, role="frame")
        elif shape_kind == "square":
            rad = finite(obj.get("radius", min(1.5, r * 0.25)), "operator radius")
            self.rect(node, owner, (x0, y0, x1, y1), fill=fill, stroke=stroke,
                      stroke_width=sw, rx=rad, role="frame")
        else:
            raise ValueError(f"Unsupported operator shape: {shape_kind!r}")
        arm = r * 0.46
        sym_w = max(0.75, sw * 1.05)
        if op in {"add", "+"}:
            self.line(node, owner, [(cx - arm, cy), (cx + arm, cy)], glyph_color, stroke_width=sym_w)
            self.line(node, owner, [(cx, cy - arm), (cx, cy + arm)], glyph_color, stroke_width=sym_w)
        elif op in {"mul", "x", "hadamard"}:
            d = arm * 0.78
            self.line(node, owner, [(cx - d, cy - d), (cx + d, cy + d)], glyph_color, stroke_width=sym_w)
            self.line(node, owner, [(cx - d, cy + d), (cx + d, cy - d)], glyph_color, stroke_width=sym_w)
        elif op in {"concat", "||"}:
            dx = arm * 0.42
            self.line(node, owner, [(cx - dx, cy - arm), (cx - dx, cy + arm)], glyph_color, stroke_width=sym_w)
            self.line(node, owner, [(cx + dx, cy - arm), (cx + dx, cy + arm)], glyph_color, stroke_width=sym_w)
        elif op in {"avg", "mean"}:
            self.line(node, owner, [(cx - arm, cy), (cx + arm, cy)], glyph_color, stroke_width=sym_w)
            dot_r = max(0.7, r * 0.12)
            self.shape(node, owner, "circle", cx=cx, cy=cy - arm * 0.65, r=dot_r, fill=glyph_color)
            self.shape(node, owner, "circle", cx=cx, cy=cy + arm * 0.65, r=dot_r, fill=glyph_color)
        elif op == "split":
            self.line(node, owner, [(cx - arm, cy), (cx, cy)], glyph_color, stroke_width=sym_w)
            self.line(node, owner, [(cx, cy), (cx + arm, cy - arm * 0.72)], glyph_color, stroke_width=sym_w)
            self.line(node, owner, [(cx, cy), (cx + arm, cy + arm * 0.72)], glyph_color, stroke_width=sym_w)
        elif op == "merge":
            self.line(node, owner, [(cx - arm, cy - arm * 0.72), (cx, cy)], glyph_color, stroke_width=sym_w)
            self.line(node, owner, [(cx - arm, cy + arm * 0.72), (cx, cy)], glyph_color, stroke_width=sym_w)
            self.line(node, owner, [(cx, cy), (cx + arm, cy)], glyph_color, stroke_width=sym_w)
        elif op == "gate":
            pts = " ".join(",".join(map(number, p)) for p in
                           [(cx, cy - arm), (cx + arm, cy), (cx, cy + arm), (cx - arm, cy)])
            self.shape(node, owner, "polygon", points=pts, fill="none", stroke=glyph_color, stroke_width=sym_w)
        else:
            raise ValueError(f"Unsupported operator type: {op!r}")

    def panel_label(self, node, obj):
        """Render a publication-standard multi-panel identifier (e.g., 'a', 'b', '(a)', '(b)')."""
        if obj.get("fill") or obj.get("stroke"):
            rad = finite(obj.get("radius", 1.5), "panel_label radius")
            self.rect(node, obj["id"], obj["bbox"],
                      fill=obj.get("fill", "none"), stroke=obj.get("stroke", "none"),
                      stroke_width=obj.get("stroke_width", 0.6), rx=rad, role="frame")
        spec = {
            **obj,
            "font_size": obj.get("font_size", 9.0),
            "weight": obj.get("weight", "bold"),
            "color": obj.get("color", "ink" if self.use_theme else "#1F2933"),
            "align": obj.get("align", "left"),
            "valign": obj.get("valign", "center"),
            "wrap": False,
        }
        self.text(node, spec)

    def plot(self, node, obj):
        from .scientific_color import validate_plot_data
        validate_plot_data(obj)
        kind = obj.get("plot_type", "group_bars" if "group_bars" in obj else "basic")
        renderers = {"basic": self._plot_basic, "group_bars": self.group_bars,
                     "dual_curve": self.dual_curve, "vectors": self._plot_basic,
                     "tensor_stack": self.tensor_stack, "encoder_block": self.encoder_block}
        if kind not in renderers:
            raise ValueError(f"Unknown mini_plot type: {kind!r}")
        renderers[kind](node, obj)

    def _plot_basic(self, node, obj):
        owner = obj["id"]
        x0, y0, x1, y1 = inset(obj["bbox"], positive(obj.get("inset_pt", 2), "plot inset"))
        x_min, x_max = point(obj.get("xlim", [0, 1]), "plot xlim")
        y_min, y_max = point(obj.get("ylim", [0, 1]), "plot ylim")
        if x_max <= x_min or y_max <= y_min:
            raise ValueError("Plot axis limits must be increasing")

        def project(value):
            x, y = point(value, "plot point")
            return (x0 + (x-x_min)/(x_max-x_min)*(x1-x0), y1 - (y-y_min)/(y_max-y_min)*(y1-y0))

        def data_rect(ax, ay, bx, by):
            a, b = project([ax, ay]), project([bx, by])
            return (min(a[0], b[0]), min(a[1], b[1]), max(a[0], b[0]), max(a[1], b[1]))

        if obj.get("_between_polygon"):
            polygon = " ".join(",".join(map(number, project(p))) for p in obj["_between_polygon"])
            self.shape(node, owner, "polygon", points=polygon, fill=obj.get("band_color", "highlight"), opacity=.7)
        for band in obj.get("shades", []):
            rect = data_rect(band["x0"], band.get("y0", y_min), band["x1"], band.get("y1", y_max))
            if all(v > 0 for v in dimensions(rect)):
                self.rect(node, owner, rect, fill=band.get("fill", "#dadffa"), opacity=band.get("opacity", 0.5))
        for bar in obj.get("bars", []):
            center, height = point([bar["x"], bar["y"]], "plot bar")
            half = positive(bar["width"], "plot bar width") / 2
            rect = data_rect(center-half, bar.get("base", 0), center+half, height)
            if all(v > 0 for v in dimensions(rect)):
                self.rect(node, owner, rect, fill=bar.get("fill", "#5f82bd"))
        if obj.get("zero_line", False) and y_min <= 0 <= y_max:
            self.line(node, owner, [project([x_min, 0]), project([x_max, 0])],
                      obj.get("zero_color", "#8091a4"), stroke_width=.65)
        series = obj.get("series", [])
        if obj.get("points"):
            series = [*series, {"points": obj["points"], "color": obj.get("color", "#2f776f")}]
        for line in series:
            points = [project(p) for p in line["points"]]
            if len(points) >= 2:
                self.line(node, owner, points, line.get("color", "#2f776f"), stroke_width=line.get("stroke_width", 1.2))
        vectors = obj.get("vectors", [])
        if not isinstance(vectors, list):
            raise ValueError("vectors must be an array of from/to records")
        if obj.get("parallelogram"):
            if len(vectors) < 2 or vectors[0]["from"] != vectors[1]["from"]:
                raise ValueError("Parallelogram vectors must start from one common origin")
            origin = point(vectors[0]["from"], "parallelogram origin")
            a, b = (point(vector["to"], "parallelogram endpoint") for vector in vectors[:2])
            end = tuple(u+v-w for u,v,w in zip(a,b,origin))
            for start in (a,b):
                self.line(node, owner, [project(start), project(end)], "guide", stroke_width=.65)
            if obj.get("resultant", True):
                vectors = [*vectors, {"from": origin, "to": end, "color": "ink",
                                      "label": obj.get("resultant_label")}]
        for vector in vectors:
            color = vector.get("color", "#4b6f9d")
            self.arrow(node, owner, [project(vector["from"]), project(vector["to"])],
                       color, vector.get("head_color", color), width=vector.get("stroke_width", 1),
                       head=positive(vector.get("head_pt", 4), "plot arrowhead"))
            if vector.get("label"):
                x,y = project(vector.get("label_at",vector["to"]))
                dx,dy = point(vector.get("label_offset_pt", [3,-6]), "vector label offset")
                self._motif_label(node, obj, vector["label"], (x+dx,y+dy,x+dx+36,y+dy+12), color=color)
        if obj.get("origin_marker") and vectors:
            x,y = project(vectors[0]["from"])
            self.shape(node, owner, "circle", cx=x, cy=y, r=1.4, fill="ink")

    def icon(self, node, obj):
        name = obj.get("icon", obj.get("name"))
        old = {"matrix", "data_matrix", "window", "time_window", "encoder", "branch", "feedback", "feedback_loop"}
        if self.use_theme or name in ICONS and name not in old:
            self.rich_icon(node, obj)
            return
        x0, y0, x1, y1 = inset(obj["bbox"], positive(obj.get("inset_pt", 2), "icon inset"))
        width, height = x1 - x0, y1 - y0
        size = min(width, height)
        x0, y0 = x0 + (width-size)/2, y0 + (height-size)/2
        stroke, fill = obj.get("color", "#2f776f"), obj.get("fill", "#e2edea")
        owner = obj["id"]

        def p(x, y):
            return (x0 + x*size, y0 + y*size)

        def line(points):
            self.line(node, owner, [p(*value) for value in points], stroke, stroke_width=.9)

        def rect(a, b, fill_color):
            self.rect(node, owner, (*p(*a), *p(*b)), fill=fill_color, stroke=stroke, stroke_width=.8, rx=1)

        def circle(x, y):
            cx, cy = p(x, y)
            self.shape(node, owner, "circle", cx=cx, cy=cy, r=size*.095, fill=fill,
                       stroke=stroke, stroke_width=.8)

        if name in {"matrix", "data_matrix"}:
            for i in range(3):
                for j in range(3):
                    rect((i*.325, j*.325), (i*.325+.25, j*.325+.25), fill)
        elif name in {"window", "time_window"}:
            for i in range(4):
                rect((i*.25, .24), (i*.25+.20, .76), fill if 0 < i < 3 else "white")
        elif name == "encoder":
            points = " ".join(",".join(map(number, p(x, y))) for x, y in
                              [(0, .1), (1, .32), (1, .68), (0, .9)])
            self.shape(node, owner, "polygon", points=points, fill=fill, stroke=stroke, stroke_width=.9)
        elif name == "branch":
            line([(.12, .5), (.51, .5), (.51, .19), (.87, .19)])
            line([(.51, .5), (.51, .81), (.87, .81)])
            for x, y in [(.12, .5), (.87, .19), (.87, .81)]:
                circle(x, y)
        elif name in {"feedback", "feedback_loop"}:
            self.arrow(node, owner, [p(.25, .43), p(.25, .13), p(.85, .13), p(.85, .68),
                                     p(.15, .68), p(.15, .49)], stroke, stroke, width=.9, head=size*.17)
        else:
            raise ValueError(f"Unknown icon: {name!r}")

    def image(self, node, obj):
        from PIL import Image

        raw_path = obj.get("path", obj.get("src"))
        if not isinstance(raw_path, str):
            raise ValueError(f"An image needs a local path: {obj['id']}")
        path = (self.folder / raw_path).resolve(strict=True)
        self.assets.add(path)
        x, y = obj["bbox"][:2]
        w, h = dimensions(obj["bbox"])
        if path.suffix.lower() == ".png":
            with Image.open(path) as source:
                if source.format != "PNG":
                    raise ValueError(f"Expected a PNG asset: {path}")
                img_w, img_h = source.size
                source.verify()
            fit = obj.get("fit", "contain")
            if fit == "contain":
                scale = min(w / img_w, h / img_h)
                iw, ih = img_w * scale, img_h * scale
                ix, iy = x + (w - iw) / 2.0, y + (h - ih) / 2.0
            elif fit == "stretch":
                ix, iy, iw, ih = x, y, w, h
            else:
                raise ValueError(f"Unsupported image fit mode: {fit!r}")
            encoded = base64.b64encode(path.read_bytes()).decode("ascii")
            add(node, "image", x=ix, y=iy, width=iw, height=ih,
                preserveAspectRatio="none", href=f"data:image/png;base64,{encoded}")
            self.paints.append(Paint(obj["id"], ("fill-image",), "asset"))
        elif path.suffix.lower() == ".svg":
            root = XML.fromstring(path.read_bytes())
            allowed = {"svg", "g", "defs", "path", "rect", "circle", "ellipse", "line", "polyline", "polygon",
                       "text", "tspan", "use", "linearGradient", "radialGradient", "stop", "clipPath", "title", "desc"}
            tag = root.tag.rpartition("}")[2]
            if tag != "svg":
                raise ValueError(f"Expected an SVG asset: {path}")
            viewbox = root.get("viewBox")
            if viewbox:
                origin_x, origin_y, source_w, source_h = map(float, re.split(r"[\s,]+", viewbox.strip()))
            else:
                origin_x = origin_y = 0
                source_w, source_h = (float(root.attrib[axis].removesuffix("px").removesuffix("pt"))
                                      for axis in ("width", "height"))
            scale = min(w / positive(source_w, "SVG view width"), h / positive(source_h, "SVG view height"))
            tx, ty = x+(w-scale*source_w)/2-origin_x*scale, y+(h-scale*source_h)/2-origin_y*scale
            prefix = f"{obj['id']}-asset-"
            ids = {element.get("id"): prefix + element.get("id") for element in root.iter() if element.get("id")}
            for element in root.iter():
                element.tag = element.tag.rpartition("}")[2]
                if element.tag not in allowed:
                    raise ValueError(f"Unsupported SVG asset element: {element.tag}")
                for attribute, value in list(element.attrib.items()):
                    local = attribute.rpartition("}")[2]
                    if local.lower().startswith("on") or local in {"style", "base"}:
                        raise ValueError(f"Unsupported SVG asset attribute: {local}")
                    if local == "href":
                        if not value.startswith("#") or value[1:] not in ids:
                            raise ValueError("An SVG decoration can only reference its own IDs")
                        del element.attrib[attribute]
                        element.set("href", "#" + ids[value[1:]])
                    elif local == "id":
                        element.set(attribute, ids[value])
                    elif "url(" in value.lower():
                        match = re.fullmatch(r"url\(#([^()]+)\)", value)
                        if not match or match[1] not in ids:
                            raise ValueError("An SVG decoration can only reference its own paint definitions")
                        element.set(attribute, f"url(#{ids[match[1]]})")
            attrs = {key: value for key, value in root.attrib.items()
                     if key not in {"viewBox", "width", "height", "preserveAspectRatio", "x", "y", "version", "transform"}}
            external = XML.Element("g", attrs)
            external.set("transform", f"translate({number(tx)} {number(ty)}) scale({number(scale)})")
            external.extend(root)
            # Derive the event count from the same transformed asset in isolation.
            probe = XML.Element("svg", dict(self.root.attrib))
            probe.append(external)
            with fitz.open(stream=pdf_from_svg(XML.tostring(probe)), filetype="pdf") as rendered:
                events = tuple(op for op, _ in rendered[0].get_bboxlog())
            if not events or any(op not in {"fill-path", "stroke-path", "fill-text", "fill-shade"} for op in events):
                raise ValueError(f"Unsupported or empty SVG decoration: {path}")
            node.append(external)
            self.paints.append(Paint(obj["id"], events, "asset"))
        else:
            raise ValueError(f"Unsupported image asset extension: {path}")

    def drawable(self, parent, obj):
        id_, kind = obj["id"], obj["type"]
        layer = add(parent, "g", id=id_, data_type=kind)
        if kind in {"text", "math"} and not self.children[id_] and id_ not in self._anchor_ids:
            self._letter_layers[id_] = (parent, len(parent)-1, layer)
        drawing = {"group_panel": self.frame, "box": self.frame, "text": self.text,
                   "math": self.math, "mini_plot": self.plot, "icon": self.icon, "image": self.image,
                   "badge": self.badge, "divider": self.divider, "tensor_stack": self.tensor_stack,
                   "encoder_block": self.encoder_block, "operator": self.operator,
                   "panel_label": self.panel_label}
        drawing[kind](layer, obj)
        for child in self.children[id_]:
            self.drawable(layer, child)

    def anchor(self, endpoint):
        node = self.entries[endpoint["id"]]
        x0, y0, x1, y1 = node["bbox"]
        offset = finite(endpoint.get("offset", 0), "anchor offset")
        port = endpoint["port"]
        if port in {"left", "right"} and abs(offset) <= (y1-y0)/2:
            location, normal = ((x0 if port == "left" else x1, (y0+y1)/2+offset), (1 if port == "right" else -1, 0))
        elif port in {"top", "bottom"} and abs(offset) <= (x1-x0)/2:
            location, normal = (((x0+x1)/2+offset, y0 if port == "top" else y1), (0, 1 if port == "bottom" else -1))
        else:
            raise ValueError(f"Port or offset outside edge: {endpoint}")
        hit = boundary_at_port(self.endpoint_geometry.get(endpoint["id"], []), location, normal)
        # Unsupported/non-vector endpoints retain their declared port and fail the
        # final visible-boundary audit, rather than inventing a contour.
        return (hit[0] if hit else location), normal

    def routing(self, spec, head_size):
        start, out = self.anchor(spec["from"])
        end, inward = self.anchor(spec["to"])
        lane = self.lanes[spec["lane"]] if "lane" in spec else None

        def dot(a, b, direction):
            return sum((y-x)*v for x, y, v in zip(a, b, direction))

        def same_axis(a, b):
            return abs(a[0]-b[0]) < 1e-7 or abs(a[1]-b[1]) < 1e-7

        if "waypoints" in spec:
            middle = [point(p, "waypoint") for p in spec["waypoints"]]
        elif same_axis(start, end) and dot(start, end, out) > 0 and dot(end, start, inward) > 0:
            middle = []
        else:
            stub = max(head_size+1, 5)
            a = tuple(v + d * stub for v, d in zip(start, out))
            b = tuple(v + d * stub for v, d in zip(end, inward))
            if lane:
                x0, y0, x1, y1 = lane["bbox"]
                if lane.get("axis", "x") == "x":
                    y = (y0+y1)/2
                    middle = [a, (a[0], y), (b[0], y), b]
                else:
                    x = (x0+x1)/2
                    middle = [a, (x, a[1]), (x, b[1]), b]
            elif out[0] and inward[0]:
                x = (a[0]+b[0])/2
                middle = [a, (x, a[1]), (x, b[1]), b]
            elif out[1] and inward[1]:
                y = (a[1]+b[1])/2
                middle = [a, (a[0], y), (b[0], y), b]
            else:
                middle = [a, (b[0], a[1]), b]
        points = [start]
        for p in [*middle, end]:
            if p != points[-1]:
                points.append(p)
        segments = list(zip(points, points[1:]))
        if not segments or not all(same_axis(a, b) for a, b in segments):
            raise ValueError(f"Connector waypoints must define orthogonal segments: {spec['id']}")
        if dot(start, points[1], out) <= 0 or dot(end, points[-2], inward) <= 0:
            raise ValueError(f"Connector must leave and enter through the requested edges: {spec['id']}")
        if lane:
            from .canvas_geometry import segment_hits
            if not any(segment_hits(a, b, lane["bbox"]) for a, b in segments):
                raise ValueError(f"Connector does not enter its routing lane: {spec['id']}")
        return points

    def connector(self, source):
        id_ = self.valid_id(source["id"])
        if id_ in self.entries or id_ in self.routes:
            raise ValueError(f"Duplicate connector ID: {id_}")
        head_size = positive(source.get("head_pt", 5), "connector arrowhead")
        style = source.get("style", "orthogonal")
        curve = None
        if style == "curved":
            start, outward = self.anchor(source["from"])
            end, approach = self.anchor(source["to"])
            distance = math.dist(start, end)
            reach = max(head_size+1, min(distance*.45, 60))
            controls = source.get("control_points_pt", [
                tuple(x+reach*d for x,d in zip(start,outward)),
                tuple(x+reach*d for x,d in zip(end,approach)),
            ])
            if len(controls) != 2 or source.get("waypoints"):
                raise ValueError("Curved connectors need two control points and no waypoints")
            a,b = (point(p, "Bezier control point") for p in controls)
            if any(sum((q-p)*d for p,q,d in zip(anchor,control,normal)) <= 0
                   for anchor,control,normal in [(start,a,outward),(end,b,approach)]):
                raise ValueError("Bezier tangents must respect the endpoint ports")
            if source.get("lane"):
                raise ValueError("Use explicit Bezier controls or an orthogonal lane")
            points = [start,end]
            curve = (start,a,b,end)
            path = "M " + " ".join(map(number,start)) + " C " + " ".join(
                number(v) for p in (a,b,end) for v in p)
            head_path = [b,end]
            start_head_path = [a, start]
        elif style == "orthogonal":
            points = self.routing(source, head_size)
            radius = finite(source.get("corner_radius_pt", 0), "connector corner radius")
            if radius < 0:
                raise ValueError("Connector corner radius cannot be negative")
            bridge = source.get("auto_bridge", self.auto_bridge)
            crossings = {}
            for i,(a,b) in enumerate(zip(points,points[1:])):
                if bridge:
                    for before in self.route_paths:
                        for c,d in zip(before,before[1:]):
                            cross = route_crossing(a,b,c,d)
                            if cross:
                                crossings.setdefault(i, []).append(cross)
            gap = positive(source.get("bridge_gap_pt", 5), "connector bridge gap") if crossings else 0
            path = orthogonal_path(points,radius,crossings,gap,head_size) if radius or crossings else None
            head_path = points
            start_head_path = [points[1], points[0]]
            self.route_paths.append(points)
        else:
            raise ValueError(f"Unknown connector style {style!r}")
        bidirectional = bool(source.get("bidirectional", False))
        self.routes[id_] = route = {
            "endpoints": [source[k]["id"] for k in ("from", "to")],
            "ports": [source["from"]["port"], source["to"]["port"]],
            "style": style,
            "points": points,
            "anchors": [points[0], points[-1]],
            "max_bends": source.get("max_bends"),
            "head_pt": float(head_size),
            "bidirectional": bidirectional,
            "dashed": bool(source.get("dash_array") or source.get("dashed")),
            "dash_array": source.get("dash_array", "3.0,2.0" if source.get("dashed") else None),
        }
        group = add(self.root, "g", id=id_, data_type="connector")
        color = source.get("color", "accent" if self.use_theme else "#2f776f")
        dash = source.get("dash_array")
        if dash is None and source.get("dashed"):
            dash = "3.0,2.0"
        self.arrow(group, id_, head_path, color, source.get("head_color", color),
                   width=positive(source.get("width_pt", self.style["line_pt"] if self.use_theme else 1.3),
                                  "connector width"),
                   head=head_size, connector=True, path=path,
                   modern=bool(self.use_theme or curve or source.get("arrowhead") == "wedge"),
                   dash_array=dash, bidirectional=bidirectional, start_head_path=start_head_path)
        if source.get("label"):
            label = source["label"] if isinstance(source["label"], dict) else {"text": source["label"]}
            label_id = id_ + ":label"
            size, _, _, width = self.typography(label)
            if "label_bbox" in source or "bbox" in label:
                rect = bbox(source.get("label_bbox", label.get("bbox")), label_id)
            else:
                segments = list(zip(points, points[1:]))
                a, b = max(segments, key=lambda pair: math.dist(*pair))
                if curve:
                    x,y = (sum(p[axis]*w for p,w in zip(curve,[1,3,3,1]))/8 for axis in (0,1))
                else:
                    x, y = (a[0]+b[0])/2, (a[1]+b[1])/2
                half = width(label["text"]) / 2 + 4
                rect = (x-half, y-size*.8, x+half, y+size*.8)
            obj = {**label, "id": label_id, "type": "text", "bbox": rect,
                   "font_size": size, "align": "center", "wrap": False, "parent": None}
            label_group = add(group, "g", id=label_id)
            self.rect(label_group, label_id, rect, rx=(rect[3]-rect[1])/2, fill=label.get("fill", "white"),
                      stroke=label.get("stroke", "#afc3bf"), stroke_width=.65, role="frame")
            self.entries[label_id] = obj
            route["label_id"] = label_id
            self.text(label_group, obj)

    def xml(self):
        from collections import defaultdict

        self._letter_layers = {}
        self._anchor_ids = {wire[end]["id"] for wire in self.connectors for end in ("from", "to")}
        self.children = defaultdict(list)
        for obj in self.entries.values():
            self.children[obj["parent"]].append(obj)
        for obj in self.children[None]:
            self.drawable(self.root, obj)
        # Measure the painted skeleton once before routing. This is the same
        # vector compiler as the final export, so every primitive (including
        # compound/sloped outlines) shares one contour-based port policy.
        self.endpoint_geometry = {}
        if self.connectors:
            # Non-endpoint labels can contain thousands of Bézier paths. They
            # never supply a port contour. Omit them only from this first pass.
            detached = list(self._letter_layers.values())
            try:
                for parent, _, layer in reversed(detached):
                    parent.remove(layer)
                skeleton = XML.tostring(self.root, encoding="utf-8")
            finally:
                for parent, index, layer in detached:
                    parent.insert(index, layer)
            skeleton_paints = [p for p in self.paints if p.owner not in self._letter_layers]
            marked, markers = marked_gradients(skeleton, self.gradients) if self.gradients else (skeleton, {})
            data = pdf_from_svg(marked)
            if markers:
                data = inject_pdf_shading(data, markers)
            with fitz.open(stream=data, filetype="pdf") as document:
                rows, _, errors = measure(document[0], skeleton_paints)
            if errors:
                raise ValueError("Cannot measure endpoint skeleton: " + str(errors[:2]))
            for row in rows:
                if row.get("segments") and row["role"] in {"frame", "graphic", "asset"}:
                    self.endpoint_geometry.setdefault(row["id"], []).append(row)
        for route in self.connectors:
            self.connector(route)
        return XML.tostring(self.root, encoding="utf-8", xml_declaration=True)


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _measure_pdf(data, scene, dpi=300):
    with fitz.open(stream=data,filetype="pdf") as doc:
        if doc.page_count != 1:
            raise ValueError("Canvas backend must produce one PDF page")
        page = doc[0]
        if not all(math.isclose(real, requested, abs_tol=.001, rel_tol=1e-7)
                   for real, requested in zip((page.rect.width, page.rect.height), scene.size)):
            raise ValueError(f"Canvas export changed the physical PDF page size: {page.rect}")
        return audit(page, scene.paints, scene.entries, scene.safe, scene.routes, scene.minima,
                     style_rules=scene.style_rules, frame_styles=scene.frame_style_records), page.get_pixmap(
            dpi=dpi, alpha=False).tobytes("png")


def _hex_rgb(color):
    import io
    from PIL import ImageColor
    return ImageColor.getrgb(color)[:3]


def _sample_stops(stops, t):
    t = max(0.0, min(1.0, t))
    for (o0, c0), (o1, c1) in zip(stops, stops[1:]):
        if t <= o1 or o1 == stops[-1][0]:
            span = max(1e-9, o1 - o0)
            u = max(0.0, min(1.0, (t - o0) / span))
            r0, g0, b0 = _hex_rgb(c0)
            r1, g1, b1 = _hex_rgb(c1)
            return (round(r0 + (r1 - r0) * u), round(g0 + (g1 - g0) * u), round(b0 + (b1 - b0) * u))
    return _hex_rgb(stops[-1][1])


def _flatten_rgba_images_for_pdf(svg_bytes, scene):
    """Pre-composite transparent RGBA PNGs onto exact parent fill/gradient for PDF emission.

    Eliminates PDF `/SMask` soft-masks on embedded slot icons so MuPDF never flips
    an incrementally patched manuscript page into transparency-group blending
    (preventing +-1..2 RGB anti-aliasing drift on untouched original text outside ROIs),
    while keeping full RGBA transparency intact in `figure.svg` and `figure.pptx`.
    """
    from PIL import Image

    XML.register_namespace("", SVG)
    root = XML.fromstring(svg_bytes)
    changed = False

    def parent_fill_for(owner_id):
        cur = scene.entries.get(owner_id, {}).get("parent")
        while cur:
            if cur in scene.frame_fills:
                return scene.frame_fills[cur]
            cur = scene.entries.get(cur, {}).get("parent")
        return "#FFFFFF"

    for group in root.iter():
        if group.tag.rpartition("}")[2] != "g":
            continue
        owner_id = group.get("id")
        if not owner_id or owner_id not in scene.entries:
            continue
        for child in group:
            if child.tag.rpartition("}")[2] != "image":
                continue
            href = child.get("href", "")
            prefix = "data:image/png;base64,"
            if not href.startswith(prefix):
                continue
            raw = base64.b64decode(href[len(prefix):])
            with Image.open(io.BytesIO(raw)) as src:
                if src.mode not in {"RGBA", "LA"} and "transparency" not in src.info:
                    continue
                rgba = src.convert("RGBA")
            w_px, h_px = rgba.size
            ix, iy = float(child.get("x", "0")), float(child.get("y", "0"))
            iw, ih = float(child.get("width", "1")), float(child.get("height", "1"))
            fill_spec = parent_fill_for(owner_id)
            if fill_spec.startswith("url(#") and fill_spec.endswith(")"):
                gdef = scene.gradients.get(fill_spec[5:-1])
            else:
                gdef = None
            if gdef:
                gx1, gy1, gx2, gy2 = gdef["axis"]
                dx, dy = gx2 - gx1, gy2 - gy1
                denom = dx * dx + dy * dy
                stops = gdef["stops"]
                bg = Image.new("RGBA", (w_px, h_px))
                bpx = bg.load()
                if abs(dy) < 1e-9 and denom > 0:
                    row_colors = [
                        (*_sample_stops(stops, (ix + (px + 0.5) / w_px * iw - gx1) / dx), 255)
                        for px in range(w_px)
                    ]
                    for py in range(h_px):
                        for px in range(w_px):
                            bpx[px, py] = row_colors[px]
                elif abs(dx) < 1e-9 and denom > 0:
                    for py in range(h_px):
                        col = (*_sample_stops(stops, (iy + (py + 0.5) / h_px * ih - gy1) / dy), 255)
                        for px in range(w_px):
                            bpx[px, py] = col
                else:
                    for py in range(h_px):
                        y_pt = iy + (py + 0.5) / h_px * ih
                        for px in range(w_px):
                            x_pt = ix + (px + 0.5) / w_px * iw
                            t = ((x_pt - gx1) * dx + (y_pt - gy1) * dy) / max(1e-9, denom)
                            bpx[px, py] = (*_sample_stops(stops, t), 255)
            else:
                rgb = _hex_rgb(fill_spec if fill_spec != "none" else "#FFFFFF")
                bg = Image.new("RGBA", (w_px, h_px), (*rgb, 255))
            flattened = Image.alpha_composite(bg, rgba).convert("RGB")
            buf = io.BytesIO()
            flattened.save(buf, format="PNG", optimize=True)
            child.set("href", prefix + base64.b64encode(buf.getvalue()).decode("ascii"))
            changed = True
    return XML.tostring(root) if changed else svg_bytes


def render_scene(scene_path, out_dir, backend="auto", export_pptx=False, fast=False, reuse_draft=False):
    """Render a point-exact Scene and verify all exported formats.

    When fast=True, skips debug_overlay.png, micro_crops.png and PPTX compilation
    for rapid layout tuning; final review renders must use fast=False.
    """
    from .svg_validator import validate_svg_bytes

    if backend not in BACKENDS:
        raise ValueError(f"Unknown canvas backend: {backend!r}")
    source = Path(scene_path).resolve(strict=True)
    raw = source.read_bytes()
    spec = json.loads(raw)
    dpi = 144 if fast else 300
    if reuse_draft and (not fast or backend == "chrome-html"):
        raise ValueError("--reuse-draft requires --fast and the local vector backend")
    if fast and export_pptx:
        raise ValueError("Draft --fast cannot export PPTX. Run a full render in a separate directory.")
    if spec.get("scientific_contract", {}).get("version") == 2:
        from .mechanism_contracts import validate_scene_contract
        validate_scene_contract(source)
    destination = Path(out_dir).resolve()
    from .workflow_quality import asset_hashes
    inputs = asset_hashes(source, spec)
    scene = Scene(spec, source.parent)
    # A draft never replaces approved evidence. Keep omitted optional outputs
    # from older passes out of the new set without deleting the user's files.
    omitted = set()
    if not scene.color_audit:
        omitted.add("color_profile.json")
    if fast:
        omitted.update(("debug_overlay.png", "micro_crops.png"))
    if not export_pptx or (export_pptx is not True and Path(export_pptx).resolve() != destination / "figure.pptx"):
        omitted.add("figure.pptx")
    audit_path = destination / "geometry_audit.json"
    if fast and audit_path.is_file() and not json.loads(audit_path.read_bytes()).get("fast_mode"):
        raise ValueError("Draft cannot overwrite a full render. Choose a separate --out-dir.")
    for name in (*OUTPUT_NAMES, "figure.pptx"):
        target = destination / name
        if target.is_symlink() or (target.exists() and (name in omitted or not target.is_file())):
            raise ValueError(f"Conflicting or stale render output {name}. Choose a separate --out-dir.")
    draft_key = None
    if reuse_draft:
        from .workflow_quality import draft_fingerprint, reuse_preview
        draft_key = draft_fingerprint(raw, inputs, scene, backend)
        replay = reuse_preview(destination, draft_key)
        if replay:
            if scene.typesetter:
                replay["typography"]["formula_cache"] = scene.typesetter.cache
            return replay
    svg = scene.xml()
    raster_declared = any("fill-image" in paint.events for paint in scene.paints)
    validation = validate_svg_bytes(svg, allow_raster=raster_declared)
    if validation["status"] != "pass":
        failures = [row["id"] for row in validation["checks"] if row["status"] != "pass"]
        raise ValueError("Generated SVG validation failed: " + ", ".join(failures))
    protected = {source, *scene.assets}
    for name in OUTPUT_NAMES:
        output = destination / name
        if output.resolve() in protected or (output.exists() and any(output.samefile(p) for p in protected)):
            raise ValueError(f"Canvas output would overwrite an input: {output}")
    pptx_path = (destination / "figure.pptx" if export_pptx is True
                 else Path(export_pptx).resolve() if export_pptx else None)
    if pptx_path and (pptx_path.resolve() in protected or pptx_path in {destination/n for n in OUTPUT_NAMES}
                      or any(pptx_path.exists() and pptx_path.samefile(p) for p in protected)):
        raise ValueError(f"PPTX output would overwrite an input: {pptx_path}")
    destination.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".canvas-", dir=destination) as tmp:
        stage = Path(tmp)
        (stage / "figure.svg").write_bytes(svg)
        (stage / "svg_validation.json").write_text(
            json.dumps(validation, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
        pdf = stage / "figure.pdf"
        active, fallback = "rich-svg-pymupdf", None
        if backend == "chrome-html":
            from .render_backends import chrome_pdf

            try:
                data = chrome_pdf(svg, *scene.size)
                report, preview = _measure_pdf(data, scene, dpi)
                if any(row["code"] == "measurement_unavailable" for row in report["violations"]):
                    raise ValueError("Chrome paint ordering or embedded glyphs could not be audited")
                active = backend
            except (OSError, RuntimeError, ValueError) as error:
                fallback = str(error)
        if active == "rich-svg-pymupdf":
            pdf_svg = _flatten_rgba_images_for_pdf(svg, scene) if raster_declared else svg
            marked, markers = marked_gradients(pdf_svg, scene.gradients) if scene.gradients else (pdf_svg,{})
            marked, dash_markers = marked_dashes(marked)
            data = pdf_from_svg(marked)
            if markers:
                data = inject_pdf_shading(data, markers)
            if dash_markers:
                data = inject_pdf_dashes(data, dash_markers)
            report, preview = _measure_pdf(data, scene, dpi)
        if not raster_declared and not report["vector_only"]:
            report["violations"].append({"code":"unexpected_raster","object_id":"canvas","bbox_pt":None,
                                         "detail":"Backend introduced a PDF image object.",
                                         "suggestion":"Use the verified offline vector backend."})
            report["status"] = "fail"
        pdf.write_bytes(data)
        png = stage / "figure.png"
        png.write_bytes(preview)
        emitted = ["figure.svg", "figure.pdf", "figure.png", "svg_validation.json"]
        if not fast:
            debug_overlay(png, stage / "debug_overlay.png", report, scene.entries, scene.lanes, scene.routes)
            micro_crops_sheet(png, stage / "micro_crops.png", report, scene.entries, scene.routes)
            emitted.extend(["debug_overlay.png", "micro_crops.png"])
        report.update({"schema_version": 2, "requested_canvas_pt": scene.size, "dpi": dpi,
                       "asset_sha256": inputs,
                       "theme": scene.theme if scene.use_theme else None,
                       "backend": active, "requested_backend": backend, "fallback_reason": fallback,
                       "fast_mode": bool(fast),
                       "vector_gradients": len(scene.gradients),
                       "pdf_sha256": sha256(pdf), "scene_sha256": hashlib.sha256(raw).hexdigest()})
        if scene.typesetter:
            report["typography"] = scene.typesetter.info
        if pptx_path and not fast and report["status"] == "pass":
            from .pptx_exporter import export_pptx as compile_pptx

            presentation = stage / "figure.svg"
            if scene.typesetter:
                # Native PPTX labels use the same layout, while PDF/SVG remain font-independent.
                for parent,group,element in scene.typesetter.native:
                    parent[list(parent).index(group)] = element
                presentation = stage / "presentation.svg"
                presentation.write_bytes(XML.tostring(scene.root,encoding='utf-8'))
            native = compile_pptx(presentation, stage / "figure.pptx", allow_raster=raster_declared)
            native["output"] = str(pptx_path)
            report["pptx"] = native
        if scene.color_audit:
            report["color_audit"] = scene.color_audit
            (stage / "color_profile.json").write_text(
                json.dumps(scene.color_profile, indent=2, allow_nan=False) + "\n", encoding="utf-8")
            emitted.append("color_profile.json")
        if source.read_bytes() != raw or asset_hashes(source, spec) != inputs:
            raise ValueError("Scene or asset changed during rendering. Render the current revision again.")
        if pptx_path and "pptx" not in report and pptx_path.exists():
            raise ValueError("Failed render would retain an outdated PPTX. Use a new --out-dir.")
        report["artifact_sha256"] = {name: sha256(stage / name) for name in emitted}
        if "pptx" in report:
            report["artifact_sha256"]["figure.pptx"] = sha256(stage / "figure.pptx")
            from .workflow_quality import replace_file
            replace_file(stage / "figure.pptx", pptx_path)
        if draft_key and report["status"] == "pass":
            from .workflow_quality import checksum
            report["draft_key"] = draft_key
            report["draft_checksum"] = checksum(report)
        payload = json.dumps(report, indent=2, ensure_ascii=False, allow_nan=False) + "\n"
        (stage / "geometry_audit.json").write_text(payload, encoding="utf-8")
        for name in (*emitted, "geometry_audit.json"):
            (stage / name).replace(destination / name)
    return json.loads(payload)
