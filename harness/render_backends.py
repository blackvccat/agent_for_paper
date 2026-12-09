"""Local optional Chrome printing for the same static SVG used by MuPDF."""

from __future__ import annotations

import math
import os
from pathlib import Path
import re
from shutil import which
import subprocess
import sys
from tempfile import TemporaryDirectory

from .svg_validator import validate_svg_bytes


CHROME_ENV = "PAPER_FIGURE_CHROME"
SVG_PROBE = (b'<svg xmlns="http://www.w3.org/2000/svg" width="72.4pt" height="54.3pt" '
             b'viewBox="0 0 72.4 54.3"><path d="M7 8 L54 37" stroke="#135879" stroke-width="2"/></svg>')


def available_chrome():
    """Locate a local executable, with an explicit override for unusual installations."""
    override = os.environ.get(CHROME_ENV)
    if override:
        path = Path(override).expanduser()
        return path.resolve() if path.is_file() and os.access(path, os.X_OK) else None
    commands = ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser",
                "chrome", "chrome.exe", "chromium.exe")
    paths = [Path(path) for command in commands if (path := which(command))]
    if sys.platform == "darwin":
        for base in (Path("/Applications"), Path.home() / "Applications"):
            paths.extend(base / (name + ".app") / "Contents" / "MacOS" / name
                         for name in ("Google Chrome", "Chromium"))
    elif sys.platform == "win32":
        for env in ("LOCALAPPDATA", "PROGRAMFILES", "PROGRAMFILES(X86)"):
            prefix = os.environ.get(env)
            if prefix:
                paths.extend(Path(prefix).joinpath(*parts) for parts in (
                    ("Google", "Chrome", "Application", "chrome.exe"),
                    ("Chromium", "Application", "chrome.exe"),
                ))
    return next((path.resolve() for path in paths if path.is_file() and os.access(path, os.X_OK)), None)


def _headless_diagnostics(result):
    diagnostic = result.stderr.decode("utf-8", errors="replace").strip().splitlines()
    return " | ".join(diagnostic[-3:])[:1200] or "no diagnostics"


def _source_html(svg_bytes, width, height):
    svg = svg_bytes.decode("utf-8-sig")
    svg = re.sub(r"\A\s*<\?xml\s[^?]*\?>", "", svg, flags=re.I)
    return f"""<!doctype html>
<html><head><meta charset="UTF-8">
<meta http-equiv="Content-Security-Policy"
      content="default-src 'none'; img-src data:; style-src 'unsafe-inline'; font-src data:; base-uri 'none'">
<style>
@page {{size:{width:.12f}pt {height:.12f}pt; margin:0}}
html,body {{margin:0; padding:0; width:{width:.12f}pt; height:{height:.12f}pt; overflow:hidden}}
body {{print-color-adjust:exact; -webkit-print-color-adjust:exact}}
body > svg {{display:block; width:{width:.12f}pt; height:{height:.12f}pt}}
</style></head><body>{svg}</body></html>"""


def _physical_pdf(pdf, width, height, allowed_images):
    import fitz

    with fitz.open(stream=pdf, filetype="pdf") as doc:
        if doc.page_count != 1:
            raise ValueError(f"Chrome figure print needs one page, received {doc.page_count}")
        page = doc[0]
        bounds = page.rect
        if max(abs(bounds.width - width), abs(bounds.height - height)) > 1:
            raise ValueError(f"Chrome ignored the physical print canvas ({bounds.width:g} × {bounds.height:g} pt)")
        events = page.get_bboxlog()
        # Text extraction represents an axial shading as a synthetic image
        # block. Count actual PDF image operators or XObjects.
        image_count = max(len(page.get_images()), sum(kind == "fill-image" for kind, _ in events))
        if image_count and not allowed_images:
            raise ValueError(f"Chrome rasterized a vector-only figure ({image_count} images)")
        if not events:
            raise ValueError("Chrome produced a blank PDF")
        if bounds.width != width or bounds.height != height:
            # Chrome quantizes @page sizes on a device grid. Anchor the exact
            # page box at the same upper-left corner, without rescaling the art.
            original = page.mediabox
            page.set_mediabox(fitz.Rect(original.x0, original.y1 - height,
                                        original.x0 + width, original.y1))
            if not all(math.isclose(actual, expected, abs_tol=.001, rel_tol=1e-7)
                       for actual, expected in zip((page.rect.width, page.rect.height), (width, height))):
                raise ValueError("Cannot normalize Chrome's physical page box")
            return doc.tobytes(garbage=3, deflate=True)
        return pdf


def chrome_pdf(svg_bytes, width_pt, height_pt, *, timeout=25):
    """Print local static SVG in an isolated headless profile with no remote assets."""
    width, height = float(width_pt), float(height_pt)
    if not (math.isfinite(width) and math.isfinite(height) and width > 0 and height > 0):
        raise ValueError("Chrome needs positive finite physical page dimensions")
    browser = available_chrome()
    if not browser:
        raise RuntimeError(f"Chrome/Chromium executable unavailable; configure {CHROME_ENV}")
    if isinstance(svg_bytes, str):
        svg_bytes = svg_bytes.encode("utf-8")
    validation = validate_svg_bytes(svg_bytes, allow_raster=True)
    if validation["status"] != "pass":
        failures = [detail for check in validation["checks"] for detail in check["details"]]
        raise ValueError("Chrome SVG input failed validation: " + "; ".join(failures[:4]))
    with TemporaryDirectory(prefix="paper-figure-headless-") as folder:
        work = Path(folder)
        source, target = work / "figure.html", work / "figure.pdf"
        source.write_text(_source_html(svg_bytes, width, height), encoding="utf-8")
        command = [
            str(browser), "--headless=new", "--disable-gpu", "--no-first-run", "--no-default-browser-check",
            "--disable-background-networking", "--disable-component-update", "--disable-sync",
            "--disable-default-apps", "--disable-extensions", "--disable-breakpad",
            "--disable-crash-reporter", "--disable-domain-reliability",
            "--disable-client-side-phishing-detection", "--host-resolver-rules=MAP * ~NOTFOUND",
            "--no-pdf-header-footer", f"--user-data-dir={work / 'profile'}",
            f"--print-to-pdf={target}", source.as_uri(),
        ]
        try:
            result = subprocess.run(command, cwd=work, stdout=subprocess.PIPE,
                                    stderr=subprocess.PIPE, timeout=timeout, check=False)
        except subprocess.TimeoutExpired as exc:
            raise RuntimeError(f"Chrome local print timed out after {timeout:g} seconds") from exc
        if result.returncode or not target.is_file():
            raise RuntimeError(f"Chrome local print failed ({result.returncode}): {_headless_diagnostics(result)}")
        return _physical_pdf(target.read_bytes(), width, height, validation["counts"]["raster_images"])


def _chrome_bundle_version(path):
    """Read macOS Info.plist version passively without launching Chrome."""
    if sys.platform != "darwin":
        return None
    plist_path = Path(path).resolve().parents[1] / "Info.plist"
    if not plist_path.is_file():
        return None
    try:
        import plistlib

        with plist_path.open("rb") as handle:
            info = plistlib.load(handle)
        return info.get("CFBundleShortVersionString") or info.get("CFBundleVersion")
    except (OSError, ValueError):
        return None


def probe_chrome(*, live=False):
    """Locate Chrome passively by default; only launch headless print when live=True."""
    path = available_chrome()
    if not path:
        return {"available": False, "status": "unavailable", "binary": None,
                "reason": f"Chrome/Chromium was not found; override with {CHROME_ENV}"}
    if not live:
        return {
            "available": False,
            "installed": True,
            "status": "installed_unprobed",
            "binary": str(path),
            "version": _chrome_bundle_version(path),
            "reason": "Passive detection avoids sandbox browser launches; pass --probe-chrome or --backend chrome-html to verify live printing.",
        }
    try:
        chrome_pdf(SVG_PROBE, 72.4, 54.3, timeout=10)
    except (OSError, RuntimeError, ValueError) as exc:
        return {"available": False, "installed": True, "status": "installed_but_unusable",
                "binary": str(path), "version": _chrome_bundle_version(path), "reason": str(exc)}
    return {"available": True, "installed": True, "status": "pass", "binary": str(path),
            "version": _chrome_bundle_version(path), "canvas_pt": [72.4, 54.3]}
