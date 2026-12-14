"""Bind planned keys and direct labels to rendered scene primitives (standard library only)."""
from __future__ import annotations

from collections import defaultdict
import math
import re
import unicodedata

from .review_contracts import need, nodes, nonempty
from .themes import load_theme


_KINDS = ("signal", "category", "shape", "abbreviation", "scale")
_TEXT = ("text", "math", "badge", "panel_label")
_FRAMES = ("box", "group_panel", "operator")


def _visible(value):
    return nonempty(value) and any(unicodedata.category(c)[0] not in "CZ" for c in value)


def _entries(blueprint):
    explanation = blueprint.get("explanation")
    plan = explanation.get("legend") if isinstance(explanation, dict) else None
    need(isinstance(plan, dict) and _visible(plan.get("reason"))
         and not plan["reason"].strip().upper().startswith("REPLACE:"), "Explain the legend or its omission")
    rows = plan.get("entries")
    need(isinstance(rows, list), "legend.entries must be a list")
    labels, samples = set(), set()
    for row in rows:
        need(isinstance(row, dict) and row.get("kind") in _KINDS, "Unknown legend kind")
        label, kind = row.get("label_id"), row["kind"]
        need(nonempty(label) and label not in labels and _visible(row.get("text")),
             "Each legend entry needs a distinct label_id and its visible text")
        labels.add(label)
        if "sample_id" in row:
            key = row["sample_id"]
            need(kind in ("signal", "category", "shape") and nonempty(key) and key not in samples,
                 f"{label}: invalid or reused legend sample")
            samples.add(key)
        selectors = {"signal", "targets", "series_id"} & row.keys()
        need(len(selectors) == 1, f"{label}: use exactly one legend selector")
        if "targets" in selectors:
            targets = row["targets"]
            need(isinstance(targets, list) and targets and all(nonempty(t) for t in targets)
                 and len(set(targets)) == len(targets), f"{label}: invalid legend targets")
        else:
            field = "signal" if kind == "signal" else "series_id"
            need(kind in ("signal", "category") and nonempty(row.get(field)),
                 f"{label}: invalid {kind} selector")
        if kind == "abbreviation":
            term = row.get("term")
            need(_visible(term) and term in row["text"] and any(c.isalnum() for c in row["text"].replace(term, "")),
                 f"{label}: include both the abbreviation and its explanation")
        if "ticks" in row:
            ticks = row["ticks"]
            need(kind == "scale" and isinstance(ticks, list) and len(ticks) >= 2, f"{label}: invalid scale ticks")
            for tick in ticks:
                need(isinstance(tick, dict) and nonempty(tick.get("label_id")) and tick["label_id"] not in labels
                     and _visible(tick.get("text")) and type(tick.get("value")) in (int, float)
                     and math.isfinite(tick["value"]), f"{label}: invalid numerical tick")
                labels.add(tick["label_id"])
    need(not labels & samples, "A legend sample cannot be its own label")
    return rows


def validate_legend_plan(blueprint, mechanism):
    """Preflight known graph obligations, deferring scene selectors until layout."""
    rows = _entries(blueprint)
    phases = {d["id"]: d.get("phase") for d in mechanism.get("dependencies", [])}
    bindings = [d for d in blueprint.get("dependency_bindings", []) if d.get("representation") == "connector"]
    wires = {cid for d in bindings for cid in d["connector_ids"]}
    signal_rows = [row for row in rows if row["kind"] == "signal"]
    listed = {cid for row in signal_rows for cid in row.get("targets", [])}
    if "dependency_bindings" in blueprint:
        need(listed <= wires and (wires or not signal_rows), "Legend references unplanned connectors")
    mixed = len({phases.get(d["id"]) for d in bindings}) > 1
    if mixed or any("reverse" in d.get("connector_directions", []) for d in bindings):
        need(any("signal" in r for r in signal_rows) or listed == wires,
             "Legend must explain mixed phases or bidirectional connectors")
    return dict(status="pass", entries=len(rows), planned_connectors=len(wires))


def _positive(value):
    return type(value) in (int, float) and math.isfinite(value) and value > 0


def _rect(obj):
    box = obj.get("bbox")
    need(isinstance(box, (list, tuple)) and len(box) == 4
         and all(type(v) in (int, float) and math.isfinite(v) for v in box)
         and box[0] < box[2] and box[1] < box[3], f"{obj.get('id')}: missing visible legend geometry")
    return box


def _near(label, item):
    """Require adjacent rows or columns. A shared page or container is insufficient."""
    a, b = _rect(label), _rect(item)
    gap = [max(0, a[i] - b[i+2], b[i] - a[i+2]) for i in (0, 1)]
    aligned = any(abs(a[i]+a[i+2]-b[i]-b[i+2]) <= max(a[i+2]-a[i], b[i+2]-b[i])
                  for i in (0, 1))
    return aligned and max(gap) <= 1.5 * label.get("font_size", 10)


def _marks(plot):
    """Use renderer paths, not display names or positions in the flat object list."""
    pid = plot["id"]
    dual = plot.get("plot_type") == "dual_curve"
    grouped = plot.get("plot_type", "group_bars" if "group_bars" in plot else "basic") == "group_bars"
    fields = ("groups",) if grouped else ("series", "bars", "vectors", "points")
    for field in fields:
        if field == "points":
            # The shorthand renderer constructs a fresh solid 1.2 pt curve.
            items = [dict(plot, stroke_width=1.2)] if plot.get("points") else []
        else:
            items = plot.get(field, plot.get("group_bars", []) if grouped else [])
        for index, item in enumerate(items):
            mid = f"{pid}.{field}" + ("" if field == "points" else f".{index}")
            mark = dict(item, id=mid, type=field, parent=pid, bbox=plot.get("bbox"))
            mark.pop("_native", None)
            if field == "points":
                mark.pop("legend_kind", None)
            if field == "bars":
                if item["y"] == item.get("base", 0):
                    continue  # A valid zero has no painted rectangle.
                x0, y0, x1, y1 = _rect(plot)
                lo, hi = plot.get("xlim", [0, 1])
                need(hi > lo, f"{pid}: invalid plot range")
                inset = plot.get("inset_pt", 2)
                center, width = item["x"], item["width"]
                factor = (x1 - x0 - 2 * inset) / (hi - lo)
                left = x0 + inset + (center - width / 2 - lo) * factor
                mark["bbox"] = [left, y0, left + width * factor, y1]
                mark.setdefault("fill", "#5f82bd")
            elif grouped:
                mark["fill"] = item.get("color", f"series_{1+index%5}")
            elif field == "vectors":
                mark.setdefault("color", "#4b6f9d")
                mark.setdefault("stroke_width", 1)
            else:
                mark.setdefault("color", f"series_{index+1}" if dual else "#2f776f")
                mark.setdefault("stroke_width", 1.2)
            if (grouped or field == "vectors" or (dual and field == "series")) and "label" in item:
                mark["_native"] = str(item["label"])
            yield mark


class _Evidence:
    def __init__(self, scene):
        self.scene = scene
        self.objects = nodes(scene)
        self.wires = {c["id"]: c for c in scene.get("connectors", [])}
        need(len(self.wires) == len(scene.get("connectors", [])) and not self.objects.keys() & self.wires.keys(),
             "Duplicate legend connector ID")
        self.intent = scene.get("color_intent", {})
        self.theme = load_theme(scene.get("theme", "acl_compact"))
        self.palette = {**self.theme["palette"], **scene.get("palette", {})}
        self.signals = defaultdict(list)
        self.series = defaultdict(list)
        self.required = {}
        self._connectors()
        self._inventory()

    def color(self, value):
        need(nonempty(value), "Missing legend paint")
        value = self.palette.get(value, value)
        value = {"black": "#000000", "white": "#FFFFFF"}.get(value, value)
        need(isinstance(value, str) and re.fullmatch(r"#[\da-fA-F]{3}(?:[\da-fA-F]{3})?", value),
             f"Invalid or invisible legend paint: {value!r}")
        return (value if len(value) == 7 else "#" + "".join(c*2 for c in value[1:])).upper()

    def style(self, obj):
        """Resolve the same defaults as Scene.connector, RichDrawing.divider and _plot_basic."""
        kind = obj.get("type")
        if kind == "divider":
            x0, y0, x1, y1 = _rect(obj)
            length = y1-y0 if obj.get("axis") == "y" else x1-x0
            width = obj.get("stroke_width", min(x1-x0, y1-y0, .7)/2)
            style = obj.get("style", "dashed")
            need(style in ("solid", "dashed") and (style != "dashed" or length > 6)
                 and _positive(width) and length > width, f"{obj['id']}: invisible or too short legend divider")
            return "line", self.color(obj.get("color", "outline")), width, style == "dashed"
        if kind in ("points", "series", "vectors"):
            need(_positive(obj["stroke_width"]), f"{obj['id']}: invalid plot line width")
            return "line", self.color(obj["color"]), obj["stroke_width"], False
        if obj["id"] in self.wires:
            themed = "theme" in self.scene
            width = obj.get("width_pt", self.theme["line_pt"] if themed else 1.3)
            need(_positive(width), f"{obj['id']}: invalid legend line width")
            return ("line", self.color(obj.get("color", "accent" if themed else "#2f776f")), width,
                    bool(obj.get("dash_array") or obj.get("dashed")))
        need(kind in (*_FRAMES, "bars", "groups"), f"{obj['id']}: expected a visible color swatch")
        need(obj.get("opacity", 1) == 1 and not obj.get("gradient"), "Use a solid swatch or direct label")
        default = "surface_end" if "theme" in self.scene and kind != "operator" else "white"
        return "fill", self.color(obj.get("fill", default))

    def _connectors(self):
        mapping = self.intent.get("signals", {})
        self.keys = self.intent.get("legend", {})
        for values in (mapping, self.keys):
            need(isinstance(values, dict) and all(nonempty(k) and nonempty(v) for k, v in values.items()),
                 "Invalid signal or legend mapping")
        need((set(mapping) | set(self.keys.values())) <= self.wires.keys(), "Unknown legend connector")
        roles = {**self.scene.get("color_profile", {}).get("roles", {}), **self.intent.get("roles", {})}
        styles = set()
        for cid, wire in self.wires.items():
            style = self.style(wire)
            phase = wire.get("semantics", {}).get("phase")
            group = mapping.get(cid) or phase or ("dashed" if style[-1] else roles.get(cid, "solid"))
            self.signals[group].append(cid)
            styles.add((style, phase, bool(wire.get("bidirectional")), self.color(wire.get("head_color", style[1]))))
        if (mapping or self.keys or len(self.signals) > 1 or len(styles) > 1
                or any(s[-1] or both or head != s[1] for s, _, both, head in styles)):
            self.required.update(dict.fromkeys(self.wires, "signal"))

    def _inventory(self):
        siblings, boxes = defaultdict(list), {}
        for oid, obj in list(self.objects.items()):
            if obj["type"] == "mini_plot":
                marks = list(_marks(obj))
                for mark in marks:
                    key = mark["id"]
                    need(key not in self.objects and key not in self.wires, f"Ambiguous mark ID {key}")
                    self.objects[key] = mark
                for family in (("series", "points"), ("bars", "groups"), ("vectors",)):
                    members = [m for m in marks if m["type"] in family and "color_value" not in m]
                    if len(members) > 1 and ("bars" not in family or len({self.style(m) for m in members}) > 1):
                        self.required.update({m["id"]: "category" for m in members})
                if (len(marks) == 1 and marks[0]["type"] in ("points", "series")
                        and "series_id" not in marks[0] and obj.get("parent")):
                    siblings[obj["parent"]].append(oid)
            if obj["type"] == "operator" and obj.get("op", "add") not in ("add", "+", "mul", "x"):
                self.required[oid] = "shape"
            if obj["type"] == "box" and self.intent.get("type") == "categorical" and obj.get("fill") != "none":
                boxes[oid] = self.style(obj)
        for peers in siblings.values():
            if len(peers) > 1:
                self.required.update(dict.fromkeys(peers, "shape"))
        if len(set(boxes.values())) > 1:
            self.required.update(dict.fromkeys(boxes, "category"))
        for key, obj in self.objects.items():
            if "series_id" in obj and obj["type"] not in (*_TEXT, "mini_plot"):
                need(nonempty(obj["series_id"]), f"{key}: invalid series identity")
                self.series[obj["series_id"]].append(key)
                self.required[key] = "category"
            if "color_value" in obj:
                self.required[key] = "scale"
            if "legend_kind" in obj:
                need(obj["legend_kind"] in _KINDS[1:], f"{key}: unknown legend_kind")
                need(self.required.get(key, obj["legend_kind"]) == obj["legend_kind"],
                     f"{key}: legend_kind conflicts with its rendered encoding")
                self.required[key] = obj["legend_kind"]

    def background(self, obj):
        parent, seen = obj.get("parent"), set()
        while parent is not None:
            need(parent in self.objects and parent not in seen, f"{obj['id']}: invalid legend parent")
            seen.add(parent)
            container = self.objects[parent]
            default = "surface_end" if "theme" in self.scene else (
                "none" if container["type"] == "group_panel" else "white")
            paint = container.get("fill", default)
            if paint != "none":
                return self.color(paint)
            parent = container.get("parent")
        return self.color(self.scene.get("background", "white"))

    def check_label(self, row, targets):
        lid = row["label_id"]
        if lid.endswith(":label") and lid[:-6] in targets:
            owner = lid[:-6]
            if owner in self.wires and self.wires[owner].get("label"):
                wire = self.wires[owner]
                label = wire["label"]
                label = dict(label) if isinstance(label, dict) else {"text": label}
                label.update(id=lid, type="text", parent=None, bbox=wire.get("label_bbox", label.get("bbox")))
                label.setdefault("fill", "white")
            else:
                mark = self.objects.get(owner, {})
                need(mark.get("type") in ("series", "groups", "vectors") and mark.get("_native") == row["text"],
                     f"{lid}: missing visible plot label")
                if mark["type"] == "series":
                    need(mark["stroke_width"] == 1.2, f"{lid}: dual_curve key has a fixed 1.2 pt width")
                return None
        else:
            label = self.objects.get(lid, {})
        kind = label.get("type")
        text = label.get("text", label.get("latex") if kind == "math" else None)
        need(kind in _TEXT and _visible(text) and text.split() == row["text"].split(),
             f"{lid}: legend text does not match the visible label")
        size = label.get("font_size", 12 if kind == "math" else 10)
        minimum = self.scene.get("min_math_pt", 6) if kind == "math" else self.scene.get("min_text_pt", 8)
        need(_positive(size) and size >= minimum and _positive(label.get("opacity", 1)),
             f"{lid}: hidden or undersized legend text")
        background = label.get("fill", "none") if kind in ("badge", "panel_label") or lid.endswith(":label") else "none"
        background = self.background(label) if background == "none" else self.color(background)
        default = "ink" if "theme" in self.scene and kind != "math" else "#203542"
        need(self.color(label.get("color", default)) != background, f"{lid}: invisible legend text")
        if lid.endswith(":label") and label.get("bbox") is None:
            return None  # Scene.connector centers an unpositioned label on its own route.
        x0, y0, x1, y1 = _rect(label)
        canvas = self.scene.get("canvas_pt")
        if canvas:
            w, h = (canvas["width_pt"], canvas["height_pt"]) if isinstance(canvas, dict) else canvas
            need(0 <= x0 < x1 <= w and 0 <= y0 < y1 <= h, f"{lid}: off-page legend text")
        return label

    def scale(self, row, targets):
        lid = row["label_id"]
        need(all("color_value" in self.objects[t] for t in targets), f"{lid}: missing numerical scale targets")
        domain = self.intent.get("domain", [])
        required = set(domain)
        if "center" in self.intent:
            required.add(self.intent["center"])
        if row.get("ticks"):
            values = {tick["value"] for tick in row["ticks"]}
            need(len(values) == len(row["ticks"]), f"{lid}: duplicate scale ticks")
            for tick in row["ticks"]:
                self.check_label(tick, [])
                literal = tick["text"].strip().strip("$").replace("−", "-")
                if re.fullmatch(r"[+-]?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?", literal):
                    need(float(literal) == tick["value"], f"{lid}: visible tick value mismatch")
        else:
            # Preserve scientific notation and distinguish minus from a range separator.
            text = row["text"].replace("−", "-")
            text = re.sub(r"(?<=\d)-(?=\d)", "–", text)
            values = {float(v) for v in re.findall(r"[+-]?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?", text)}
        need(len(values) >= 2 and required <= values, f"{lid}: show the scale bounds and any center")

    def direct(self, row, target, label):
        lid = row["label_id"]
        if label is None:
            need(lid == target + ":label", f"{lid}: native label belongs to another mark")
            return
        if row["kind"] == "signal":
            wire = self.wires[target]
            bound = wire.get("semantics", {}).get("label_id", wire.get("label_id"))
            need(lid == target + ":label" or lid == bound, f"{lid}: unrelated to connector {target}")
            # Bounding envelope only. Exact route ownership remains a print-proof check.
            points = list(wire.get("waypoints", [])) + list(wire.get("control_points_pt", []))
            for end in ("from", "to"):
                port = wire.get(end, {})
                x, y, r, b = _rect(self.objects.get(port.get("id"), {}))
                offset = port.get("offset", 0)
                xmid, ymid = (x+r)/2 + offset, (y+b)/2 + offset
                points.append({"left": (x, ymid), "right": (r, ymid),
                               "top": (xmid, y), "bottom": (xmid, b)}[port["port"]])
            for lane in self.scene.get("lanes", []):
                if lane["id"] == wire.get("lane"):
                    x, y, r, b = _rect(lane)
                    points.append(((x+r)/2, (y+b)/2))
            xs, ys = zip(*points)
            item = dict(bbox=[min(xs)-.5, min(ys)-.5, max(xs)+.5, max(ys)+.5])
        else:
            item = self.objects[target]
            if row["kind"] == "abbreviation":
                text = item.get("text", item.get("latex", ""))
                need(item["type"] in _TEXT and nonempty(text) and row["term"] in text,
                     f"{target}: missing abbreviation")
                self.check_label(dict(label_id=target, text=text), [])
                return  # A glossary may be separate if it repeats the actual term.
            need(item["type"] not in _TEXT and _positive(item.get("opacity", 1)),
                 f"{target}: expected a mark, not a legend label")
        need(_near(label, item), f"{lid}: direct label too far from {target}")

    def match(self, row, targets, sample, label):
        key = self.objects.get(sample)
        need(key and sample not in targets and _positive(key.get("opacity", 1))
             and label and _near(label, key), f"{sample}: missing, hidden or detached legend sample")
        if row["kind"] == "signal":
            need(key["type"] == "divider" and self.keys.get(sample, targets[0]) in targets,
                 f"{sample}: signal legend must reference its actual divider")
            groups = self.intent.get("signals", {})
            need(len({groups.get(cid) for cid in targets}) == 1
                 and len({bool(self.wires[cid].get("bidirectional")) for cid in targets}) == 1,
                 f"{sample}: mixed arrow or signal classes require separate labels")
        if row["kind"] == "category":
            need(key["type"] in ("box", "divider"), f"{sample}: expected a box or divider key")
        if row["kind"] == "shape":
            need(key["type"] in ("operator", "icon"), f"{sample}: use a native shape key or direct label")
            def glyph(obj):
                if obj["type"] == "icon":
                    return "icon", obj.get("icon", obj.get("name"))
                return obj["type"], obj.get("op", "add"), obj.get("shape", "circle")
            style = glyph(key)
            need(all(glyph(self.objects[t]) == style for t in targets), f"{sample}: shape mismatch")
            return style
        style = self.style(key)
        if style[0] == "line":
            need(style[1] != self.background(key), f"{sample}: invisible legend sample")
        for target in targets:
            obj = self.wires.get(target) or self.objects[target]
            need(obj.get("type") != "groups", f"{target}: use direct labels for translucent bands")
            need(self.style(obj) == style, f"{sample}: color, width or dash mismatch with {target}")
            if "head_color" in obj:
                need(self.color(obj["head_color"]) == style[1], f"{target}: separate head color needs a direct label")
            if "series_id" in key:
                need(key["series_id"] == obj.get("series_id"), f"{sample}: different series from {target}")
        return style


def audit_legend(scene, blueprint):
    """Reconcile each planned key against every covered item, including inferred obligations."""
    rows = _entries(blueprint)
    audit = _Evidence(scene)
    covered, samples, styles, bindings, terms = {}, set(), {}, [], set()
    for row in rows:
        kind, lid = row["kind"], row["label_id"]
        sample = row.get("sample_id")
        if "signal" in row:
            targets = audit.signals.get(row["signal"], [])
        elif "series_id" in row:
            targets = [t for t in audit.series.get(row["series_id"], []) if t != sample]
        else:
            targets = row["targets"]
        available = audit.wires if kind == "signal" else audit.objects
        need(targets and set(targets) <= available.keys(), f"{lid}: missing legend targets")
        if kind == "signal" and not sample:
            matches = [key for key, cid in audit.keys.items() if cid in targets]
            need(len(matches) <= 1, f"{lid}: ambiguous legend samples")
            sample = matches[0] if matches else None
        label = audit.check_label(row, targets)
        if label and "series_id" in label:
            need(kind == "category" and all(available[t].get("series_id") == label["series_id"] for t in targets),
                 f"{lid}: legend label belongs to another series")
        if sample:
            need(sample not in samples, f"{sample}: reused legend key")
            style = audit.match(row, targets, sample, label)
            need(styles.setdefault((kind, style), row["text"]) == row["text"],
                 f"{sample}: indistinguishable legend samples need direct labels")
            samples.add(sample)
        elif kind == "scale":
            need(label, f"{lid}: a scale needs visible text")
            audit.scale(row, targets)
        else:
            need(kind == "abbreviation" or len(targets) == 1 or "series_id" in row,
                 f"{lid}: use a matching sample or label each mark directly")
            for target in targets:
                audit.direct(row, target, label)
        for target in targets:
            if kind == "abbreviation":
                term = target, row["term"]
                need(term not in terms and covered.get(target, kind) == kind, f"{target}: duplicate abbreviation")
                terms.add(term)
            else:
                need(target not in covered, f"{target}: duplicate legend entry")
            covered[target] = kind
        bindings.append(dict(kind=kind, label_id=lid, sample_id=sample, targets=sorted(targets)))
    need(set(audit.keys) <= samples and not samples & covered.keys(), "Orphaned or self-referencing legend key")
    missing = sorted(t for t, kind in audit.required.items() if t not in samples and covered.get(t) != kind)
    need(not missing, f"Missing legend or direct labels for {missing}")
    return dict(status="pass", entries=len(rows), samples=len(samples), targets=len(covered),
                connectors=len(audit.wires), bindings=bindings)
