"""Verify one rendered revision independently of the render process."""
from __future__ import annotations

import hashlib
import os
from pathlib import Path
import shutil
from tempfile import NamedTemporaryFile

from .review_contracts import need, nodes, read, sha


def replace_file(source, target):
    """Write to a sibling first. Never truncate a linked file through its name."""
    target = Path(target)
    target.parent.mkdir(parents=True, exist_ok=True)
    pending = None
    try:
        with NamedTemporaryFile(dir=target.parent, prefix=".pending-", delete=False) as output:
            pending = Path(output.name)
            with Path(source).open("rb") as stream:
                shutil.copyfileobj(stream, output)
        os.replace(pending, target)
    finally:
        if pending:
            pending.unlink(missing_ok=True)


def asset_hashes(scene, spec):
    result = {}
    for key, obj in nodes(spec).items():
        if obj["type"] == "image":
            path = obj.get("path", obj.get("src"))
            need(isinstance(path, str) and path, f"Image {key} needs a local path")
            result[key] = sha(Path(scene).parent / path)
    return result


def check_bindings(spec, source):
    """Bind type and color evidence to the very document being patched."""
    style, palette = spec.get("typography"), spec.get("color_profile")
    if style:
        if any(o["type"] == "math" for o in nodes(spec).values()):
            need(style.get("engine") == "lualatex", "MathText is a draft engine for style-bound scenes")
        from .scientific_typesetting import INDEX, font_path
        need(style.get("manifest_sha256") == sha(INDEX),
             "Font catalog differs from the reviewed scene")
        # This command also runs on its own, after transfer to a different machine.
        for face in read(INDEX):
            font_path(face)
    if palette:
        from .scientific_color import validate
        validate(spec)
        if source and palette.get("schema")==3:
            from .scientific_color import inspect_pdf
            actual = inspect_pdf(source, spec["color_intent"].get("regions"))
            need(actual == palette["evidence"], "Color reference evidence differs from the actual PDF")
    identities = []
    if source:
        identities.append(sha(source))
    if style:
        identities.append(style.get("source_sha256"))
    if palette:
        identities.append(palette.get("evidence", {}).get("source_sha256"))
    need(all(identities) and len(set(identities)) <= 1, "Typography or color evidence belongs to a different manuscript")


def verify_render(scene, out_dir, source=None, pptx=None, *, pixels=True, method_report=None):
    """Check formal output files. No edits, review decisions or approvals."""
    scene = Path(scene).resolve(strict=True)
    directory = Path(out_dir).resolve(strict=True)
    spec = read(scene)
    if spec.get("scientific_contract", {}).get("version") == 2:
        from .mechanism_contracts import validate_scene_contract
        validate_scene_contract(scene, final=True, method_report=method_report)
    check_bindings(spec, source)
    report = read(directory / "geometry_audit.json")
    need(report.get("schema_version") == 2 and report.get("fast_mode") is False
         and report.get("dpi") == 300 and report.get("status") == "pass" and report.get("violations") == [],
         "Expected a full, passing 300 DPI render without violations")
    need(report.get("scene_sha256") == sha(scene), "Scene no longer matches the inspected render")
    need(report.get("asset_sha256") == asset_hashes(scene, spec),
         "Missing or changed asset evidence. Run a fresh full render.")
    expected = {"figure.png", "figure.svg", "figure.pdf", "micro_crops.png", "debug_overlay.png", "svg_validation.json"}
    if "color_profile" in spec:
        expected.add("color_profile.json")
        need(read(directory / "color_profile.json") == spec["color_profile"], "Color report differs from scene")
    else:
        need(not (directory / "color_profile.json").exists(), "Stale color_profile.json")
    style = spec.get("typography")
    need(report.get("typography", {}).get("profile") == style, "Typography differs from scene")
    slides = Path(pptx) if pptx else directory / "figure.pptx"
    export = report.get("pptx")
    if export is not None:
        expected.add("figure.pptx")
        need(export.get("status") == "pass" and export.get("reopened") is True
             and not export.get("gradient_downgrades") and export.get("sha256") == sha(slides),
             "PPTX is stale, incomplete or downgraded")
    else:
        need(not pptx and not slides.exists(), "Stale or missing requested PPTX")
    files = report.get("artifact_sha256", {})
    need(set(files) == expected, "Render manifest file set is incomplete or unexpected")
    for name in sorted(expected):
        path = slides if name == "figure.pptx" else directory / name
        need(path.is_file() and not path.is_symlink() and sha(path) == files[name],
             f"Stale or missing render file: {name}")
    need(files["figure.pdf"] == report.get("pdf_sha256"), "PDF identity mismatch")
    need(read(directory / "svg_validation.json").get("status") == "pass", "SVG checks failed")
    metrics = report["connector_metrics"]
    routes = {c["id"]: c for c in spec.get("connectors", [])}
    pairs = {(key, end, obj[end]["id"]) for key, obj in routes.items() for end in ("from", "to")}
    contacts = metrics["endpoint_contacts"]
    actual = {(r["connector_id"], r["endpoint"], r["object_id"]) for r in contacts}
    need(len(pairs) == len(contacts) and pairs == actual and all(r["status"] == "pass" for r in contacts),
         "Missing, mismatched or failed endpoint observations")
    signals = metrics["rendered_signal_styles"]
    need(set(signals) == set(routes) and all(v["status"] == "pass" for v in signals.values()),
         "Incomplete rendered signal evidence")
    if pixels:
        from PIL import Image
        import fitz
        from .svg_validator import validate_svg
        need(validate_svg(directory / "figure.svg", allow_raster=bool(report["asset_sha256"]))["status"] == "pass",
             "SVG failed independent validation")
        size = spec["canvas_pt"]
        if isinstance(size, dict):
            size = [size["width_pt"], size["height_pt"]]
        with fitz.open(directory / "figure.pdf") as doc, Image.open(directory / "figure.png") as png:
            need(len(doc) == 1 and all(abs(a-b) <= .001 for a,b in zip(doc[0].rect[2:], size)),
                 "Exported PDF no longer has the requested physical size")
            pix = doc[0].get_pixmap(dpi=300, alpha=False)
            need(png.format == "PNG" and png.mode == "RGB" and png.size == (pix.width, pix.height)
                 and hashlib.sha256(pix.samples).digest() == hashlib.sha256(png.tobytes()).digest(),
                 "Preview pixels differ from the final PDF")
    return dict(status="pass", scene_sha256=report["scene_sha256"], files=len(expected), endpoints=len(pairs),
                dpi=300, pixel_match=pixels, claim_boundary="Output integrity only. Independent science and visual reviews required.")


def checksum(value):
    import json
    return hashlib.sha256(json.dumps(value, sort_keys=True, allow_nan=False).encode()).hexdigest()


def draft_fingerprint(raw, inputs, scene, backend):
    """Reuse is local to a specific renderer, source bundle and measured formula shapes."""
    import platform
    from importlib import metadata
    import fitz
    version = {}
    for name in ("Pillow","matplotlib","fontTools","PyMuPDF"):
        try:
            version[name] = metadata.version(name)
        except metadata.PackageNotFoundError:
            version[name] = None
    typesetter = scene.typesetter
    if typesetter and typesetter.records and typesetter.cache.get("cache_status") != "verified":
        return None
    renderer = {p.name:sha(p) for p in Path(__file__).parent.glob("*.py") if not p.name.startswith("test_")}
    if typesetter:
        from .scientific_typesetting import INDEX
        renderer["fonts"] = {name:sha(INDEX.parent / row["path"]) for name,row in read(INDEX).items()}
    return checksum([hashlib.sha256(raw).hexdigest(), inputs, renderer, backend, platform.python_version(),
                     platform.system(), platform.machine(), fitz.VersionFitz, version,
                     typesetter.records if typesetter else None])


def reuse_preview(directory, key):
    """Partial writes, edited inputs and damaged caches all trigger a full rebuild."""
    if not key:
        return None
    try:
        data = read(directory / "geometry_audit.json")
        integrity = data.pop("draft_checksum")
        if (data["draft_key"] != key or checksum(data) != integrity or data["fast_mode"] is not True
                or data["status"] != "pass" or data["violations"] or data["dpi"] != 144):
            return None
        files = data["artifact_sha256"]
        expected = {"figure.png", "figure.pdf", "figure.svg", "svg_validation.json"}
        if "color_audit" in data:
            expected.add("color_profile.json")
        if set(files) != expected or any(sha(directory / name) != files[name] for name in expected):
            return None
        return dict(data, draft_checksum=integrity, reused_draft=True)
    except (ValueError, TypeError, KeyError, OSError, AttributeError, RecursionError):
        return None


def smoke_test(out_dir):
    """Use a small generated fixture, never a user's manuscript or a reviewer identity."""
    import json
    import fitz
    from .canvas_engine import render_scene
    from .pdf_patcher import patch_pdf
    from .preservation_audit import audit_preservation
    from .scientific_color import bind, inspect_pdf
    from .scientific_typesetting import apply_style, match
    from .survey_pdf import survey_pdf
    from .workflow_helpers import measure_scene_typography

    base = Path(out_dir).resolve()
    base.mkdir(parents=True, exist_ok=False)
    def save(path, data):
        path.write_text(json.dumps(data, indent=2, allow_nan=False) + "\n", encoding="utf-8")

    source = base / "source.pdf"
    with fitz.open() as doc:
        page = doc.new_page(width=400, height=420)
        for y, text in [(35, "Figure 1 shows how two real components determine the length of a vector."),
                        (190, "Figure 1: Vector length in the Euclidean plane."),
                        (235, "We compute the nonnegative square root of the sum of the squares.")]:
            page.insert_text((35, y), text, fontsize=10, fontname="tiro")
        for i in range(3):
            y = 260 + 12*i
            page.draw_line((35, y), (190, y), color=(.2,.35,.45))
            page.draw_line((205, y), (355, y), color=(.6,.3,.2))
        doc.new_page(width=400, height=420).insert_text((35,45), "Unchanged appendix", fontname="tiro")
        doc.set_metadata({"title":"Synthetic local installation test"})
        doc.save(source)
    fingerprint = sha(source)
    survey = survey_pdf(source, base / "survey")
    candidates = [r for r in survey["figures"] if r["figure_id"] == "Figure 1" and r["page"] == 1]
    need(len(candidates) == 1 and candidates[0]["slot_status"] == "verified_blank",
         "Synthetic caption and blank slot did not resolve")
    rect = candidates[0]["roi"]["rect_pt"]
    need(rect[2]-rect[0] >= 254 and rect[3]-rect[1] >= 100, "Incorrect synthetic slot dimensions")
    sample = dict(canvas_pt=[254,100], theme="acl_compact", objects=[
        dict(id="pair", type="box", bbox=[12,26,92,74]),
        dict(id="label", type="text", text="Components", parent="pair", weight="bold",
             font_size=10, align="center", bbox=[16,32,88,68]),
        dict(id="norm", type="box", bbox=[132,26,242,74]),
        dict(id="eq", type="math", latex=r"$r=\sqrt{a^2+b^2}$", parent="norm",
             font_size=12, bbox=[137,30,237,70])],
        connectors=[{"id":"map","from":{"id":"pair","port":"right"},"to":{"id":"norm","port":"left"},
                     "width_pt":1.1,"head_pt":4}],
        color_intent={"type":"architecture","roles":{"norm":"focus","map":"focus"}})
    save(base / "layout.json", sample)
    styled = apply_style(sample, match(source))
    save(base / "typed.json", styled)
    scene = base / "scene.json"
    save(scene, bind(styled, inspect_pdf(source)))
    measured = measure_scene_typography(scene)
    save(base / "measure.json", measured)
    need(measured["status"] == "pass", "Synthetic typography failed, see measure.json")
    rendered = render_scene(scene, base, export_pptx=True)
    need(rendered["status"] == "pass", "Synthetic render failed, see geometry_audit.json")
    checked = verify_render(scene, base, source, base / "figure.pptx")
    placements = base / "placements.json"
    save(placements, dict(source_sha256=fingerprint, coordinates="Visible-page upper-left origin and points",
         placements=[dict(figure_id="Figure 1", page=1, roi_pt=rect, figure_pdf="figure.pdf",
                          figure_sha256=sha(base / "figure.pdf"))]))
    patched = base / "patched.pdf"
    patch_pdf(source, placements, patched)
    audit = audit_preservation(source, patched, placements, base / "audit", "synthetic-install", "automated-smoke")
    checks = audit["outputs"][0]["checks"]
    need(sha(source) == fingerprint and audit["status"] == "pass" and len(checks) == 6
         and all(c["status"] == "pass" for c in checks), "Synthetic preservation checks failed")
    result = dict(status="pass", synthetic=True, source_sha256=fingerprint, verified=checked,
                  preservation_checks=len(checks), math=measured["measured_math"],
                  profile=styled["typography"]["profile"], output=str(base))
    save(base / "smoke.json", result)
    return result


def prepare_proof(source, layout, scene, directory, export_pptx=False):
    """One bounded production pass. Never approves, patches or replaces an earlier proof."""
    import json
    from .canvas_engine import OUTPUT_NAMES, render_scene
    from .scientific_color import bind, inspect_pdf
    from .scientific_typesetting import apply_style, match
    from .workflow_helpers import measure_scene_typography
    from .signal_audit import audit_signals
    from .editorial_color import audit_palette

    source, layout, scene, directory = map(Path, (source, layout, scene, directory))
    need(scene.parent.resolve()==layout.parent.resolve(), "Keep relative references beside the layout")
    outputs = [scene] + [directory/name for name in (*OUTPUT_NAMES, "figure.pptx",
                                                     "measure.json", "signal_audit.json", "palette_review.json", "method_audit.json")]
    need(len(set(p.resolve() for p in outputs))==len(outputs), "Conflicting proof output paths")
    need(not any(p.is_symlink() or p.exists() for p in outputs), "Use a new proof location")
    raw = read(layout)
    need(not raw.get("color_profile"), "Supply a layout without a frozen color_profile")
    if raw.get("typography"):
        from .scientific_typesetting import _check_style
        _check_style(raw["typography"])
        typed = raw
    else:
        typed = apply_style(raw, match(source))
    data = bind(typed, inspect_pdf(source,typed.get("color_intent",{}).get("regions")))
    def save(path, obj):
        with path.open("x", encoding="utf8") as f:
            json.dump(obj, f, ensure_ascii=False, indent=2, allow_nan=False)
    directory.mkdir(parents=True, exist_ok=True)
    save(scene, data)
    measured = measure_scene_typography(scene)
    save(directory/"measure.json", measured)
    need(measured["status"]=="pass", "Measurement failed. Inspect measure.json")
    rendered = render_scene(scene, directory, export_pptx=export_pptx)
    need(rendered["status"]=="pass", "Render failed. Inspect geometry_audit.json")
    assessment = {}
    result = verify_render(scene, directory, source, method_report=assessment)
    if assessment:
        save(directory/"method_audit.json", assessment)
        result["method"] = {k:assessment[k] for k in ("selected","expression","independent_review_required")}
    signals = audit_signals(data,rendered["connector_metrics"])
    save(directory/"signal_audit.json", signals)
    palette = audit_palette(data)
    save(directory/"palette_review.json", palette)
    return dict(result, palette_flags=palette["flags"], palette_notes=palette["observations"], policy=data["color_profile"]["selection"]["policy"],
                signal_pairs_to_review=signals["review_count"], report=str(directory/"signal_audit.json"))
