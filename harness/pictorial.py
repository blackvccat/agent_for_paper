"""Original illustration belongs to an actual method object, never an answer label.

All artwork locations, silhouettes, materials and actions come from the author.
The vector proof remains usable when generation is unavailable. No paper presets.
"""
from __future__ import annotations
from copy import deepcopy
import json
import math
import re
from .review_contracts import need
from .iconography import numbers,translate


class Subjects:
    def __init__(self,kit):
        self.kit=kit
        self.blocks={}
        self.sites=[]

    def carve(self,role,shape,feature):
        self.kit.pigment(role)
        need(role not in self.blocks,'Define the reusable subject just once: '+role)
        for path in (shape,feature):translate(path,50,50,100)
        need(shape.strip().endswith('Z') and shape!=feature,'Use an original closed silhouette plus internal detail')
        self.blocks[role]=[shape,feature]

    def add(self,groups,members,current,role,x,y,side,*paths):
        numbers(x,y,side)
        need(members and members[-1][0]==current,'Draw the portrait INSIDE its own member')
        need(16<=side<=125 and len(self.sites)<32,'Use 16–125pt portraits, at most 32 per plate')
        if paths:
            need(len(paths)==2,'Supply silhouette and feature together')
            if role not in self.blocks:self.carve(role,*paths)
            else:need(self.blocks[role]==list(paths),'Reuse an identity with the same outline')
        need(role in self.blocks,'Define carve for '+role+' first')
        shape,feature=self.blocks[role]
        at=len(groups[current])
        self.sites.append(dict(group=current,member=members[-1][1],index=at,role=role,area=[x,y,side]))
        # Both paths are authored, vector, and inspected without any generated content.
        return (self.kit.motif(role,x,y,side,shape,'tone','ink',.9)+
                self.kit.motif(role,x,y,side,feature,'none','line',max(.65,side*.036)))

    def move(self,source,first,last,dest,identity,at,dx,dy):
        for site in list(self.sites):
            if site['group']==source and first<=site['index']<last:
                need(len(self.sites)<32 and site['member']==identity,'Inconsistent carried subject')
                x,y,s=site['area']
                self.sites.append(dict(site,group=dest,index=at+site['index']-first,area=[x+dx,y+dy,s]))

    def finish(self,result):
        if not self.sites:return
        need(not self.kit.icons and not result.get('spots'),'Use portraits directly, without a detached icon key')
        for site in self.sites:
            tile=self.kit.roles[site['role']]['tile']
            if tile is not None:
                self.kit.icon(site['role'],*site['area'])
                site['tile']=tile
        result['subjects']=dict(paths=self.blocks,sites=self.sites)

    @staticmethod
    def align(data):
        # Optical fitting may split a stroke or reparent a preceding contour.
        if not data.get('subjects'):return
        for site in data['subjects']['sites']:
            x,y,side=site['area']
            paths=[translate(p,x,y,side) for p in data['subjects']['paths'][site['role']]]
            rows=data['groups'][site['group']]
            found=[i for i in range(len(rows)-1) if rows[i][0]==rows[i+1][0]=='d'
                   and [rows[i][1],rows[i+1][1]]==paths]
            if len(found)==1:site['index']=found[0]
            else:
                # Carried paths have absolute translated coordinates with different formatting.
                for edit in data.get('contour_bindings',[]):
                    if edit['owner']==site['group']:site['index']+=edit['count']
                for edit in data.get('clearance',[]):
                    if edit.get('knockout') and edit['group']==site['group'] and edit['index']<site['index']:
                        site['index']+=1


def exposed_ground(data,width):
    """Remove ONLY the two known proxy paths, then inspect the residual page for collisions."""
    from .atelier import draw
    import fitz
    sites=data['subjects']['sites']
    layers=deepcopy(data['groups'])
    totals=[]
    for site in sites:
        if 'tile' not in site:continue
        key=site['group']
        x,y,side=site['area']
        i=site['index']
        name=site['role']
        need(data['identity']['roles'][name]['tile']==site['tile'],'Mismatched illustration identity')
        totals.append([site['tile'],x,y,side])
        rows=layers[key]
        offsets=[(k,p) for g,k,p in data['members'] if g==key and p<=i]
        if site.get('sources'):
            check=deepcopy(data)
            identify_insets(check,{key:(site['sources'][0].split('/')[0],site['member'])})
            need(data==check,'Inconsistent detail sources')
        else:need(offsets and offsets[-1][0]==site['member'],'Portrait outside declared member')
        for j,path in enumerate(data['subjects']['paths'][name]):
            row=rows[i+j]
            expected=translate(path,x,y,side)
            need(row[0]=='d' and same_shape(row[1],expected),'Only the exact native portrait can be substituted')
            rows[i+j]=['c',x,y,1,'none','none']
    need(totals==data['spots'],'Unbound subject aperture')
    raw=draw(width,data['height'],layers,data['portrait_style'],sketch=False)[0]
    with fitz.open(stream=raw.encode(),filetype='svg') as doc:return doc.convert_to_pdf()


def same_shape(a,b):
    def parts(path):
        return re.findall(r'[MLQCZHV]|[-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][-+]?\d+)?',path)
    aa,bb=parts(a),parts(b)
    return bool(aa) and len(aa)==len(bb) and all(x==y or (not x.isalpha() and not y.isalpha() and
        abs(float(x)-float(y))<.0002) for x,y in zip(aa,bb))


def directions(prepared,available):
    return """Design the illustration WITHIN the science. Find the hard operation and let the picture of a specific participating object live at its actual place of use. Reprise that object where its state, location or owner changes. No gallery, title strip, icon row, badges, stock panel sequence or detached key. Express different actions with visibly different cuts, masks, joins, contrast and geometry. Do not repeat whole panels to tell a one-field change. Keep visual richness concentrated on the act itself. Give the change a large, purposeful, deeply worked focal shape. Distinguish alternatives even in monochrome. Use local role colours for crisp joins and structural outlines, hues in the material itself, white paper and quiet native labels. Avoid captions and unexplained shorthand.
These roles have already been declared by the art director. Use their exact identifiers, do not redefine them:
"""+prepared+"""
For each useful subject design a vector double with carve(role,'closed SVG path ending Z','feature SVG path') before drawing. Absolute M L H V Q C Z only, both paths within a local 0..100 square. Use multiple subpaths for internal features. Within member(), depict(role,centerX,centerY,side) stamps that illustration onto the real object. Reuse it or carry the member. Size 30–62pt in a flat, empty white square. Keep the edges clear. Do NOT draw another symbol in that square. Anchor adjacent state marks, operands or direct names to it. Native action, status, evidence, arrowheads and any changing values must remain OUTSIDE and survive removal of art. A portrait is an identity, never a measurement or a result. Do not substitute a stock drawing for a mechanism. """+(
    """The last image is the commissioned artwork. A depict call integrates the corresponding quadrant directly at the point of use. Tile numbers are 0,1,2,3 in reading order. Use the useful commissions within actual members, at meaningful scale, integrated with the illustrated parts. Avoid columns or rows of small replicas. Use each tile sparingly. Never use signatures, icon, vignette or inlay. If every tile would mislead, use only native ink and explain in retention.""" if available else
    """No generated material is available. The two custom paths will print directly.""")


def workflow_note():
    return """Work as an illustrator and method reader. First separate two different ledgers.
1. Give the full method in connections. Write each necessary operation as {before,condition,change,after,receiver,at}. Include rejected content and contrasting outcomes, exceptions with exact entry and rejoin, evidence that survives and per-entity conditions. Handle the general rule AND show it actually changing something in the example. Choose a counterexample when the first input would pass through unchanged. Do not invent empirical quantities.
Write traces as an array, one entry per independently decided item in the example. Each is {id,source,input,changes,guards,output,symbols}. Source identifies the paper passage, symbols lists concise unique tokens to print where the case is recognizable. Check the original example for multiple events of the same type. Do NOT collapse two actors, two histories, or two opposite outcomes into one. Include the original conditions, order of events, thresholds, exceptions and each item at its point of use. Show an actual branch, not just a difference in final labels. Reserve local marks for EACH input to a joint decision. Put all subjects' distinct information into the science and make it survive removal of decoration.
2. Inventory only PHYSICAL illustrated objects in the picture. Design a compact original object with internal parts, not separate icons for all its properties or copies of a whole sequence. Aim for 4–8 members in total. Each action's at is an exact 'group/identity' address in inventory. Many steps may share the SAME physical object. Add focus='group/identity' for the dominant cutaway where the visible change is performed. Do not omit any operand from its physical representation. Keep independent cases individually readable. Physical groups need not correspond to time. The relationships are the full logic. Omit duplicate snapshots of unchanged states. Preserve the backbone of the best study. Show exactly where lines enter, separate, meet, bypass and terminate.
Design vivid object materials for the pivotal interaction. Give each cast item hosts naming its exact inventory addresses. Commission illustrations large enough to read as parts in use. Choose the medium afresh, maintain a common scale of craftsmanship, cut edges, expressive grain, coloured contours and legible silhouettes. Do not use repeated icons as the method."""


def compact_editor(width,choice,facts,source,issue):
    return ("""You are the print editor. Look at the actual proof if attached. Return a JSON object with replace, a list of [unique exact old substring,new substring] pairs in order, [] if already excellent. Repair all defects. No prose. You can instead return a corrected full drawing program. Keep every registered state member and retain the author's distinctive original art. Verify each input, changed operand, branch re-entry, exact output and exception against the evidence. Inspect all letter, edge and arrow collisions. Nothing belongs in a detached caption or legend. Each member needs a shape and another non-text mark. Use a minimum of 10pt. Role bindings and depict inside members are protected. A portrait has two native vector paths and must have a completely clear white square for the commissioned art. Do not delete illustrations to fix a collision. Scientific reading notes must NEVER be pasted into the plate. No paragraph or explanatory column, including inside a frame. Preserve the logic in the picture by showing a relevant part surviving, an excluded part leaving, a changed part before AND after, and separate branch endpoints. Build a tightly spaced original composition. Keep the working material at its point of transformation. Avoid a little row of illustrations acting like a key. Align the meaningful conditions directly with their effects. Give real room to your illustrations. The finished height should usually fit within the width. Avoid creating text stacks or new states to fix missing information. Correct all open wires. The detail may be an existing group name or a unique member name. Concentrate the art in the pivotal transformation. Unchanged copies may hide a missing operation. Confirm the change visually. Upper left origin, print width """+str(width)+
    '\nEvidence '+json.dumps(facts,ensure_ascii=False,separators=(',',':'))+'\nBrief '+
    json.dumps({k:choice[k] for k in ('connections','inventory','explanation') if k in choice},ensure_ascii=False,separators=(',',':'))+
    '\nSource:\n'+source+'\nFix: '+issue[:610])


def cost_report(events,complete):
    """Only numeric counters. No session transcripts or paper contents."""
    from .design_run import stats
    parts={}
    for row in events:
        stage=row['role']
        group='canvas' if stage.startswith('canvas') else stage.partition('-')[0]
        if group in ('main','sketch','selection'):group='research' if stage!='sketch-reader' else 'sketch-reader'
        parts.setdefault(group,[]).append(row)
    total=stats(events)
    return dict(scope='Workflow CLI including automatic revisions. Host conversation, development and image service billing are separate.',
                service_image_tokens=None,complete=complete,
                calls=len(events),sessions=len({e.get('thread') for e in events if e.get('thread')}),
                recorded=total,by_stage={k:dict(calls=len(v),**stats(v)) for k,v in parts.items()},
                mean_input=round(total['input_tokens']/max(1,len(events))),
                peak_input=max((x['input_tokens'] for x in events),default=0),
                failed_or_incomplete=[x['role'] for x in events if not x.get('complete')])


def seat(data,ref,side,contact,color,group):
    """Clip an inferred landing to an illustrated member. Explicit ports stay exact."""
    if not side or not data.get('subjects'):return contact
    for obj in data['subjects']['sites']:
        if 'tile' not in obj:continue
        name=obj['group']+'/'+obj['member']
        if ref.split(':')[0] not in (obj['group'],name):continue
        x,y,size=obj['area']
        radius=size/2
        if max(abs(contact[0]-x),abs(contact[1]-y))>radius+1:continue
        dx,dy={'T':(0,-1),'B':(0,1),'R':(1,0),'L':(-1,0)}[side]
        u=x+dx*(radius+2)
        v=y+dy*(radius+2)
        # Place a visible interface on the *vector* layer. The art remains optional.
        edge=min(8,size*.2)
        data['groups'][group].append(['l',color,1.2,u-edge*dy,v+edge*dx,u+edge*dy,v-edge*dx])
        return (u,v)
    return contact


def schematic(data,width,style):
    """Render all drawable content for diagnosis even when final composition failed.
    Unresolved links are explicitly omitted, with no fictitious endpoints or approval.
    """
    import fitz
    from .atelier import shape,label,ink
    from .concept_batch import svg
    groups=data['groups']
    issues=[]
    marks=[]
    h=data['height']
    if not (48<=h<=min(780,width*2)):issues.append(f'height {h} exceeds print area, redesign within {round(width)}pt')
    missing=[]
    omitted=0
    for group in data['states']:
        ids=[(key,start) for g,key,start in data['members'] if g==group]
        for j,(k,start) in enumerate(ids):
            rows=groups[group][start:ids[j+1][1] if j+1<len(ids) else None]
            if not any(r[0] in ('d','r','c') for r in rows) or sum(r[0]!='t' for r in rows)<2:
                missing.append(group+'/'+k)
    if missing:issues.append('need illustrated members, 2+ marks each: '+','.join(missing))
    for obj in data.get('sites',[]):
        x,y,d=obj['area']
        if min(x,y,width-x,h-y)<d/2:issues.append('outside: '+obj['group']+'/'+obj['member']+' at '+str((x,y)))
    for name,rows in groups.items():
        for row in rows:
            if row[0]=='link':
                omitted+=1
                continue
            try:
                if row[0]=='t':
                    _,x,y,text,pt,color,*face=row
                    _,mark,spec=label(text,style,pt,x,y,face[0] if face else 'normal',len(marks),ink(color),True)
                    l,t,r,b=spec['box']
                    if min(l,t,width-r,h-b)<0:issues.append('outside '+text)
                else:mark=shape(row,[])
                marks.append(mark)
            except (ValueError,IndexError,TypeError):issues.append('invalid mark in '+name)
    if omitted:issues.append(str(omitted)+' pending links omitted in rough proof')
    body=svg(width,max(48,min(h,1800)),*marks)
    with fitz.open(stream=body.encode(),filetype='svg')as doc:
        z=min(1040/width,1200/max(48,h))
        buf=doc[0].get_pixmap(matrix=fitz.Matrix(z,z)).tobytes('png')
    return buf,' / '.join(dict.fromkeys(issues))[:510]


def canvas_contract(width):
    return f"""The print canvas is {width} points wide. Decide the coordinates on that actual width. Aim at a compact landscape composition no taller than the width; absolute engine limit {min(780,width*2)}pt. Choose one memorable active transformation and fan only the states that really differ out of it. A whole new panel for every intermediate state or outcome cannot fit. No off-page overflow. finish detail must be a visible illustration with substantial geometry, not labels or notes. Each member needs two or more non-text marks, including a shape. A lone path and text do NOT suffice. A depict already counts as two. For port wire or link, the vector structures outside the portrait should be the consumers. Check all carried object positions after applying offsets. Leave at least 3pt around artwork. Make informed use of real colour and ink; avoid repeating the same form simply to restate each line. Do not turn surface texture into a table. Optional carve and depict are for subjects actually participating in the operation. Include the useful subjects INSIDE their actions."""


def restore_attempt(base,choice,sheet):
    """Rebuild only the billed public canvas replies in order. No host-supplied edits."""
    from .production import sessions,read
    from .design_run import tally,parse
    from .iconography import bind_roles,commission_roles
    from uuid import UUID
    import hashlib
    events=[e for e in tally(base)['entries'] if e['role'].startswith('canvas')]
    need(1<=len(events)<=(6 if (base/'restart.json').is_file() else 4),'Only a first incomplete canvas can be resumed')
    prepared=commission_roles(choice,bool(sheet))
    source=''
    for i,event in enumerate(events,1):
        sid=event['thread']
        need(str(UUID(sid))==sid and event['role']=='canvas'+str(i) and
             read(base/f'return-{i}.json')['worker']==sid,'Missing billed artist')
        logs=list(sessions().rglob('*'+sid+'.jsonl'))
        need(len(logs)==1 and not logs[0].is_symlink(),'Missing original CLI session')
        raw=None
        with logs[0].open() as stream:
            for line in stream:
                if 'task_complete' not in line[:240]:continue
                obj=json.loads(line)
                msg=obj.get('payload',{})
                if obj.get('type')!='event_msg' or msg.get('type')!='task_complete':continue
                text=msg.get('last_agent_message') or ''
                for candidate in (text,text+'\n',text.strip()):
                    if hashlib.sha256(candidate.encode()).hexdigest()==event['response']:raw=candidate
        need(raw,'Cannot verify the original author response')
        if source and raw.strip().removeprefix('```json').strip().startswith('{'):
            for before,after in parse(raw)['replace']:
                if before and before not in source and after and after in source:continue
                need(before and source.count(before)==1,'Ambiguous original drawing patch')
                source=source.replace(before,after,1)
        else:source=raw
        source=bind_roles(source,prepared)
    return len(events),source


def triage(data,profile):
    """Collect simultaneous diagnostics. Never treat a rough proof as final output."""
    import fitz
    from .atelier import label,ink,prose_label
    items=[]
    issues=[]
    w=profile['layout']['width_pt']
    for name,rows in data['groups'].items():
        for row in rows:
            if row[0]!='t':continue
            _,x,y,text,size,color,*face=row
            if prose_label(text):issues.append('compress to a direct, short label: '+text)
            b=fitz.Rect(label(text,profile['style'],size,x,y,face[0] if face else 'normal',0,ink(color),True)[2]['box'])
            if min(b.x0,b.y0,w-b.x1,data['height']-b.y1)<0:issues.append('outside: '+text)
            for box,prior in items:
                if b.intersects(box):issues.append('overlap '+text+' / '+prior)
            items.append((b,text))
    for site in data.get('sites',[]):
        x,y,d=site['area']
        rect=fitz.Rect(x-d/2,y-d/2,x+d/2,y+d/2)
        for b,text in items:
            if rect.intersects(b):issues.append('clear portrait: '+text)
    for node in data['junctions']:
        src={e['source'] for e in data['links'] if e['target']==node}
        dst={e['target'] for e in data['links'] if e['source']==node}
        if not src or not dst or len(src|dst)<3:
            issues.append(f'{node} is not a split/merge. Use a regular port for a bend, or connect every real input and output with named wire calls.')
    return list(dict.fromkeys(issues))[:10]


def identify_insets(data, aliases):
    """Only allow a terminal detail whose every incoming link identifies the depicted subject."""
    for group,(state,alias) in aliases.items():
        sites=data['subjects']['sites'] if data.get('subjects') else []
        details=[s for s in sites if s['group']==group]
        need(group==data['detail'] and len(details)==1 and group not in data['states'],
             'Use one referenced close-up in the detail group')
        site=details[0]
        known={state+'/'+s['member'] for s in sites if s['group']==state and s['role']==site['role']}
        sources=set()
        for edge in data.get('links',[]):
            src=edge.get('source_object','').split(':')[0]
            dst=edge.get('target_object','').split(':')[0]
            need(src!=group and edge['group']!=group,'Close-up must be a terminal detail')
            if dst==group:
                need(src in known,'Close-up needs an illustrated source of the same role')
                sources.add(src)
        need(sources and site['member']==alias,'Unlinked duplicate is not a method object')
        site['sources']=sorted(sources)


def trim_empty_footer(data,width,style):
    """Allow a small excess of blank substrate only. Inspect full native contours before cropping."""
    cap=min(width*2,780)
    if not cap<data['height']<=cap*1.05:return
    from .atelier import shape,label,ink,svg
    import fitz
    paths=[]
    for rows in data['groups'].values():
        for row in rows:
            if row[0]=='t':
                _,x,y,s,size,color,*weight=row
                _,outline,item=label(s,style,size,x,y,weight[0] if weight else 'normal',0,ink(color),False)
                need(item['box'][3]<cap-1,'Text outside paper')
                paths.append(outline)
            else:paths.append(shape(row,[]))
    with fitz.open(stream=svg(width,data['height'],*paths).encode(),filetype='svg') as doc:
        with fitz.open(stream=doc.convert_to_pdf(),filetype='pdf') as pdf:
            need(all(e['rect'].y1+(e.get('width') or 0)/2<cap-1 for e in pdf[0].get_drawings()),
                 'Illustration outside paper')
    need(all(y+side/2<cap-1 for _,x,y,side in data.get('spots',[])),'Portrait outside paper')
    data['blank_footer_removed']=data['height']-cap
    data['height']=cap


def action_map(choice):
    """Index logical transitions by their physical witness. No mapping is inferred from words."""
    slots={g+'/'+k:[] for g,items in choice['inventory'].items() for k in items}
    actions=choice.get('connections')
    unresolved=[]
    if isinstance(actions,list):
        for n,action in enumerate(actions,1):
            loc=action.get('at') if isinstance(action,dict) else None
            refs=loc if isinstance(loc,list) else [loc]
            valid=[r for r in refs if isinstance(r,str) and r in slots]
            if len(valid)!=len(refs) or not valid:unresolved.append(n)
            for r in dict.fromkeys(valid):slots[r].append(n)
    return dict(visible=slots,unlocated=unresolved)


def art_space(choice,width):
    """Allocate relative area, not slots or coordinates. Give co-located changes more room."""
    plan=action_map(choice)
    weights={k:1+len(v)**.5 for k,v in plan['visible'].items()}
    focus=choice.get('focus')
    if isinstance(focus,str) and focus in weights:weights[focus]*=2
    total=sum(weights.values())
    # Use equivalent area, never prescribe a grid, aspect ratio or reading direction.
    for key,value in weights.items():
        plan['visible'][key]=dict(actions=plan['visible'][key],share=round(100*value/total,1))
    plan["width_pt"]=width
    return plan


def print_delta(data,choice):
    """Index the ink that actually survived. Flag unchanged repeats to the artist before review."""
    from collections import Counter
    by_role=Counter(s['role'] for s in data.get('subjects',{}).get('sites',[]) if not s.get('sources'))
    parts=action_map(choice)
    private={}
    members=data['members']
    for i,(group,identity,pos) in enumerate(members):
        key=group+'/'+identity
        rows=data['groups'][group]
        end=next((j for g,_,j in members[i+1:] if g==group),len(rows))
        content=rows[pos:end]
        private[key]=dict(text=[a[3] for a in content if a[0]=='t'],
                          geometry=sum(a[0] in ('c','d','l','r') for a in content))
    repeats=[e['target']+'/'+e['identity'] for e in data.get('continuity',[]) if not e['edits']]
    return dict(parts,ink=private,cast=dict(by_role),unchanged_copies=repeats,traces=case_book(choice,private))


def action_brief(choice,width):
    plan=art_space(choice,width)
    plan['independent_cases']=case_book(choice)
    return """The working surface is a physical composition, not a state table. The numbers below are suggested percentages of visual area per object. Actions are 1-based references to connections. Combine actions within a single object through separate marks or contact points. Do not print planning text or numbers. Start with the largest changed object and finish the internal operation before wiring anything to it. Place the input and output of each independent case first. Work backwards from each outcome. Show every contributing condition and its origin via actual marks. A shared symbol without an owner is not sufficient. Keep identities and time visible as local labels attached to the corresponding native marks. Draw what would have been there before the change, what is actually lost, and the surviving part in one local scene. Show contrast under a changed condition. Trace every conclusion back to each operand. Give branches a VISIBLE point of origin and each join a physical consumer. Ports cannot float in air.
"""+json.dumps(plan,separators=(',',':'))


def relief_layers(kit,role,x,y,w,h,layers):
    """Print independently coloured, author-drawn contours from local coordinates in any aspect."""
    numbers(x,y,w,h)
    need(3<=w<=1300 and 3<=h<=780 and isinstance(layers,list) and 1<=len(layers)<=24,'Invalid local drawing')
    def paint(key):
        if key=='none' or (isinstance(key,str) and re.fullmatch('#[a-fA-F0-9]{6}',key)):return key
        return kit.pigment(role,key)
    for layer in layers:
        path,fill,line,*stroke=layer
        need(len(stroke)<=1,'One stroke width per contour')
        yield ['d',translate(path,x+w/2,y+h/2,w,height=h),paint(fill),paint(line),stroke[0] if stroke else .9]


def run_in_heading(data,style,width):
    """Typeset short title + attribute pairs side by side in a single enclosing object."""
    import fitz
    from .atelier import shape
    from .concept_batch import svg
    from .print_design import label_width
    members=data['members']
    edits=[]
    for i,(g,k,start) in enumerate(members):
        rows=data['groups'][g]
        stop=next((pos for h,_,pos in members[i+1:] if h==g),len(rows))
        if stop-start<3:continue
        frame=rows[start]
        first=next((pos for pos in range(start+1,stop) if rows[pos][0]!='l'),stop)
        if first+1>=stop:continue
        a,b=rows[first:first+2]
        if (frame[0] not in ('r','d') or a[0]!='t' or b[0]!='t' or a[6:]!=['bold']
                or b[6:] or abs(a[1]-b[1])>.5 or not .72*a[4]<=b[2]-a[2]<=1.85*a[4]
                or not 1.075*b[4]<=a[4]<=1.3*b[4] or not 3<=len(b[3].split())<=4):continue
        with fitz.open(stream=svg(width,data['height'],shape(frame,[])).encode(),filetype='svg') as doc:
            outlines=doc[0].get_drawings()
            if not outlines:continue
            box=outlines[0]['rect']
        em=a[4];y=(a[2]+b[2])/2
        wa=label_width(style,a[3],em,'bold')
        wb=label_width(style,b[3],em)
        gap=.85*em
        if (abs(a[1]-(box.x0+box.x1)/2)>1 or box.width<wa+wb+gap+8 or
                box.y0+em>y or y+em*.5>=box.y1):continue
        left=a[1]-(wa+wb+gap)/2
        one,two=left+wa/2,left+wa+gap+wb/2
        area=fitz.Rect(left-1,y-em,left+wa+gap+wb+1,y+em*.4)
        other=[shape(r,[]) for r in (rows[start+1:first]+rows[first+2:stop]) if r[0] in ('c','r','d','l')]
        if other:
            with fitz.open(stream=svg(width,data['height'],*other).encode(),filetype='svg')as doc:
                if any(area.intersects(p['rect']) for p in doc[0].get_drawings()):continue
        edits.append(dict(group=g,member=k,run_in=True,before=[a[:],b[:]]))
        a[1:3]=[one,y];b[1:3]=[two,y];b[4]=em
    return edits


def case_book(choice,ink=None):
    """An agent supplies the meaning and trace. Only compare literal keys, never infer a domain."""
    rows=choice.get('traces')
    if not isinstance(rows,list):return []
    out=[]
    for row in rows:
        if not isinstance(row,dict):continue
        proof={k:row[k] for k in ('id','source','input','changes','guards','output','symbols') if k in row}
        if ink is not None:
            symbols=row.get('symbols')
            if isinstance(symbols,list):
                # Counts are diagnostic only. Two identical terms in a single caption do
                # not prove attribution. Never use this to decide a scientific pass.
                proof['visible_at']={t:[host for host,body in ink.items() if any(
                    re.search(r'(?<!\w)'+re.escape(t)+r'(?!\w)',s) for s in body['text'])]
                    for t in symbols if isinstance(t,str) and 0<len(t)<=32}
        if proof:out.append(proof)
    return out


def editor_notes(choice,data):
    if not data:return ''
    sheet=print_delta(data,choice)
    traces=case_book(choice,sheet['ink'])
    if not traces:return ''
    return '\nRead this literal proof by actor. Each case requires its OWN originating mark and each intervention and decision must be attributable. Missing short keys may need a direct label. Use shared geometry where identical, never drop a case. Do not typeset this report. '+json.dumps(traces,ensure_ascii=False,separators=(',',':'))[:2100]
