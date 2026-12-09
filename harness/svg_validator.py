"""Validate the self-contained, static SVG dialect used by the figure harness."""

from __future__ import annotations

import base64
from collections import Counter, defaultdict
import json
import math
from pathlib import Path
import re
from xml.etree import ElementTree as ET


SVG_NS = "http://www.w3.org/2000/svg"
XLINK_NS = "http://www.w3.org/1999/xlink"
XML_NS = "http://www.w3.org/XML/1998/namespace"
NUM = r"[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?"
NUMBER = re.compile(NUM, re.ASCII)
BAD_NUMBER = re.compile(r"(?<![A-Za-z0-9_#])(?:nan|inf(?:inity)?)(?![A-Za-z0-9_])", re.I)
ID = re.compile(r"[A-Za-z_][A-Za-z0-9_.:-]*")
URL = re.compile(r"""url\(\s*(?:('|")\s*)?#([A-Za-z_][A-Za-z0-9_.:-]*)\s*(?(1)\1)\s*\)""", re.I)
DIRECTIVES = re.compile(r"<!\s*(?:DOCTYPE|ENTITY)|<\?(?!xml[\t\r\n ])", re.I | re.ASCII)
TAGS = set("""
svg g defs title desc path rect circle ellipse line polygon polyline text tspan use
linearGradient radialGradient stop clipPath mask marker symbol pattern image
""".split())
GEOMETRY = {"path", "rect", "circle", "ellipse", "line", "polygon", "polyline", "use"}
TEXT = {"text", "tspan"}
PAINT_FIELDS = {
    "style", "fill", "stroke", "clip-path", "mask", "marker", "marker-start", "marker-mid", "marker-end",
}
SAFE_STYLE_FIELDS = (PAINT_FIELDS - {"style"}) | {
    "color", "fill-rule", "clip-rule", "fill-opacity", "stroke-width", "stroke-linecap",
    "stroke-linejoin", "stroke-opacity", "stroke-miterlimit", "stroke-dasharray", "stroke-dashoffset",
    "stop-color", "stop-opacity", "opacity", "font-family", "font-size", "font-style", "font-weight",
    "dominant-baseline", "alignment-baseline", "text-anchor", "letter-spacing", "word-spacing",
    "paint-order", "shape-rendering", "font-kerning", "visibility", "display", "white-space",
}
NUMERIC_FIELDS = {
    "d", "x", "y", "x1", "x2", "y1", "y2", "cx", "cy", "r", "rx", "ry", "fx", "fy", "fr",
    "dx", "dy", "width", "height", "offset", "stroke-width", "stroke-opacity", "stroke-dasharray",
    "stroke-dashoffset", "stroke-miterlimit", "fill-opacity", "opacity", "stop-opacity", "font-size",
    "font-weight", "letter-spacing", "word-spacing", "rotate", "textLength", "transform",
    "gradientTransform", "patternTransform", "viewBox", "points", "pathLength", "markerWidth",
    "markerHeight", "refX", "refY",
}
NUMERIC_STYLE = NUMERIC_FIELDS | {"stop-color", "color", "fill", "stroke"}
HEX_COLOR = re.compile(r"#[0-9A-Fa-f]{3,8}(?![A-Za-z0-9_-])")
CHECKS = ("xml", "canvas", "static_svg", "local_references", "raster_policy",
          "finite_numbers", "unique_ids", "path_geometry")
COMMAND_ARGS = dict(M=2, L=2, H=1, V=1, C=6, S=4, Q=4, T=2, A=7, Z=0)


def name_parts(name):
    """Split ElementTree's expanded XML name into namespace and local name."""
    if name.startswith("{"):
        namespace, name = name[1:].split("}", 1)
        return namespace, name
    return "", name


def parse_viewbox(value):
    if not value or not re.fullmatch(rf"\s*{NUM}(?:\s*,\s*|\s+){NUM}"
                                    rf"(?:\s*,\s*|\s+){NUM}(?:\s*,\s*|\s+){NUM}\s*", value):
        raise ValueError("viewBox requires four numeric coordinates")
    values = [float(match.group()) for match in NUMBER.finditer(value)]
    x, y, width, height = values
    if not all(map(math.isfinite, [*values, x + width, y + height])) or width <= 0 or height <= 0:
        raise ValueError("viewBox requires finite coordinates and positive width and height")
    return values


def path_segments(value):
    """Count static SVG path segments and check argument counts and finite values."""
    i = 0
    current = None
    seen_move = False
    count = 0
    command_set = "MmLlHhVvCcSsQqTtAaZz"

    def separator(pos, allow_comma):
        while pos < len(value) and value[pos] in " \t\r\n":
            pos += 1
        if pos < len(value) and value[pos] == ",":
            if not allow_comma:
                raise ValueError("unexpected comma")
            pos += 1
            while pos < len(value) and value[pos] in " \t\r\n":
                pos += 1
            if pos == len(value) or value[pos] in command_set or value[pos] == ",":
                raise ValueError("expected coordinates after comma")
        return pos

    while (i := separator(i, current is not None)) < len(value):
        explicit = value[i] in command_set
        if explicit:
            current = value[i]
            i += 1
        if current is None:
            raise ValueError("expected an SVG path command")
        op = current.upper()
        if not seen_move and op != "M":
            raise ValueError("path must begin with a moveto")
        if op == "Z":
            current = None
            continue
        for index in range(COMMAND_ARGS[op]):
            i = separator(i, index > 0 or not explicit)
            if op == "A" and index in (3, 4):
                if i >= len(value) or value[i] not in "01":
                    raise ValueError("arc flags must be 0 or 1")
                i += 1
                continue
            match = NUMBER.match(value, i)
            if not match:
                raise ValueError(f"missing or invalid coordinates for {current}")
            number = float(match.group())
            if not math.isfinite(number):
                raise ValueError(f"non-finite coordinate for {current}")
            if op == "A" and index in (0, 1) and number < 0:
                raise ValueError("arc radii cannot be negative")
            i = match.end()
        if op == "M":
            seen_move = True
            current = "L" if current == "M" else "l"
        else:
            count += 1
    if not count:
        raise ValueError("path has no drawing segments")
    return count


def _raster(value):
    match = re.fullmatch(r"data:image/(png|jpeg|webp|gif);base64,([A-Za-z0-9+/=]+)", value, re.I)
    if not match:
        return False
    kind, encoded = match.groups()
    try:
        data = base64.b64decode(encoded, validate=True)
    except ValueError:
        return False
    headers = {"png": b"\x89PNG\r\n\x1a\n", "jpeg": b"\xff\xd8\xff",
               "webp": b"RIFF", "gif": b"GIF8"}
    return data.startswith(headers[kind.lower()]) and (kind.lower() != "webp" or data[8:12] == b"WEBP")


def _cycle(graph):
    active = set()
    finished = set()
    for first in graph:
        if first in finished:
            continue
        active.add(first)
        stack = [(first, iter(graph[first]))]
        while stack:
            owner, children = stack[-1]
            child = next(children, None)
            if child is None:
                stack.pop()
                active.remove(owner)
                finished.add(owner)
            elif child in active:
                return child
            elif child not in finished:
                active.add(child)
                stack.append((child, iter(graph.get(child, ()))))
    return None


def _non_finite(field, value):
    if field in {"fill", "stroke", "stop-color", "color"}:
        value = HEX_COLOR.sub("", URL.sub("", value))
    if field == "d" and re.search(r"nan|inf", value, re.I):
        return True
    return bool(BAD_NUMBER.search(value) or any(not math.isfinite(float(m.group()))
                                               for m in NUMBER.finditer(value)))


def validate_svg_bytes(data, allow_raster=False):
    """Return a machine-readable safety and structure report without executing SVG."""
    errors = defaultdict(list)
    counts = Counter()
    viewbox = None
    ids = set()
    refs = set()
    graph = defaultdict(set)
    root = None
    try:
        if not isinstance(data, (bytes, str)):
            raise ValueError("SVG source must be XML bytes or text")
        if isinstance(data, bytes):
            data = data.decode("utf-8-sig")
        if DIRECTIVES.search(data):
            raise ValueError("Declarations, entities and processing instructions are prohibited")
        root = ET.fromstring(data)
        if name_parts(root.tag) not in {("", "svg"), (SVG_NS, "svg")}:
            raise ValueError("document root must be SVG")
    except (ValueError, ET.ParseError) as exc:
        errors["xml"].append(str(exc))
        root = None

    if root is not None:
        try:
            viewbox = parse_viewbox(root.get("viewBox"))
        except ValueError as exc:
            errors["canvas"].append(str(exc))

        stack = [(root, None)]
        while stack:
            node, owner = stack.pop()
            namespace, tag = name_parts(node.tag)
            counts[tag] += 1
            identity = node.get("id")
            context = f"<{tag} id={identity!r}>" if identity is not None else f"<{tag}>"
            if tag not in TAGS or namespace not in {"", SVG_NS}:
                errors["static_svg"].append(f"{context}: unsupported or active element")
            if identity is not None:
                if not ID.fullmatch(identity) or identity in ids:
                    errors["unique_ids"].append(f"{context}: invalid or duplicate ID")
                ids.add(identity)
                if owner is not None:
                    graph[owner].add(identity)
                owner = identity

            href_count = 0
            node_refs = set()
            for key, item in node.attrib.items():
                attribute_ns, attribute = name_parts(key)
                folded = attribute.lower()
                if (folded.startswith("on") or folded in {"base", "src", "srcset", "action"}
                        or (attribute_ns and (attribute_ns, attribute) not in
                            {(XLINK_NS, "href"), (XML_NS, "space"), (XML_NS, "lang")})):
                    errors["static_svg"].append(f"{context}: prohibited attribute {attribute}")
                if attribute in NUMERIC_STYLE and _non_finite(attribute, item):
                    errors["finite_numbers"].append(f"{context}: non-finite {attribute}")
                if folded == "href":
                    href_count += 1
                    if tag == "image":
                        if not (allow_raster and _raster(item)):
                            errors["raster_policy"].append(f"{context}: only explicitly allowed embedded raster data is accepted")
                    elif item.startswith("#") and ID.fullmatch(item[1:]):
                        node_refs.add(item[1:])
                    else:
                        errors["local_references"].append(f"{context}: SVG references must be local IDs")
                if attribute in PAINT_FIELDS or "url(" in item.lower():
                    if "\\" in item or "/*" in item or "@" in item or "{" in item or "}" in item:
                        errors["static_svg"].append(f"{context}: prohibited CSS indirection in {attribute}")
                    if attribute == "style":
                        for declaration in item.split(";"):
                            if not declaration.strip():
                                continue
                            field, delimiter, value = declaration.partition(":")
                            field = field.strip().lower()
                            if not delimiter or field not in SAFE_STYLE_FIELDS or not value.strip():
                                errors["static_svg"].append(f"{context}: unsupported CSS declaration {field.strip()}")
                            elif field in NUMERIC_STYLE and _non_finite(field, value):
                                errors["finite_numbers"].append(f"{context}: non-finite CSS {field}")
                    for match in URL.finditer(item):
                        node_refs.add(match[2])
                    if re.search(r"url\s*\(", URL.sub("", item), re.I):
                        errors["local_references"].append(f"{context}: paint references must be local IDs")
            if href_count > 1:
                errors["local_references"].append(f"{context}: conflicting href attributes")
            if tag == "image" and not allow_raster:
                if href_count == 0:
                    errors["raster_policy"].append(f"{context}: raster images require explicit permission")
            elif tag == "image" and href_count != 1:
                errors["raster_policy"].append(f"{context}: embedded raster needs one valid href")
            if tag == "path":
                try:
                    path_segments(node.get("d", ""))
                except ValueError as exc:
                    errors["path_geometry"].append(f"{context}: {exc}")
            refs.update(node_refs)
            if owner is not None:
                graph[owner].update(node_refs)
            stack.extend((child, owner) for child in reversed(node))

        if refs - ids:
            missing = ", ".join(sorted(refs - ids))
            errors["local_references"].append(f"Unresolved references: {missing}")
        cycle = _cycle(graph)
        if cycle is not None:
            errors["local_references"].append(f"Cyclic SVG definition/reference: {cycle}")

    checks = [{"id": key, "status": "fail" if errors[key] else
               ("not_run" if root is None and key != "xml" else "pass"), "details": errors[key]}
              for key in CHECKS]
    return {
        "status": "fail" if any(errors.values()) else "pass",
        "viewbox": viewbox,
        "allow_raster": bool(allow_raster),
        "counts": {
            "elements": sum(counts.values()),
            "vectors": sum(counts[tag] for tag in GEOMETRY),
            "paths": counts["path"],
            "text": sum(counts[tag] for tag in TEXT),
            "raster_images": counts["image"],
            "unique_ids": len(ids),
            "by_tag": dict(sorted(counts.items())),
        },
        "checks": checks,
    }


def validate_svg(path, allow_raster=False):
    source = Path(path)
    report = validate_svg_bytes(source.read_bytes(), allow_raster=allow_raster)
    return {"source": str(source), **report}


def report_json(path, report):
    Path(path).write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
