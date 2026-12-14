"""Find caption-led blank rectangles on unmodified PDF pages."""
from __future__ import annotations

from collections import Counter, defaultdict
from functools import lru_cache
import hashlib
from io import BytesIO
import json
import math
import os
from pathlib import Path
import re
import sys
from tempfile import NamedTemporaryFile
import unicodedata

import fitz
from PIL import Image, ImageDraw, __version__ as pillow_version

from .pdf_patcher import annotation_rects, visible_rotation


NUMBER = r"[A-Z]?\d+(?:[.-]\d+)*"
CAPTION = re.compile(
    rf"^\s*(?P<prefix>Figure|Fig\.?|图|圖)\s*(?P<number>{NUMBER})"
    r"(?:\s*(?:[:。]|[.](?!\d)|[—–])\s*|\s+-\s+|(?P<space>\s+)|$)(?P<title>.*)$", re.I
)
REFERENCE = re.compile(rf"(?:\b(?:Figures?|Figs?\.?)|[图圖])\s*({NUMBER})(?!\d)", re.I)
PROSE_START = re.compile(
    r"^(?:所示|中|可[见知]|为|是|显示|表明|说明|展示|给出|描述|示出|列出|和图|与图|的|[，,。]|"
    r"比较了|对比了|采用|使用|提出了|揭示了|分别|可以|反映了|呈现了)"
)
EXPERIMENT = re.compile(
    r"\b(experiment|results?|performance|accuracy|ablation|comparison|"
    r"benchmark|distribution|convergence|sensitivity|runtime)\b|"
    r"实验|结果|性能|精度|准确率|消融|对比|比较|基准|分布|收敛|敏感性|运行时间", re.I
)
METHOD = re.compile(
    r"\b(method|framework|architecture|pipeline|workflow|schematic|"
    r"mechanism|illustration|overview|procedure|algorithm)\b|方法|框架|架构|结构|流程|示意|机理|机制|概览|算法", re.I
)


def _label(text):
    match = CAPTION.match(unicodedata.normalize("NFKC", text))
    if not match:
        return None
    if match["space"] and (match["prefix"] not in {"图", "圖"} or PROSE_START.match(match["title"])):
        return None
    return _number(match["number"])


def _number(text):
    return (text.lstrip("0") or "0") if text.isdecimal() else text.upper()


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
    rotation = visible_rotation(page)
    lines = []
    for block_id, block in enumerate(blocks):
        for line in block.get("lines", []):
            spans = line["spans"]
            if any(span["text"].strip() for span in spans):
                # Invisible OCR or suppressed author text is not caption
                # evidence, but its complete bounds remain protected below.
                visible = [span for span in spans if span.get("alpha", 255) > 0
                           and span.get("char_flags", 16) & (16 | 32)]
                lines.append({
                    "text": "".join(span["text"] for span in visible).strip(),
                    "bbox": fitz.Rect(line["bbox"]) * rotation,
                    "block": block_id,
                    "size": max(span["size"] for span in visible or spans),
                })
    return lines


def _captions(lines):
    captions = []
    consumed = set()
    labels = [_label(line["text"]) for line in lines]
    for index, line in enumerate(lines):
        if not labels[index]:
            continue
        bounds = fitz.Rect(line["bbox"])
        accession = [line["text"]]
        members = [index]
        for next_index in range(index + 1, len(lines)):
            following = lines[next_index]
            rect = following["bbox"]
            if (
                following["block"] != line["block"]
                or not following["text"]
                or labels[next_index]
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
        captions.append((labels[index], " ".join(accession), bounds, members))
    return captions, consumed


def _line_samples(lines, width):
    middle = width / 2
    samples = [line["bbox"] for line in lines if line["bbox"].width >= width * 0.13]
    return (
        [r for r in samples if r.x1 < middle + 8 and r.x0 < width * 0.30],
        [r for r in samples if r.x0 >= middle - 8 and r.x1 > width * 0.70],
        [r for r in samples if r.width >= width * 0.42],
        sum(r.x0 < middle - 20 and r.x1 > middle + 20 for r in samples),
    )


def _layout(width, local_prose, peer_samples):
    left, right, _, local_wide = _line_samples(local_prose, width)
    all_left, all_right, useful = peer_samples
    # Some two-column pages start with a title or abstract across both columns.
    if (len(left) >= 2 and len(right) >= 2) or (
        len(all_left) >= 3 and len(all_right) >= 3 and local_wide < 3
    ):
        x0 = max(0, min(rect.x0 for rect in all_left))
        x3 = min(width, max(rect.x1 for rect in all_right))
        x1 = max(rect.x1 for rect in all_left)
        x2 = min(rect.x0 for rect in all_right)
        if x2 - x1 >= 5:
            # Mirroring the measured column starts recovers the column edge
            # even when the longest line stops short of the margin.
            left_width = max(x1 - x0, x3 - x2)
            x1 = min(x0 + left_width, x2 - 5)
            x3 = max(x3, min(x2 + left_width, width - x0))
            return {"left_column": (x0, x1), "right_column": (x2, x3), "full_width": (x0, x3)}
    left_edge = min((r.x0 for r in useful), default=width * 0.08)
    right_edge = max((r.x1 for r in useful), default=width * 0.92)
    if left_edge < width * 0.30:
        right_edge = max(right_edge, min(width - left_edge, width * 0.97))
    return {"full_width": (max(0, left_edge), min(width, right_edge))}


def _occupied(page, lines, ignore_white_redactions=False):
    obstacles = [line["bbox"] for line in lines]
    rotation = visible_rotation(page)
    page_area = page.rect.width * page.rect.height
    for drawing in page.get_drawings():
        rect = fitz.Rect(drawing["rect"]) * rotation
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
    obstacles.extend(fitz.Rect(info["bbox"]) * rotation for info in page.get_image_info())
    obstacles.extend(link["from"] for link in page.get_links() if "from" in link)
    obstacles.extend(annotation_rects(page))
    obstacles.extend(annot.rect * rotation for annot in page.annots() or ())
    obstacles.extend(widget.rect * rotation for widget in page.widgets() or ())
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
    raster = Image.frombytes("RGB", (image.width, image.height), image.samples)
    return all(low == 255 for low, _ in raster.getextrema())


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
        if roi is not None and all(_visible_blank(page, roi, dpi) for dpi in (144, 300)):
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


def _layouts(pages):
    # All local lines also occur in the corresponding peer set. Retain only
    # its extreme edges and the count thresholds needed by the layout rule.
    @lru_cache(maxsize=None)
    def peer_samples(width):
        lines = (line for _, _, body, w in pages if abs(w - width) <= 0.1 for line in body)
        groups = _line_samples(lines, width)
        return tuple(group if len(group) <= 3 else [
            min(group, key=lambda r: r.x0), max(group, key=lambda r: r.x1), group[0]
        ] for group in groups[:3])

    return [_layout(width, prose, peer_samples(width)) for _, _, prose, width in pages]


def _reference_index(pages, layouts):
    """Sort and scan each prose line once, keeping nearby text in its own column."""
    references = defaultdict(list)
    for index, ((_, _, body, _), layout) in enumerate(zip(pages, layouts), 1):
        body.sort(key=lambda line: _reading_key(layout, line["bbox"]))
        for i, line in enumerate(body):
            text = unicodedata.normalize("NFKC", line["text"])
            numbers = {_number(m[1]) for m in REFERENCE.finditer(text)}
            if not numbers:
                continue
            key = _reading_key(layout, line["bbox"])
            context = " ".join(
                entry["text"] for entry in body[max(0, i - 1):i + 2]
                if "left_column" not in layout or _reading_key(layout, entry["bbox"])[0] == key[0]
            )
            for number in numbers:
                references[number].append(((index, key), {
                    "page": index, "text": context, "bbox_pt": _coords(line["bbox"]),
                }))
    return references


def _neighbors(prose, layout, bounds):
    key = _reading_key(layout, bounds)
    if "left_column" in layout and key[0] != 1:
        prose = [line for line in prose if _reading_key(layout, line["bbox"])[0] in (1, key[0])]
    prose = sorted(prose, key=lambda line: line["bbox"].y0)
    return {
        "above": [line["text"] for line in prose if line["bbox"].y1 <= bounds.y0][-2:],
        "below": [line["text"] for line in prose if line["bbox"].y0 >= bounds.y1][:2],
    }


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
        roi = item["roi"] or item.get("review_candidate_roi")
        if roi:
            box = tuple(x * scale for x in roi["rect_pt"])
            color = (62, 146, 125) if item["roi"] else (195, 74, 42)
            draw.rectangle(box, fill=(*color, 35), outline=color, width=2)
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
        "label_pattern": "Figure, Fig., 图 or 圖 with numeric, chapter or supplementary labels",
        "textless_pages": [],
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
            if not any(line["text"] for line in lines):
                report["textless_pages"].append(page.number + 1)
            captions, consumed = _captions(lines)
            prose = [line for i, line in enumerate(lines) if line["text"] and i not in consumed]
            pages.append((lines, captions, prose, page.rect.width))
        layouts = _layouts(pages)
        references = _reference_index(pages, layouts)
        counts = Counter(number for _, captions, _, _ in pages for number, *_ in captions)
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
                caption_key = (page.number + 1, _reading_key(layout, bounds))
                refs = [dict(entry, position="before" if key < caption_key else "after")
                        for key, entry in references.get(number, ())]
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
                    "caption_neighbors": _neighbors(prose, layout, bounds),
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
                if counts[number] > 1:
                    item["slot_status"] = "requires_slot_review"
                    item["slot_issue"] = "Repeated figure number needs unique identification before placement"
                page_results.append(item)
                report["figures"].append(item)
            for i, first in enumerate(page_results):
                for second in page_results[i + 1:]:
                    if first["roi"] and second["roi"] and fitz.Rect(first["roi"]["rect_pt"]).intersects(fitz.Rect(second["roi"]["rect_pt"])):
                        first["slot_status"] = second["slot_status"] = "requires_slot_review"
                        first["slot_issue"] = second["slot_issue"] = "Proposed rectangles overlap"
            for item in page_results:
                if item["slot_status"] != "verified_blank" and item["roi"]:
                    item["review_candidate_roi"], item["roi"] = item["roi"], None
            preview_name = f"survey-page-{page.number + 1:03d}.png"
            _preview(page, page_results, out_dir / preview_name)
            for item in page_results:
                item["preview"] = preview_name
    if hashlib.sha256(source.read_bytes()).hexdigest() != source_sha256:
        raise ValueError("Input PDF changed during survey")
    payload = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
    _write(out_dir / "survey.json", payload.encode("utf-8"))
    return report
