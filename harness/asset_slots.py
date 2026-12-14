"""Inventory all visual elements. Prepare only optional built-in conceptual artwork."""

from __future__ import annotations

from collections import deque
from hashlib import sha256
import json
import math
import os
from pathlib import Path
import re
from tempfile import NamedTemporaryFile

from PIL import Image

from .asset_policy import CONCEPTS, bound_assets, scene_slots
from .review_contracts import nodes, read
from .themes import load_theme


def _protect_inputs(output, scene_path, spec):
    """Keep manifests away from the scene, its artwork and original evidence."""
    if not output.exists():
        return
    paths = [scene_path]
    for obj in nodes(spec).values():
        raw = obj.get("path", obj.get("src"))
        if obj["type"] == "image" and isinstance(raw, str):
            paths.append(scene_path.parent / raw)
    for field in ("mechanism", "blueprint"):
        ref = spec.get("scientific_contract", {}).get(field)
        if ref:
            path = scene_path.parent / ref["path"]
            paths.append(path)
            if field == "mechanism" and path.is_file():
                paths.extend(path.parent / src["path"] for src in read(path).get("sources", []))
    if any(p.exists() and output.samefile(p) for p in paths):
        raise ValueError("Manifest output aliases a scene, asset or evidence input")


def plan_beautification(scene_path, out_path):
    """Inventory the complete baseline, leaving every design decision pending."""
    from .review_contracts import inventory_nodes, reference

    scene_path = Path(scene_path).resolve(strict=True)
    output = Path(out_path).resolve()
    spec = json.loads(scene_path.read_text(encoding="utf-8"))
    _protect_inputs(output, scene_path, spec)
    rows = [{"id": key, "type": obj["type"], "parent": obj.get("parent"),
             "bbox_pt": obj["bbox"], "action": "pending", "reason": "",
             "semantic_purpose": "", "candidate_additions": []}
            for key, obj in inventory_nodes(spec).items()]
    result = {"schema_version": 1, "status": "pending", "baseline_scene": reference(scene_path),
              "inventory": rows, "instructions": "Resolve every retain/redraw/remove decision; add explicit rows for new semantic elements. Pending items cannot pass review. Native labels and equations remain editable vectors."}
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return result


def compare_beautification(before_path, after_path, output_path):
    """An unscaled side-by-side QA sheet; source images are never changed."""
    from PIL import ImageDraw
    from .review_contracts import reference

    before_path, after_path = (Path(p).resolve(strict=True) for p in (before_path, after_path))
    output_path = Path(output_path).resolve()
    if output_path in {before_path, after_path} or (output_path.exists() and any(output_path.samefile(p) for p in (before_path, after_path))):
        raise ValueError("Comparison output aliases an input preview")
    with Image.open(before_path) as raw_before, Image.open(after_path) as raw_after:
        before, after = raw_before.convert("RGB"), raw_after.convert("RGB")
        if before.size != after.size:
            raise ValueError("Before/after previews must have the same dimensions; do not rescale for comparison")
        w, h = before.size
        canvas = Image.new("RGB", (2*w + 24, h + 32), "white")
        canvas.paste(before, (0, 32))
        canvas.paste(after, (w + 24, 32))
        draw = ImageDraw.Draw(canvas)
        draw.text((8, 8), "BEFORE - same print scale", fill="#263441")
        draw.text((w + 32, 8), "AFTER - same print scale", fill="#263441")
        output_path.parent.mkdir(parents=True, exist_ok=True)
        canvas.save(output_path, format="PNG")
    return {"status": "pass", "before": reference(before_path), "after": reference(after_path),
            "comparison": reference(output_path), "dimensions_px": [2*w + 24, h + 32]}


def _finite_bbox(bbox):
    if not isinstance(bbox, (list, tuple)) or len(bbox) != 4:
        raise ValueError("bbox_pt must be [x0, y0, x1, y1]")
    vals = [float(v) for v in bbox]
    if any(not math.isfinite(v) for v in vals) or vals[2] <= vals[0] or vals[3] <= vals[1]:
        raise ValueError(f"Invalid bbox_pt: {bbox!r}")
    return tuple(vals)


def contain_rect(bbox_pt, img_w, img_h):
    """Compute centered aspect-ratio-preserving sub-rectangle inside bbox_pt."""
    x0, y0, x1, y1 = _finite_bbox(bbox_pt)
    if img_w <= 0 or img_h <= 0:
        raise ValueError("Image dimensions must be positive")
    box_w, box_h = x1 - x0, y1 - y0
    scale = min(box_w / img_w, box_h / img_h)
    fit_w, fit_h = img_w * scale, img_h * scale
    fx0 = x0 + (box_w - fit_w) / 2.0
    fy0 = y0 + (box_h - fit_h) / 2.0
    return (fx0, fy0, fx0 + fit_w, fy0 + fit_h)


def extract_asset_slots(scene_path, out_path=None):
    """Emit prompts only for positively authorized concepts, including nested slots."""
    source = Path(scene_path).resolve(strict=True)
    spec = json.loads(source.read_text(encoding="utf-8"))
    declared = scene_slots(spec)
    policy = bound_assets(spec, source, listing=bool(declared))
    theme_name = spec.get("theme", "acl_compact")
    theme = load_theme(theme_name)
    palette = {**theme["palette"], **spec.get("palette", {})}
    icon_style_cfg = theme.get("icon_style", {})
    default_style = icon_style_cfg.get(
        "style_prompt",
        "clean flat 2D academic editorial glyph, crisp uniform linework, matte low-saturation solid fills, restrained corners",
    )
    forbidden = icon_style_cfg.get(
        "forbidden",
        "NO gradients, NO 3D bevels, NO glossy highlights, NO drop shadows, NO bounding frame/card, NO cute cartoon mascots, STRICTLY ZERO text/letters/numbers/watermarks",
    )
    venue_label = icon_style_cfg.get("venue", theme.get("venue_family", theme_name))
    slots = []
    for obj in declared.values():
        meta = obj["asset_slot"]
        if meta["asset_kind"] not in CONCEPTS:
            if policy is None:
                raise ValueError("Source artwork needs a blueprint and mechanism evidence")
            continue
        x0, y0, x1, y1 = _finite_bbox(obj["bbox"])
        w_pt, h_pt = x1 - x0, y1 - y0
        ratio = round(w_pt / h_pt, 4)
        slot_palette = meta.get("palette") or [
            palette.get("accent", "#2C5E8A"),
            palette.get("ink", "#1F2D3D"),
            palette.get("outline", "#A8B5C2"),
            "#FFFFFF",
        ]
        if not isinstance(slot_palette, list) or not all(
            isinstance(c, str) and re.fullmatch(r"#[0-9A-Fa-f]{6}", c) for c in slot_palette
        ):
            raise ValueError("Concept palette must contain hex colors")
        style = meta.get("style", default_style)
        subject = str(meta["semantic_subject"]).strip()
        target_dpi = int(meta.get("target_dpi", 600))
        min_w_px = max(512, math.ceil(w_pt / 72.0 * target_dpi))
        min_h_px = max(512, math.ceil(h_pt / 72.0 * target_dpi))
        motif = "icon" if meta["asset_kind"] == "concept_icon" else "schematic"
        prompt = (
            f"Create a single isolated conceptual {motif} ({venue_label}) representing: {subject}. "
            f"Use symbolic geometry only. Exclude realistic imagery, measured values, axes and scientific claims. "
            f"Visual style: {style}. "
            f"Color palette strictly limited to matte flat solid fills from: {', '.join(slot_palette)}. "
            f"Composition: centered single geometric {motif} filling ~80% of the frame with clean margin, "
            f"aspect ratio approximately {w_pt:.1f}:{h_pt:.1f}, crisp legibility at {min(w_pt, h_pt):.1f}pt print size. "
            f"Hard constraints: PURE SOLID WHITE (#FFFFFF) background edge-to-edge; {forbidden}."
        )
        slots.append({
            "id": obj["id"],
            "asset_kind": meta["asset_kind"],
            "allow_generation": True,
            "provider": "builtin_image_gen",
            "parent": obj.get("parent"),
            "current_type": obj.get("type"),
            "fallback_primitive": meta.get("fallback_primitive", obj.get("type")),
            "bbox_pt": [round(x0, 3), round(y0, 3), round(x1, 3), round(y1, 3)],
            "size_pt": [round(w_pt, 3), round(h_pt, 3)],
            "aspect_ratio": ratio,
            "recommended_min_px": [min_w_px, min_h_px],
            "semantic_subject": subject,
            "venue_style": venue_label,
            "grayscale_required": bool(icon_style_cfg.get("grayscale_required", False)),
            "palette": slot_palette,
            "style": style,
            "prompt": prompt,
        })
    manifest = {
        "status": "pass",
        "schema_version": 2,
        "scene": str(source),
        "scene_sha256": sha256(source.read_bytes()).hexdigest(),
        "theme": theme_name,
        "slot_count": len(slots),
        "evidence_slots": policy["evidence_slots"] if policy else [],
        "slots": slots,
    }
    if out_path:
        dest = Path(out_path).resolve()
        _protect_inputs(dest, source, spec)
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return manifest


def _median_border_rgb(pixels, width, height):
    samples = []
    step_x = max(1, width // 64)
    step_y = max(1, height // 64)
    for x in range(0, width, step_x):
        samples.append(pixels[x, 0][:3])
        samples.append(pixels[x, height - 1][:3])
    for y in range(0, height, step_y):
        samples.append(pixels[0, y][:3])
        samples.append(pixels[width - 1, y][:3])
    samples.sort()
    rs = sorted(c[0] for c in samples)
    gs = sorted(c[1] for c in samples)
    bs = sorted(c[2] for c in samples)
    mid = len(samples) // 2
    return (rs[mid], gs[mid], bs[mid])


def _color_dist(rgb, ref):
    return max(abs(rgb[0] - ref[0]), abs(rgb[1] - ref[1]), abs(rgb[2] - ref[2]))


def _remove_border_background(rgba_img, bg_tolerance=28, feather=22):
    """Remove only border-connected background pixels, preserving interior whites."""
    width, height = rgba_img.size
    px = rgba_img.load()
    # Respect already-transparent inputs if border pixels are predominantly transparent
    border_alphas = []
    for x in range(0, width, max(1, width // 40)):
        border_alphas.extend((px[x, 0][3], px[x, height - 1][3]))
    for y in range(0, height, max(1, height // 40)):
        border_alphas.extend((px[0, y][3], px[width - 1, y][3]))
    if border_alphas and sum(a < 16 for a in border_alphas) / len(border_alphas) >= 0.75:
        return rgba_img, None, False

    bg_rgb = _median_border_rgb(px, width, height)
    visited = bytearray(width * height)
    bg_mask = bytearray(width * height)
    queue = deque()

    def try_seed(x, y):
        idx = y * width + x
        if visited[idx]:
            return
        r, g, b, a = px[x, y]
        if a < 16 or _color_dist((r, g, b), bg_rgb) <= bg_tolerance:
            visited[idx] = 1
            bg_mask[idx] = 1
            queue.append((x, y))

    for x in range(width):
        try_seed(x, 0)
        try_seed(x, height - 1)
    for y in range(height):
        try_seed(0, y)
        try_seed(width - 1, y)

    while queue:
        cx, cy = queue.popleft()
        for nx, ny in ((cx - 1, cy), (cx + 1, cy), (cx, cy - 1), (cx, cy + 1)):
            if 0 <= nx < width and 0 <= ny < height:
                idx = ny * width + nx
                if not visited[idx]:
                    r, g, b, a = px[nx, ny]
                    if a < 16 or _color_dist((r, g, b), bg_rgb) <= bg_tolerance:
                        visited[idx] = 1
                        bg_mask[idx] = 1
                        queue.append((nx, ny))

    # Zero alpha for confirmed background pixels
    for y in range(height):
        row = y * width
        for x in range(width):
            if bg_mask[row + x]:
                r, g, b, _ = px[x, y]
                px[x, y] = (r, g, b, 0)

    # Anti-aliased soft edge feathering + color defringing for 1-2px halo removal
    if feather > 0:
        band = bg_tolerance + feather
        boundary = []
        for y in range(height):
            row = y * width
            for x in range(width):
                if bg_mask[row + x]:
                    continue
                if any(
                    0 <= nx < width and 0 <= ny < height and bg_mask[ny * width + nx]
                    for nx, ny in ((x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1))
                ):
                    boundary.append((x, y))
        for x, y in boundary:
            r, g, b, a = px[x, y]
            dist = _color_dist((r, g, b), bg_rgb)
            if dist < band:
                ratio = max(0.0, min(1.0, (dist - bg_tolerance * 0.5) / max(1.0, band - bg_tolerance * 0.5)))
                new_a = round(a * ratio)
                if new_a <= 8:
                    px[x, y] = (r, g, b, 0)
                else:
                    # Un-mix background color from semi-transparent edge pixel (defringe)
                    inv = max(0.25, ratio)
                    nr = max(0, min(255, round((r - bg_rgb[0] * (1.0 - inv)) / inv)))
                    ng = max(0, min(255, round((g - bg_rgb[1] * (1.0 - inv)) / inv)))
                    nb = max(0, min(255, round((b - bg_rgb[2] * (1.0 - inv)) / inv)))
                    px[x, y] = (nr, ng, nb, new_a)

    return rgba_img, list(bg_rgb), True


def prepare_slot_asset(
    raw_image_path,
    output_png_path,
    bbox_pt,
    *,
    asset_kind=None,
    min_dpi=300.0,
    max_dpi=900.0,
    remove_bg=True,
    bg_tolerance=28,
    feather=24,
    pad_ratio=0.03,
    report_path=None,
):
    """Clean an explicitly identified concept. Never matte original evidence."""
    if not isinstance(asset_kind, str) or asset_kind not in CONCEPTS:
        raise ValueError("prepare-asset needs an explicit concept_icon or concept_schematic asset_kind")
    source = Path(raw_image_path).resolve(strict=True)
    dest = Path(output_png_path).absolute()
    if dest.resolve() == source or (dest.exists() and dest.samefile(source)):
        raise ValueError("Prepared asset output aliases the raw input image")
    if dest.suffix.lower() != ".png":
        raise ValueError("Prepared slot asset must be saved as a .png file")

    x0, y0, x1, y1 = _finite_bbox(bbox_pt)
    if not all(math.isfinite(v) for v in (min_dpi, max_dpi)) or min_dpi < 300 or max_dpi < min_dpi:
        raise ValueError("Invalid min_dpi / max_dpi bounds")
    if report_path:
        rp = Path(report_path).resolve()
        if rp in {source, dest.resolve()} or (rp.exists() and (rp.samefile(source) or
                (dest.exists() and rp.samefile(dest)))):
            raise ValueError("Asset report path aliases source or output image")

    with Image.open(source) as raw:
        raw.load()
        orig_size = raw.size
        rgba = raw.convert("RGBA")

    bg_rgb = None
    bg_removed = False
    if remove_bg:
        rgba, bg_rgb, bg_removed = _remove_border_background(rgba, bg_tolerance=bg_tolerance, feather=feather)

    # Tightly trim fully transparent outer margin
    alpha_bbox = rgba.getchannel("A").getbbox()
    if alpha_bbox is None:
        raise ValueError("Image became completely transparent after background removal")
    trimmed = rgba.crop(alpha_bbox)
    tw, th = trimmed.size

    # Add subtle breathing padding so edge pixels are never clipped by renderers
    pad_px = max(2, round(max(tw, th) * max(0.0, float(pad_ratio))))
    padded = Image.new("RGBA", (tw + 2 * pad_px, th + 2 * pad_px), (0, 0, 0, 0))
    padded.paste(trimmed, (pad_px, pad_px))

    # Compute exact aspect-preserving fit inside bbox_pt
    fx0, fy0, fx1, fy1 = contain_rect((x0, y0, x1, y1), padded.width, padded.height)
    fit_w_pt, fit_h_pt = fx1 - fx0, fy1 - fy0

    # Downsample cleanly if excessively high DPI (keeps PDF/PPTX compact and sharp)
    cur_dpi_x = padded.width / (fit_w_pt / 72.0)
    cur_dpi_y = padded.height / (fit_h_pt / 72.0)
    cur_dpi = min(cur_dpi_x, cur_dpi_y)
    if cur_dpi > max_dpi:
        scale = max_dpi / cur_dpi
        new_w = max(1, round(padded.width * scale))
        new_h = max(1, round(padded.height * scale))
        resampling = getattr(Image, "Resampling", Image).LANCZOS
        padded = padded.resize((new_w, new_h), resampling)

    eff_dpi_x = padded.width / (fit_w_pt / 72.0)
    eff_dpi_y = padded.height / (fit_h_pt / 72.0)
    eff_dpi = min(eff_dpi_x, eff_dpi_y)
    if eff_dpi + 1e-6 < min_dpi:
        raise ValueError(
            f"Prepared asset effective DPI ({eff_dpi:.1f}) is below required min_dpi ({min_dpi:.1f})"
        )

    rgba_data = list(padded.getdata())
    transparent_px = sum(1 for _, _, _, a in rgba_data if a < 16)
    opaque_pixels = [(r, g, b) for r, g, b, a in rgba_data if a >= 240]
    interior_white_px = sum(1 for r, g, b in opaque_pixels if r >= 240 and g >= 240 and b >= 240)
    if opaque_pixels:
        lumas = [0.2126 * r + 0.7152 * g + 0.0722 * b for r, g, b in opaque_pixels]
        luma_span = round(max(lumas) - min(lumas), 1)
        high_sat = 0
        for r, g, b in opaque_pixels:
            mx, mn = max(r, g, b), min(r, g, b)
            sat = (mx - mn) / mx if mx > 0 else 0.0
            if sat > 0.85 and mx > 120:
                high_sat += 1
        high_sat_ratio = round(high_sat / len(opaque_pixels), 4)
    else:
        luma_span, high_sat_ratio = 0.0, 0.0
    hygiene_warnings = []
    if high_sat_ratio > 0.15:
        hygiene_warnings.append("High neon saturation fraction (>15%); consider lower-saturation matte editorial colors.")
    if luma_span < 35.0:
        hygiene_warnings.append("Low grayscale luminance span (<35); may lose contrast in B&W print.")
    transparent_ratio = transparent_px / max(1, padded.width * padded.height)

    dest.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=dest.parent, prefix=".slot-asset-", suffix=".png", delete=False) as handle:
        stage = Path(handle.name)
        try:
            padded.save(stage, format="PNG", optimize=True)
            handle.close()
            os.replace(stage, dest)
        finally:
            stage.unlink(missing_ok=True)

    report = {
        "status": "pass",
        "asset_kind": asset_kind,
        "source": str(source),
        "source_sha256": sha256(source.read_bytes()).hexdigest(),
        "output": str(dest),
        "sha256": sha256(dest.read_bytes()).hexdigest(),
        "original_size_px": list(orig_size),
        "output_size_px": [padded.width, padded.height],
        "bbox_pt": [round(x0, 3), round(y0, 3), round(x1, 3), round(y1, 3)],
        "fit_bbox_pt": [round(fx0, 3), round(fy0, 3), round(fx1, 3), round(fy1, 3)],
        "effective_dpi": round(eff_dpi, 1),
        "min_dpi": float(min_dpi),
        "background_removed": bg_removed,
        "detected_bg_rgb": bg_rgb,
        "transparent_ratio": round(transparent_ratio, 4),
        "interior_white_preserved_px": interior_white_px,
        "grayscale_luma_span": luma_span,
        "high_saturation_ratio": high_sat_ratio,
        "style_hygiene_warnings": hygiene_warnings,
    }
    if report_path:
        rp.parent.mkdir(parents=True, exist_ok=True)
        rp.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return report
