"""Paper-local drawing vocabulary and in-place scientific studies.

Only contours and styles can be carried between scenes. Evidence, state,
mark placement and chronological operations belong to the current scene.
"""
from __future__ import annotations
from copy import deepcopy
from .review_contracts import need
from .atelier import num,ink
from .visual_language import move,swatch,resolve_colours

IDEATE="""Before sketching, trace the smallest difference that changes each result. Find its source, transformation, unaffected neighbour and downstream use. Draw the decisive operation inside the real object at least once, including the alternative when evidenced. Reuse contour, ink meaning, material and lettering for recurring roles within this paper. Spend visual detail where competing explanations diverge. Drop incidental words first."""

GUIDE="""Trace columns are fact number, page, owner, rule, change, consumer. Consider shared_owners together. Depict the internal differences that explain outcomes. Preserve chronology even when owners recur. Keep this paper's own visual vocabulary. Optional scene.hand has types {role:[size,ink,face]} and forms {role:[native d/r/c/l marks at local origin without words]}. Use ["type",role,x,baseline,text] or ["stamp",role,x,y] in nodes. scene.palette inks work here too. For a complex operation draw the evidence inside its owner with ["unfold",id,x,y] at the intended origin and scene.details[id]={"source":[fact_number],"shows":"what distinguishes the outcomes","marks":[local marks]}. Can include type/stamp and show, keep, select, drop, replace, veil on real pieces. No extra nodes. Place once in state order. Never put source/shows prose on the canvas. Use forms for recurring geometry, pieces for changing data. A compact local study can replace an explanatory subtitle."""

def trace(study,crit):
    """Find repeated operations inside an owner without guessing a domain or a layout."""
    from .visual_language import packed
    owners={};sequence=[]
    for i,f in enumerate(study['facts'],1):
        key=str(f.get('owner','')).strip()
        if key:owners.setdefault(key,[]).append(i)
        sequence.append([i,f['page'],key,f['rule'],f.get('effect',''),f.get('next','')])
    return packed(dict(trace=sequence,shared_owners=[ids for ids in owners.values() if len(ids)>1],
                       studies=dict(zip('ABC',study['ideas'][:3])),observations=crit))

def library(scene,digest):
    """No graph, facts, state, titles, positions or raw text in the export."""
    hand=scene.get('hand',{})
    palette=scene.get('palette',{})
    need(isinstance(hand,dict) and set(hand)<={'types','forms'},'Use hand.types and hand.forms')
    need(isinstance(palette,dict) and all(ink(c)!='none' for c in palette.values()),'Invalid paper inks')
    need(isinstance(hand.get('types',{}),dict) and isinstance(hand.get('forms',{}),dict),'Name each type and form')
    for size,col,face in hand.get('types',{}).values():
        need(num(size)>0 and ink(swatch(col,palette))!='none' and face in ('normal','bold','serif'),'Unknown paper lettering')
    for rows in hand.get('forms',{}).values():
        need(isinstance(rows,list) and 0<len(rows)<=100,'Give the local outline once')
        for m in rows:
            need(isinstance(m,list) and m and m[0] in ('d','r','c','l'),'Keep labels, data and actions out of reusable contours')
            resolve_colours(move(m,0,0),palette)
    keys={k:scene[k] for k in ('ink','palette','hand') if k in scene}
    if 'ink' in keys:need(ink(swatch(keys['ink'],palette))!='none','Visible paper ink')
    return dict(version=1,source=digest,**deepcopy(keys))

def inherit(scene,asset,digest):
    need(asset.get('version')==1 and asset.get('source')==digest,'Use art from this manuscript')
    need(library(asset,digest)==asset,'Only a paper vocabulary can be reused')
    merged=deepcopy(scene)
    for key in ('ink','palette','hand'):
        if key not in asset:continue
        if key=='ink':
            need(merged.get(key,asset[key])==asset[key],'Conflicting paper ink')
            merged[key]=asset[key]
            continue
        dst=merged.setdefault(key,{})
        groups=[(dst,asset[key])] if key=='palette' else [
            (dst.setdefault(k,{}),v) for k,v in asset[key].items()]
        for target,roles in groups:
            for role,value in roles.items():
                need(role not in target or target[role]==value,'Conflicting paper role '+role)
                target[role]=deepcopy(value)
    return merged

def expand(scene,bank):
    """Translate local details before state evaluation and print measurement."""
    library(scene,None)
    hand=scene.get('hand',{})
    studies=scene.get('details',{})
    need(isinstance(studies,dict),'Use named local studies')
    from .mechanism_depth import bind,views
    studies=bind(studies,bank)
    records={}
    def marks(rows,owner,dx=0,dy=0,inner=False):
        for row in rows:
            op=row[0]
            if op=='type':
                _,role,x,y,value=row
                size,col,face=hand['types'][role]
                yield ['t',dx+num(x),dy+num(y),value,size,col,face]
            elif op=='stamp':
                _,role,x,y=row
                for m in hand['forms'][role]:yield move(m,dx+num(x),dy+num(y))
            elif op=='unfold':
                _,key,x,y=row
                need(not inner and key in studies and key not in records,'Place each study once at its operation')
                block=studies[key]
                source=block.get('source')
                if isinstance(source,list):
                    facts=bank.get('_facts',[])
                    need(source and all(type(i)==int and 0<i<=len(facts) for i in source),'Unknown evidence reference')
                    source=[dict(fact=i,page=facts[i-1]) for i in source]
                else:need(isinstance(source,str) and source.strip(),'Identify the evidence location')
                need(isinstance(block.get('shows'),str) and block['shows'].strip() and
                     isinstance(block.get('marks'),list) and block['marks'],'Give the change shown and native marks')
                records[key]=dict(owner=owner,source=source,shows=block['shows'])
                local=marks(block['marks'],owner,num(x),num(y),True)
                illustrated=False
                for m in local:
                    if m[0] not in ('t','a','l'):illustrated=True
                    yield m
                if key in bank.get('_depth',{}):
                    need(illustrated,'Show a visible operation inside '+key)
                    _,before,_,after=bank['_depth'][key]
                    records[key].update(before=before,after=after)
            elif inner:
                if op in ('sift','turn'):
                    yield from views(row,dx,dy)
                elif op in ('show','keep','select','replace','veil','drop','echo','register','subset'):
                    yield [op,row[1],dx+num(row[2]),dy+num(row[3]),*row[4:]]
                else:
                    need(op in ('d','r','c','l','a','t'),'Use native marks or named piece operations in a local study')
                    yield move(row,dx,dy)
            else:yield row
    nodes={}
    for key,node in scene['nodes'].items():
        rows=node['marks'] if isinstance(node,dict) else node
        group=[]
        for m in marks(rows,key):
            need(len(group)<520,'Oversized object')
            group.append(m)
        nodes[key]=group
    need(records.keys()==studies.keys(),'Place all requested details in their owners')
    return nodes,records
