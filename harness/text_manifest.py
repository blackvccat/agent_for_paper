"""Restore recorded live text in the physical coordinate system of an SVG."""

from __future__ import annotations

import json
import math
from pathlib import Path
import re
from tempfile import NamedTemporaryFile
from xml.etree import ElementTree as ET

from .svg_validator import ID, SVG_NS, XLINK_NS, XML_NS, name_parts, validate_svg_bytes


_COLOR = re.compile(r"#[0-9A-Fa-f]{3,8}|[A-Za-z]+")
_NON_PAINTING = {"defs", "title", "desc"}


def _finite(value, field):
    try:
        if isinstance(value, bool):
            raise ValueError()
        result = float(value)
    except (TypeError, ValueError, OverflowError):
        raise ValueError(f"{field} must be a finite number") from None
    if not math.isfinite(result):
        raise ValueError(f"{field} must be a finite number")
    return result


def _positive(value, field):
    result = _finite(value, field)
    if result <= 0:
        raise ValueError(f"{field} must be positive")
    return result


def _integer(value, field):
    # Existing SVG metadata is an integer string. Manifest authors can use
    # numbers or the same serial form.
    if isinstance(value, str) and re.fullmatch(r"\d+", value):
        return int(value)
    if type(value) is not int or value < 0:
        raise ValueError(f"{field} must be a nonnegative integer")
    return value


def _pair_scale(manifest, width, height):
    source_canvas = manifest.get("source_canvas")
    if not isinstance(source_canvas, dict):
        raise ValueError("Pixel coordinates need source_canvas.width and source_canvas.height")
    original_width = _positive(source_canvas.get("width", source_canvas.get("width_px")), "source_canvas.width")
    original_height = _positive(source_canvas.get("height", source_canvas.get("height_px")), "source_canvas.height")
    return width / original_width, height / original_height


def _space(value):
    if value == "px":
        return "pixels"
    if value not in {"svg", "pixels", "normalized"}:
        raise ValueError("coordinate_space and font_size_space support svg, pixels and normalized")
    return value


def _decimal(value):
    # Round-trip precision with deterministic spelling of negative zero.
    return format(value or 0.0, ".15g")


def _label(item, manifest, viewbox, default_order, namespace):
    if not isinstance(item, dict):
        raise ValueError("Each text element must be an object")
    identity = item.get("id")
    content = item.get("content", item.get("text"))
    if not isinstance(identity, str) or not ID.fullmatch(identity):
        raise ValueError("Text element needs a valid SVG ID")
    if not isinstance(content, str) or not content.strip():
        raise ValueError(f"Text element {identity} needs nonempty content")
    order = _integer(item.get("paint_order", default_order), f"paint_order of {identity}")
    x0, y0, width, height = viewbox
    space = _space(item.get("coordinate_space", manifest.get("coordinate_space", "normalized")))
    size_space = _space(item.get("font_size_space", "pixels" if space == "pixels" else "svg"))
    x, y = _finite(item.get("x"), f"x of {identity}"), _finite(item.get("y"), f"y of {identity}")
    base_size = _positive(item.get("font_size", 12), f"font_size of {identity}")
    if space == "normalized":
        x, y = x0 + x * width, y0 + y * height
    if space == "pixels" or size_space == "pixels":
        sx, sy = _pair_scale(manifest, width, height)
        if space == "pixels":
            x, y = x0 + x * sx, y0 + y * sy
    if size_space == "pixels":
        base_size *= sy
    elif size_space == "normalized":
        base_size *= height

    color = item.get("fill", item.get("color", "#202c37"))
    if not isinstance(color, str) or not _COLOR.fullmatch(color):
        raise ValueError(f"Unsupported SVG text color for {identity}")
    anchor = item.get("text_anchor", item.get("align", "start"))
    anchor = {"left": "start", "center": "middle", "right": "end"}.get(anchor, anchor)
    if anchor not in {"start", "middle", "end"}:
        raise ValueError(f"Unsupported SVG text anchor for {identity}")
    opacity = _finite(item.get("opacity", 1), f"opacity of {identity}")
    if not 0 <= opacity <= 1:
        raise ValueError(f"Text opacity must lie in [0, 1]: {identity}")
    family = item.get("font_family", "Helvetica, Arial, sans-serif")
    weight = str(item.get("font_weight", "normal"))
    style = item.get("font_style", "normal")
    if not isinstance(family, str) or not family.strip() or len(family) > 512:
        raise ValueError(f"Invalid font family for {identity}")
    if not re.fullmatch(r"normal|bold|[1-9]00", weight) or style not in {"normal", "italic", "oblique"}:
        raise ValueError(f"Invalid SVG text weight or style for {identity}")
    rotation = _finite(item.get("rotation", item.get("rotation_deg", 0)), f"rotation of {identity}")
    metadata = {"id": identity, "data-paint-order": str(order)}
    if rotation:
        metadata["transform"] = f"rotate({_decimal(rotation)} {_decimal(x)} {_decimal(y)})"
    text_attrs = {"x": _decimal(x), "y": _decimal(y), "font-size": _decimal(base_size),
                  "font-family": family, "font-weight": weight, "font-style": style, "fill": color,
                  "text-anchor": anchor, "opacity": _decimal(opacity), f"{{{XML_NS}}}space": "preserve"}
    for baseline in ("alignment_baseline", "dominant_baseline"):
        if baseline in item:
            value = item[baseline]
            if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z-]+", value):
                raise ValueError(f"Invalid {baseline} for {identity}")
            text_attrs[baseline.replace("_", "-")] = value

    def tag(local):
        return f"{{{namespace}}}{local}" if namespace else local

    lines = content.splitlines()
    if len(lines) == 1:
        element = ET.Element(tag("text"), {**metadata, **text_attrs})
        element.text = content
    else:
        line_step = base_size * _positive(item.get("line_height", 1.2), f"line_height of {identity}")
        element = ET.Element(tag("g"), metadata)
        for index, line in enumerate(lines):
            if not line:
                continue
            run = ET.SubElement(element, tag("text"), {**text_attrs, "id": f"{identity}-line-{index+1}",
                                                      "y": _decimal(y + index * line_step)})
            run.text = line
    return order, element, {"id": identity, "x": x, "y": y, "font_size": base_size, "paint_order": order}


def _checked(data, allow_raster, description):
    report = validate_svg_bytes(data, allow_raster=allow_raster)
    if report["status"] != "pass":
        issues = [item for check in report["checks"] for item in check["details"]]
        raise ValueError(f"{description}: {', '.join(issues[:5])}")
    return report


def merge_text(svg_path, manifest_path, output_path, *, allow_raster=False):
    """Merge live text at stable top-level paint slots and validate before publishing.

    Equal-order text stays in manifest order and paints before the geometry at
    that slot. Definitions and non-painting metadata do not occupy paint slots.
    """
    source = Path(svg_path).resolve(strict=True)
    manifest_file = Path(manifest_path).resolve(strict=True)
    dest = Path(output_path).expanduser()
    if (dest.resolve() in {source, manifest_file}
            or (dest.exists() and any(dest.samefile(p) for p in (source, manifest_file)))):
        raise ValueError("Merged SVG cannot overwrite either input")
    data = source.read_bytes()
    base = _checked(data, allow_raster, "Input SVG failed validation")
    root = ET.fromstring(data)
    namespace, _ = name_parts(root.tag)
    manifest = json.loads(manifest_file.read_text(encoding="utf-8-sig"))
    if not isinstance(manifest, dict) or str(manifest.get("schema_version", 1)) not in {"1", "1.0"}:
        raise ValueError("Text manifest schema_version must be 1 or 1.0")
    rows = manifest.get("text_elements", manifest.get("items"))
    if not isinstance(rows, list):
        raise ValueError("Text manifest needs a text_elements array")

    non_painting = []
    records = []
    for child in root:
        if name_parts(child.tag)[1] in _NON_PAINTING:
            non_painting.append(child)
        else:
            index = len(records)
            order = _integer(child.get("data-paint-order", index), "SVG data-paint-order")
            records.append((order, 1, index, child))
    # Imported vectors keep their source order even if the source annotations
    # do not form an increasing paint-order sequence.
    if any(left[0] > right[0] for left, right in zip(records, records[1:])):
        raise ValueError("Existing SVG data-paint-order must follow existing geometry order")
    end_order = records[-1][0] + 1 if records else 0
    mapped = []
    for index, row in enumerate(rows):
        order, child, geometry = _label(row, manifest, base["viewbox"], end_order, namespace)
        records.append((order, 0, index, child))
        mapped.append(geometry)
    records.sort(key=lambda row: row[:3])
    root[:] = non_painting + [row[3] for row in records]
    ET.register_namespace("", SVG_NS)
    ET.register_namespace("xlink", XLINK_NS)
    payload = ET.tostring(root, encoding="utf-8", xml_declaration=True)
    final = _checked(payload, allow_raster, "Merged SVG failed validation")

    dest.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=dest.parent, prefix=".merge-svg-", delete=False) as staging:
        staging_path = Path(staging.name)
        try:
            staging.write(payload)
            staging.close()
            staging_path.replace(dest)
        finally:
            staging_path.unlink(missing_ok=True)
    return {"status": "pass", "output": str(dest), "live_text_count": len(rows),
            "mapped_text": mapped, "viewbox": final["viewbox"], "validation": final}
