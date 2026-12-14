"""Independently compare original and patched PDF snapshots and write gate evidence."""

from __future__ import annotations

from collections import Counter
from contextlib import ExitStack
from hashlib import sha256
import json
import math
import os
from pathlib import Path
import re
import tempfile

import fitz
from PIL import Image, ImageChops

from .pdf_patcher import (
    POINT_TOLERANCE, _pdf_parse, _trailer, annotation_overlaps, content_rect, digest, inherited_key,
    pdf_to_visible, source_and_placements, verify_input_snapshot, verify_static_figure, visible_rotation,
)


DPI_LEVELS = (144, 300)
GLYPHS = "glyphs_fonts_positions_colors"
LAYOUT = "captions_line_numbers_tables_layout"
METADATA = "links_bookmarks_metadata_ids"
OBJECTS = "original_objects_streams"
PIXELS = "outside_roi_pixels"
FIGURES = "figure_placement"
SUMMARIES = {
    GLYPHS: "Original glyph identities, font attributes, sizes, coordinates and colors compared per page.",
    LAYOUT: "Page geometry and original extracted glyph layout, including captions and line numbers, compared.",
    METADATA: "Interactive links, annotations, bookmarks, XML metadata, document IDs and newest trailer Info compared.",
    OBJECTS: "Original byte prefix, indirect objects, raw streams and original page resource bindings compared.",
    PIXELS: "Every RGB pixel outside the fixed ROIs compared independently at 144 DPI and 300 DPI.",
    FIGURES: "Added Form XObjects checked against the pinned figure streams, native placement, and visible differences.",
}

_OPER = re.compile(rb"\s*q\s+/([^\s/]+)\s+Do\s+Q\s*")
_WRAPPER = re.compile(rb"(?:\s*[qQ]\s*)*")


def _serial(value):
    if isinstance(value, bytes):
        return {"hex": value.hex()}
    if isinstance(value, fitz.Rect):
        return list(value)
    if isinstance(value, fitz.Point):
        return list(value)
    if isinstance(value, fitz.Quad):
        return [list(p) for p in value]
    if isinstance(value, fitz.Matrix):
        return list(value)
    raise TypeError(f"Unserializable value {type(value)}")


def _fingerprint(value):
    return digest(json.dumps(value, default=_serial, ensure_ascii=True,
                             sort_keys=True, separators=(",", ":")).encode("ascii"))


def _write_json(path, data):
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent,
                                     prefix=".audit-", delete=False) as stream:
        name = Path(stream.name)
        try:
            stream.write(json.dumps(data, default=_serial, ensure_ascii=False, indent=2) + "\n")
            stream.flush()
            os.replace(name, path)
        finally:
            if name.exists():
                name.unlink()


def _evidence(path, summary):
    return {"path": str(path), "sha256": digest(path.read_bytes()), "summary": summary}


def _page_fields(document, xref):
    return {key: document.xref_get_key(xref, key) for key in document.xref_get_keys(xref)}


def _resolved_dictionary(document, value):
    kind, payload = value
    if kind == "null":
        return {}
    if kind == "xref":
        payload = document.xref_object(int(payload.split()[0]))
    parsed = _pdf_parse(payload)
    if not isinstance(parsed, dict):
        raise ValueError("Expected a PDF resource dictionary")
    return parsed


def _xobjects(document, resources):
    raw = resources.get(b"/XObject", {})
    if isinstance(raw, tuple):
        return _resolved_dictionary(document, ("xref", f"{raw[0]} {raw[1]} R"))
    return raw


def _resource_subset(source, before, patched, after):
    orig = _resolved_dictionary(source, inherited_key(source, before.xref, "Resources"))
    new = _resolved_dictionary(patched, inherited_key(patched, after.xref, "Resources"))
    orig_forms, new_forms = _xobjects(source, orig), _xobjects(patched, new)
    original_fields = {k: v for k, v in orig.items() if k != b"/XObject"}
    candidate_fields = {k: v for k, v in new.items() if k != b"/XObject"}
    return (original_fields == candidate_fields
            and all(k in new_forms and new_forms[k] == v for k, v in orig_forms.items()))


def _glyphs(page):
    physical = visible_rotation(page)
    rows = []
    for span in page.get_texttrace():
        properties = {k: v for k, v in span.items() if k not in {"chars", "bbox", "seqno"}}
        for character in span["chars"]:
            rows.append((properties, character, fitz.Rect(character[3]) * physical))
    return rows


def _glyph_rows(page, roi_list, source=False):
    rows = _glyphs(page)
    overlaps = sum(any(bounds.intersects(roi) for roi in roi_list) for _, _, bounds in rows)
    preserved, new = [], []
    for props, char, bounds in rows:
        if not source and any((roi + (-POINT_TOLERANCE, -POINT_TOLERANCE,
                                      POINT_TOLERANCE, POINT_TOLERANCE)).contains(bounds) for roi in roi_list):
            new.append((props, char))
        else:
            preserved.append((props, char))
    return preserved, new, overlaps


def _layout_rows(page, roi_list, source=False):
    flags = fitz.TEXTFLAGS_RAWDICT & ~fitz.TEXT_PRESERVE_IMAGES
    raw = page.get_text("rawdict", flags=flags)
    rotate = visible_rotation(page)
    rows = []
    for block in raw["blocks"]:
        for line in block.get("lines", []):
            for span in line["spans"]:
                style = {k: v for k, v in span.items() if k not in {"chars", "bbox", "origin"}}
                for char in span["chars"]:
                    bounds = fitz.Rect(char["bbox"]) * rotate
                    if not source and any((roi + (-POINT_TOLERANCE, -POINT_TOLERANCE,
                                                  POINT_TOLERANCE, POINT_TOLERANCE)).contains(bounds) for roi in roi_list):
                        continue
                    rows.append((line["dir"], line["wmode"], style, char))
    # Extraction may assemble blocks in a different order after adding a Form.
    return Counter(_fingerprint(row) for row in rows)


def _page_geometry(page):
    return {key: list(getattr(page, key)) for key in
            ("rect", "mediabox", "cropbox", "bleedbox", "trimbox", "artbox")} | {
                "rotation": page.rotation, "label": page.get_label(), "xref": page.xref,
            }


def _annotation_rows(page):
    rows = []
    for xref, subtype, name in page.annot_xrefs():
        doc = page.parent
        rows.append((xref, subtype, name, doc.xref_object(xref)))
    return rows


def _render(page, dpi):
    pixels = page.get_pixmap(dpi=dpi, colorspace=fitz.csRGB, alpha=False, annots=True)
    return Image.frombytes("RGB", (pixels.width, pixels.height), pixels.samples), (pixels.x, pixels.y)


def _inside_box(roi, dpi, origin, size):
    scale = dpi / 72
    bounds = (
        math.ceil(roi.x0 * scale - 1e-8) - origin[0],
        math.ceil(roi.y0 * scale - 1e-8) - origin[1],
        math.floor(roi.x1 * scale + 1e-8) - origin[0],
        math.floor(roi.y1 * scale + 1e-8) - origin[1],
    )
    return (max(0, bounds[0]), max(0, bounds[1]), min(size[0], bounds[2]), min(size[1], bounds[3]))


def _delta(before, after):
    r, g, b = ImageChops.difference(before, after).split()
    return ImageChops.lighter(ImageChops.lighter(r, g), b)


def _nonzero(image):
    histogram = image.histogram()
    return sum(histogram[1:])


def _figure_graph(document, value, recursion=()):
    if isinstance(value, tuple):
        xref, _ = value
        if xref in recursion:
            return "cycle", recursion.index(xref)
        contents = _pdf_parse(document.xref_object(xref))
        if document.xref_is_stream(xref):
            stream = document.xref_stream(xref)
            contents = {k: v for k, v in contents.items() if k not in {b"/Length", b"/Filter", b"/DecodeParms"}}
            return "stream", digest(stream), _figure_graph(document, contents, recursion + (xref,))
        return _figure_graph(document, contents, recursion + (xref,))
    if isinstance(value, dict):
        return tuple((key, _figure_graph(document, value[key], recursion)) for key in sorted(value))
    if isinstance(value, list):
        return tuple(_figure_graph(document, item, recursion) for item in value)
    return value


def _numeric_array(document, xref, key, expected, default=None):
    kind, payload = document.xref_get_key(xref, key)
    if kind == "null" and default is not None:
        return default
    if kind != "array":
        raise ValueError(f"Form {xref} has an invalid {key}")
    values = _pdf_parse(payload)
    if len(values) != expected:
        raise ValueError(f"Form {xref} has an invalid {key}")
    numbers = tuple(float(value) for value in values)
    if not all(math.isfinite(value) for value in numbers):
        raise ValueError(f"Form {xref} has a nonfinite {key}")
    return numbers


def _near_point(pt, expected):
    return abs(pt.x - expected.x) <= POINT_TOLERANCE and abs(pt.y - expected.y) <= POINT_TOLERANCE


def _same_rect(actual, expected):
    return _near_point(actual.tl, expected.tl) and _near_point(actual.br, expected.br)


def _matrices(source_figure, page, wrapper, fullpage):
    doc = page.parent
    identity = (1, 0, 0, 1, 0, 0)
    wrapper_matrix = fitz.Matrix(_numeric_array(doc, wrapper, "Matrix", 6, identity))
    full_matrix = fitz.Matrix(_numeric_array(doc, fullpage, "Matrix", 6, identity))
    on_page = pdf_to_visible(page)
    transform = ~pdf_to_visible(source_figure) * full_matrix * wrapper_matrix * on_page
    actual_wrapper = fitz.Rect(_numeric_array(doc, wrapper, "BBox", 4)) * wrapper_matrix * on_page
    actual_payload = fitz.Rect(_numeric_array(doc, fullpage, "BBox", 4)) * full_matrix * wrapper_matrix * on_page
    return transform, actual_wrapper, actual_payload


def _content_invocations(original_page, patched_page):
    original = original_page.get_contents()
    patched = patched_page.get_contents()
    if original:
        start = next((i for i in range(len(patched)) if patched[i:i + len(original)] == original), None)
    else:
        start = 0
    if start is None:
        return False, []
    doc = patched_page.parent
    prefix, suffix = patched[:start], patched[start + len(original):]
    valid = all(_WRAPPER.fullmatch(doc.xref_stream(xref) or b"") for xref in prefix)
    invocations = []
    for xref in suffix:
        stream = doc.xref_stream(xref) or b""
        match = _OPER.fullmatch(stream)
        if match:
            invocations.append((xref, b"/" + match.group(1)))
        elif invocations or not _WRAPPER.fullmatch(stream):
            valid = False
    return valid, invocations


def _verify_form(page, figure_page, placement, wrapper):
    doc, art = page.parent, figure_page.parent
    candidate = {"figure_id": placement.figure_id, "page": placement.page,
                 "roi_pt": list(placement.roi), "wrapper_form_xref": wrapper}
    try:
        # Re-opened, hash-pinned figure input is the authority. Its content
        # streams alone cannot reveal an annotation lost in a legacy patch.
        verify_static_figure(figure_page)
        if doc.xref_get_key(wrapper, "Subtype") != ("name", "/Form"):
            raise ValueError("Appended invocation is not a native Form XObject")
        if (doc.xref_stream(wrapper) or b"").strip() != b"/fullpage Do":
            raise ValueError("Wrapper adds content other than the figure Form")
        resources = _resolved_dictionary(doc, doc.xref_get_key(wrapper, "Resources"))
        form = _xobjects(doc, resources).get(b"/fullpage")
        if not isinstance(form, tuple) or doc.xref_get_key(form[0], "Subtype") != ("name", "/Form"):
            raise ValueError("Wrapper has no valid figure payload Form")
        xref = form[0]
        target = content_rect(page, figure_page, placement)
        transform, footprint, payload = _matrices(figure_page, page, wrapper, xref)
        fig_rect = figure_page.rect
        orientation = all(_near_point(corner * transform, expected) for corner, expected in
                          ((fig_rect.tl, target.tl), (fig_rect.tr, target.tr), (fig_rect.bl, target.bl)))
        native_size = (orientation and _same_rect(footprint, target)
                       and _same_rect(payload & footprint, target))
        original_resources = _resolved_dictionary(art, inherited_key(art, figure_page.xref, "Resources"))
        grafted_resources = _resolved_dictionary(doc, doc.xref_get_key(xref, "Resources"))
        resource_match = _figure_graph(art, original_resources) == _figure_graph(doc, grafted_resources)
        stream_match = doc.xref_stream(xref) == figure_page.read_contents()
        return candidate | {
            "expected_pt": list(target), "actual_pt": list(footprint), "payload_pt": list(payload),
            "figure_form_xref": xref, "figure_sha256": placement.figure_sha256,
            "native_size_and_orientation": native_size, "resources_match": resource_match,
            "figure_content_stream_matches": stream_match,
            "pass": native_size and resource_match and stream_match,
        }
    except (IndexError, KeyError, RuntimeError, ValueError) as exc:
        return candidate | {"pass": False, "error": str(exc)}


def audit_preservation(source, patched, placements_path, out_dir, task_id, reviewer):
    """Produce a hash-bound six-check report from PDF contents and independent renders."""
    if not isinstance(task_id, str) or not task_id.strip() or not isinstance(reviewer, str) or not reviewer.strip():
        raise ValueError("Preservation audit requires nonempty task_id and reviewer")
    original_bytes, placements, figure_bytes, placement_manifest_sha = source_and_placements(source, placements_path)
    patched = Path(patched).resolve(strict=True)
    protected = [Path(source).resolve(strict=True), patched,
                 Path(placements_path).resolve(strict=True), *figure_bytes]
    if patched.samefile(protected[0]):
        raise ValueError("Preservation candidate must be distinct from the original")
    patched_bytes = patched.read_bytes()
    out = Path(out_dir).resolve()
    by_page = {}
    for placement in placements:
        by_page.setdefault(placement.page, []).append(placement)
    png_names = [f"page-{number:03d}-{dpi}dpi-outside-diff.png"
                 for number in by_page for dpi in DPI_LEVELS]
    fixed = [out / name for name in ["preservation.json", *png_names,
                                     *(f"{check}.json" for check in SUMMARIES)]]
    # Additional failure images for unrelated pages are checked before writing below.
    for path in fixed:
        _ensure_output_path(path, protected)
    out.mkdir(parents=True, exist_ok=True)
    checks = {check: {"failures": [], "pages": []} for check in SUMMARIES}
    evidence_images = {check: [] for check in SUMMARIES}
    placements_found = {}
    visible_counts = {}
    with ExitStack() as stack:
        old = stack.enter_context(fitz.open("pdf", original_bytes))
        new = stack.enter_context(fitz.open("pdf", patched_bytes))
        figures = {key: stack.enter_context(fitz.open("pdf", value))
                   for key, value in figure_bytes.items()}
        if any(fig.page_count != 1 or fig.needs_pass for fig in figures.values()):
            raise ValueError("Expected readable single-page PDFs for all declared figures")
        if old.needs_pass or new.needs_pass or not (old.is_pdf and new.is_pdf):
            raise ValueError("Original and candidate must be readable PDFs")
        checks[LAYOUT].update(original_page_count=old.page_count, candidate_page_count=new.page_count)
        if old.page_count != new.page_count:
            checks[LAYOUT]["failures"].append("Page count changed.")
            checks[GLYPHS]["failures"].append("Page count differs, so full document glyphs cannot match.")
            checks[PIXELS]["failures"].append("Page count differs, so full document pixels cannot match.")
        checks[OBJECTS]["byte_prefix_exact"] = patched_bytes.startswith(original_bytes)
        if not checks[OBJECTS]["byte_prefix_exact"] or len(patched_bytes) <= len(original_bytes):
            checks[OBJECTS]["failures"].append("Candidate does not extend the original byte prefix.")
        _compare_document_metadata(old, new, original_bytes, patched_bytes, checks)
        allowed_page_xrefs = {old[n - 1].xref for n in by_page if 1 <= n <= old.page_count}
        _compare_original_objects(old, new, allowed_page_xrefs, checks[OBJECTS])
        for i in range(min(old.page_count, new.page_count)):
            old_page = old[i]
            new_page = new[i]
            entries = by_page.get(i + 1, [])
            rois = [placement.roi for placement in entries]
            _compare_page_text(old_page, new_page, rois, checks)
            _compare_page_interactivity(old_page, new_page, checks[METADATA])
            valid_contents, invocations = _content_invocations(old_page, new_page)
            resources_match = _resource_subset(old, old_page, new, new_page)
            checks[OBJECTS]["pages"].append({
                "page": i + 1, "original_content_xrefs": old_page.get_contents(),
                "candidate_content_xrefs": new_page.get_contents(),
                "original_order_preserved_with_only_allowed_streams": valid_contents,
                "original_resource_bindings_preserved": resources_match,
            })
            if not valid_contents or not resources_match:
                checks[OBJECTS]["failures"].append(f"Page {i + 1}: original content sequence or resource binding changed.")
            _check_page_forms(old_page, new_page, entries, invocations, figures,
                              checks[FIGURES], placements_found)
            for dpi in DPI_LEVELS:
                _compare_page_pixels(old_page, new_page, entries, dpi, out, protected, checks,
                                     visible_counts, evidence_images[PIXELS])
    for placement in placements:
        row = placements_found.get(placement.figure_id, {
            "figure_id": placement.figure_id, "page": placement.page, "pass": False,
            "error": "Required figure Form invocation absent",
        })
        observations = visible_counts.get(placement.figure_id, {})
        row["pixel_observations"] = observations
        visible = len(observations) == len(DPI_LEVELS) and all(x["changed_pixels"] > 0 and x["original_blank"]
                                                              for x in observations.values())
        row["pass"] = row["pass"] and visible
        checks[FIGURES]["pages"].append(row)
        if not row["pass"]:
            checks[FIGURES]["failures"].append(f"{placement.figure_id}: native placement, source payload, blank region or visibility check failed.")
    checks[GLYPHS]["total_original_glyphs"] = sum(
        page["original_glyph_count"] for page in checks[GLYPHS]["pages"])
    checks[PIXELS]["outside_changed_pixels_by_dpi"] = {
        str(dpi): sum(page.get("outside_changed_pixels", 0) for page in checks[PIXELS]["pages"]
                      if page["dpi"] == dpi) for dpi in DPI_LEVELS
    }
    evidence = []
    for check, details in checks.items():
        path = out / f"{check}.json"
        status = "fail" if details["failures"] else "pass"
        _write_json(path, {"id": check, "status": status, **details})
        evidence.append({
            "id": check, "status": status,
            "evidence": [_evidence(path, SUMMARIES[check]), *evidence_images[check]],
        })
    status = "pass" if all(item["status"] == "pass" for item in evidence) else "fail"
    report = {"task_id": task_id, "reviewer": reviewer, "status": status,
              "source_sha256": digest(original_bytes),
              "placements_sha256": placement_manifest_sha,
              "outputs": [{"path": str(patched), "sha256": digest(patched_bytes),
                           "figure_ids": [row["figure_id"] for row in checks[FIGURES]["pages"] if row["pass"]],
                           "checks": evidence}]}
    verify_input_snapshot(source, report["source_sha256"], placements_path, placement_manifest_sha, figure_bytes)
    if patched.read_bytes() != patched_bytes:
        raise ValueError("Candidate PDF changed during the preservation audit")
    _write_json(out / "preservation.json", report)
    return report


def _ensure_output_path(path, protected):
    if path.is_symlink() or path.resolve() in protected:
        raise ValueError(f"Audit output aliases protected input or a symlink: {path}")
    if path.exists() and any(path.samefile(input_path) for input_path in protected):
        raise ValueError(f"Audit output aliases protected input: {path}")


def _compare_document_metadata(old, new, original, patched, checks):
    meta = checks[METADATA]
    for field, before, after in (
        ("document_metadata", old.metadata, new.metadata),
        ("xml_metadata", old.get_xml_metadata(), new.get_xml_metadata()),
        ("bookmarks", old.get_toc(simple=False), new.get_toc(simple=False)),
        ("page_labels", old.get_page_labels(), new.get_page_labels()),
    ):
        meta[field] = {"match": before == after, "original_sha256": _fingerprint(before),
                       "candidate_sha256": _fingerprint(after)}
        if before != after:
            meta["failures"].append(f"{field} changed.")
    try:
        source_offset, _, source_raw, source_effective = _trailer(original, old)
        new_offset, recent, candidate_raw, candidate_effective = _trailer(patched, new)
        previous = recent.get(b"/Prev")
        previous_offset = int(previous) if previous and previous.isdigit() else None
        meta["trailer"] = {
            "original_actual_fields": source_raw, "original_effective_fields": source_effective,
            "candidate_actual_fields": candidate_raw, "candidate_effective_fields": candidate_effective,
            "original_startxref": source_offset, "candidate_startxref": new_offset,
            "candidate_previous_xref": previous_offset,
        }
        if candidate_effective != source_effective or candidate_raw != source_effective:
            meta["failures"].append("Latest physical trailer or effective Info, ID, Root or Encrypt changed.")
        linked = previous_offset == source_offset and new_offset >= len(original)
        checks[OBJECTS]["direct_incremental_revision"] = linked
        if not linked:
            checks[OBJECTS]["failures"].append("Latest xref is not a single appended revision linked to the original xref.")
    except (IndexError, KeyError, ValueError, TypeError) as exc:
        meta["failures"].append(f"Cannot establish latest physical trailer references: {exc}")
        checks[OBJECTS]["failures"].append("Incremental xref lineage could not be measured.")


def _compare_original_objects(old, new, page_xrefs, details):
    changes, hashed = [], 0
    for xref in range(1, old.xref_length()):
        before = old.xref_object(xref)
        after = new.xref_object(xref) if xref < new.xref_length() else None
        if xref in page_xrefs and after:
            keys_before = _page_fields(old, xref)
            keys_after = _page_fields(new, xref)
            allowed = {"Resources", "Contents"}
            matching = ({k: v for k, v in keys_before.items() if k not in allowed}
                        == {k: v for k, v in keys_after.items() if k not in allowed})
        else:
            matching = before == after
        if matching and old.xref_is_stream(xref):
            matching = new.xref_is_stream(xref) and old.xref_stream_raw(xref) == new.xref_stream_raw(xref)
            hashed += 1
        if not matching:
            changes.append(xref)
    details.update(original_xrefs=old.xref_length() - 1, original_raw_streams_compared=hashed,
                   changed_original_xrefs=changes)
    if changes:
        details["failures"].append(f"{len(changes)} original indirect objects changed outside the allowed page fields.")


def _compare_page_text(before, after, rois, checks):
    number = before.number + 1
    before_chars, _, overlaps = _glyph_rows(before, rois, source=True)
    after_chars, added, _ = _glyph_rows(after, rois)
    glyphs = {"page": number, "original_glyph_count": len(before_chars),
              "candidate_preserved_glyph_count": len(after_chars), "figure_glyph_count": len(added),
              "original_glyphs_intersecting_roi": overlaps,
              "original_trace_sha256": _fingerprint(before_chars),
              "candidate_preserved_trace_sha256": _fingerprint(after_chars)}
    checks[GLYPHS]["pages"].append(glyphs)
    if before_chars != after_chars or overlaps:
        checks[GLYPHS]["failures"].append(f"Page {number}: original glyph trace differs or overlaps a proposed ROI.")
    old_geometry, new_geometry = _page_geometry(before), _page_geometry(after)
    old_layout, new_layout = _layout_rows(before, rois, True), _layout_rows(after, rois)
    checks[LAYOUT]["pages"].append({
        "page": number, "original_page_geometry": old_geometry, "candidate_page_geometry": new_geometry,
        "original_layout_glyphs": sum(old_layout.values()), "candidate_original_layout_glyphs": sum(new_layout.values()),
        "original_layout_sha256": _fingerprint(old_layout), "candidate_original_layout_sha256": _fingerprint(new_layout),
    })
    if old_geometry != new_geometry or old_layout != new_layout:
        checks[LAYOUT]["failures"].append(f"Page {number}: page boxes or original extracted text layout changed.")


def _compare_page_interactivity(before, after, details):
    old_links, new_links = before.get_links(), after.get_links()
    old_annots, new_annots = _annotation_rows(before), _annotation_rows(after)
    details["pages"].append({
        "page": before.number + 1, "original_links": len(old_links), "original_annotations": len(old_annots),
        "original_links_sha256": _fingerprint(old_links), "candidate_links_sha256": _fingerprint(new_links),
        "original_annotations_sha256": _fingerprint(old_annots), "candidate_annotations_sha256": _fingerprint(new_annots),
    })
    if old_links != new_links or old_annots != new_annots:
        details["failures"].append(f"Page {before.number + 1}: links or annotations changed.")


def _check_page_forms(before, after, entries, invocations, figures, details, found):
    original_res = _resolved_dictionary(before.parent, inherited_key(before.parent, before.xref, "Resources"))
    bundle = _resolved_dictionary(after.parent, inherited_key(after.parent, after.xref, "Resources"))
    old_forms = _xobjects(before.parent, original_res)
    new_forms = _xobjects(after.parent, bundle)
    added = {key: value for key, value in new_forms.items() if key not in old_forms}
    names = [name for _, name in invocations]
    if len(entries) != len(invocations) or Counter(names) != Counter(added.keys()):
        details["failures"].append(f"Page {before.number + 1}: added Form calls do not match the planned placements.")
    for placement, (_, name) in zip(entries, invocations):
        form = added.get(name)
        if isinstance(form, tuple):
            found[placement.figure_id] = _verify_form(after, figures[placement.figure][0], placement, form[0])


def _compare_page_pixels(before, after, entries, dpi, out, protected, checks, visible_counts, images):
    base, old_origin = _render(before, dpi)
    candidate, new_origin = _render(after, dpi)
    number = before.number + 1
    checked = {"page": number, "dpi": dpi, "original_dimensions_px": base.size,
               "candidate_dimensions_px": candidate.size, "rois": []}
    checks[PIXELS]["pages"].append(checked)
    if base.size != candidate.size or old_origin != new_origin:
        checks[PIXELS]["failures"].append(f"Page {number} at {dpi} DPI: raster frame or origin changed.")
        return
    # A long manuscript usually has only a handful of altered pages. Still
    # compare every pixel at each resolution, but avoid several full-size PIL
    # allocations on unchanged pages without any masked region.
    if not entries and base == candidate:
        checked.update(outside_changed_pixels=0, outside_max_channel_diff=0,
                       outside_diff_bbox_px=None,
                       outside_diff_sha256=sha256(bytes(base.width * base.height)).hexdigest())
        return
    outside = _delta(base, candidate)
    for placement in entries:
        box = _inside_box(placement.roi, dpi, old_origin, base.size)
        if box[2] <= box[0] or box[3] <= box[1]:
            continue
        extrema = base.crop(box).getextrema()
        uniform = all(lo == hi for lo, hi in extrema)
        white = all(lo == 255 for lo, _ in extrema)
        annotation_overlap = annotation_overlaps(before, placement.roi)
        changed = _nonzero(outside.crop(box))
        observation = {"figure_id": placement.figure_id, "box_px": box,
                       "original_visually_uniform": uniform, "original_pure_white": white,
                       "original_annotation_overlap": annotation_overlap,
                       "original_blank": white and not annotation_overlap, "changed_pixels": changed}
        visible_counts.setdefault(placement.figure_id, {})[str(dpi)] = observation
        checked["rois"].append(observation)
        outside.paste(0, box)
    count = _nonzero(outside)
    checked.update(outside_changed_pixels=count, outside_max_channel_diff=outside.getextrema()[1],
                   outside_diff_bbox_px=outside.getbbox(), outside_diff_sha256=sha256(outside.tobytes()).hexdigest())
    if count:
        checks[PIXELS]["failures"].append(f"Page {number} at {dpi} DPI: {count} changed pixels outside ROIs.")
        path = out / f"page-{number:03d}-{dpi}dpi-outside-diff.png"
        _ensure_output_path(path, protected)
        outside.point(lambda value: 255 if value else 0).save(path)
        images.append(_evidence(path, f"Changed pixels outside ROIs on page {number} at {dpi} DPI."))
