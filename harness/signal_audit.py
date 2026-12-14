"""Reproducible, advisory checks on the connector shafts in a coloured scene."""
from collections import defaultdict
from itertools import combinations, product
import math

from .themes import load_theme


# Machado, Oliveira & Fernandes (2009), doi:10.1109/TVCG.2009.113.
# Maximum severity matrices act on linear sRGB. Clip *after* projection.
_CVD = {
    "protanopia": ((.152286, 1.052583, -.204868), (.114503, .786281, .099216),
                   (-.003882, -.048116, 1.051998)),
    "deuteranopia": ((.367322, .860646, -.227968), (.280085, .672501, .047413),
                     (-.011820, .042940, .968881)),
}
_GRAY, _CVD_DISTANCE, _WIDTH_RATIO = 10, 10, 1.25  # Project review heuristics.


def _simulate(rgb, matrix):
    """Return D65 CIELAB for simulated colours, without 8-bit requantisation."""
    def linear(x):
        return x / 12.92 if x <= .04045 else ((x + .055) / 1.055) ** 2.4

    def f(t):
        return t ** (1 / 3) if t > (6 / 29) ** 3 else t / (3 * (6 / 29) ** 2) + 4 / 29

    channels = tuple(map(linear, rgb))
    r, g, b = (min(1, max(0, sum(x * w for x, w in zip(channels, row)))) for row in matrix)
    x = f((.4124564 * r + .3575761 * g + .1804375 * b) / .95047)
    y = f(.2126729 * r + .7151522 * g + .0721750 * b)
    z = f((.0193339 * r + .1191920 * g + .9503041 * b) / 1.08883)
    return 116 * y - 16, 500 * (x - y), 200 * (y - z)


def _pair(a, b, groups, paints):
    # Compare every distinct style, since one class can span several colours.
    minima, risks = {}, set()
    dash_distinct, width_ratio, unencoded = True, math.inf, None
    for left, right in product(groups[a]["styles"], groups[b]["styles"]):
        p, q = paints[left["color"]], paints[right["color"]]
        distances = {"delta_lstar": abs(p["lstar"] - q["lstar"])}
        distances.update({name + "_delta_e76": math.dist(p[name], q[name]) for name in _CVD})
        different = left["dashed"] != right["dashed"]
        narrow, wide = sorted((left["width_pt"], right["width_pt"]))
        dash_distinct &= different
        width_ratio = min(width_ratio, wide / narrow)
        for key, value in distances.items():
            minima[key] = min(minima.get(key, math.inf), value)
            if value < (_GRAY if key == "delta_lstar" else _CVD_DISTANCE):
                risks.add(key)
                if not different and wide / narrow < _WIDTH_RATIO and unencoded is None:
                    unencoded = [s["connector_ids"][0] for s in (left, right)]
    return dict(classes=[a, b], **{key: round(value, 4) for key, value in minima.items()},
                dash_distinct=dash_distinct, min_width_ratio=round(width_ratio, 4),
                risks=sorted(risks), review=bool(risks), unencoded_example=unencoded)


def _dividers(parent):
    for group in parent.get("groups", []):
        yield from _dividers(group)
    for obj in parent.get("objects", []):
        if obj.get("type") == "divider":
            yield obj
        elif obj.get("type") in ("box", "group_panel"):
            yield from _dividers(obj)


def _lengths(groups, metrics, wires):
    # Keep the geometry audit's definition (chord length on curved routes).
    rows = metrics.get("per_connector", {})
    if not isinstance(rows, dict) or set(rows) != set(wires):
        raise ValueError("Signal metrics and connector IDs differ")
    lengths = {}
    for cid, row in rows.items():
        value = row.get("total_length_pt") if isinstance(row, dict) else None
        if type(value) not in (float, int) or not math.isfinite(value) or value < 0:
            raise ValueError(f"Invalid signal length for {cid}")
        lengths[cid] = value
    total = math.fsum(lengths.values())
    for group in groups.values():
        length = math.fsum(lengths[cid] for cid in group["connector_ids"])
        group.update(length_pt=round(length, 3), length_share=round(length / total, 6) if total else None)
    return round(total, 3)


def audit_signals(scene, metrics=None):
    """Check optional legend mappings and flag potentially confusable classes."""
    from .scientific_color import _lightness, _opaque, rgb

    intent = scene.get("color_intent", {})
    signals, legend = intent.get("signals", {}), intent.get("legend", {})
    for key, mapping in (("signals", signals), ("legend", legend)):
        if not isinstance(mapping, dict) or not all(isinstance(s, str) and s.strip()
                                                    for s in (*mapping.keys(), *mapping.values())):
            raise ValueError(f"color_intent.{key} requires nonempty string keys and values")
    roles = {**scene.get("color_profile", {}).get("roles", {}), **intent.get("roles", {})}
    theme = load_theme(scene.get("theme", "acl_compact"))
    palette = {**theme["palette"], **scene.get("palette", {})}
    default, width = ("accent", theme["line_pt"]) if "theme" in scene else ("#2f776f", 1.3)

    def color(obj, fallback):
        value = obj.get("color", fallback)
        return _opaque(palette.get(value, value))

    variants, wires, paints = defaultdict(lambda: defaultdict(list)), {}, {}
    for wire in scene.get("connectors", []):
        cid = wire["id"]
        if cid in wires:
            raise ValueError(f"Duplicate signal connector {cid}")
        stroke = color(wire, default)
        dashed = bool(wire.get("dash_array") or wire.get("dashed"))
        pt = float(wire.get("width_pt", width))
        if not math.isfinite(pt) or pt <= 0:
            raise ValueError(f"Invalid signal width for {cid}")
        phase = wire.get("semantics", {}).get("phase")
        name = signals.get(cid) or phase or ("dashed" if dashed else roles.get(cid, "solid"))
        variants[name][stroke, dashed, pt].append(cid)
        wires[cid] = (stroke, dashed)
        if stroke not in paints:
            paints[stroke] = dict(lstar=_lightness(stroke),
                                  **{key: _simulate(rgb(stroke), m) for key, m in _CVD.items()})

    missing = (set(signals) | set(legend.values())) - set(wires)
    if missing:
        raise ValueError(f"Unknown signal or legend connector IDs: {sorted(missing)}")
    if legend:
        dividers = {obj["id"]: obj for obj in _dividers(scene)}
        for did, cid in legend.items():
            if did not in dividers:
                raise ValueError(f"Unknown legend divider {did}")
            obj = dividers[did]
            style = obj.get("style", "dashed")
            if style not in ("solid", "dashed") or (color(obj, "outline"), style == "dashed") != wires[cid]:
                raise ValueError(f"Legend {did} must match connector {cid} in color and dash style")
            if style == "dashed" and "bbox" in obj:
                # RichDrawing.divider draws one solid segment when size <= 6 pt.
                axis = int(obj.get("axis") == "y")
                if obj["bbox"][axis + 2] - obj["bbox"][axis] <= 6:
                    raise ValueError(f"Legend {did} is too short to display dashes for {cid}")

    groups = {}
    for name, styles in sorted(variants.items()):
        ids = sorted(cid for members in styles.values() for cid in members)
        groups[name] = dict(count=len(ids), connector_ids=ids, styles=[
            dict(color=stroke, lstar=round(paints[stroke]["lstar"], 4), dashed=dash,
                 width_pt=pt, connector_ids=sorted(members))
            for (stroke, dash, pt), members in sorted(styles.items())])
    pairs = [_pair(a, b, groups, paints) for a, b in combinations(groups, 2)]
    review = sum(row["review"] for row in pairs)
    unencoded = sum(bool(row["unencoded_example"]) for row in pairs)
    warnings = []
    if review:
        warnings.append(f"Review {review} signal pair(s) in grayscale or simulated red-green vision. "
                        f"{unencoded} lack distinct dashes or widths. Check labels at print size.")
    report = dict(method=dict(cvd="Machado 2009 severity 1.0, linear sRGB, D65 Lab",
                              delta_lstar=_GRAY, delta_e76=_CVD_DISTANCE, width_ratio=_WIDTH_RATIO),
                  groups=groups, pairs=pairs, legend=dict(sorted(legend.items())),
                  review_count=review, warnings=warnings)
    if metrics is not None:
        report["total_length_pt"] = _lengths(groups, metrics, wires)
    return report
