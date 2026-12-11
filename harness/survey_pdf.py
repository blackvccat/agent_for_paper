"""Find caption-led blank rectangles on unmodified PDF pages."""
from __future__ import annotations

import hashlib
from io import BytesIO
import json
import math
import os
from pathlib import Path
import re
import sys
from tempfile import NamedTemporaryFile

import fitz
from PIL import Image, ImageDraw, __version__ as pillow_version


CAPTION = re.compile(r"^\s*(?:Figure|Fig\.)\s+(\d+)\s*[:：]\s*(.*)$", re.I)
EXPERIMENT = re.compile(
    r"\b(experiment|results?|performance|accuracy|ablation|comparison|"
    r"benchmark|distribution|convergence|sensitivity|runtime)\b", re.I
)
METHOD = re.compile(
    r"\b(method|framework|architecture|pipeline|workflow|schematic|"
    r"mechanism|illustration|overview|procedure|algorithm)\b", re.I
)


def probe_tools():
    """Run a local smoke check of the actual vector and preview tool chain."""
    import matplotlib
    from matplotlib.mathtext import MathTextParser

    if sys.version_info < (3, 9):
        raise RuntimeError("Python 3.9 or later is required")
    svg = b'<svg xmlns="http://www.w3.org/2000/svg" width="36pt" height="24pt"><path d="M1 1 L20 20" stroke="black"/></svg>'
    with fitz.open("svg", svg) as vector:
        with fitz.open("pdf", vector.convert_to_pdf()) as document:
            page = document[0]
            if page.rect != fitz.Rect(0, 0, 36, 24) or not page.get_drawings():
                raise RuntimeError("PyMuPDF SVG vector conversion failed")
            with Image.open(BytesIO(page.get_pixmap().tobytes("png"))) as image:
                image.verify()
    if not MathTextParser("path").parse("$x_1$").glyphs:
        raise RuntimeError("matplotlib mathtext vector glyph probe failed")
    return {
        "python": ".".join(map(str, sys.version_info[:3])),
        "pymupdf": fitz.VersionBind,
        "pillow": pillow_version,
        "matplotlib": matplotlib.__version__,
        "status": "pass",
    }


def _page_lines(page):
    blocks = page.get_text("dict", flags=fitz.TEXTFLAGS_DICT & ~fitz.TEXT_PRESERVE_IMAGES)["blocks"]
    lines = []
    for block_id, block in enumerate(blocks):
        for line in block.get("lines", []):
            text = "".join(span["text"] for span in line["spans"]).strip()
            if text:
                lines.append({
                    "text": text,
                    "bbox": fitz.Rect(line["bbox"]) * page.rotation_matrix,
                    "block": block_id,
                    "size": max(span["size"] for span in line["spans"]),
                })
    return lines


def _captions(lines):
    captions = []
    consumed = set()
    for index, line in enumerate(lines):
        match = CAPTION.match(line["text"])
        if not match:
            continue
        bounds = fitz.Rect(line["bbox"])
        accession = [line["text"]]
        members = [index]
        for next_index in range(index + 1, len(lines)):
            following = lines[next_index]
            rect = following["bbox"]
            if (
                following["block"] != line["block"]
                or CAPTION.match(following["text"])
                or rect.y0 < bounds.y0
                or rect.y0 - bounds.y1 > 0.7 * line["size"]
                or abs(following["size"] - line["size"]) > 0.5
                or rect.x1 < bounds.x0 - line["size"]
                or rect.x0 > bounds.x1 + line["size"]
            ):
                break
            bounds |= rect
            accession.append(following["text"])
            members.append(next_index)
        consumed.update(members)
        captions.append((int(match.group(1)), " ".join(accession), bounds, members))
    return captions, consumed


def _line_samples(lines, width):
    return [line["bbox"] for line in lines if line["bbox"].width >= width * 0.13]


def _layout(page_rect, local_prose, peer_prose):
    width = page_rect.width
    middle = width / 2
    local = _line_samples(local_prose, width)
    peer = _line_samples(peer_prose, width)

    def sides(samples):
        left = [r for r in samples if r.x1 < middle + 8 and r.x0 < width * 0.30]
        right = [r for r in samples if r.x0 >= middle - 8 and r.x1 > width * 0.70]
        return left, right

    left, right = sides(local)
    all_left, all_right = sides(peer)
    local_wide = [r for r in local if r.x0 < middle - 20 and r.x1 > middle + 20]
    # Some two-column pages start with a title or abstract across both columns.
    if (len(left) >= 2 and len(right) >= 2) or (
        len(all_left) >= 3 and len(all_right) >= 3 and len(local_wide) < 3
    ):
        left = left + all_left
        right = right + all_right
        x0 = min(rect.x0 for rect in left)
        x3 = max(rect.x1 for rect in right)
        x1 = max(rect.x1 for rect in left)
        x2 = min(rect.x0 for rect in right)
        if x2 - x1 >= 5:
            # Mirroring the measured column starts recovers the column edge
            # even when the longest line stops short of the margin.
            left_width = max(x1 - x0, x3 - x2)
            x1 = min(x0 + left_width, x2 - 5)
            x3 = max(x3, min(x2 + left_width, width - x0))
            return {"left_column": (x0, x1), "right_column": (x2, x3), "full_width": (x0, x3)}
    useful = [r for r in local + peer if r.width >= width * 0.42]
    left_edge = min((r.x0 for r in useful), default=width * 0.08)
    right_edge = max((r.x1 for r in useful), default=width * 0.92)
    if left_edge < width * 0.30:
        right_edge = max(right_edge, min(width - left_edge, width * 0.97))
    return {"full_width": (max(0, left_edge), min(width, right_edge))}


def _occupied(page, lines, ignore_white_redactions=False):
    obstacles = [line["bbox"] for line in lines]
    page_area = page.rect.width * page.rect.height
    for drawing in page.get_drawings():
        rect = fitz.Rect(drawing["rect"]) * page.rotation_matrix
        fill = drawing.get("fill")
        stroke = drawing.get("color")
        white_fill = bool(fill and min(fill) >= 0.99)
        white_or_no_stroke = stroke is None or (bool(stroke) and min(stroke) >= 0.99)
        if drawing["type"] == "f" and white_fill and rect.width * rect.height >= page_area * 0.97:
            continue
        if ignore_white_redactions and drawing["type"] in {"f", "fs"} and white_fill and white_or_no_stroke:
            continue
        # Hairlines still occupy space.
        stroke_half = max(0.25, (drawing.get("width") or 0) / 2)
        rect += (-stroke_half, -stroke_half, stroke_half, stroke_half)
        obstacles.append(rect)
    obstacles.extend(fitz.Rect(info["bbox"]) * page.rotation_matrix for info in page.get_image_info())
    obstacles.extend(link["from"] for link in page.get_links() if "from" in link)
    obstacles.extend(annot.rect * page.rotation_matrix for annot in page.annots() or ())
    obstacles.extend(widget.rect * page.rotation_matrix for widget in page.widgets() or ())
    return obstacles


def _blank_above(bounds, lane, obstacles, page_rect, padding):
    x0, x1 = lane
    bottom = bounds.y0 - padding
    top = page_rect.height * 0.045
    for rect in obstacles:
        if rect.x0 < x1 and rect.x1 > x0 and rect.y0 < bottom:
            top = max(top, rect.y1 + padding)
    if bottom - top < 18 or x1 - x0 < 18:
        return None
    return fitz.Rect(x0, top, x1, bottom)


def _visible_blank(page, rect, dpi=144):
    # Test only pixels fully inside the candidate. This avoids neighbouring
    # antialiasing being interpreted as content inside a fractional edge.
    scale = dpi / 72
    left = math.ceil(rect.x0 * scale)
    top = math.ceil(rect.y0 * scale)
    right = math.floor(rect.x1 * scale)
    bottom = math.floor(rect.y1 * scale)
    clip = fitz.Rect(left / scale, top / scale, right / scale, bottom / scale)
    image = page.get_pixmap(
        matrix=fitz.Matrix(scale, scale), colorspace=fitz.csRGB, clip=clip
    )
    return min(image.samples, default=0) == 255


def _choose_roi(page, caption, layout, obstacles, padding):
    full = _blank_above(caption, layout["full_width"], obstacles, page.rect, padding)
    if "left_column" not in layout:
        candidates = [("full_width", full)]
    else:
        left_end = layout["left_column"][1]
        right_start = layout["right_column"][0]
        midpoint = (left_end + right_start) / 2
        center = (caption.x0 + caption.x1) / 2
        spans = caption.x0 < left_end and caption.x1 > right_start
        close_to_gutter = abs(center - midpoint) < page.rect.width * 0.075
        side = "left_column" if center <= midpoint else "right_column"
        column = _blank_above(caption, layout[side], obstacles, page.rect, padding)
        if spans or close_to_gutter:
            candidates = [("full_width", full)]
        else:
            candidates = [(side, column)]
    for lane, roi in candidates:
        if roi is not None and _visible_blank(page, roi):
            return lane, roi, None
    return None, None, "No verified blank rectangle above the original caption at the inferred column width"


def _reading_key(layout, rect):
    if "left_column" not in layout:
        return rect.y0, rect.x0
    midpoint = (layout["left_column"][1] + layout["right_column"][0]) / 2
    if rect.x0 < midpoint < rect.x1:
        return 1, rect.y0
    return (0 if rect.x1 <= midpoint else 2), rect.y0


def _coords(rect):
    return [round(value, 4) for value in rect]


def _write(path, payload):
    with NamedTemporaryFile(dir=path.parent, prefix=".survey-", delete=False) as handle:
        temporary = Path(handle.name)
        try:
            handle.write(payload)
            handle.close()
            os.replace(temporary, path)
        finally:
            temporary.unlink(missing_ok=True)


def _preview(page, results, destination):
    scale = 1.5
    pixmap = page.get_pixmap(matrix=fitz.Matrix(scale, scale), alpha=False)
    image = Image.frombytes("RGB", (pixmap.width, pixmap.height), pixmap.samples)
    overlay = Image.new("RGBA", image.size)
    draw = ImageDraw.Draw(overlay)
    for item in results:
        draw.rectangle(tuple(x * scale for x in item["caption_bbox_pt"]), outline="#a05318", width=2)
        roi = item["roi"]
        if roi:
            box = tuple(x * scale for x in roi["rect_pt"])
            draw.rectangle(box, fill=(62, 146, 125, 35), outline="#188569", width=2)
            draw.text((box[0] + 4, box[1] + 4), item["figure_id"], fill="#123d32")
    png = BytesIO()
    Image.alpha_composite(image.convert("RGBA"), overlay).convert("RGB").save(png, format="PNG")
    _write(destination, png.getvalue())


def survey_pdf(source, out_dir, padding_pt=2.0, tools=None):
    """Write survey.json and previews using visible-page top-left pt coordinates."""
    source = Path(source).resolve(strict=True)
    out_dir = Path(out_dir)
    if not math.isfinite(padding_pt) or padding_pt < 0:
        raise ValueError("padding_pt must be finite and nonnegative")
    source_sha256 = hashlib.sha256(source.read_bytes()).hexdigest()
    report = {
        "source": str(source),
        "source_sha256": source_sha256,
        "coordinates": "1-based page index; visible-page upper-left origin; pt",
        "label_pattern": "Figure N: or Fig. N:",
        "padding_pt": padding_pt,
        "tools": probe_tools() if tools is None else tools,
        "figures": [],
    }
    with fitz.open(source) as document:
        if not document.is_pdf or document.needs_pass or document.page_count == 0:
            raise ValueError("An unlocked, readable PDF with at least one page is required")
        report["page_count"] = document.page_count
        names = ["survey.json"] + [
            f"survey-page-{i:03d}.png" for i in range(1, document.page_count + 1)
        ]
        for name in names:
            output = out_dir / name
            if output.resolve() == source or (output.exists() and output.samefile(source)):
                raise ValueError("Survey output aliases the original PDF")
        pages = []
        for page in document:
            lines = _page_lines(page)
            captions, consumed = _captions(lines)
            prose = [line for i, line in enumerate(lines) if i not in consumed]
            pages.append((lines, captions, prose, page.rect.width))
        layouts = []
        for page, (_, _, prose, width) in zip(document, pages):
            peer_prose = [line for _, _, body, w in pages if abs(w - width) <= 0.1 for line in body]
            layouts.append(_layout(page.rect, prose, peer_prose))
        out_dir.mkdir(parents=True, exist_ok=True)
        for page, (lines, captions, prose, _), layout in zip(document, pages, layouts):
            if not captions:
                continue
            obstacles = _occupied(page, lines)
            redaction_obstacles = None
            page_results = []
            for number, caption, bounds, _ in sorted(captions, key=lambda entry: _reading_key(layout, entry[2])):
                column, rect, issue = _choose_roi(page, bounds, layout, obstacles, padding_pt)
                candidate_col, candidate_rect = None, None
                if rect is None:
                    if redaction_obstacles is None:
                        redaction_obstacles = _occupied(page, lines, ignore_white_redactions=True)
                    candidate_col, candidate_rect, _ = _choose_roi(page, bounds, layout, redaction_obstacles, padding_pt)
                refs = []
                matcher = re.compile(r"\b(?:Figures?|Figs?\.)\s+" + str(number) + r"(?!\d|\.\d)", re.I)
                caption_key = (page.number + 1, _reading_key(layout, bounds))
                for index, ((_, _, body, _), reference_layout) in enumerate(zip(pages, layouts), 1):
                    body = sorted(body, key=lambda line: _reading_key(reference_layout, line["bbox"]))
                    for line_index, line in enumerate(body):
                        if matcher.search(line["text"]):
                            line_key = (index, _reading_key(reference_layout, line["bbox"]))
                            position = "before" if line_key < caption_key else "after"
                            text = " ".join(entry["text"] for entry in body[max(0, line_index - 1):line_index + 2])
                            refs.append({"page": index, "position": position, "text": text, "bbox_pt": _coords(line["bbox"])})
                hint = "method_derivable" if METHOD.search(caption) and not EXPERIMENT.search(caption) else "blocked_missing_data"
                item = {
                    "figure_id": f"Figure {number}",
                    "page": page.number + 1,
                    "caption": caption,
                    "caption_bbox_pt": _coords(bounds),
                    "column_type": column,
                    "roi": None,
                    "slot_status": "verified_blank" if rect is not None else "requires_slot_review",
                    "reference_context": refs,
                    "caption_neighbors": {
                        "above": [line["text"] for line in prose if line["bbox"].y1 <= bounds.y0][-2:],
                        "below": [line["text"] for line in prose if line["bbox"].y0 >= bounds.y1][:2],
                    },
                    "triage_hint": hint,
                    "triage_requires_context_and_data_review": True,
                }
                if rect is not None:
                    values = _coords(rect)
                    item["roi"] = {
                        "rect_pt": values, "x0": values[0], "y0": values[1], "x1": values[2], "y1": values[3],
                        "width_pt": round(values[2] - values[0], 4), "height_pt": round(values[3] - values[1], 4),
                    }
                else:
                    item["slot_issue"] = issue
                    if candidate_rect is not None:
                        cvals = _coords(candidate_rect)
                        item["redaction_candidate_roi"] = {
                            "column_type": candidate_col,
                            "rect_pt": cvals, "x0": cvals[0], "y0": cvals[1], "x1": cvals[2], "y1": cvals[3],
                            "width_pt": round(cvals[2] - cvals[0], 4), "height_pt": round(cvals[3] - cvals[1], 4),
                            "note": "Visually pure-white (255) region covered by a white redaction rectangle; confirm visually before locking ROI.",
                        }
                page_results.append(item)
                report["figures"].append(item)
            for i, first in enumerate(page_results):
                for second in page_results[i + 1:]:
                    if first["roi"] and second["roi"] and fitz.Rect(first["roi"]["rect_pt"]).intersects(fitz.Rect(second["roi"]["rect_pt"])):
                        first["slot_status"] = second["slot_status"] = "requires_slot_review"
                        first["slot_issue"] = second["slot_issue"] = "Proposed rectangles overlap"
            preview_name = f"survey-page-{page.number + 1:03d}.png"
            _preview(page, page_results, out_dir / preview_name)
            for item in page_results:
                item["preview"] = preview_name
    seen = {}
    for figure in report["figures"]:
        seen.setdefault(figure["figure_id"], []).append(figure)
    for group in seen.values():
        if len(group) > 1:
            for figure in group:
                figure["slot_status"] = "requires_slot_review"
                figure["slot_issue"] = "Repeated figure number needs unique identification before placement"
    if hashlib.sha256(source.read_bytes()).hexdigest() != source_sha256:
        raise ValueError("Input PDF changed during survey")
    payload = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
    _write(out_dir / "survey.json", payload.encode("utf-8"))
    return report
