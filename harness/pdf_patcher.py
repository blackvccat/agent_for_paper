"""Append native PDF figure Forms to hash-pinned, read-only manuscript slots."""

from __future__ import annotations

from contextlib import ExitStack
from dataclasses import dataclass
from hashlib import sha256
import json
import math
import os
from pathlib import Path
import re
import tempfile

import fitz
from PIL import Image


POINT_TOLERANCE = 0.002
_STARTXREF = re.compile(rb"(?<![^\r\n])[ \t]*startxref[\x00\t\n\f\r ]+(\d+)[\x00\t\n\f\r ]+%%EOF")

_TOKEN = re.compile(
    rb"%[^\r\n]*|<<|>>|<[^>]*>|/[^\x00\t\n\f\r ()<>\[\]{}/%]*"
    rb"|[\[\]()]|[^\x00\t\n\f\r ()<>\[\]{}/%]+"
)

@dataclass(frozen=True)
class Placement:
    figure_id: str
    page: int
    roi: fitz.Rect
    figure: Path
    figure_sha256: str


def digest(data):
    return sha256(data).hexdigest()


def source_and_placements(source, placements_path):
    """Read one stable snapshot of every declared input, relative to the manifest."""
    source = Path(source).resolve(strict=True)
    manifest = Path(placements_path).resolve(strict=True)
    plan_bytes = manifest.read_bytes()
    plan = json.loads(plan_bytes.decode("utf-8"))
    if not isinstance(plan, dict):
        raise ValueError("Placement manifest must be a JSON object")
    original = source.read_bytes()
    if digest(original) != plan.get("source_sha256"):
        raise ValueError("Source PDF SHA-256 does not match the placement manifest")
    rows = plan.get("placements")
    if not isinstance(rows, list) or not rows:
        raise ValueError("Placement manifest needs a nonempty placements array")
    placements, figure_bytes, ids = [], {}, set()
    for index, row in enumerate(rows, 1):
        if not isinstance(row, dict):
            raise ValueError(f"Placement {index} must be a JSON object")
        figure_id = row.get("figure_id")
        page = row.get("page")
        if not isinstance(figure_id, str) or not figure_id.strip() or figure_id in ids:
            raise ValueError("Each figure_id must be a unique nonempty string")
        if type(page) is not int or page < 1:
            raise ValueError("Placement page must be a positive 1-based integer")
        values = row.get("roi_pt")
        if (not isinstance(values, list) or len(values) != 4
                or any(type(v) not in (int, float) or not 0 <= v <= fitz.FZ_MAX_INF_RECT
                       for v in values)):
            raise ValueError(f"{figure_id}: roi_pt must contain four finite nonnegative page coordinates")
        roi = fitz.Rect(values)
        if roi.is_empty or roi.is_infinite:
            raise ValueError(f"{figure_id}: empty or invalid ROI")
        if any(p.page == page and p.roi.intersects(roi) for p in placements):
            raise ValueError(f"{figure_id}: overlapping placement ROIs on page {page}")
        if not isinstance(row.get("figure_pdf"), str) or not row["figure_pdf"].strip():
            raise ValueError(f"{figure_id}: figure_pdf must specify a path")
        figure = (manifest.parent / row["figure_pdf"]).resolve(strict=True)
        if figure == source or figure.samefile(source):
            raise ValueError(f"{figure_id}: figure PDF must be distinct from manuscript")
        if figure not in figure_bytes:
            figure_bytes[figure] = figure.read_bytes()
        figure_sha = row.get("figure_sha256")
        if digest(figure_bytes[figure]) != figure_sha:
            raise ValueError(f"{figure_id}: figure PDF SHA-256 mismatch")
        placements.append(Placement(figure_id, page, roi, figure, figure_sha))
        ids.add(figure_id)
    return original, placements, figure_bytes, digest(plan_bytes)


def verify_input_snapshot(source, source_sha, placements_path, manifest_sha, figure_bytes):
    """Do not publish a pass against inputs that changed during a long run."""
    for path, expected in [(Path(source), source_sha), (Path(placements_path), manifest_sha)]:
        if digest(path.read_bytes()) != expected:
            raise ValueError(f"PDF workflow input changed during processing: {path}")
    for path, data in figure_bytes.items():
        if path.read_bytes() != data:
            raise ValueError(f"Figure changed during processing: {path}")


def visible_rotation(page):
    """Map unrotated physical page coordinates to the visible PDF page."""
    if page.rotation == 90:
        return fitz.Matrix(0, 1, -1, 0, page.rect.width, 0)
    if page.rotation == 180:
        return fitz.Matrix(-1, 0, 0, -1, page.rect.width, page.rect.height)
    if page.rotation == 270:
        return fitz.Matrix(0, -1, 1, 0, 0, page.rect.height)
    return fitz.Matrix(1, 0, 0, 1, 0, 0)


def pdf_to_visible(page):
    media, crop = page.mediabox, page.cropbox
    cropped = media & fitz.Rect(crop.x0, media.y1 - crop.y1, crop.x1, media.y1 - crop.y0)
    if cropped.is_empty:
        raise ValueError(f"Page {page.number + 1}: invalid effective CropBox")
    rotate = visible_rotation(page)
    unrotated = page.rect * ~rotate
    sx, sy = unrotated.width / cropped.width, unrotated.height / cropped.height
    return fitz.Matrix(sx, 0, 0, -sy, -cropped.x0 * sx, cropped.y1 * sy) * rotate


def content_rect(page, figure_page, placement):
    roi = placement.roi
    if not page.rect.contains(roi):
        raise ValueError(f"{placement.figure_id}: ROI is outside page {placement.page}")
    width, height = figure_page.rect.width, figure_page.rect.height
    if width <= 0 or height <= 0 or figure_page.rotation:
        raise ValueError(f"{placement.figure_id}: figure needs a nonempty, unrotated page")
    if width > roi.width + POINT_TOLERANCE or height > roi.height + POINT_TOLERANCE:
        raise ValueError(f"{placement.figure_id}: native figure size exceeds reserved ROI")
    x0 = roi.x0 + (roi.width - width) / 2
    y0 = roi.y0 + (roi.height - height) / 2
    return fitz.Rect(x0, y0, x0 + width, y0 + height)


def inherited_key(document, xref, key):
    visited = set()
    while xref not in visited:
        visited.add(xref)
        value = document.xref_get_key(xref, key)
        if value[0] != "null":
            return value
        kind, parent = document.xref_get_key(xref, "Parent")
        if kind != "xref":
            break
        xref = int(parent.split()[0])
    return "null", "null"


def cloned_resources(document, xref):
    """Use private page resource dictionaries so siblings and ancestor xrefs stay intact."""
    kind, value = inherited_key(document, xref, "Resources")
    if kind == "xref":
        value = document.xref_object(int(value.split()[0]))
    elif kind == "null":
        value = "<<>>"
    elif kind != "dict":
        raise ValueError("Invalid page Resources dictionary")
    resource_xref = document.get_new_xref()
    document.update_object(resource_xref, value)
    kind, value = document.xref_get_key(resource_xref, "XObject")
    if kind == "xref":
        dictionary = document.xref_object(int(value.split()[0]))
        document.xref_set_key(resource_xref, "XObject", dictionary)
    return f"{resource_xref} 0 R"


def latest_xref_section(data):
    """Read the latest physically written trailer or cross-reference stream dictionary."""
    last = None
    for candidate in _STARTXREF.finditer(data):
        last = candidate
    if last is None:
        raise ValueError("PDF has no readable startxref/EOF pair")
    offset = int(last.group(1))
    if offset >= last.start():
        raise ValueError("PDF startxref points past its section")
    section = data[offset:last.start()]
    if section.startswith(b"xref"):
        match = re.search(rb"(?<![^\r\n])[ \t]*trailer\s*(?=<<)", section)
        if match is None:
            raise ValueError("Latest PDF xref table has no trailer")
        return offset, section[match.end():]
    header = re.match(rb"\d+\s+\d+\s+obj\s*(?=<<)", section)
    if not header:
        raise ValueError("Unsupported latest PDF cross-reference section")
    return offset, section[header.end():]


def _tokens(data):
    i = 0
    while match := _TOKEN.search(data, i):
        token = match.group()
        i = match.end()
        if token.startswith(b"%"):
            continue
        if token == b"(":
            start, depth = match.start(), 1
            while i < len(data) and depth:
                char = data[i]
                if char == 92:
                    i += 2
                    continue
                depth += (char == 40) - (char == 41)
                i += 1
            if depth:
                raise ValueError("Unterminated PDF literal string")
            token = data[start:i]
        yield token


def _pdf_value(tokens, pos):
    token = tokens[pos]
    if token == b"<<":
        pos += 1
        values = {}
        while tokens[pos] != b">>":
            key = tokens[pos]
            if not key.startswith(b"/"):
                raise ValueError(f"Invalid PDF dictionary key: {key!r}")
            value, pos = _pdf_value(tokens, pos + 1)
            values[key] = value
        return values, pos + 1
    if token == b"[":
        pos += 1
        values = []
        while tokens[pos] != b"]":
            value, pos = _pdf_value(tokens, pos)
            values.append(value)
        return values, pos + 1
    if token.isdigit() and pos + 2 < len(tokens):
        generation, marker = tokens[pos + 1:pos + 3]
        if generation.isdigit() and marker == b"R":
            return (int(token), int(generation)), pos + 3
    if token.startswith(b"<"):
        text = re.sub(rb"\s", b"", token[1:-1])
        return bytes.fromhex((text + b"0" * (len(text) % 2)).decode("ascii")), pos + 1
    if token.startswith(b"("):
        return _literal_bytes(token[1:-1]), pos + 1
    return token, pos + 1


def _literal_bytes(text):
    escape = re.compile(rb"\\([0-7]{1,3}|\r\n|[\s\S])")
    controls = {b"n": b"\n", b"r": b"\r", b"t": b"\t", b"b": b"\b", b"f": b"\f",
                b"\r\n": b"", b"\r": b"", b"\n": b""}
    def replace(match):
        value = match.group(1)
        if value[:1] in [b"0", b"1", b"2", b"3", b"4", b"5", b"6", b"7"]:
            return bytes([int(value, 8) % 256])
        return controls.get(value, value)
    return escape.sub(replace, text)


def _pdf_parse(value):
    data = value.encode("utf-8") if isinstance(value, str) else value
    # A trailer stream can follow the top-level dictionary. Stop before any data.
    result, _ = _pdf_value(list(_tokens(data)), 0)
    return result


def _trailer(data, document):
    offset, section = latest_xref_section(data)
    tokens, depth = [], 0
    for token in _tokens(section):
        tokens.append(token)
        depth += (token == b"<<") - (token == b">>")
        if depth == 0:
            break
    actual, _ = _pdf_value(tokens, 0)
    effective = {}
    for key in ("Info", "ID", "Root", "Encrypt"):
        kind, value = document.xref_get_key(-1, key)
        effective[key] = None if kind == "null" else _pdf_parse(value)
    normalized = {key: actual.get(b"/" + key.encode("ascii")) for key in effective}
    normalized = {k: (None if v == b"null" else v) for k, v in normalized.items()}
    return offset, actual, normalized, effective


def verify_static_figure(page):
    """show_pdf_page copies page contents, but omits annotations and forms."""
    doc = page.parent
    catalog = doc.pdf_catalog()
    # Read raw arrays as well as recognizing PDF forms. A link or an unknown
    # annotation subtype can be absent from the high-level annots() iterator.
    for owner, key in ((page.xref, "Annots"), (catalog, "AcroForm/Fields")):
        kind, value = doc.xref_get_key(owner, key)
        if kind == "null":
            continue
        if kind == "xref":
            value = doc.xref_object(int(value.split()[0]))
        if not re.fullmatch(r"\s*\[\s*\]\s*", value):
            raise ValueError(
                f"Figure PDF has {key}: annotations, links and form fields cannot be "
                "placed losslessly. Supply a reviewed static figure PDF."
            )
    if doc.xref_get_key(catalog, "AcroForm/XFA")[0] != "null":
        raise ValueError("Figure PDF contains XFA forms. Supply a reviewed static figure PDF.")


def patch_pdf(source, placements_path, output):
    """Incrementally save a staged copy, then publish to a new output path atomically."""
    original, placements, figure_bytes, manifest_sha = source_and_placements(source, placements_path)
    output = Path(output).absolute()
    if output.exists() or output.is_symlink():
        raise FileExistsError(f"Patch output must be a new file: {output}")
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".patch-", dir=output.parent) as folder, ExitStack() as stack:
        temporary = Path(folder) / "candidate.pdf"
        temporary.write_bytes(original)
        document = stack.enter_context(fitz.open(str(temporary)))
        if (not document.is_pdf or document.needs_pass
                or document.xref_get_key(-1, "Encrypt")[0] != "null"):
            raise ValueError("Expected an unencrypted, readable PDF manuscript")
        if document.get_sigflags() > 0 or any(
                widget.field_type == fitz.PDF_WIDGET_TYPE_SIGNATURE
                for page in document for widget in page.widgets()):
            raise ValueError("Signature flags prohibit figure-only incremental patching")
        if document.is_repaired or not document.can_save_incrementally():
            raise ValueError("Manuscript cannot be saved incrementally")
        figures = {}
        for path, data in figure_bytes.items():
            figure = stack.enter_context(fitz.open("pdf", data))
            if figure.needs_pass or figure.page_count != 1:
                raise ValueError(f"Expected a readable single-page figure PDF: {path}")
            try:
                verify_static_figure(figure[0])
            except ValueError as exc:
                raise ValueError(f"{path}: {exc}") from exc
            if not figure[0].read_contents().strip():
                raise ValueError(f"Figure page contains no static content: {path}")
            figures[path] = figure
        original_xref, _, _, original_trailer = _trailer(original, document)
        by_page = {}
        for placement in placements:
            if placement.page > document.page_count:
                raise ValueError(f"{placement.figure_id}: page number exceeds manuscript length")
            by_page.setdefault(placement.page, []).append(placement)
        result = []
        for number, entries in by_page.items():
            page = document[number - 1]
            rotation = page.rotation
            derotate = ~visible_rotation(page)
            original_page = document.xref_object(page.xref)
            resources = cloned_resources(document, page.xref)
            original_contents = private_contents_value(document, page.xref)
            targets = [content_rect(page, figures[p.figure][0], p) for p in entries]
            for placement in entries:
                verify_blank(page, placement)
            document.xref_set_key(page.xref, "Resources", resources)
            document.xref_set_key(page.xref, "Contents", original_contents)
            page = document.reload_page(page)
            if rotation:
                page.set_rotation(0)
            for placement, target in zip(entries, targets):
                xref = page.show_pdf_page(target * derotate, figures[placement.figure],
                                          rotate=rotation, overlay=True)
                result.append({"figure_id": placement.figure_id, "page": number,
                               "roi_pt": list(placement.roi), "embedded_rect_pt": list(target),
                               "figure_sha256": placement.figure_sha256, "form_xref": xref})
            # Restore the original page dictionary, including an inherited or absent Rotate.
            contents = document.xref_get_key(page.xref, "Contents")[1]
            document.update_object(page.xref, original_page)
            document.xref_set_key(page.xref, "Resources", resources)
            document.xref_set_key(page.xref, "Contents", contents)
        document.save(str(temporary), incremental=True, no_new_id=True,
                      encryption=fitz.PDF_ENCRYPT_KEEP)
        patched = temporary.read_bytes()
        if len(patched) <= len(original) or not patched.startswith(original):
            raise ValueError("Save did not preserve the original PDF byte prefix")
        with fitz.open("pdf", patched) as check:
            offset, section, written_trailer, effective_trailer = _trailer(patched, check)
            if written_trailer != original_trailer or effective_trailer != original_trailer:
                raise ValueError("Incremental save changed the source Info, ID, Root or Encrypt entry")
            if offset < len(original) or section.get(b"/Prev") != str(original_xref).encode("ascii"):
                raise ValueError("Incremental save did not link directly to the original cross-reference")
        verify_input_snapshot(source, digest(original), placements_path, manifest_sha, figure_bytes)
        os.link(temporary, output)
    return {"status": "pass", "output": str(output), "source_sha256": digest(original),
            "output_sha256": digest(patched), "placements_sha256": manifest_sha,
            "placements": result}


def private_contents_value(document, xref):
    """Convert the page's existing Contents to a local array without changing generations."""
    kind, value = document.xref_get_key(xref, "Contents")
    if kind == "null":
        return "[]"
    if kind == "xref":
        target = int(value.split()[0])
        return f"[{value}]" if document.xref_is_stream(target) else document.xref_object(target)
    if kind != "array":
        raise ValueError("Unsupported PDF page Contents value")
    return value


def annotation_rects(page):
    """Include annotation types that get_links() or annots() can omit."""
    transform = pdf_to_visible(page)
    for xref, _, _ in page.annot_xrefs():
        kind, value = page.parent.xref_get_key(xref, "Rect")
        if kind == "xref":
            value = page.parent.xref_object(int(value.split()[0]))
        elif kind != "array":
            raise ValueError(f"Page {page.number + 1}: cannot verify annotation {xref} bounds")
        coords = _pdf_parse(value)
        if not isinstance(coords, list) or len(coords) != 4:
            raise ValueError(f"Page {page.number + 1}: invalid annotation {xref} bounds")
        values = tuple(float(c) for c in coords)
        if not all(math.isfinite(v) for v in values):
            raise ValueError(f"Page {page.number + 1}: nonfinite annotation {xref} bounds")
        yield fitz.Rect(values).normalize() * transform


def annotation_overlaps(page, roi):
    return any(rect.intersects(roi) for rect in annotation_rects(page))


def verify_blank(page, placement):
    """Reject original visible marks, glyphs and interactive bounds in the locked slot."""
    roi = placement.roi
    rotation = visible_rotation(page)
    if any((fitz.Rect(char[3]) * rotation).intersects(roi)
           for span in page.get_texttrace() for char in span["chars"]):
        raise ValueError(f"{placement.figure_id}: original text intersects the proposed ROI")
    if annotation_overlaps(page, roi):
        raise ValueError(f"{placement.figure_id}: original annotation or link intersects the proposed ROI")
    for dpi in (144, 300):
        pix = page.get_pixmap(dpi=dpi, colorspace=fitz.csRGB, alpha=False, clip=roi, annots=True)
        scale = dpi / 72
        x0, y0 = math.ceil(roi.x0 * scale - 1e-8) - pix.x, math.ceil(roi.y0 * scale - 1e-8) - pix.y
        x1, y1 = math.floor(roi.x1 * scale + 1e-8) - pix.x, math.floor(roi.y1 * scale + 1e-8) - pix.y
        if x1 <= x0 or y1 <= y0:
            raise ValueError(f"{placement.figure_id}: proposed ROI is too small to verify")
        raster = Image.frombytes("RGB", (pix.width, pix.height), pix.samples).crop((x0, y0, x1, y1))
        if any(low != 255 for low, _ in raster.getextrema()):
            raise ValueError(f"{placement.figure_id}: proposed ROI is not pure white at {dpi} DPI")
