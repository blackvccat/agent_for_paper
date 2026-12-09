"""Read the paint operations of a rendered canvas and check physical geometry."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from io import BytesIO
from math import sqrt
import re

import fitz
from PIL import Image, ImageDraw, ImageFont

EPS = 0.015


@dataclass
class Paint:
    owner: str
    events: tuple
    role: str = "graphic"
    reference_bbox: tuple = ()
    reference_size: float = 0
    character: str = ""
    expected_text: str = ""


def bounds(boxes):
    boxes = list(boxes)
    if boxes:
        return (min(r[0] for r in boxes), min(r[1] for r in boxes),
                max(r[2] for r in boxes), max(r[3] for r in boxes))
    return None


def contains(outer, inner):
    return (outer[0] <= inner[0] + EPS and outer[1] <= inner[1] + EPS
            and outer[2] + EPS >= inner[2] and outer[3] + EPS >= inner[3])


def overlaps(a, b):
    return (min(a[2], b[2]) - max(a[0], b[0]) > EPS
            and min(a[3], b[3]) - max(a[1], b[1]) > EPS)


def expand(rect, delta):
    return (rect[0] - delta, rect[1] - delta, rect[2] + delta, rect[3] + delta)


def real_cubic_bounds(points):
    """Find extrema of the exported cubic Bezier, including its endpoints."""
    ranges = []
    for axis in (0, 1):
        a, b, c, d = [p[axis] for p in points]
        p, q, r = -a + 3*b - 3*c + d, 2*(a - 2*b + c), b - a
        roots = []
        if abs(p) > 1e-10:
            discriminant = q*q - 4*p*r
            if discriminant >= 0:
                roots = [(-q - sqrt(discriminant)) / (2*p),
                         (-q + sqrt(discriminant)) / (2*p)]
        elif abs(q) > 1e-10:
            roots = [-r/q]
        values = [a, d]
        for t in roots:
            if 0 < t < 1:
                u = 1 - t
                values.append(u**3*a + 3*u*u*t*b + 3*u*t*t*c + t**3*d)
        ranges.append((min(values), max(values)))
    return (ranges[0][0], ranges[1][0], ranges[0][1], ranges[1][1])


def path_bounds(drawing):
    parts = []
    for item in drawing["items"]:
        if item[0] == "c":
            parts.append(real_cubic_bounds(item[1:]))
        elif item[0] == "l":
            parts.append(bounds((p.x, p.y, p.x, p.y) for p in item[1:]))
        elif item[0] == "re":
            parts.append(tuple(item[1]))
        elif item[0] == "qu":
            parts.append(tuple(item[1].rect))
    return bounds(parts) or tuple(drawing["rect"])


def linear_segments(drawing):
    result = []
    for item in drawing["items"]:
        if item[0] == "l":
            result.append((tuple(item[1]), tuple(item[2])))
        elif item[0] == "c":
            result.extend(_cubic_segments(tuple(tuple(point) for point in item[1:])))
        elif item[0] == "re":
            rect = item[1]
            if rect.width == 0 or rect.height == 0:
                result.append((tuple(rect.tl), tuple(rect.br)))
            else:
                corners = [tuple(getattr(rect, k)) for k in ("tl", "tr", "br", "bl")]
                result.extend(zip(corners, corners[1:] + corners[:1]))
        elif item[0] == "qu":
            quad = item[1]
            corners = [tuple(getattr(quad, k)) for k in ("ul", "ur", "lr", "ll")]
            result.extend(zip(corners, corners[1:] + corners[:1]))
    return result


def _cubic_segments(points, depth=0):
    a,b,c,d = points
    dx,dy = d[0]-a[0],d[1]-a[1]
    length = sqrt(dx*dx+dy*dy)
    if length:
        distance = max(abs((p[0]-a[0])*dy-(p[1]-a[1])*dx)/length for p in (b,c))
    else:
        distance = max(sqrt((p[0]-a[0])**2+(p[1]-a[1])**2) for p in (b,c))
    chord = max(length,0.000001)
    control_length = sum(sqrt((p[0]-q[0])**2+(p[1]-q[1])**2) for p,q in zip(points,points[1:]))
    if depth >= 12 or (distance <= .04 and control_length-chord <= .04):
        return [(a,d)]
    ab,bc,cd = [tuple((x+y)/2 for x,y in zip(p,q)) for p,q in zip(points,points[1:])]
    left = tuple((x+y)/2 for x,y in zip(ab,bc))
    right = tuple((x+y)/2 for x,y in zip(bc,cd))
    center = tuple((x+y)/2 for x,y in zip(left,right))
    return _cubic_segments((a,ab,left,center),depth+1)+_cubic_segments((center,right,cd,d),depth+1)


def stroke_bounds(drawing, rect):
    # Generated primitives use rounded caps and joins.
    return expand(rect, drawing["width"] / 2)


def segment_hits(a, b, box):
    """Clip a segment to a rectangle without relying on a segment AABB."""
    start, finish = 0.0, 1.0
    for x, y, low, high in zip(a, b, box[:2], box[2:]):
        delta = y - x
        if abs(delta) < 1e-8:
            if not low <= x <= high:
                return False
            continue
        u, v = sorted(((low - x) / delta, (high - x) / delta))
        start, finish = max(start, u), min(finish, v)
        if finish < start:
            return False
    return True


def triangle_hits(points, box):
    if len(points) != 3:
        return False
    sides = list(zip(points, points[1:] + points[:1]))
    if any(segment_hits(a, b, box) for a, b in sides):
        return True
    x, y = box[:2]
    cross = [(b[0] - a[0])*(y - a[1]) - (b[1] - a[1])*(x - a[0])
             for a, b in sides]
    return all(v >= 0 for v in cross) or all(v <= 0 for v in cross)


def normalized(name):
    return re.sub(r"[^a-z0-9]", "", name.lower())


class PdfFonts:
    """Resolve the outlines of PDF glyph IDs from the embedded font programs."""

    def __init__(self, page):
        from matplotlib.ft2font import FT2Font

        self.fonts = {}
        self.cache = {}
        for record in page.get_fonts(full=True):
            xref, _, _, family = record[:4]
            _, _, _, content = page.parent.extract_font(xref)
            if not content:
                continue
            try:
                face = FT2Font(BytesIO(content))
                embedded_name = fitz.Font(fontbuffer=content).name
            except (RuntimeError, ValueError):
                continue
            face.set_size(1024, 72)
            for alias in (family, embedded_name, face.family_name, face.postscript_name):
                if alias and alias != "UNAVAILABLE":
                    self.fonts.setdefault(normalized(alias), face)

    def glyph(self, span, char):
        from matplotlib import ft2font
        from matplotlib.path import Path

        codepoint, index, (x, y), _ = char
        if index <= 0:
            raise ValueError(f"Unmapped glyph U+{codepoint:04X} in {span['font']}")
        font = self.fonts.get(normalized(span["font"]))
        if font is None:
            raise ValueError(f"Embedded glyph outlines unavailable for {span['font']}")
        key = (font, index)
        if key not in self.cache:
            flags = (ft2font.LoadFlags.NO_HINTING if hasattr(ft2font, "LoadFlags") else ft2font.LOAD_NO_HINTING)
            font.load_glyph(index, flags=flags)
            vertices, codes = font.get_path()
            self.cache[key] = tuple(Path(vertices, codes).get_extents().extents) if len(vertices) else None
        outline = self.cache[key]
        if outline is None:
            return None
        x0, y0, x1, y1 = (v * span["size"] / 1024 for v in outline)
        return (x + x0, y - y1, x + x1, y - y0)


def measure(page, paints):
    """Associate source objects with PDF operations, failing closed on drift."""
    log = page.get_bboxlog()
    traces = defaultdict(list)
    drawings = {}
    for span in page.get_texttrace():
        traces[span["seqno"]].append(span)
    clips = []
    for drawing in page.get_drawings(extended=True):
        if drawing["type"] == "clip":
            clips.append(tuple(drawing["scissor"]))
            continue
        if "seqno" not in drawing:
            continue
        seq = drawing["seqno"]
        drawings[seq] = drawing
        if drawing["type"] == "fs":
            drawings[seq + 1] = drawing

    fonts = PdfFonts(page) if traces else None
    measured, glyphs, errors = [], [], []
    index = 0
    offset = 0
    for paint in paints:
        for wanted in paint.events:
            if index >= len(log) or wanted != log[index][0]:
                found = log[index][0] if index < len(log) else "end of PDF"
                return measured, glyphs, [*errors, (paint.owner, f"Operation {index}: expected {wanted}, found {found}")]
            operation, logged_box = log[index]
            row = {"id": paint.owner, "role": paint.role, "seqno": index, "bbox": logged_box}
            if operation == "fill-text":
                boxes = []
                limit = len(paint.expected_text)
                pairs = []
                while index < len(log) and log[index][0] == "fill-text":
                    trace_chars = [(span,char) for span in traces.get(index,[]) for char in span["chars"]]
                    if not trace_chars:
                        errors.append((paint.owner, f"No PDF glyph trace for operation {index}"))
                    take = min(limit-len(pairs),len(trace_chars)-offset) if limit else len(trace_chars)-offset
                    pairs.extend(trace_chars[offset:offset+take])
                    offset += take
                    if offset == len(trace_chars):
                        offset = 0
                        index += 1
                    if not limit or len(pairs) == limit:
                        break
                if limit and "".join(chr(char[0]) for _,char in pairs) != paint.expected_text:
                    errors.append((paint.owner, "Exported text differs from the Scene text paint"))
                for span,char in pairs:
                    try:
                        rect = fonts.glyph(span, char)
                    except (ValueError, RuntimeError) as exc:
                        errors.append((paint.owner, str(exc)))
                        continue
                    if rect:
                        boxes.append(rect)
                        glyphs.append({**row, "bbox": rect, "font": span["font"],
                                       "size_pt": span["size"], "glyph_id": char[1],
                                       "character": chr(char[0]), "kind": "text"})
                row["bbox"] = bounds(boxes)
                if paint.reference_bbox:
                    row["assigned_bbox"] = paint.reference_bbox
                if row["bbox"]:
                    measured.append(row)
                continue
            elif operation == "fill-shade":
                expected = paint.reference_bbox
                match = next((i for i,clip in enumerate(clips) if expected and all(
                    abs(a-b) <= .08 for a,b in zip(clip,expected))),None)
                if match is None:
                    errors.append((paint.owner, "No bounded PDF clip matches the SVG gradient"))
                    row["bbox"] = None
                else:
                    row["bbox"] = clips.pop(match)
            elif operation in {"fill-path", "stroke-path"}:
                drawing = drawings.get(index)
                if drawing is None:
                    errors.append((paint.owner, f"No PDF vector path for operation {index}"))
                else:
                    row["bbox"] = path_bounds(drawing)
                    if operation == "stroke-path":
                        row["bbox"] = stroke_bounds(drawing, row["bbox"])
                    if paint.role in {"route", "head"}:
                        row["segments"] = linear_segments(drawing)
                        row["cubic"] = any(item[0] == "c" for item in drawing["items"])
                        if not row["segments"]:
                            errors.append((paint.owner, f"No connector segments for operation {index}"))
                        row["stroke_pt"] = drawing["width"] or 0
                    if paint.role == "math":
                        reference = paint.reference_bbox
                        actual = row["bbox"]
                        axis = 0 if reference[2] - reference[0] >= reference[3] - reference[1] else 1
                        ratio = (actual[axis+2] - actual[axis]) / (reference[axis+2] - reference[axis])
                        glyphs.append({**row, "font": "MathText outline", "size_pt": paint.reference_size * ratio,
                                       "character": paint.character, "kind": "math"})
            if row["bbox"]:
                measured.append(row)
            index += 1
    if index != len(log):
        errors.append(("canvas", f"{len(log) - index} unassigned exported PDF operations"))
    return measured, glyphs, errors


def audit(page, paints, entries, safe, routes, minima):
    measured, glyphs, errors = measure(page, paints)
    violations, seen = [], set()

    def issue(code, subject, box, detail, fix, obstacle=None):
        key = (code, subject, obstacle)
        if key not in seen:
            seen.add(key)
            item = {"code": code, "object_id": subject, "bbox_pt": box,
                    "detail": detail, "suggestion": fix}
            if obstacle:
                item["obstacle_id"] = obstacle
            violations.append(item)

    def ancestor(outer, inner):
        parent = entries.get(inner, {}).get("parent")
        while parent:
            if parent == outer:
                return True
            parent = entries[parent].get("parent")
        return False

    def related(a, b):
        return a == b or ancestor(a, b) or ancestor(b, a)

    if not measured:
        errors.append(("canvas", "The PDF contains no measurable visible objects"))
    for owner, error in errors:
        issue("measurement_unavailable", owner, entries.get(owner, {}).get("bbox"), error,
              "Simplify unsupported SVG operations or replace unsupported glyph fonts.")
    box_geometry = defaultdict(list)
    for row in measured:
        owner, rect, role = row["id"], row["bbox"], row["role"]
        if not contains(safe, rect):
            issue("outside_safe_area", owner, rect, "Exported paint exceeds the safe rectangle.",
                  "Move or resize the object or reroute the connector inward.")
        if role == "frame":
            box_geometry[owner].append(rect)
        if role in {"text", "math", "math_rule", "asset", "graphic"} and owner in entries:
            entry = entries[owner]
            container = row.get("assigned_bbox", entry.get("content_bbox", entry["bbox"]))
            if not contains(container, rect):
                is_text = role in {"text", "math", "math_rule"}
                issue("text_overflow" if is_text else "object_overflow", owner, rect,
                      "Exported paint exceeds its assigned rectangle.",
                      "Increase the assigned rectangle or reflow its content.")
            parent = entry.get("parent")
            if parent and role in {"text", "math", "math_rule"} and not contains(entries[parent]["bbox"], rect):
                issue("text_overflow", owner, rect, "Exported text exceeds its containing panel.",
                      "Move the label or enlarge the containing panel.", parent)

    frames = {key: bounds(value) for key, value in box_geometry.items()}
    for i, (left, a) in enumerate(frames.items()):
        for right, b in list(frames.items())[i+1:]:
            if not related(left, right) and overlaps(a, b):
                issue("box_overlap", left, bounds([a, b]), "Unrelated exported frames overlap.",
                      "Separate the two frames or declare the intended containment.", right)
    for row in glyphs:
        owner, rect = row["id"], row["bbox"]
        for obstacle, frame in frames.items():
            if not related(owner, obstacle) and overlaps(rect, frame):
                issue("text_box_collision", owner, rect, "Exported glyph overlaps an unrelated frame.",
                      "Move the label or increase the distance between panels.", obstacle)
    ordered_glyphs = sorted(glyphs, key=lambda item: item["bbox"][0])
    for i, row in enumerate(ordered_glyphs):
        for j in range(i+1, len(ordered_glyphs)):
            other = ordered_glyphs[j]
            if other["bbox"][0] >= row["bbox"][2] - EPS:
                break
            if row["id"] != other["id"] and overlaps(row["bbox"], other["bbox"]):
                a, b = sorted((row["id"], other["id"]))
                issue("text_overlap", a, bounds([row["bbox"], other["bbox"]]),
                      "Exported glyph bounds of independent objects overlap.",
                      "Move the labels or give each label its own region.", b)
    obstacles = [("box", id_, rect) for id_, rect in frames.items()]
    obstacles += [("text", g["id"], g["bbox"]) for g in glyphs]
    for row in measured:
        if row["role"] not in {"route", "head"}:
            continue
        route = row["id"]
        endpoints = routes[route]["endpoints"]
        for kind, obstacle, rect in obstacles:
            if obstacle == routes[route].get("label_id"):
                continue
            if kind == "box" and (obstacle in endpoints or any(ancestor(obstacle, n) for n in endpoints)):
                continue
            segments = row.get("segments", [])
            if row["role"] == "route":
                padding = max(0, row["stroke_pt"] / 2 - EPS) + (.04 if row.get("cubic") else 0)
                collision = any(segment_hits(a, b, expand(rect, padding)) for a, b in segments)
            else:
                collision = triangle_hits(list(dict.fromkeys(p for line in segments for p in line)), rect)
            if collision:
                issue(f"connector_{kind}_collision", route, rect, "Exported connector crosses an unrelated obstacle.",
                      "Move its waypoints or reserve a separate routing lane.", obstacle)
    observed_minima = {}
    for kind, limit in minima.items():
        sized = [item for item in glyphs if item["kind"] == kind]
        observed_minima[kind] = round(min(item["size_pt"] for item in sized), 4) if sized else None
        for item in sorted(sized, key=lambda value: value["size_pt"]):
            if item["size_pt"] + EPS < limit:
                issue(f"{kind}_below_minimum", item["id"], item["bbox"],
                      f"Measured {item['size_pt']:.3f} pt; requires {limit:g} pt.",
                      "Increase font size or simplify the label/formula to create space.")
    return {"status": "fail" if violations else "pass", "canvas_pt": [page.rect.width, page.rect.height],
            "safe_rect_pt": safe, "violations": violations, "glyphs": glyphs,
            "measured_objects": measured, "min_text_pt": observed_minima["text"],
            "min_math_pt": observed_minima["math"], "minimum_required_pt": minima,
            "measurement": "PDF embedded font outlines, glyph origins and text sizes; exported math and figure paths",
            "vector_only": not any(op == "fill-image" for op, _ in page.get_bboxlog())}


def debug_overlay(clean_png, destination, report, entries, lanes, routes, dpi=300):
    clean = Image.open(clean_png).convert("RGBA")
    layer = Image.new("RGBA", clean.size)
    draw = ImageDraw.Draw(layer)
    scale = dpi / 72
    font = ImageFont.load_default(size=12)

    def box(rect, color, width=2):
        draw.rectangle(tuple(v * scale for v in rect), outline=color, width=width)

    def dotted(rect, color):
        x0, y0, x1, y1 = (int(v * scale) for v in rect)
        for y in (y0, y1):
            for x in range(x0, x1, 14):
                draw.line((x, y, min(x + 8, x1), y), fill=color, width=2)
        for x in (x0, x1):
            for y in range(y0, y1, 14):
                draw.line((x, y, x, min(y + 8, y1)), fill=color, width=2)

    for x in range(0, int(report["canvas_pt"][0]), 20):
        draw.line((x * scale, 0, x * scale, layer.height), fill=(85, 125, 175, 55))
        draw.text((x * scale + 2, 1), str(x), font=font, fill=(33, 77, 118, 210))
    for y in range(20, int(report["canvas_pt"][1]), 20):
        draw.line((0, y * scale, layer.width, y * scale), fill=(85, 125, 175, 55))
        draw.text((2, y * scale + 1), str(y), font=font, fill=(33, 77, 118, 210))
    box(report["safe_rect_pt"], (232, 134, 21, 220), 3)
    for lane in lanes.values():
        dotted(lane["bbox"], (53, 137, 115, 180))
    for id_, entry in entries.items():
        rect = entry["bbox"]
        if entry["type"] == "group_panel":
            dotted(rect, (134, 75, 178, 215))
        else:
            box(rect, (62, 113, 181, 160))
        draw.text((rect[0] * scale + 2, rect[1] * scale + 1), id_, font=font,
                  fill=(29, 79, 156, 225), stroke_width=1, stroke_fill=(255, 255, 255, 220))
    for g in report["glyphs"]:
        box(g["bbox"], (25, 151, 76, 150), 1)
    for route in routes.values():
        for x, y in route["anchors"]:
            x, y = x * scale, y * scale
            draw.ellipse((x-5, y-5, x+5, y+5), fill=(225, 140, 30, 220), outline=(0, 0, 0, 220))
    for item in report["violations"]:
        rect = item["bbox_pt"]
        if rect:
            rect = tuple(max(1, min(v, end)) for v, end in zip(
                rect, (layer.width / scale-1, layer.height / scale-1) * 2))
            box(rect, (224, 30, 43, 235), 4)
            draw.text((rect[0] * scale + 2, rect[1] * scale + 2), item["code"],
                      fill=(178, 10, 20, 255), stroke_width=1, stroke_fill="white", font=font)
    Image.alpha_composite(clean, layer).convert("RGB").save(destination, dpi=(dpi, dpi))
