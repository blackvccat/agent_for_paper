"""Paper-derived scopes, routing and removable illustration checks."""
from __future__ import annotations
from collections import defaultdict
from itertools import combinations
from pathlib import Path
from xml.etree import ElementTree as ET
import base64
import json

from .review_contracts import need, sha


def inside_scope(spec, group):
    """Derive the boundary from real paths, independently of where the panel is drawn."""
    members=set(group["members"])
    internal=[e for e in spec["links"] if e["from"] in members and e["to"] in members]
    sources=members.intersection(spec["inputs"])
    targets=members.intersection(spec["outputs"])
    for e in spec["links"]:
        if e["id"] in group["enters"]:sources.add(e["to"])
        if e["id"] in group["leaves"]:targets.add(e["from"])
    def reach(seed,a,b):
        found=set(seed)
        while True:
            more={e[b] for e in internal if e[a] in found}-found
            if not more:return found
            found.update(more)
    need(internal and sources and targets and reach(sources,"from","to")==members
         and reach(targets,"to","from")==members,"Show the internal path from entry to return or outcome")
    # Multiple independent lanes are fine, but an isolated passthrough is not
    # a detail. It belongs in the overview or beside the expanded region.
    need({v for e in internal for v in (e["from"],e["to"])}==members,
         "An isolated node cannot explain this operation")
    return dict(entry=sorted(sources),exit=sorted(targets),edges=[e["id"] for e in internal],
                conditions=[e["id"] for e in internal if e.get("kind")=="choice"])


def parallel_routes(edges):
    """Find squeezes at print scale, including short returns near arrow ends.

    The flow viewBox is in points. Only project straight segments. A cubic's
    control polygon is not its ink. Keep the closest run for each pair.
    """
    from math import dist
    from .flow import coords
    segments = []
    risks = {}
    for edge in edges:
        if edge.get('curve'):
            continue
        pts = coords(edge)
        width = float(edge.get('width', 1.15))
        for a, b in zip(pts, pts[1:]):
            length = dist(a, b)
            if length < 3:
                continue
            dx, dy = (b[0]-a[0])/length, (b[1]-a[1])/length
            for key, c, d, weight in segments:
                if key == edge['id']:
                    continue
                offsets = [dx*(y-a[1])-dy*(x-a[0]) for x, y in (c, d)]
                if abs(offsets[0]-offsets[1]) > 1e-6:
                    continue
                gap = abs(offsets[0])
                if gap > max(2, (width+weight)/2 + .75) + 1e-6:
                    continue
                lo, hi = sorted(dx*(x-a[0])+dy*(y-a[1]) for x, y in (c, d))
                run = min(length, hi)-max(0, lo)
                if run >= 3-1e-6:
                    pair = tuple(sorted((key, edge['id'])))
                    risks[pair] = min(risks.get(pair, (float('inf'), 0)), (gap, -run))
            segments.append((edge['id'], a, b, width))
    return [dict(edges=list(k), separation_pt=round(gap, 3), length_pt=round(-run, 3))
            for k, (gap, run) in sorted(risks.items())]


def structure(spec):
    """List actual splits, joins and inter-scope traffic without choosing a layout."""
    from .flow import samples
    edges=spec["links"]
    incoming=defaultdict(list)
    outgoing=defaultdict(list)
    for e in edges:
        outgoing[e["from"]].append(e["id"])
        incoming[e["to"]].append(e["id"])
    hubs={key:dict(receive=incoming[key],send=outgoing[key],join=spec.get("joins",{}).get(key))
          for key in spec["nodes"] if max(len(incoming[key]),len(outgoing[key]))>1}
    # Measure the actual outlets. Distance is a prompt for inspection, not a
    # classification: independent signals and a shared record can look similar.
    from math import dist
    for name, hub in hubs.items():
        if len(hub["send"]) < 2:
            continue
        ports={e["id"]:list(e["points"][0]) for e in edges if e["from"]==name}
        hub["origins_pt"]=ports
        hub["span_pt"]=round(max(dist(a,b) for a,b in combinations(ports.values(),2)),3)
    scopes={}
    for group in spec.get("scopes",[]):
        name=group["id"]
        members=group["members"]
        need(isinstance(name,str) and name.strip() and name not in scopes and isinstance(members,list)
             and members and len(set(members))==len(members) and set(members)<=spec["nodes"].keys(),
             "Scope needs a unique identity and real member nodes")
        need(isinstance(group.get("meaning"),str) and len(group["meaning"].strip())>=8,
             "Explain the shared operation or boundary")
        inside=set(members)
        scopes[name]=dict(frame=group.get("frame"),members=members,
                          enters=[e["id"] for e in edges if e["from"] not in inside and e["to"] in inside],
                          leaves=[e["id"] for e in edges if e["from"] in inside and e["to"] not in inside])
    for a,b in combinations(scopes.values(),2):
        x,y=set(a["members"]),set(b["members"])
        if a["frame"] and b["frame"]:
            need(a["frame"]!=b["frame"] and (not x&y or x<y or y<x),
                 "Draw separate or nested scopes, or mark a shared object outside both frames")
    for g in spec.get("scopes",[]):
        need(type(g.get("unfold",False)) is bool,"unfold must be a boolean")
        if g.get("unfold"):
            scope=scopes[g["id"]]
            scope["inside"]=inside_scope(spec,scope)
        if "detail_of" in g:
            origin = g["detail_of"]
            need(origin in spec["nodes"] and origin not in g["members"],
                 "Bind the detail to a different visible overview node")
            scopes[g["id"]]["detail_of"]=origin
    # Sampled proximity is a review cue, not an assertion of a graph join.
    visits=defaultdict(set)
    encounters=set()
    for edge in edges:
        for x,y in samples(edge)[6:-6]:
            cell=round(x),round(y)
            for prior in visits[cell]:
                if prior!=edge["id"]:
                    encounters.add(tuple(sorted((prior,edge["id"]))))
            visits[cell].add(edge["id"])
    return dict(scopes=scopes,junctions=hubs,near_routes=[list(k)for k in sorted(encounters)],
                parallel_routes=parallel_routes(edges),
                feedback=[e["id"]for e in edges if e["kind"]=="feedback"])


def check_frames(spec, mask, labels, anchors, scale):
    """Inspect the painted boundary of each registered rectangular enclosure."""
    frame_ids=set()
    result=structure(spec)
    for key,group in result["scopes"].items():
        frame=group["frame"]
        if frame is None:
            continue
        need(isinstance(frame,str) and frame and frame not in frame_ids and frame not in spec["nodes"]
             and frame not in spec["nodes"].values(), "Use a distinct frame mark")
        frame_ids.add(frame)
        box=mask(frame).getbbox()
        x,y,u,v=box
        for name,bounds in labels.items():
            l,t,r,b=bounds
            if name in group["members"]:
                need(x<=l and y<=t and r<=u and b<=v, "Member label outside frame: "+name)
            else:
                need(r<=x or u<=l or b<=y or v<=t, "Unrelated object in frame: "+name)
        for edge in spec["links"]:
            if edge["from"] in group["members"] or edge["to"] in group["members"]:
                continue
            need(not any(x+scale < a*scale < u-scale and y+scale < b*scale < v-scale
                         for a,b in anchors[edge["id"]]), "Unrelated route through frame: "+key+"/"+edge["id"])
    return result


def require_layout(spec, layout):
    if not layout["junctions"] and not layout["feedback"]:
        return
    meaningful = [g for g in layout["scopes"].values()
                  if 1 < len(g["members"]) < len(spec["nodes"])]
    need(meaningful,"Identify the meaningful local scope of a split, join or feedback loop")
    covered = set().union(*(set(g["members"]) for g in meaningful))
    need(set(layout["junctions"])<=covered,"Unassigned split or join: "+str(sorted(set(layout["junctions"])-covered)))
    for edge in spec["links"]:
        if edge["kind"]=="feedback":
            need({edge["from"],edge["to"]}<=covered,
                 "Identify both the feedback origin and the updated object")


def check_outlets(notes, forks):
    from .communication import concrete
    outlets=notes.get("outlets",{})
    need(isinstance(outlets,dict) and set(outlets)==set(forks),"Inspect each fork's signal origins")
    for node,edges in forks.items():
        reading=outlets[node]
        need(isinstance(reading,dict) and reading.get("kind") in ("shared","distinct","conditional","mixed"),
             "Identify the visible relationship of outgoing signals")
        concrete(reading,("source",))
        signals=reading.get("signals")
        need(isinstance(signals,dict) and set(signals)==edges,"Attribute every outgoing edge")
        concrete(signals,tuple(edges))


def scene_layout(row,scene):
    from .communication import concrete
    from .review_contracts import nodes
    edges=scene.get("connectors",[])
    if not edges:
        return
    notes=row.get("trace",{}).get("layout",{})
    concrete(notes,("grouping","route_space","reference_key"))
    objects=nodes(scene)
    ins=defaultdict(int)
    outs=defaultdict(int)
    for edge in edges:
        outs[edge['from']['id']]+=1
        ins[edge['to']['id']]+=1
    hubs={k for k in set(ins)|set(outs) if max(ins[k],outs[k])>1}
    groups={o["parent"] for o in objects.values() if o.get("parent") and o["id"] in set(ins)|set(outs)}
    for key,ids in (("scopes",groups),("junctions",hubs)):
        rows=notes.get(key,{})
        need(isinstance(rows,dict) and set(rows)==ids,"Review the native scene "+key)
        if rows:
            concrete(rows,tuple(rows))
    forks=defaultdict(set)
    for i,edge in enumerate(edges,1):
        node=edge['from']['id']
        if outs[node]>1:
            forks[node].add(edge.get('id') or 'edge-'+str(i))
    need(all(len(v)==outs[k] for k,v in forks.items()),"Duplicate outgoing route identifier")
    check_outlets(notes,forks)


def check_print(trace, spec, layout):
    """Use each reader's existing walks. Do not hand them the answer pre-recall."""
    from .communication import concrete
    from .flow import walk
    links = {e['id']: e for e in spec['links']}
    paths = defaultdict(set)
    for steps in trace.get('walks', []):
        seq = walk(links, steps)
        need(seq[0] in spec['inputs'] and seq[-1] in spec['outputs'], 'Incomplete reader path')
        paths[seq[-1]].update(steps)
    observations = trace.get('outcomes')
    need(isinstance(observations, dict) and set(observations) == set(spec['outputs']),
         'Identify what changes the result for each output')
    readings = {}
    for output, item in observations.items():
        need(isinstance(item, dict) and item.get('step') in paths[output],
             'The decisive step must lie on a path to '+output)
        readings[output] = item.get('finding')
    concrete(readings, tuple(readings))
    expected = {tuple(item['edges']) for item in layout['parallel_routes']}
    notes = trace['layout'].get('parallel_routes', [])
    need(isinstance(notes, list) and len(notes) == len(expected), 'Inspect parallel runs at final size')
    for note in notes:
        need(isinstance(note, dict) and isinstance(note.get('edges'), list)
             and all(isinstance(k,str) for k in note['edges']), 'Identify both routes')
        pair = tuple(sorted(note['edges']))
        need(pair in expected and note.get('relation') in ('shared', 'separate'),
             'Unresolved or stale parallel route')
        expected.remove(pair)
        concrete(note, ('reading',))


def check_read(row, spec, *, print_read=False):
    """Validate the reader's own attribution, not an author's pass flag."""
    from .communication import concrete
    if not spec:
        return
    layout=structure(spec)
    require_layout(spec,layout)
    notes=row.get("trace",{}).get("layout",{})
    concrete(notes,("grouping","route_space","reference_key"))
    for key in ("scopes","junctions"):
        marks=notes.get(key,{})
        need(isinstance(marks,dict) and set(marks)==set(layout[key]),"Missing or stale "+key)
        if marks:
            concrete(marks,tuple(marks))
    pairs=notes.get("near_routes",[])
    need(isinstance(pairs,list) and len(pairs)==len(layout["near_routes"]),"Review nearby paths")
    forks={k:set(h["send"]) for k,h in layout["junctions"].items() if len(h["send"])>1}
    check_outlets(notes,forks)
    seen=set()
    for item in pairs:
        pair=sorted(item["edges"])
        need(pair in layout["near_routes"] and tuple(pair) not in seen,"Wrong or repeated route pair")
        seen.add(tuple(pair))
        concrete(item,("reading",))
    if print_read:
        check_print(row['trace'], spec, layout)


def separate(raw, scene_path):
    """Keep originals in the image proof. Only the geometry probe drops all bitmaps.

    The ordinary asset_plan, generation, source inventory and preservation checks
    stay mandatory. Never expose allow_raster as a global switch on vector proofs.
    """
    from .asset_policy import CONCEPTS, scene_slots
    from .svg_validator import validate_svg_bytes
    from .divergence import vector,raster
    from .studio import digest,encoded
    from .communication import png
    from .flow import NS
    from PIL import ImageChops
    data=raw.encode()
    need(validate_svg_bytes(data,allow_raster=True)["status"]=="pass","Unsafe scene SVG")
    scene=json.loads(scene_path.read_text())
    slots=scene_slots(scene)
    tree=ET.fromstring(data)
    root=ET.fromstring(data)
    concepts=set()
    images={}
    for parent in tree.iter():
        for el in list(parent):
            if el.tag!=NS+"image":
                continue
            ident=parent.get("id")
            need(ident in slots and ident not in images and slots[ident]["type"]=="image","Unregistered raster")
            obj=slots[ident]
            source=(scene_path.parent/obj.get("path",obj.get("src"))).resolve(strict=True)
            payload=el.get("href","")
            need(payload.startswith("data:image/png;base64,") and
                 base64.b64decode(payload.split(",",1)[1],validate=True)==source.read_bytes(),
                 "Illustration differs from the declared local PNG")
            images[ident]=sha(source)
            slot=obj["asset_slot"]
            if slot["asset_kind"] in CONCEPTS:
                concepts.add(ident)
                parent.remove(el)
            else:
                need(slot.get("source_sha256")==images[ident],"Supplied evidence fingerprint changed")
    expected={k for k,o in slots.items() if o["type"]=="image" and
              Path(o.get("path",o.get("src"))).suffix.lower()==".png"}
    need(images and set(images)==expected,"Missing rendered asset or empty artwork inventory")
    for e in scene.get("connectors",[]):
        ends={e[s]["id"] for s in ("from","to")}
        ends.update(e.get("semantics",{}).get(k)for k in ("source_object","target_object"))
        need(not ends & concepts, "Optional artwork cannot be a scientific endpoint")
    full=raster(root,1200)
    without=raster(tree,1200)
    if concepts:
        delta=ImageChops.difference(full,without).convert("L")
        need(sum(delta.histogram()[12:])>=12,"Illustration contributes no visible change")
    files={"full.png":png(full),"without-concepts.png":png(without)}
    for parent in tree.iter():
        for el in list(parent):
            if el.tag==NS+"image":
                parent.remove(el)
    core=ET.tostring(tree,encoding="unicode")
    vector(core)
    files["geometry.svg"]=core.encode()
    info=dict(svg=digest(data),scene=sha(scene_path),assets=images,optional=sorted(concepts),
              files={k:digest(v) for k,v in files.items()})
    files["separation.json"]=encoded(info)
    return files,info,digest(files["separation.json"])


def read_scene(raw, path, row):
    """Use the geometry copy for mechanical tests only. Both rendered views are bound."""
    from .communication import concrete
    files,info,key=separate(raw,path)
    notes=row["studio"].get("illustrations",{})
    need(notes.get("proof_sha256")==key and notes.get("decision")=="accept",
         "Inspect the actual full plate and the version without conceptual art")
    concrete(notes,("native_path","remaining_evidence","visual_contribution"))
    items=notes.get("assets",{})
    need(isinstance(items,dict) and set(items)==set(info["assets"]),"Review each actual illustration")
    concrete(items,tuple(items))
    return files["geometry.svg"].decode()


def add_parser(commands):
    p=commands.add_parser("logic-proof",help="Separate optional illustration from a verified native scene")
    for name in ("svg","scene","out-dir"):
        p.add_argument("--"+name,type=Path,required=True)


def command(args):
    from .studio import write_fresh
    files,info,key=separate(args.svg.read_text(),args.scene)
    write_fresh(args.out_dir,files)
    return dict(status="pass",optional=info["optional"],proof_sha256=key,approved=False)
