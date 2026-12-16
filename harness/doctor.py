"""Report module integrity and runtime capabilities without installing software."""

from __future__ import annotations

import hashlib
from importlib import metadata
from importlib.util import find_spec
import json
from pathlib import Path, PurePosixPath
import platform
import re
import sys

from .render_backends import probe_chrome


ROOT = Path(__file__).resolve().parents[1]
IDENTITY = "paper-figure-in-place-patcher"
REQUIRED_INDEX = {
    "gemini-extension.json", "skills/paper-figure-workflow/SKILL.md",
    "paper-figure-workflow/references/workflow-detail.md",
    "harness/process_art.py","harness/engraving.py","harness/pictorial.py","harness/iconography.py","harness/print_design.py","harness/concept_art.py","harness/illustration.py","harness/atelier.py","harness/design_run.py","harness/test_design_run.py",
    "paper-figure-workflow/references/design-run.md",
    "paper.py", ".claude-plugin/plugin.json", ".claude-plugin/marketplace.json",
    ".agents/plugins/marketplace.json", "paper-figure-workflow/references/hosts.md",
    "harness/test_portable.py",
    "harness/logic_layout.py","harness/test_logic_layout.py",
    "harness/art_proof.py","harness/test_art_proof.py","paper-figure-workflow/references/art-proof.md",
    "harness/composition.py","harness/test_composition.py","paper-figure-workflow/references/composition.md",
    "harness/narrative.py","harness/test_narrative.py","paper-figure-workflow/references/narrative.md",
    "harness/flow.py","harness/test_flow.py","paper-figure-workflow/references/flow.md",
    "harness/studio.py","harness/studio_data.py","harness/test_studio.py",
    "paper-figure-workflow/references/studio.md",
    "harness/production.py","harness/test_production.py","harness/revision.py",
    "harness/test_revision.py","harness/press.py","harness/test_press.py",
    "paper-figure-workflow/references/budget.md",
    "harness/communication.py", "harness/test_communication.py",
    "paper-figure-workflow/references/communication.md",
    "harness/relay.py", "harness/test_relay.py", "paper-figure-workflow/references/relay.md",
    "harness/session_usage.py", "harness/test_session_usage.py", "harness/concept_batch.py",
    "harness/test_concept_batch.py",
    "harness/compact.py", "harness/test_compact.py", "harness/test_pack_story.py",
    "harness/test_label_policy.py", "paper-figure-workflow/references/compact.md",
    "harness/delivery_page.py", "harness/test_delivery_page.py",
    "paper-figure-workflow/scripts/workflow_guard.py",
    "harness/lettering.py", "harness/test_lettering.py",
    "harness/divergence.py", "harness/test_divergence.py",
    "paper-figure-workflow/references/divergence.md",
    "harness/method_reading.py", "harness/test_method_reading.py",
    "paper-figure-workflow/references/method-reading.md",
    "harness/object_extraction.py", "harness/object_exploration.py", "harness/object_graphics.py",
    "harness/test_object_extraction.py", "harness/test_object_exploration.py",
    "paper-figure-workflow/references/object-exploration.md",
    "harness/signal_audit.py", "harness/workflow_usage.py", "harness/editorial_color.py",
    "harness/test_signal_audit.py", "harness/test_workflow_usage.py", "harness/test_editorial_color.py",
    "paper-figure-workflow/references/production.md", "paper-figure-workflow/references/independent-review.md",
    "harness/scientific_color.py", "harness/test_color.py", "paper-figure-workflow/references/color.md",
    "fonts/manifest.json","harness/scientific_typesetting.py","harness/test_typesetting.py",
    "paper-figure-workflow/references/typography.md",
    "harness/method_design.py", "harness/test_method_design.py", "harness/method_options.py", "harness/test_method_options.py",
    "harness/legend_policy.py", "harness/test_legend_policy.py", "harness/asset_policy.py", "harness/test_asset_policy.py",
    "paper-figure-workflow/references/method-design.md", "paper-figure-workflow/references/asset-policy.md",
    "paper-figure-workflow/references/legend-policy.md",
    "harness/mechanism_contracts.py", "harness/test_mechanism_contracts.py",
    "paper-figure-workflow/templates/mechanism.template.json",
    "paper-figure-workflow/templates/source_inventory.template.json",
    "paper-figure-workflow/templates/mechanism_review.template.json",
    "paper-figure-workflow/templates/blueprint.template.json",
    "harness/review_contracts.py", "harness/test_review_contracts.py",
    "paper-figure-workflow/references/review_contracts.md",
    "paper-figure-workflow/templates/semantic_review.template.json",
    "paper-figure-workflow/templates/visual_review.template.json",
    "AGENTS.md", "module.json", "runtime-lock.json", ".codex-plugin/plugin.json",
    "paper-figure-workflow/SKILL.md", "paper-figure-workflow/references/design_self_prompt.md",
    "paper-figure-workflow/templates/scene.template.json",
    "harness/cli.py", "harness/canvas_engine.py", "harness/canvas_geometry.py", "harness/rich_canvas.py",
    "harness/workflow_helpers.py", "harness/workflow_quality.py", "harness/test_workflow_quality.py",
    "harness/test_pdf_workflow.py", "README.md", "CHANGELOG.md", "requirements.txt",
    "harness/themes.py", "harness/icons.py", "harness/svg_validator.py", "harness/pptx_exporter.py",
    "harness/text_manifest.py", "harness/render_backends.py", "harness/doctor.py",
}
CORE = ("PyMuPDF", "Pillow", "matplotlib")
PPTX = ("fontTools", "python-pptx")
GRADIENT_PROBE = (
    b'<svg xmlns="http://www.w3.org/2000/svg" width="60pt" height="36pt" viewBox="0 0 60 36">'
    b'<defs><linearGradient id="g"><stop offset="0" stop-color="#24668f"/>'
    b'<stop offset="1" stop-color="#d3e4ee"/></linearGradient></defs>'
    b'<rect x="4" y="4" width="52" height="28" rx="3" fill="url(#g)"/></svg>'
)
VECTOR_PROBE = (
    b'<svg xmlns="http://www.w3.org/2000/svg" width="60pt" height="36pt" viewBox="0 0 60 36">'
    b'<rect x="4" y="4" width="52" height="28" rx="3" fill="#24668f" fill-opacity=".85"/></svg>'
)


def _read_object(root, relative):
    payload = json.loads((root / relative).read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        raise ValueError(f"{relative} must be a JSON object")
    return payload


def _version_tuple(value):
    match = re.match(r"^(\d+(?:\.\d+)*)", str(value))
    if not match:
        return ()
    parts = tuple(int(part) for part in match[1].split("."))
    return (*parts, *((0,) * max(0, 3 - len(parts))))


def _package(name, requirement):
    if not isinstance(requirement, dict):
        return {"status": "invalid_lock", "version": None}
    minimum, tested = requirement.get("minimum"), requirement.get("tested")
    import_name = requirement.get("import")
    try:
        version = metadata.version(name)
    except metadata.PackageNotFoundError:
        version = None
    importable = False
    if isinstance(import_name, str) and re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", import_name):
        try:
            importable = find_spec(import_name) is not None
        except (ImportError, ValueError):
            pass
    available = bool(version and importable and _version_tuple(minimum)
                     and _version_tuple(version) >= _version_tuple(minimum))
    return {"available": available, "status": "pass" if available else "unavailable",
            "version": version, "tested": tested, "minimum": minimum,
            "tested_version_match": version == tested, "importable": importable,
            "required": requirement.get("required", False)}


def _integrity(root, snapshot):
    files = snapshot.get("files")
    if not isinstance(files, dict) or not files:
        return {"status": "fail", "verified": 0, "errors": ["Missing module file index"]}
    entries = {}
    errors = [f"Missing integrity record for {path}" for path in sorted(REQUIRED_INDEX - set(files))]
    for relative, expected in sorted(files.items()):
        candidate = PurePosixPath(relative)
        if (candidate.is_absolute() or ".." in candidate.parts or "\\" in relative or not candidate.parts
                or candidate.parts[0] in {"runs", ".workflow"} or candidate.as_posix() != relative
                or not isinstance(expected, str) or not re.fullmatch(r"[a-f0-9]{64}", expected)):
            errors.append(f"Invalid integrity record for {relative}")
            continue
        path = root.joinpath(*candidate.parts)
        try:
            resolved = path.resolve(strict=True)
            if not path.is_file() or path.is_symlink() or resolved != path:
                raise ValueError("expected a regular module file without symbolic links")
            actual = hashlib.sha256(path.read_bytes()).hexdigest()
            entries[relative] = {"expected_sha256": expected, "actual_sha256": actual,
                                 "status": "pass" if expected == actual else "fail"}
            if expected != actual:
                errors.append(f"SHA-256 mismatch: {relative}")
        except (OSError, ValueError, RuntimeError) as exc:
            errors.append(f"{relative}: {exc}")
    return {"status": "fail" if errors else "pass",
            "verified": sum(row["status"] == "pass" for row in entries.values()),
            "checks": entries, "errors": errors}


def _vector_probe():
    try:
        import fitz
        from .rich_canvas import inject_pdf_shading, marked_gradients

        with fitz.open(stream=VECTOR_PROBE, filetype="svg") as image:
            pdf = image.convert_to_pdf()
        with fitz.open(stream=pdf, filetype="pdf") as doc:
            page = doc[0]
            raster_count = max(len(page.get_images()), sum(kind == "fill-image" for kind, _ in page.get_bboxlog()))
            vector_paths = len(page.get_drawings())
            width, height = page.rect.width, page.rect.height
        with fitz.open(stream=GRADIENT_PROBE, filetype="svg") as image:
            gradient_pdf = image.convert_to_pdf()
        with fitz.open(stream=gradient_pdf, filetype="pdf") as doc:
            native_gradient = any(kind == "fill-shade" for kind, _ in doc[0].get_bboxlog())
        marked, markers = marked_gradients(GRADIENT_PROBE, {
            "g": {"axis": (4, 4, 56, 32), "stops": [(0, "#24668f"), (1, "#d3e4ee")],
                  "bbox": (4, 4, 56, 32)},
        })
        with fitz.open(stream=marked, filetype="svg") as image:
            rich_pdf = inject_pdf_shading(image.convert_to_pdf(), markers)
        with fitz.open(stream=rich_pdf, filetype="pdf") as doc:
            page = doc[0]
            paints = page.get_bboxlog()
            gradient_images = max(len(page.get_images()), sum(kind == "fill-image" for kind, _ in paints))
            shaded = any(kind == "fill-shade" for kind, _ in paints)
            pixmap = page.get_pixmap(alpha=False)
            samples = [pixmap.pixel(x, y) for x, y in ((12, 8), (49, 29))]
            gradient_size = (page.rect.width, page.rect.height)
        color_changed = samples[0] != samples[1] and all(pixel != (255, 255, 255) for pixel in samples)
        available = (vector_paths > 0 and not raster_count and not gradient_images and shaded
                     and color_changed and (width, height) == gradient_size == (60, 36))
        return {"available": available, "status": "pass" if available else "failed_probe",
                "canvas_pt": [width, height], "raster_images": raster_count + gradient_images,
                "vector_paths": vector_paths, "mupdf_native_svg_gradient": native_gradient,
                "rich_pdf_axial_shading": shaded, "gradient_samples_rgb": samples}
    except (ImportError, OSError, ValueError, RuntimeError) as exc:
        return {"available": False, "status": "failed_probe", "reason": str(exc)}


def _workflow_version(path):
    """Read the local skill's two-space metadata.version, never examples in its body."""
    try:
        lines = path.read_text(encoding="utf-8-sig").splitlines()
        if not lines or lines[0] != "---":
            return None
        header = lines[1:lines.index("---", 1)]
    except (OSError, ValueError):
        return None
    if header.count("metadata:") != 1:
        return None
    versions = []
    for line in header[header.index("metadata:") + 1:]:
        if line and not line.startswith((" ", "#")):
            break
        if line.startswith("  version:"):
            match = re.fullmatch(r"""  version: +(['"]?)([\w.+-]+)\1 *""", line)
            if not match:
                return None
            versions.append(match.group(2))
    return versions[0] if len(versions) == 1 else None


def doctor(root=None, *, probe_live_chrome=False):
    """Return offline module integrity, installed versions and measured backend availability."""
    root = Path(root).resolve() if root is not None else ROOT
    names = ("module.json", "runtime-lock.json", "入口核验.json", ".codex-plugin/plugin.json")
    config = {}
    errors = []
    for name in names:
        try:
            config[name] = _read_object(root, name)
        except (OSError, ValueError) as exc:
            errors.append(f"{name}: {exc}")
            config[name] = {}
    module, lock, snapshot, plugin = (config[name] for name in names)
    version = module.get("version")
    skill_path = "paper-figure-workflow/SKILL.md"
    skill_version = _workflow_version(root / skill_path)
    if module.get("agent_workflow") != skill_path or snapshot.get("workflow") != skill_path:
        errors.append("Workflow entry must point to " + skill_path)
    if not skill_version or skill_version != version:
        errors.append(f"SKILL.md metadata.version {skill_version!r} must match module version {version!r}")
    if not isinstance(version, str) or any(val != version for val in
            (lock.get("module_version"), snapshot.get("version"), plugin.get("version"))):
        errors.append("Module, snapshot, lock and plugin versions must agree")
    if any(val != IDENTITY for val in (module.get("module_id"), lock.get("module_id"),
                                       snapshot.get("package"), plugin.get("name"))):
        errors.append("Module, snapshot, lock and plugin identities must agree")
    try:
        gemini = _read_object(root, "gemini-extension.json")
        if (module.get("gemini_extension") != "gemini-extension.json" or
                gemini.get("name") != "agent-for-paper" or gemini.get("version") != version):
            errors.append("Gemini extension identity or version mismatch")
        claude = _read_object(root, ".claude-plugin/plugin.json")
        if claude.get("version") != version or claude.get("name") != IDENTITY:
            errors.append("Claude plugin identity or version mismatch")
        for host, manifest, folder in (("Codex", plugin, ".agents/plugins"),
                                       ("Claude", claude, ".claude-plugin")):
            if manifest.get("skills") != "./paper-figure-workflow":
                errors.append(f"{host} must point directly to the workflow skill")
            market = _read_object(root, folder + "/marketplace.json")
            entries = market.get("plugins")
            if not (market.get("name") == "agent-for-paper" and isinstance(entries, list)
                    and len(entries) == 1 and isinstance(entries[0], dict)
                    and entries[0].get("name") == IDENTITY
                    and entries[0].get("source") == ("./" if host == "Claude" else
                                                       {"source": "local", "path": "./"})):
                errors.append(f"Invalid {host} marketplace entry")
    except (OSError, ValueError) as exc:
        errors.append(f"Distribution metadata: {exc}")
    if lock.get("schema_version") != 1:
        errors.append("Unsupported runtime-lock schema_version")

    integrity = _integrity(root, snapshot)
    try:
        catalog = _read_object(root,"fonts/manifest.json")
        need_fonts = {"fonts/" + item["path"]:item["sha256"] for item in catalog.values()}
        indexed = {name:value for name,value in snapshot["files"].items() if name.endswith(".otf")}
        if not need_fonts or need_fonts != indexed or len(need_fonts) != len(catalog):
            errors.append("Font catalog and indexed OpenType files differ")
    except (OSError, KeyError, TypeError, ValueError, AttributeError):
        errors.append("Unreadable font catalog or integrity index")
    minimum = (lock.get("python") or {}).get("minimum") if isinstance(lock.get("python"), dict) else None
    python_ok = bool(_version_tuple(minimum) and sys.version_info[:3] >= _version_tuple(minimum))
    locked = lock.get("packages")
    if not isinstance(locked, dict) or not set(CORE + PPTX).issubset(locked):
        errors.append("Runtime lock must describe all core and optional packages")
        locked = locked if isinstance(locked, dict) else {}
    packages = {name: _package(name, rule) for name, rule in sorted(locked.items())}
    core = python_ok and all(packages.get(name, {}).get("available") for name in CORE)
    if core:
        backends = {"rich-svg-pymupdf": _vector_probe(), "chrome-html": probe_chrome(live=probe_live_chrome)}
    else:
        unavailable = {"available": False, "status": "unavailable", "reason": "Core runtime prerequisites missing"}
        backends = {name: dict(unavailable) for name in ("rich-svg-pymupdf", "chrome-html")}
    pptx = python_ok and all(packages.get(name, {}).get("available") for name in PPTX)
    backends["pptx-ooxml"] = {"available": pptx, "status": "pass" if pptx else "unavailable",
                            "uses": list(PPTX)}
    tex = None
    if packages.get("PyMuPDF", {}).get("available"):
        try:
            from .scientific_typesetting import runtime
            tex, _ = runtime()
        except ImportError as error:
            errors.append(f"Cannot import typesetting runtime: {error}")
    return {
        "scientific_typography":{"lualatex":tex,"font_tools":bool(find_spec("fontTools")),
                                 "catalog":str(root/"fonts/manifest.json"),
                                 "note":"Passive discovery. Use measure-text for an actual compilation."},
        "status": "pass" if not errors and integrity["status"] == "pass"
                            and backends["rich-svg-pymupdf"]["available"] else "fail",
        "module_id": IDENTITY,
        "module_version": version,
        "workflow_version": skill_version,
        "platform": {"system": platform.system(), "release": platform.release(), "machine": platform.machine()},
        "python": {"version": platform.python_version(), "executable": sys.executable,
                   "minimum": minimum, "status": "pass" if python_ok else "unavailable"},
        "packages": packages,
        "backends": backends,
        "available_backends": [name for name, info in backends.items() if info["available"]],
        "file_integrity": integrity,
        "errors": errors,
    }
