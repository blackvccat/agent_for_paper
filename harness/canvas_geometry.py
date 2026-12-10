"""Read the paint operations of a rendered canvas and check physical geometry."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from io import BytesIO
import math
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


def _simplify_orthogonal(points):
    """Collapse collinear intermediate vertices on an orthogonal polyline."""
    if len(points) <= 2:
        return list(points)
    out = [points[0]]
    for pt in points[1:]:
        if math.hypot(pt[0] - out[-1][0], pt[1] - out[-1][1]) < 1e-6:
            continue
        if len(out) >= 2:
            a, b = out[-2], out[-1]
            same_x = abs(a[0] - b[0]) < 1e-5 and abs(b[0] - pt[0]) < 1e-5
            same_y = abs(a[1] - b[1]) < 1e-5 and abs(b[1] - pt[1]) < 1e-5
            if same_x or same_y:
                out[-1] = pt
                continue
        out.append(pt)
    return out


def _evaluate_connectors(routes, style_rules):
    max_bends_default = int((style_rules or {}).get("max_connector_bends", 2))
    min_seg = float((style_rules or {}).get("min_bend_segment_pt", 8.0))
    min_stair = float((style_rules or {}).get("min_staircase_offset_pt", 18.0))
    min_conn_len = float((style_rules or {}).get("min_connector_length_pt", 12.0))
    min_head = float((style_rules or {}).get("min_arrowhead_pt", 2.5))
    # Publication policy counts both heads and permits only stricter overrides.
    max_head_ratio = min(0.35, float((style_rules or {}).get("max_head_ratio", 0.35)))
    max_bidir_head_ratio = min(max_head_ratio, float(
        (style_rules or {}).get("max_bidirectional_head_ratio", max_head_ratio)))
    min_parallel_gap = float((style_rules or {}).get("min_parallel_gap_pt", 6.0))
    per_connector = {}
    straight_count = 0
    total_bends = 0
    max_bends_seen = 0
    micro_jog_ids = []
    staircase_ids = []
    excess_bend_ids = []
    too_short_ids = []
    ortho_segments = []

    for cid, info in routes.items():
        style = info.get("style", "orthogonal")
        pts = _simplify_orthogonal(info.get("points", info.get("anchors", [])))
        head_pt = float(info.get("head_pt", 5.0))
        bidirectional = bool(info.get("bidirectional", False))
        ratio_limit = max_bidir_head_ratio if bidirectional else max_head_ratio
        if style == "curved":
            total_len = round(math.hypot(pts[-1][0] - pts[0][0], pts[-1][1] - pts[0][1]), 3) if len(pts) >= 2 else 0.0
            head_ratio = round(((2.0 if bidirectional else 1.0) * head_pt) / total_len, 4) if total_len > 1e-6 else 999.0
            short_reasons = []
            if total_len + 1e-6 < min_conn_len:
                short_reasons.append(f"length {total_len:.2f} pt < {min_conn_len:g} pt")
            if head_pt + 1e-6 < min_head:
                short_reasons.append(f"head_pt {head_pt:.2f} pt < {min_head:g} pt")
            if head_ratio > ratio_limit + 1e-6:
                short_reasons.append(f"head ratio {head_ratio:.2f} > {ratio_limit:g}")
            too_short = bool(short_reasons)
            if too_short:
                too_short_ids.append(cid)
            per_connector[cid] = {
                "style": "curved",
                "bends": 0,
                "segments": 1,
                "min_segment_pt": None,
                "total_length_pt": total_len,
                "head_pt": head_pt,
                "bidirectional": bidirectional,
                "head_ratio": head_ratio,
                "too_short": too_short,
                "too_short_reasons": short_reasons,
            }
            continue
        seg_lens = [round(math.hypot(b[0] - a[0], b[1] - a[1]), 3) for a, b in zip(pts, pts[1:])]
        total_len = round(sum(seg_lens), 3)
        head_ratio = round(((2.0 if bidirectional else 1.0) * head_pt) / total_len, 4) if total_len > 1e-6 else 999.0
        short_reasons = []
        if total_len + 1e-6 < min_conn_len:
            short_reasons.append(f"length {total_len:.2f} pt < {min_conn_len:g} pt")
        if head_pt + 1e-6 < min_head:
            short_reasons.append(f"head_pt {head_pt:.2f} pt < {min_head:g} pt")
        if head_ratio > ratio_limit + 1e-6:
            short_reasons.append(f"head ratio {head_ratio:.2f} > {ratio_limit:g}")
        too_short = bool(short_reasons)
        bends = max(0, len(seg_lens) - 1)
        min_seg_len = min(seg_lens) if seg_lens else 0.0
        if bends == 0:
            straight_count += 1
        total_bends += bends
        max_bends_seen = max(max_bends_seen, bends)
        limit = max_bends_default if info.get("max_bends") is None else int(info["max_bends"])
        has_micro_jog = bends >= 2 and min_seg_len + 1e-6 < min_seg
        ports = info.get("ports") or []
        opposite_h = set(ports) == {"left", "right"}
        opposite_v = set(ports) == {"top", "bottom"}
        lateral = abs(pts[-1][1] - pts[0][1]) if opposite_h else abs(pts[-1][0] - pts[0][0]) if opposite_v else None
        has_staircase = bends == 2 and lateral is not None and 0.01 < lateral + 1e-6 < min_stair
        exceeds_bends = bends > limit
        if has_micro_jog:
            micro_jog_ids.append(cid)
        if has_staircase:
            staircase_ids.append(cid)
        if exceeds_bends:
            excess_bend_ids.append(cid)
        if too_short:
            too_short_ids.append(cid)
        for a, b in zip(pts, pts[1:]):
            if abs(a[1] - b[1]) < 1e-5 and abs(b[0] - a[0]) > 1e-5:
                ortho_segments.append(("h", a[1], min(a[0], b[0]), max(a[0], b[0]), cid))
            elif abs(a[0] - b[0]) < 1e-5 and abs(b[1] - a[1]) > 1e-5:
                ortho_segments.append(("v", a[0], min(a[1], b[1]), max(a[1], b[1]), cid))
        per_connector[cid] = {
            "style": style,
            "bends": bends,
            "max_bends_allowed": limit,
            "segments": len(seg_lens),
            "segment_lengths_pt": seg_lens,
            "total_length_pt": total_len,
            "min_segment_pt": min_seg_len,
            "head_pt": head_pt,
            "bidirectional": bidirectional,
            "head_ratio": head_ratio,
            "micro_jog": has_micro_jog,
            "unnecessary_staircase": has_staircase,
            "exceeds_max_bends": exceeds_bends,
            "too_short": too_short,
            "too_short_reasons": short_reasons,
        }

    crowded_pairs = {}
    for i, seg_a in enumerate(ortho_segments):
        axis_a, coord_a, lo_a, hi_a, cid_a = seg_a
        for seg_b in ortho_segments[i + 1:]:
            axis_b, coord_b, lo_b, hi_b, cid_b = seg_b
            if axis_a != axis_b or cid_a == cid_b:
                continue
            overlap_lo = max(lo_a, lo_b)
            overlap_hi = min(hi_a, hi_b)
            overlap = overlap_hi - overlap_lo
            gap = abs(coord_a - coord_b)
            if overlap > 2.0 and 0.01 < gap + 1e-6 < min_parallel_gap:
                pair_key = tuple(sorted((cid_a, cid_b)))
                if axis_a == "h":
                    cbox = [overlap_lo, min(coord_a, coord_b), overlap_hi, max(coord_a, coord_b)]
                else:
                    cbox = [min(coord_a, coord_b), overlap_lo, max(coord_a, coord_b), overlap_hi]
                prev = crowded_pairs.get(pair_key)
                if prev is None or gap < prev["gap_pt"]:
                    crowded_pairs[pair_key] = {
                        "connector_a": pair_key[0],
                        "connector_b": pair_key[1],
                        "axis": axis_a,
                        "gap_pt": round(gap, 3),
                        "overlap_pt": round(overlap, 3),
                        "bbox_pt": [round(v, 3) for v in cbox],
                    }

    parallel_crowding = [crowded_pairs[k] for k in sorted(crowded_pairs)]
    total = len(routes)
    return {
        "total_connectors": total,
        "straight_connectors": straight_count,
        "straight_ratio": round(straight_count / total, 4) if total else 1.0,
        "total_bends": total_bends,
        "max_bends": max_bends_seen,
        "connectors_with_micro_jog": micro_jog_ids,
        "connectors_with_unnecessary_staircase": staircase_ids,
        "connectors_exceeding_max_bends": excess_bend_ids,
        "connectors_too_short": too_short_ids,
        "parallel_crowding": parallel_crowding,
        "per_connector": per_connector,
    }


def audit(page, paints, entries, safe, routes, minima, *, style_rules=None, frame_styles=None):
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
    connector_metrics = _evaluate_connectors(routes, style_rules)
    policy = (style_rules or {}).get("policy", "legacy")
    if policy == "publication_flat":
        max_group_r = float(style_rules.get("max_group_radius_pt", 2.5))
        max_box_r = float(style_rules.get("max_box_radius_pt", 3.0))
        min_seg = float(style_rules.get("min_bend_segment_pt", 8.0))
        min_stair = float(style_rules.get("min_staircase_offset_pt", 18.0))
        min_parallel_gap = float(style_rules.get("min_parallel_gap_pt", 6.0))
        connector_endpoints = {ep for info in routes.values() for ep in info.get("endpoints", [])}
        for cid, metric in connector_metrics["per_connector"].items():
            pts = routes[cid].get("points", routes[cid]["anchors"])
            cbox = [min(p[0] for p in pts), min(p[1] for p in pts),
                    max(p[0] for p in pts), max(p[1] for p in pts)]
            if metric.get("exceeds_max_bends"):
                issue("connector_excessive_bends", cid, cbox,
                      f"Orthogonal connector has {metric['bends']} bends (max allowed {metric['max_bends_allowed']}).",
                      "Realign modules or simplify layout topology so links use 0-1 bends (at most 2).")
            if metric.get("micro_jog"):
                issue("connector_micro_jog", cid, cbox,
                      f"Bent connector has short jog segment ({metric['min_segment_pt']:.2f} pt < {min_seg:g} pt).",
                      "Align endpoint ports or boxes so the connector runs straight without stair-step jogs.")
            if metric.get("unnecessary_staircase"):
                issue("connector_unnecessary_staircase", cid, cbox,
                      f"Opposite-face 2-bend Z-staircase has tiny lateral offset (< {min_stair:g} pt).",
                      "Align the two boxes or port offsets so this link becomes a clean 0-bend straight line.")
            if metric.get("too_short"):
                issue("connector_too_short", cid, cbox,
                      f"Connector {cid} violates minimum legibility proportions ({'; '.join(metric['too_short_reasons'])}).",
                      "Widen the inter-module gutter (>= 12 pt), use head_pt >= 2.5 pt, or merge dual opposite links into a single bidirectional connector.")
        for crowd in connector_metrics.get("parallel_crowding", []):
            issue("connector_parallel_crowding", crowd["connector_a"], crowd["bbox_pt"],
                  f"Parallel segments of {crowd['connector_a']} and {crowd['connector_b']} run only {crowd['gap_pt']:.2f} pt apart (< {min_parallel_gap:g} pt) over {crowd['overlap_pt']:.2f} pt.",
                  "Increase parallel spacing to >= 6 pt or merge opposite-direction links into a single bidirectional connector.",
                  crowd["connector_b"])
        all_anchors = [(cid, pt) for cid, info in routes.items() for pt in info.get("anchors", [])]
        for eid, entry in entries.items():
            if entry.get("type") != "divider":
                continue
            dbox = entry["bbox"]
            touching = sorted({
                cid for cid, pt in all_anchors
                if math.hypot(max(dbox[0] - pt[0], 0.0, pt[0] - dbox[2]),
                              max(dbox[1] - pt[1], 0.0, pt[1] - dbox[3])) <= 3.5
            })
            if len(touching) >= 2:
                issue("dangling_bus_divider", eid, list(dbox),
                      f"Divider {eid} acts as an unlabeled bus with {len(touching)} connector anchors within 3.5 pt ({', '.join(touching[:4])}).",
                      "Replace the dangling divider line with a real labeled entity/pool card or an explicit operator junction node.")
        for rec in (frame_styles or []):
            fid, ftype, fbox = rec["id"], rec["type"], list(rec["bbox"])
            if rec.get("fill") == "none" and rec.get("stroke") == "none" and fid in connector_endpoints:
                issue("invisible_anchor_box", fid, fbox,
                      f"Frame {fid} ({ftype}) has fill='none' and stroke='none' yet serves as a connector endpoint.",
                      "Replace the invisible anchor box with a visible labeled entity/pool card or an explicit operator node.")
            if rec.get("has_gradient"):
                issue("decorative_gradient", fid, fbox,
                      f"Frame {fid} ({ftype}) uses a decorative gradient fill under publication_flat policy.",
                      "Replace decorative gradient with a crisp matte flat solid fill.")
            if rec.get("elevation", 0) > 0 or rec.get("opacity", 1.0) < 1.0 - 1e-6:
                issue("transparent_frame_or_shadow", fid, fbox,
                      f"Frame {fid} ({ftype}) uses elevation={rec.get('elevation')} or opacity={rec.get('opacity')}.",
                      "Remove transparent shadows and translucent fills; use opaque flat fills and hairline strokes.")
            limit_r = max_group_r if ftype == "group_panel" else max_box_r
            if rec.get("radius_pt", 0.0) > limit_r + 1e-6:
                issue("excessive_corner_radius", fid, fbox,
                      f"Frame {fid} ({ftype}) corner radius {rec['radius_pt']:.2f} pt exceeds limit {limit_r:g} pt.",
                      f"Tighten corner radius to <= {limit_r:g} pt for crisp publication editorial geometry.")

    return {"status": "fail" if violations else "pass", "canvas_pt": [page.rect.width, page.rect.height],
            "safe_rect_pt": safe, "violations": violations, "glyphs": glyphs,
            "measured_objects": measured, "min_text_pt": observed_minima["text"],
            "min_math_pt": observed_minima["math"], "minimum_required_pt": minima,
            "style_policy": policy, "connector_metrics": connector_metrics,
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


def micro_crops_sheet(clean_png, destination, report, entries, routes, dpi=300, zoom=2.5, max_tiles=6):
    """Assemble a 250%-zoom inspection contact sheet of the tightest micro-details."""
    clean = Image.open(clean_png).convert("RGB")
    scale = dpi / 72.0
    canvas_w, canvas_h = float(report["canvas_pt"][0]), float(report["canvas_pt"][1])

    def _clamp_window(rect):
        x0, y0, x1, y1 = (float(v) for v in rect)
        cx, cy = (x0 + x1) / 2.0, (y0 + y1) / 2.0
        w = max(64.0, min(124.0, (x1 - x0) + 28.0))
        h = max(44.0, min(86.0, (y1 - y0) + 24.0))
        w = min(w, canvas_w)
        h = min(h, canvas_h)
        nx0 = max(0.0, min(canvas_w - w, cx - w / 2.0))
        ny0 = max(0.0, min(canvas_h - h, cy - h / 2.0))
        return (nx0, ny0, nx0 + w, ny0 + h)

    def _iou(a, b):
        ix = max(0.0, min(a[2], b[2]) - max(a[0], b[0]))
        iy = max(0.0, min(a[3], b[3]) - max(a[1], b[1]))
        inter = ix * iy
        area_a = max(1e-6, (a[2] - a[0]) * (a[3] - a[1]))
        area_b = max(1e-6, (b[2] - b[0]) * (b[3] - b[1]))
        return inter / max(1e-6, area_a + area_b - inter)

    candidates = []
    # Priority 0: Any audit violation bboxes
    for v in report.get("violations", []):
        if v.get("bbox_pt"):
            candidates.append((0, f"[!] {v['code']}: {v['object_id']}", tuple(v["bbox_pt"])))

    # Priority 1: Parallel crowding pairs & shortest/tightest connectors
    cm = report.get("connector_metrics") or {}
    for crowd in cm.get("parallel_crowding", []):
        candidates.append((1, f"Crowded: {crowd['connector_a']} / {crowd['connector_b']} ({crowd['gap_pt']:.1f}pt)",
                           tuple(crowd["bbox_pt"])))
    per_conn = cm.get("per_connector") or {}
    shortest = sorted(
        per_conn.items(),
        key=lambda kv: (kv[1].get("total_length_pt") if kv[1].get("total_length_pt") is not None else 1e9, kv[0]),
    )
    for cid, metric in shortest[:4]:
        pts = routes[cid].get("points", routes[cid]["anchors"])
        rbox = (min(p[0] for p in pts), min(p[1] for p in pts), max(p[0] for p in pts), max(p[1] for p in pts))
        if (rbox[2] - rbox[0]) > 110.0 or (rbox[3] - rbox[1]) > 80.0:
            # Focus on destination arrowhead junction if route spans across the canvas
            tx, ty = pts[-1]
            rbox = (tx - 24.0, ty - 16.0, tx + 24.0, ty + 16.0)
        tag = "bidir" if metric.get("bidirectional") else f"{metric.get('bends', 0)}b"
        tlen = metric.get("total_length_pt")
        len_s = f"{tlen:.1f}pt" if tlen is not None else "curve"
        candidates.append((2, f"Link {cid} ({len_s}, {tag})", rbox))

    # Priority 2: Bent connector elbows (focus on tightest bend vertex)
    bent = sorted(
        [(cid, m) for cid, m in per_conn.items() if (m.get("bends") or 0) >= 1],
        key=lambda kv: (-(kv[1].get("bends") or 0), kv[1].get("min_segment_pt") or 1e9, kv[0]),
    )
    for cid, metric in bent[:3]:
        pts = _simplify_orthogonal(routes[cid].get("points", routes[cid]["anchors"]))
        pivot = pts[1] if len(pts) >= 3 else pts[-1]
        pbox = (pivot[0] - 26.0, pivot[1] - 18.0, pivot[0] + 26.0, pivot[1] + 18.0)
        candidates.append((3, f"Elbow {cid} ({metric['bends']} bends)", pbox))

    # Priority 3: Operators, images, icons, math, mini-plots
    for kind, prio, prefix in (("operator", 4, "Op"), ("image", 4, "Asset"),
                               ("icon", 5, "Icon"), ("math", 5, "Math"), ("mini_plot", 6, "Plot")):
        for eid, entry in entries.items():
            if entry.get("type") == kind:
                candidates.append((prio, f"{prefix}: {eid}", tuple(entry["bbox"])))

    # Fallback quadrants so minimal diagrams still produce a readable contact sheet
    mx, my = canvas_w / 2.0, canvas_h / 2.0
    for qname, qbox in (
        ("Region TL", (0, 0, mx, my)),
        ("Region TR", (mx, 0, canvas_w, my)),
        ("Region BL", (0, my, mx, canvas_h)),
        ("Region BR", (mx, my, canvas_w, canvas_h)),
    ):
        candidates.append((9, qname, qbox))

    selected = []
    for _, label, raw_box in sorted(candidates, key=lambda item: item[0]):
        win = _clamp_window(raw_box)
        cx, cy = (win[0] + win[2]) / 2.0, (win[1] + win[3]) / 2.0
        duplicate = False
        for _, prev in selected:
            pcx, pcy = (prev[0] + prev[2]) / 2.0, (prev[1] + prev[3]) / 2.0
            if _iou(win, prev) > 0.42 or math.hypot(cx - pcx, cy - pcy) < 26.0:
                duplicate = True
                break
        if not duplicate:
            selected.append((label, win))
            if len(selected) >= max_tiles:
                break

    if not selected:
        selected = [("Full canvas", (0.0, 0.0, canvas_w, canvas_h))]

    cols = 2 if len(selected) > 1 else 1
    rows = math.ceil(len(selected) / cols)
    tile_w, tile_h = 840, 560
    label_h = 44
    pad = 28
    header_h = 64
    sheet_w = pad + cols * (tile_w + pad)
    sheet_h = header_h + pad + rows * (tile_h + label_h + pad)

    sheet = Image.new("RGB", (sheet_w, sheet_h), (248, 250, 252))
    draw = ImageDraw.Draw(sheet)
    title_font = ImageFont.load_default(size=24)
    tile_font = ImageFont.load_default(size=18)
    meta_font = ImageFont.load_default(size=14)

    status = report.get("status", "unknown").upper()
    vcount = len(report.get("violations", []))
    draw.rectangle((0, 0, sheet_w, header_h), fill=(26, 39, 52))
    draw.text(
        (pad, 18),
        f"Micro-Detail Inspection ({int(round(zoom * 100))}% Zoom) | Status: {status} | Violations: {vcount} | Regions: {len(selected)}",
        font=title_font,
        fill=(255, 255, 255),
    )

    resampling = getattr(Image, "Resampling", Image).LANCZOS
    for idx, (label, win) in enumerate(selected):
        r, c = divmod(idx, cols)
        tx = pad + c * (tile_w + pad)
        ty = header_h + pad + r * (tile_h + label_h + pad)
        draw.rectangle((tx, ty, tx + tile_w, ty + label_h + tile_h), fill=(255, 255, 255),
                       outline=(176, 189, 202), width=2)
        draw.rectangle((tx + 1, ty + 1, tx + tile_w - 1, ty + label_h), fill=(238, 243, 248))
        draw.line((tx, ty + label_h, tx + tile_w, ty + label_h), fill=(195, 206, 217), width=1)
        short_label = label if len(label) <= 46 else label[:43] + "..."
        draw.text((tx + 12, ty + 10), short_label, font=tile_font, fill=(24, 39, 54))
        coord_text = f"[{win[0]:.0f}..{win[2]:.0f}, {win[1]:.0f}..{win[3]:.0f}] pt"
        draw.text((tx + tile_w - 185, ty + 14), coord_text, font=meta_font, fill=(85, 102, 118))

        px0 = max(0, int(round(win[0] * scale)))
        py0 = max(0, int(round(win[1] * scale)))
        px1 = min(clean.width, max(px0 + 1, int(round(win[2] * scale))))
        py1 = min(clean.height, max(py0 + 1, int(round(win[3] * scale))))
        crop = clean.crop((px0, py0, px1, py1))
        cw, ch = crop.size
        target_w = int(round(cw * zoom))
        target_h = int(round(ch * zoom))
        fit = min((tile_w - 16) / max(1, target_w), (tile_h - 16) / max(1, target_h), 1.0)
        out_w = max(1, int(round(target_w * fit)))
        out_h = max(1, int(round(target_h * fit)))
        zoomed = crop.resize((out_w, out_h), resample=resampling)
        ox = tx + (tile_w - out_w) // 2
        oy = ty + label_h + (tile_h - out_h) // 2
        sheet.paste(zoomed, (ox, oy))
        draw.rectangle((ox - 1, oy - 1, ox + out_w, oy + out_h), outline=(215, 222, 230), width=1)

    sheet.save(destination, dpi=(dpi, dpi))
