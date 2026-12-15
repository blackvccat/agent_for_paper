"""Evidence for art direction. No prescribed drawing, hue list or authorship score."""
from __future__ import annotations

from collections import Counter
from itertools import combinations
from pathlib import Path
import math

from .review_contracts import need, sha


def add_parser(commands):
    p = commands.add_parser("art-proof", help="Compare structure, rendered inks, reduction and a local detail")
    for key in ("svg", "alternate", "out-dir"):
        p.add_argument("--"+key, required=True, type=Path)
    p.add_argument("--focus", required=True, help="ID of the critical non-text mark or group")
    p.add_argument("--detail", required=True, help="ID of a distinct local mark needing scrutiny")


def _hex(rgb):
    return "#%02X%02X%02X" % rgb


def palette(img):
    """Area-weighted samples of actual flat ink, including composited fill/opacity.

    Ignore sparse antialiasing shades. These samples prioritise inspection, not
    the total count of allowable colours, and do not identify semantic groups.
    """
    from PIL import ImageColor
    n = img.width * img.height
    samples = []
    flat=img.getcolors(n)
    for count, rgb in sorted(flat, reverse=True):
        if count < max(12, n * .0007):
            break
        if max(rgb)-min(rgb) < 32 or any(math.dist(rgb, s) < 44 for s in samples):
            continue
        samples.append(rgb)
        if len(samples) == 5:
            break
    counts = {c:k for k,c in flat}
    swatches = {_hex(c):dict(grey=ImageColor.getcolor(_hex(c),"L"),
                              area_pct=round(100*counts[c]/n,3)) for c in samples}
    nearby = [[a,b] for a,b in combinations(swatches,2)
              if abs(swatches[a]["grey"]-swatches[b]["grey"]) <= 12]
    return swatches, nearby


def _concerns(tree, swatches, nearby):
    risks = []
    if swatches and max(value["area_pct"] for value in swatches.values()) > 30:
        risks.append("dominant_surface")
    if nearby:
        risks.append("grey_neighbours")
    loud = [ink for ink in swatches if max(bytes.fromhex(ink[1:]))-min(bytes.fromhex(ink[1:])) >= 120]
    if len(loud) >= 3 and swatches[loud[2]]["area_pct"] >= .35 * swatches[loud[0]]["area_pct"]:
        risks.append("competing_accents")
    if any(el.tag.split('}')[-1] in ("linearGradient","radialGradient","filter")
           or el.get("filter") or "opacity" in el.get("style","")
           or any(el.get(k) not in (None,"1","1.0") for k in ("opacity","fill-opacity","stroke-opacity"))
           for el in tree.iter()):
        risks.append("surface_effects")
    vb = tree.get("viewBox","").replace(","," ").split()
    if len(vb)==4:
        w,h = map(float,vb[2:])
        cards = Counter()
        for el in tree.iter():
            if el.tag.split('}')[-1] != 'rect':
                continue
            try:
                x,y = float(el.get("width")),float(el.get("height"))
            except (TypeError,ValueError):
                continue
            if x*y > w*h*.018:
                cards[round(x/w,2),round(y/h,2)] += 1
        if any(count>=3 for count in cards.values()):
            risks.append("repeated_frames")
    return risks


def _diff(a,b):
    from PIL import ImageChops
    return ImageChops.difference(a.convert("L"),b.convert("L"))


def _inset(image, box):
    """Magnify the local region only, preserving a little surrounding context."""
    x,y,u,v=box
    return image.crop((max(x-15,0),max(y-15,0),min(image.width,u+15),min(image.height,v+15)))


def _visible_edges(image):
    # Detect local transitions in any rendered channel, irrespective of polarity.
    from PIL import ImageChops, ImageFilter
    hi = image.filter(ImageFilter.MaxFilter(3))
    lo = image.filter(ImageFilter.MinFilter(3))
    r,g,b = ImageChops.subtract(hi,lo).split()
    return ImageChops.lighter(r,ImageChops.lighter(g,b)).point(lambda v:255 if v>=28 else 0)


def reading_layer(art, structure):
    """Show visible letter-dependent pixels. Neither a point-size estimate nor an aesthetic score."""
    from PIL import Image, ImageChops, ImageOps
    need(art.size==structure.size,"Mismatched type comparison")
    # White knockout letters and equal-luminance colour on colour also count.
    r,g,b=ImageChops.difference(art.convert("RGB"),structure.convert("RGB")).split()
    change=ImageChops.lighter(r,ImageChops.lighter(g,b))
    mask=change.point(lambda x:255 if x>=24 else 0)
    count=mask.histogram()[255]
    if not count:
        return None,None
    w,h=art.size
    # Locate the densest overlapping quarter-width / third-height window.
    # Store as fractions of the canvas so the reader can find it at print scale.
    ww,hh=max(1,w//4),max(1,h//3)
    def starts(length,window):
        return sorted(set(range(0,length-window+1,max(1,window//2)))|{length-window})
    best=-1
    for y in starts(h,hh):
        for x in starts(w,ww):
            hits=mask.crop((x,y,x+ww,y+hh)).histogram()[255]
            if hits>best:
                best=hits
                box=[round(z,4) for z in (x/w,y/h,(x+ww)/w,(y+hh)/h)]
    base=ImageOps.colorize(structure.convert("L"),"#9CA6A8","#FFFFFF")
    proof=Image.composite(Image.new("RGB",base.size,"#9D281F"),base,mask)
    return proof,dict(changed_area_pct=round(100*count/(w*h),3),
                      densest_rect=box,local_pct=round(100*best/(ww*hh),3))


def build(raw, other, focus, detail):
    from PIL import Image, ImageChops
    from .communication import png, strip_labels
    from .divergence import vector, distance, signature, raster, remove
    from .flow import check_tiers
    from .studio import digest, encoded
    need(isinstance(focus,str) and isinstance(detail,str) and focus and detail and focus!=detail,
         "Inspect a distinct focus and a local detail")
    tree = vector(raw)
    check_tiers(raw)
    primary, alt = strip_labels(raw), strip_labels(other)
    # Compare line geometry independent of ink, text, scale, margins and translation.
    separation = distance(signature(primary), signature(alt))
    need(separation > .02, "No substantive geometry change after removing lettering and colour")
    # Hidden shapes must not count as design exploration.
    view = raster(primary, 420)
    prior = raster(alt, 420)
    from .divergence import transfer_loss
    if view.size == prior.size:
        need(transfer_loss(_visible_edges(view),_visible_edges(prior)) > .015,
             "Visible structures coincide after removing the lettering")
    without = remove(primary,focus)
    small = raster(primary,320)
    missing = raster(without,320)
    reduction = _diff(small,missing)
    grey_pixels = sum(reduction.histogram()[22:])
    need(grey_pixels >= 6, "Key mark lost in reduced grey proof. Provide a stronger non-colour cue")
    colour = raster(tree,900)
    grey = colour.convert("L")
    magnified = raster(tree,2250)
    local = ImageChops.difference(magnified,raster(remove(tree,detail),2250)).convert("L")
    box = local.point(lambda v:255 if v>=12 else 0).getbbox()
    need(box and sum(local.histogram()[12:])>=12,"Missing or hidden local detail")
    need((box[2]-box[0])*(box[3]-box[1]) <= .65*magnified.width*magnified.height,
         "Choose a local mark, not the entire plate")
    swatches, nearby = palette(colour)
    alerts = _concerns(tree,swatches,nearby)
    # Use the same longest dimension, preserving aspect ratio and margins.
    def fit(im):
        im=im.convert("RGB")
        im.thumbnail((420,420),Image.Resampling.LANCZOS if hasattr(Image,'Resampling') else Image.LANCZOS)
        return im
    pair=[fit(im) for im in (prior,view)]
    board=Image.new("RGB",(sum(im.width for im in pair)+12,max(im.height for im in pair)),"white")
    for x,im in zip((0,pair[0].width+12),pair):
        board.paste(im,(x,(board.height-im.height)//2))
    files = {name+".png":png(im) for name,im in (
        ("structure",board),("print",colour),("grey",grey),("reduced",small.convert("L")),
        ("without",missing.convert("L")),("detail",_inset(magnified,box)))}
    info = dict(version=1,svg=digest(raw.encode()),alternate=digest(other.encode()),
                focus=focus,detail=detail,geometry_distance=round(separation,5),
                grey_changed_pixels=grey_pixels,swatches=swatches,near_grey=nearby,
                inspect=alerts,files={k:digest(v)for k,v in files.items()})
    # Run after the first read. Derive both masks from renderings, not a
    # self-reported word count. Only explicitly tagged lettering is measurable.
    overlay,reading=reading_layer(colour,raster(primary,900))
    if reading is not None:
        previous,before=reading_layer(raster(vector(other),900),raster(alt,900))
        files["lettering.png"]=png(overlay)
        if previous is not None:
            files["alternate-lettering.png"]=png(previous)
        info["lettering"]=dict(current=reading,alternate=before)
        info["inspect"].append("lettering_dependence")
        info["files"]={name:digest(payload) for name,payload in files.items()}
    files["proof.json"]=encoded(info)
    return files,info,digest(files["proof.json"])


def command(args):
    from .studio import write_fresh
    files,info,key = build(args.svg.read_text(),args.alternate.read_text(),args.focus,args.detail)
    write_fresh(args.out_dir,files)
    return dict(status="pass",proof_sha256=key,inspect=info["inspect"],
                inks=list(info["swatches"]),review_required=True,approved=False)


def verify(gate, art, raw, focus, role):
    """Called separately inside each existing independent read, after blind recall."""
    from .communication import concrete
    from .method_reading import clean
    record=art.get("art_proof")
    need(isinstance(record,dict) and record.get("decision")=="accept",
         "Missing independent art proof or art veto")
    need(art.get("alternate_svg"), "Show a real alternative")
    path=gate.path(art["alternate_svg"])
    locks={gate.key(x["path"]):x["sha256"] for x in gate.plan["scope"]["protected_inputs"]}
    need(locks.get(gate.key(path))==sha(path), "Unprotected or changed comparison")
    _,info,key=build(raw,path.read_text(),focus,record.get("detail"))
    need(record.get("proof_sha256")==key,"Review the current art proof and comparison")
    checks = ("gain","tradeoff","close_read","grey_read",
              "misreading" if role=="science" else "restraint")
    concrete(record,checks)
    notes = [record[k] for k in checks]
    for field,items in (("ink_roles",info["swatches"]),("findings",info["inspect"])):
        rows=record.get(field)
        need(isinstance(rows,dict) and set(rows)==set(items),"Unresolved or stale "+field)
        if rows:
            concrete(rows,tuple(rows))
            notes.extend(rows.values())
    need(len({clean(v).casefold() for v in notes})==len(notes),
         "Provide distinct observations for the artwork, colours and risks")
    need(not {clean(v).casefold() for v in notes} &
         {clean(v["finding"]).casefold() for v in art.get("facets",{}).values() if isinstance(v,dict) and v.get("finding")},
         "Do not recycle the general review as inspection of a detail")
