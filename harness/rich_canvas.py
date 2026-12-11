"""Rich SVG primitives and vector PDF gradient conversion for the Scene IR."""

from __future__ import annotations

import math
import re
from xml.etree import ElementTree as XML

import fitz

from .icons import contours

_NUMBER = rb"[-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][-+]?\d+)?"
_RGB = re.compile(rb"(?<!\S)(" + _NUMBER + rb")\s+(" + _NUMBER + rb")\s+(" + _NUMBER + rb")\s+rg\b")
_RGB_STROKE = re.compile(rb"(?<!\S)(" + _NUMBER + rb")\s+(" + _NUMBER + rb")\s+(" + _NUMBER + rb")\s+(?:RG|SCN)\b")
_PATH_FILL = re.compile(rb"\s+((?:(?:" + _NUMBER + rb"|re|[mlcqhvb])\s+)+)(f\*?)(?=$|[\s/])")
_STROKE_TAIL = re.compile(rb"[\s\S]*?\bS(?=$|[\s/])")


def fmt(value):
    return f"{value:.9f}".rstrip("0").rstrip(".") or "0"


def _coord(point):
    return " ".join(fmt(v) for v in point)


def _color_components(color):
    color = {"black": "#000000", "white": "#ffffff"}.get(color, color).lstrip("#")
    if len(color) == 3:
        color = "".join(char * 2 for char in color)
    return tuple(int(color[i:i+2], 16) for i in (0, 2, 4))


def _rgb_array(color):
    return "[" + " ".join(fmt(channel / 255) for channel in _color_components(color)) + "]"


def _pdf_function(stops):
    functions = [
        "<< /FunctionType 2 /Domain [0 1] /C0 " + _rgb_array(left[1]) +
        " /C1 " + _rgb_array(right[1]) + " /N 1 >>"
        for left, right in zip(stops, stops[1:])
    ]
    if len(functions) == 1:
        return functions[0]
    bounds = " ".join(fmt(offset) for offset, _ in stops[1:-1])
    encode = " ".join("0 1" for _ in functions)
    return ("<< /FunctionType 3 /Domain [0 1] /Bounds [" + bounds + "] "
            "/Encode [" + encode + "] /Functions [" + " ".join(functions) + "] >>")


def marked_gradients(svg_bytes, gradients):
    """Substitute unique solid markers during MuPDF's SVG-to-path conversion."""
    XML.register_namespace("", "http://www.w3.org/2000/svg")
    root = XML.fromstring(svg_bytes)
    used = {tuple(int(hexcolor[i:i+2], 16) for i in (0, 2, 4))
            for hexcolor in re.findall(r"#([a-fA-F0-9]{6})(?![a-fA-F0-9])", svg_bytes.decode("utf-8"))}
    for hexcolor in re.findall(r"#([a-fA-F0-9]{3})(?![a-fA-F0-9])", svg_bytes.decode("utf-8")):
        used.add(_color_components("#"+hexcolor))
    markers = {}
    counter = 0x10E010
    for element in root.iter():
        fill = element.get("fill", "")
        ref = fill[5:-1] if fill.startswith("url(#") and fill.endswith(")") else None
        if ref not in gradients:
            continue
        while _color_components(f"#{counter:06x}") in used:
            counter += 1
        replacement = f"#{counter:06x}"
        color = _color_components(replacement)
        used.add(color)
        element.set("fill", replacement)
        markers[color] = gradients[ref]
        counter += 1
    return XML.tostring(root), markers


def inject_pdf_shading(pdf_bytes, markers):
    """Turn the measured solid contours into PDF clips painted by axial shading."""
    with fitz.open(stream=pdf_bytes, filetype="pdf") as pdf:
        page = pdf[0]
        streams = page.get_contents()
        if len(streams) != 1:
            raise ValueError("SVG compiler emitted an unexpected PDF stream form")
        contents = page.read_contents()
        replacements = []
        resources = []
        seen = set()
        for match in _RGB.finditer(contents):
            rgb = tuple(round(255 * float(channel)) for channel in match.groups())
            if rgb not in markers:
                continue
            path_match = _PATH_FILL.match(contents, match.end())
            if path_match is None or rgb in seen:
                raise ValueError("Could not isolate one native gradient contour in the PDF")
            seen.add(rgb)
            definition = markers[rgb]
            name = f"PhaseAGradient{len(resources)}"
            xref = pdf.get_new_xref()
            pdf.update_object(xref, "<< /ShadingType 2 /ColorSpace /DeviceRGB /Coords [" +
                              " ".join(fmt(v) for v in definition["axis"]) + "] /Function " +
                              _pdf_function(definition["stops"]) + " /Extend [true true] >>")
            resources.append(f"/{name} {xref} 0 R")
            contour, fill_op = path_match.groups()
            clip = b"W*" if fill_op == b"f*" else b"W"
            command = b" q " + contour + b" " + clip + b" n /" + name.encode() + b" sh Q "
            replacements.append((match.end(), path_match.end(), command))
        if seen != set(markers):
            raise ValueError("The PDF compiler did not preserve every gradient paint marker")
        for start, end, replacement in reversed(replacements):
            contents = contents[:start] + replacement + contents[end:]
        resource_type, value = pdf.xref_get_key(page.xref, "Resources")
        if resource_type == "xref":
            owner, key = int(value.split()[0]), "Shading"
        else:
            owner, key = page.xref, "Resources/Shading"
        pdf.xref_set_key(owner, key, "<<" + " ".join(resources) + ">>")
        pdf.update_stream(streams[0], contents)
        return pdf.tobytes(garbage=0, deflate=True, no_new_id=True)


def marked_dashes(svg_bytes):
    """Substitute unique stroke color markers so MuPDF preserves dash definitions into PDF."""
    XML.register_namespace("", "http://www.w3.org/2000/svg")
    root = XML.fromstring(svg_bytes)
    used = {tuple(int(hexcolor[i:i+2], 16) for i in (0, 2, 4))
            for hexcolor in re.findall(r"#([a-fA-F0-9]{6})(?![a-fA-F0-9])", svg_bytes.decode("utf-8"))}
    for hexcolor in re.findall(r"#([a-fA-F0-9]{3})(?![a-fA-F0-9])", svg_bytes.decode("utf-8")):
        used.add(_color_components("#" + hexcolor))
    markers = {}
    counter = 0x10D010
    for element in root.iter():
        dash = element.get("stroke-dasharray", "")
        stroke = element.get("stroke", "none")
        if not dash or dash == "none" or stroke == "none":
            continue
        vals = [float(v) for v in re.split(r"[,\s]+", dash.strip()) if v]
        if not vals:
            continue
        while _color_components(f"#{counter:06x}") in used:
            counter += 1
        replacement = f"#{counter:06x}"
        color = _color_components(replacement)
        used.add(color)
        orig_rgb = _color_components(stroke)
        element.set("stroke", replacement)
        markers[color] = {"stroke_rgb": orig_rgb, "dashes": vals}
        counter += 1
    return (XML.tostring(root), markers) if markers else (svg_bytes, {})


def open_degenerate_strokes(body):
    """MuPDF emits two-point SVG polylines as zero-area closed rectangles.

    Dashing that rectangle paints both directions and can fill every gap. Keep
    each such stroke an open, single traversal before applying native dashes.
    """
    pattern = re.compile(rb"(?<!\S)(" + _NUMBER + rb")\s+(" + _NUMBER + rb")\s+(" +
                         _NUMBER + rb")\s+(" + _NUMBER + rb")\s+re(?=$|[\s/])")
    def replace(match):
        x,y,w,h = map(float, match.groups())
        if abs(w) > 1e-9 and abs(h) > 1e-9:
            return match[0]
        return (fmt(x) + " " + fmt(y) + " m " + fmt(x+w) + " " + fmt(y+h) + " l").encode()
    return pattern.sub(replace, body)


def inject_pdf_dashes(pdf_bytes, dash_markers):
    """Restore real stroke colors and inject native PDF dash operators `[a b] 0 d`."""
    if not dash_markers:
        return pdf_bytes
    with fitz.open(stream=pdf_bytes, filetype="pdf") as pdf:
        page = pdf[0]
        streams = page.get_contents()
        if len(streams) != 1:
            raise ValueError("SVG compiler emitted an unexpected PDF stream form")
        contents = page.read_contents()
        replacements = []
        seen = set()
        for match in _RGB_STROKE.finditer(contents):
            rgb = tuple(round(255 * float(channel)) for channel in match.groups())
            if rgb not in dash_markers:
                continue
            tail = _STROKE_TAIL.match(contents, match.end())
            if tail is None or rgb in seen:
                raise ValueError("Could not isolate one dashed vector stroke in the PDF")
            seen.add(rgb)
            spec = dash_markers[rgb]
            orig = " ".join(fmt(c / 255.0) for c in spec["stroke_rgb"]).encode()
            dash_arr = " ".join(fmt(v) for v in spec["dashes"]).encode()
            # Keep line-width/color graphics state intact for subsequent MuPDF SCN/S ops;
            # switch dash & butt-cap for this stroke only, then restore solid & round-cap.
            body = open_degenerate_strokes(contents[match.end():tail.end()])
            rep = b" " + orig + b" RG 0 J [" + dash_arr + b"] 0 d" + body + b" [] 0 d 1 J "
            replacements.append((match.start(), tail.end(), rep))
        if seen != set(dash_markers):
            raise ValueError("The PDF compiler did not preserve every dashed stroke marker")
        for start, end, rep in reversed(replacements):
            contents = contents[:start] + rep + contents[end:]
        pdf.update_stream(streams[0], contents)
        return pdf.tobytes(garbage=0, deflate=True, no_new_id=True)


def _toward(a, b, distance):
    length = math.dist(a, b)
    return tuple(x + (y-x)*distance/length for x, y in zip(a, b))


def _path(points):
    return "M " + " L ".join(_coord(point) for point in points)


def _crossing(a, b, c, d):
    if a[1] != b[1] or c[0] != d[0]:
        return None
    x, y = c[0], a[1]
    if min(a[0], b[0]) < x < max(a[0], b[0]) and min(c[1], d[1]) < y < max(c[1], d[1]):
        return x, y
    return None


def route_crossing(a, b, c, d):
    return _crossing(a, b, c, d) or _crossing(c, d, a, b)


def orthogonal_path(points, radius, crossings, gap, head=0):
    """Round eligible corners; interrupt strokes only inside straight segments."""
    cuts = [0.0]
    for a, pivot, b in zip(points, points[1:], points[2:]):
        straight = a[0] == pivot[0] == b[0] or a[1] == pivot[1] == b[1]
        cuts.append(0 if straight else min(radius, math.dist(a, pivot)/2, math.dist(pivot, b)/2))
    cuts.append(0.0)
    commands = ["M " + _coord(points[0])]
    for i, (a,b) in enumerate(zip(points, points[1:])):
        length = math.dist(a,b)
        lo, hi = cuts[i], length - cuts[i+1]
        clearance_hi = hi - (head if i + 2 == len(points) else 0)
        ranges = []
        for point in crossings.get(i, []):
            distance = math.dist(a, point)
            if lo < distance - gap / 2 < distance + gap / 2 < clearance_hi:
                ranges.append((distance - gap / 2, distance + gap / 2))
        cursor = lo
        for start, end in sorted(ranges):
            if start >= cursor:
                commands += ["L " + _coord(_toward(a, b, start)), "M " + _coord(_toward(a, b, end))]
                cursor = end
            elif end > cursor:
                # Reposition the preceding move so nearby overlapping gaps merge.
                commands[-1] = "M " + _coord(_toward(a, b, end))
                cursor = end
        commands.append("L " + _coord(_toward(a, b, hi)))
        if cuts[i+1]:
            after = _toward(b, points[i+2], cuts[i+1])
            commands.append("Q " + _coord(b) + " " + _coord(after))
    return " ".join(commands)


class RichDrawing:
    """Rich drawing operations on the legacy Scene's normalized point geometry."""

    def gradient_fill(self, declaration, rect):
        if declaration is True:
            declaration = {"stops": [[0, "surface_start"], [1, "surface_end"]]}
        if not isinstance(declaration, dict):
            raise ValueError("Gradient must be true or an object")
        stops = declaration.get("stops", [[0, "surface_start"], [1, "surface_end"]])
        parsed = []
        for stop in stops:
            offset, color = (stop["offset"], stop["color"]) if isinstance(stop, dict) else stop
            if (not isinstance(offset, (int, float)) or isinstance(offset, bool)
                    or not math.isfinite(offset) or not 0 <= offset <= 1):
                raise ValueError("Gradient stop offsets must be finite and inside [0,1]")
            color = self.color(color)
            if color == "none":
                raise ValueError("Gradient stops must be opaque colors")
            parsed.append((offset, color))
        if len(parsed) < 2 or any(a[0] >= b[0] for a,b in zip(parsed, parsed[1:])):
            raise ValueError("A gradient needs at least two strictly ordered stops")
        if parsed[0][0] != 0:
            parsed.insert(0, (0, parsed[0][1]))
        if parsed[-1][0] != 1:
            parsed.append((1, parsed[-1][1]))
        x0,y0,x1,y1 = rect
        direction = declaration.get("direction", "vertical")
        axes = {"vertical": (x0,y0,x0,y1), "horizontal": (x0,y0,x1,y0),
                "diagonal": (x0,y0,x1,y1)}
        if direction not in axes:
            raise ValueError(f"Unknown gradient direction: {direction!r}")
        axis = axes[direction]
        number = len(self.gradients)
        gradient_id = f"_scene_gradient_{number}"
        existing = set(self.entries) | {connector["id"] for connector in self.connectors}
        while gradient_id in existing or gradient_id in self.gradients:
            number += 1
            gradient_id = f"_scene_gradient_{number}"
        element = XML.SubElement(self.defs, "linearGradient", {
            "id": gradient_id, "gradientUnits": "userSpaceOnUse",
            **dict(zip(("x1","y1","x2","y2"), map(fmt,axis))),
        })
        for offset,color in parsed:
            XML.SubElement(element, "stop", {"offset":fmt(offset), "stop-color":color})
        self.gradients[gradient_id] = {"axis":axis,"stops":parsed,"bbox":tuple(rect)}
        return f"url(#{gradient_id})"

    def rich_frame(self, node, obj, radius):
        owner, rect = obj["id"], obj["bbox"]
        themed = self.use_theme
        default_fill = "none" if obj["type"] == "group_panel" else "white"
        default_stroke = "none" if obj["type"] == "group_panel" else "#78958f"
        fill = obj.get("fill", "surface_end" if themed else default_fill)
        stroke = obj.get("stroke", "outline" if themed else default_stroke)
        default_grad = bool(themed and self.style.get("default_gradient", False) and "fill" not in obj)
        gradient = obj.get("gradient", default_grad)
        if gradient:
            fill = self.gradient_fill(gradient, rect)
        elevation = obj.get("elevation", 0)
        if type(elevation) is not int or elevation not in (0,1,2):
            raise ValueError("elevation must be 0, 1, or 2")
        opacity = obj.get("opacity", 1.0)
        dash = obj.get("dash_array")
        if dash is None and obj.get("dashed"):
            dash = "3.2,2.2"
        if hasattr(self, "frame_style_records"):
            self.frame_style_records.append({
                "id": owner,
                "type": obj["type"],
                "bbox": tuple(rect),
                "fill": str(fill),
                "stroke": str(stroke),
                "radius_pt": float(radius),
                "has_gradient": bool(gradient),
                "elevation": int(elevation),
                "opacity": float(opacity),
                "has_accent_bar": bool(obj.get("accent_bar")),
                "dashed": bool(dash),
            })
        if elevation:
            x0,y0,x1,y1 = rect
            base_shadow = self.style.get("shadow_opacity", 0.035) or 0.035
            for spread, offset, op in ((1.5,2.8,0.65),(0.7,2.0,1),(0,1.5,1.35))[-(elevation+1):]:
                self.rect(node, owner, (x0-spread,y0+offset-spread,x1+spread,y1+offset+spread),
                          fill="shadow", opacity=base_shadow*op,
                          rx=radius+spread, role="decoration")
        frame_attrs = {"stroke_dasharray": dash} if dash else {}
        self.rect(node, owner, rect, role="frame", rx=radius, fill=fill, stroke=stroke,
                  opacity=opacity,
                  stroke_width=obj.get("stroke_width", self.style["outline_pt"] if themed else .8),
                  **frame_attrs)
        if obj.get("accent_bar"):
            bar = obj["accent_bar"]
            bar = {"color":bar} if isinstance(bar,str) else {} if bar is True else bar
            position = bar.get("position","top")
            size = bar.get("size_pt",2)
            pad = max(2,min(radius/2,5))
            x0,y0,x1,y1 = rect
            if not isinstance(size,(int,float)) or not 0 < size < min(x1-x0,y1-y0)-2*pad:
                raise ValueError("Invalid accent bar thickness")
            if position == "top":
                box = (x0+pad,y0+pad,x1-pad,y0+pad+size)
            elif position == "left":
                box = (x0+pad,y0+pad,x0+pad+size,y1-pad)
            else:
                raise ValueError("accent_bar.position must be top or left")
            self.rect(node, owner, box, fill=bar.get("color","accent"), rx=size/2)
        if obj.get("badge"):
            info = obj["badge"]
            info = {"text":str(info)} if not isinstance(info,dict) else info
            x0,y0,x1,y1 = rect
            box = info.get("bbox", (x0+max(radius,7), y0+8, x0+max(radius,7)+26, y0+24))
            self.badge(node, {**info, "bbox":box, "id":owner, "embedded":True})

    def badge(self,node,obj):
        x0,y0,x1,y1 = obj["bbox"]
        self.rect(node,obj["id"],obj["bbox"],fill=obj.get("fill","highlight"),
                  stroke=obj.get("stroke","none"),rx=(y1-y0)/2,
                  role="graphic" if obj.get("embedded") else "frame")
        self.text(node,{**obj,"align":"center","wrap":False,"font_size":obj.get("font_size",8),
                        "weight":obj.get("weight","bold"),"color":obj.get("color","ink")})

    def divider(self,node,obj):
        x0,y0,x1,y1 = obj["bbox"]
        style = obj.get("style","dashed")
        if style == "gradient":
            self.rect(node,obj["id"],obj["bbox"],fill=self.gradient_fill(
                obj.get("gradient",{"direction":"horizontal","stops":[[0,"outline"],[1,"surface_end"]]}),obj["bbox"]))
            return
        vertical = obj.get("axis") == "y"
        origin = y0 if vertical else x0
        end = y1 if vertical else x1
        size = end-origin
        count = max(1,math.ceil(size/6)) if style == "dashed" else 1
        if style not in {"dashed","solid"}:
            raise ValueError(f"Unsupported divider style: {style}")
        width = obj.get("stroke_width", min(x1-x0,y1-y0,0.7)/2)
        inset = width/2
        for i in range(count):
            start = origin+inset+(size-2*inset)*i/count
            finish = origin+inset+(size-2*inset)*(i+(0.57 if count>1 else 1))/count
            p,q = (((x0+x1)/2,start),((x0+x1)/2,finish)) if vertical else (
                (start,(y0+y1)/2),(finish,(y0+y1)/2))
            self.line(node,obj["id"],[p,q],obj.get("color","outline"),stroke_width=width)

    def rich_icon(self,node,obj):
        x0,y0,x1,y1 = obj["bbox"]
        width = obj.get("stroke_width",self.style["icon_line_pt"])
        size = min(x1-x0,y1-y0) - 2*obj.get("inset_pt",2)
        if size <= 0:
            raise ValueError("The icon has no usable space")
        scale = size/24
        transform = f"translate({fmt((x0+x1-size)/2)} {fmt((y0+y1-size)/2)}) scale({fmt(scale)})"
        fills = {"surface":obj.get("fill","highlight"),"line":"none",
                 "secondary":obj.get("upper_fill","surface_start"),"accent":obj.get("side_fill","surface_end")}
        for role,path in contours(obj.get("icon",obj.get("name"))):
            self.shape(node,obj["id"],"path",d=path,transform=transform,
                       fill=fills[role],stroke=obj.get("color","accent"),stroke_width=width/scale)

    def _motif_label(self,node,obj,text,rect,**options):
        self.text(node,{"id":obj["id"],"bbox":rect,"text":str(text),
                        "font_size":self.minima["text"],"wrap":False,**options})

    def group_bars(self,node,obj):
        groups = obj.get("groups",obj.get("group_bars"))
        if not isinstance(groups,list) or not groups:
            raise ValueError("group_bars requires a nonempty groups array")
        sizes = [item["value"] for item in groups]
        if any(isinstance(v,bool) or not isinstance(v,(int,float)) or not math.isfinite(v) or v<=0 for v in sizes):
            raise ValueError("group_bars values must be positive finite numbers")
        total = sum(sizes)
        if not math.isfinite(total):
            raise ValueError("group_bars total must be finite")
        threshold = obj.get("threshold")
        if threshold is not None and (not isinstance(threshold,(int,float)) or isinstance(threshold,bool)
                                       or not math.isfinite(threshold) or not 0 < threshold <= total):
            raise ValueError("group_bars threshold is outside the data range")
        cumulative = 0
        cut = total
        x0,y0,x1,y1 = obj["bbox"]
        top,bottom = y0+4,y1-14
        if bottom-top<8:
            raise ValueError("group_bars needs room for its band and labels")
        for i, (item, size) in enumerate(zip(groups,sizes)):
            left = x0+2+(x1-x0-4)*cumulative/total
            right = x0+2+(x1-x0-4)*(cumulative+size)/total
            chosen = threshold is None or cumulative<threshold
            if chosen:
                cut = cumulative+size
            self.rect(node,obj["id"],(left,top,right,bottom),
                      fill=item.get("color",f"series_{1+i%5}"),opacity=0.56 if chosen else 0.16,rx=1.2)
            if chosen:
                self.rect(node,obj["id"],(left,bottom-3,right,bottom),fill="highlight",opacity=.55)
            if "label" in item:
                self._motif_label(node,obj,item["label"],(left+1,top,right-1,bottom-1),align="center",color="ink")
            cumulative += size
        if threshold is not None:
            mark = x0+2+(x1-x0-4)*threshold/total
            for i in range(4):
                start = top+(bottom-top)*i/4
                self.line(node,obj["id"],[(mark,start),(mark,start+(bottom-top)/7)],"ink",stroke_width=.65)
            edge = x0+2+(x1-x0-4)*cut/total
            self.line(node,obj["id"],[(edge,top),(edge,bottom+.8)],"accent",stroke_width=1)
            self._motif_label(node,obj,obj.get("cut_label","k"),(max(x0,edge-9),bottom+2,min(x1,edge+9),y1-1),
                              align="center",weight="bold",color="accent")

    def dual_curve(self,node,obj):
        series = obj.get("series")
        if not isinstance(series,list) or len(series)!=2 or any(len(s["points"])<2 for s in series):
            raise ValueError("dual_curve requires two series with at least two points")
        x0,y0,x1,y1=obj["bbox"]
        colors = [s.get("color",f"series_{i+1}") for i,s in enumerate(series)]
        points = [s["points"] for s in series]
        shade=[]
        if obj.get("shade_between",True):
            if [p[0] for p in points[0]] != [p[0] for p in points[1]]:
                raise ValueError("dual_curve band requires shared sample x coordinates")
            shade=points[0]+list(reversed(points[1]))
        base={**obj,"bbox":(x0,y0,x1,y1-14),"series":[{**s,"color":c} for s,c in zip(series,colors)],
              "_between_polygon":shade}
        self._plot_basic(node,base)
        for i,(series_i,color) in enumerate(zip(series,colors)):
            left = x0+(x1-x0)*i/2+4
            right = x0+(x1-x0)*(i+1)/2
            self.line(node,obj["id"],[(left,y1-6),(left+7,y1-6)],color,stroke_width=1.2)
            self._motif_label(node,obj,series_i.get("label",f"Series {i+1}"),(left+10,y1-12,right,y1),color="ink")

    def tensor_stack(self,node,obj):
        x0,y0,x1,y1=obj["bbox"]
        slices=obj.get("slices",3)
        if type(slices) is not int or not 1<=slices<=7:
            raise ValueError("tensor_stack slices must be 1–7")
        slot=min((x1-x0)*.09,(y1-y0)*.10)
        depth=min((x1-x0)*.15,(y1-y0)*.20)
        left=x0+3
        top=y0+3+depth+slot*(slices-1)
        right=x1-3-depth-slot*(slices-1)
        bottom=y1-3
        if right-left<=4 or bottom-top<=4:
            raise ValueError("tensor_stack bounds too small")
        for i in reversed(range(slices)):
            x,y = left+i*slot,top-i*slot
            r,b = right+i*slot,bottom-i*slot
            faces = [
                ([(x,y),(x+depth,y-depth),(r+depth,y-depth),(r,y)],"surface_start"),
                ([(r,y),(r+depth,y-depth),(r+depth,b-depth),(r,b)],"accent"),
                ([(x,y),(r,y),(r,b),(x,b)],"surface_end"),
            ]
            for points,fill in faces:
                self.shape(node,obj["id"],"polygon",points=" ".join(_coord(p).replace(" ",",") for p in points),
                           fill=fill,stroke="outline",stroke_width=.72,
                           opacity=.85 if fill=="accent" else 1)
            if i==0:
                for j in (1,2):
                    self.line(node,obj["id"],[(x+(r-x)*j/3,y),(x+(r-x)*j/3,b)],"outline",stroke_width=.5)
                    self.line(node,obj["id"],[(x,y+(b-y)*j/3),(r,y+(b-y)*j/3)],"outline",stroke_width=.5)

    def encoder_block(self,node,obj):
        x0,y0,x1,y1=obj["bbox"]
        x0,y0,x1,y1=x0+3,y0+3,x1-3,y1-3
        height=y1-y0
        if min(x1-x0,height)<=6:
            raise ValueError("encoder_block needs room for its faces")
        face=min(5,(x1-x0)/9)
        points=[(x0,y0),(x1-face,y0+height*.22),(x1-face,y1-height*.22),(x0,y1)]
        for pts,color in [(points,"surface_end"),([points[1],(x1,points[1][1]-face),
                               (x1,points[2][1]-face),points[2]],"highlight")]:
            self.shape(node,obj["id"],"polygon",points=" ".join(_coord(p).replace(" ",",") for p in pts),
                       fill=color,stroke="accent",stroke_width=.85)
        if obj.get("label"):
            self._motif_label(node,obj,obj["label"],(x0+4,y0+3,x1-face-3,y1-3),align="center",color="ink")
