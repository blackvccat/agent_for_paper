"""Compose an original method picture from the author's objects and edits.

A piece has a durable identity. Its displayed states are computed, never copied
from a second model answer. The layout, pictures, words and topology are authored.
"""
from __future__ import annotations
from copy import deepcopy
import json, math
from .review_contracts import need
from .production import read,sha
from .concept_art import artwork,place,witness
from .iconography import palette
from .engraving import compose

BRIEF="""You are the illustrator of this research paper. Design an original, compact, beautiful publication spread in the language of the paper. Return the finished drawing inside scene as described below. The examples of syntax are independent operations, NOT a suggested layout. Compose freely. In your first sketch count real slots: on this sheet a word costs about 24pt, each object row 18pt and a picture 45pt. Reuse short source names. Draw a concrete counterfactual pair that differs in the decisive operation. Trace exceptional routes all the way to a consumer. Make the illustration a working part: design one family of related portraits of the same subject before, during and after contact with the tool. Place its native field or mechanism in that same row. Use asymmetry, coherent lighting and decisive negative shapes. Avoid unrelated props, fake ornament or restating a picture using a parallel icon. Give the actual operation the largest silhouette. Show what a replacement means for the next consumer. Draw partial matches, ambiguous inputs and exceptions only where supported by the paper. Put detail in the physical actions; give objects and the paths between them very different scales, profiles, ink and texture. No wall of panels, no badges, caption, slogans, subtitles, or detached strip of icons. Start with a tangible, scientifically exact change inside a visible object, at sufficient scale that one can tell WHAT changed without reading a paragraph. Preserve a clear entry, complete main path and distinct endpoints. Explicit labels and art cooperate.
Return scene = {ink, forms, pieces, nodes, layouts, edges, focus, detail}. ink is a dark six-digit hex. All IDs are short Latin words with no spaces. Choose colours yourself. Work at the given width in print points. Choose a limited family of elegant harmonious inks with intentional tonal contrast, not default software hues.
pieces: map from an object ID to an array of its visible tokens. Preserve identifiers, times and actual attributes as separate operands. Represent the smallest example that actually distinguishes the cases. For selection, put REAL candidates side by side with the visible keep/drop operations on each actual record; include an eligible and an excluded item. For a transformation that acts on a specific field use replace, not a label stating that it happened. If an archive and an active subset both exist, show their fork BEFORE any destructive edit. Carry the identity of each affected case explicitly into the next operation. Do NOT invent observations or data. Redraw the SAME identity across distinct operations by reference, never copy-and-edit strings.
nodes: map of unique ID to {title,color,rows}. A node is a local drawing surface with no box. Titles optional (1-3 words). Optional boundary "scope" encloses a functional scope. Reserve it for a joint mechanism that really has an inside and an outside. Optional weight 1..4. Do not assign one box per step. Vary scale and asymmetry: a dominant working subject with aligned changes and a small focused detail is more effective than equal cells. Each node contains rows. A row is a short array of tokens OR one structured operation:
{"use":"id","op":"keep"} inspects and retains the entire piece, attaches a keep mark. {"use":"id","op":"drop"} shows it exiting with a crossed termination, removes it from downstream state. Optional "label" replaces the short action label. {"use":"id","op":"replace","field":"EXACT single original token","to":"new short token"} prints the original piece, a transformation arrow at that precise field and the replacement, preserving the rest in place. Use this whenever a value is masked or substituted; give the actual neutral substitute or a descriptive neutral role if the paper has no literal. Never put an old value in a replacement. For multiple separate operations on one item, set "as":"freshID" for each destination and use it as next input. {"use":"id","op":"show"} displays the current object. Input pieces and edits are registered in reading order of nodes. A token #id references the resulting piece. A single #id may also be a whole row. Bind every changed field to the right owner; if a shared statement changes two owners, show that intact statement and trace BOTH consequences. Distinguish rules from copies of evidence. Represent each required condition and the local comparison or calculation which changes each outcome.
Tokens are short strings: plain labels, =emphasis, [operand], ?condition, !outcome, -> or <- for a real inline arrow, & for a conjunction, + for a sum/merge, | for a separator. Allow 5pt per character plus space. Do not write prose. Aim for a compact landscape composition covering most of the ink area. Identify the actual sources, changed parts, what survives, ALL final actions, bypass and reentry. Use adjacency or explicit connections, not implicit order between distant objects. Summarize secondary details without dropping decisive conditions.
Draw original miniature mechanisms with @name:height tokens. Define each in forms = {"name":{"shape":"M...Z","detail":"M...","inset":"M...Z","color":"#hex","ratio":1.2}}. Each has custom SVG paths inside 0..100; use absolute M L H V Q C Z only. One expressive silhouette, incised interior details, optional inset. Width/height ratio 0.5..2.5, height 18..62pt. Draw meaningful object states and material changes, not interchangeable symbols. Reuse related forms where they change. Reserve prominent visual space for art that shows the method happening. Draw several operational @forms as sectional or paired studies of the actual working parts. An additional ^0:60 token inserts commissioned illustration zero into the action on an unframed white surface. ^1:42, ^2:48, ^3:40 analogous. These depict only the specific participating objects, not evidence. Draw several prominent, beautiful illustrations AT their sites of use. An image row can include precise native labels and editable parts beside that image. Use both commissioned and custom native drawings. Secure identity and logic even if the generated layer is hidden. Never line up ^ tokens to form an icon strip.
layouts: offer two different spatial compositions of the same contents. Each is a nested tree of {"across":[...]} or {"down":[...]}, leaves are node IDs, every node ONCE. Use the relationships in the selected study. The print engine measures both. No empty panels. edges: list of [sourceID,targetID] or [sourceID,targetID,"#hex"]. Use ID/2 for a port on row 2 (count from 1). Link physical neighbours in short routes, with separate ports for distinct signals. A fourth entry "reference" creates a leader without an arrow for a scope or limitation, not a process input. Give each branch an origin and a real consumer. Don't send an audit copy or caveat into the main decision unless it is an operand. focus and detail are two DIFFERENT node IDs, detail is a small working part."""

DIRECT="""Read the supplied evidence and compare the actual studies. Return your decision and design as ONE JSON object. Top-level fields chosen and alternative (different A B C), costs (object with 3 distinct short reasons), reason, retain, change, art, explanation (short strings), medium, spots, scene. Derive a worked example in explanation: exact inputs, conditions, changed fields, exceptional route and outputs, checked against the source. Make it visible. Shape both the native drawings and commissioned illustrations in concert; give them the same scale of detail, gesture and ink. Medium is an anonymous English description of the chosen artistic medium and ink palette (<300 chars). Spots are four distinct short English subject descriptions in reading order, to be painted as four matching exquisite individual illustrations, with natural lifted edges or surfaces as suited to the subject, expressive interiors and a useful profile, not rectangles or logos. Design a coherent sequence of physical objects in action, trimming spare space at the silhouette. Show a useful gesture, cut or contact. Assign each a visual job the native drawing does not repeat. Avoid inscribed text, identifiers, people, exact science, data, diagrams or measurements. Do not send paper content. If no safe subjects exist give []."""

def derive(scene):
    """Expand actual pieces and record their provenance without introducing facts."""
    raw=deepcopy(scene)
    forms=raw.setdefault('forms',{}) or {}
    raw['forms']=forms
    pieces=raw.get('pieces') or {}
    values=raw.setdefault('values',{})
    initial={};state={};history=[]
    def tokens(v):
        if isinstance(v,dict):v=v.get('tokens',v.get('parts',v.get('items')))
        return [str(x).strip() for x in (v if isinstance(v,list) else [v]) if str(x).strip()]
    for key,val in pieces.items():
        state[key]=initial[key]=tokens(val)
    def resolve(key):
        key=str(key).lstrip('#')
        need(key in state and state[key] is not None,'Use only live pieces: '+key)
        return list(state[key])
    def expand(words):
        line=[]
        for token in words:
            if token.startswith('#') and token[1:] in state:line+=resolve(token)
            else:line.append(token)
        return line
    def actor(token):
        key=token.partition(':')[0]
        if key in ('^0','^1','^2','^3'):
            mark='artwork'+key[1]
            forms[mark]=dict(artwork=int(key[1]),tile=int(key[1]),ratio=1)
            return '@'+mark+(':'+token.partition(':')[2] if ':' in token else ':43')
        return token
    def unpack(v):
        return v.strip().strip('[]').lstrip('=!?')
    for gid,node in raw['nodes'].items():
        out=[]
        for row in node['rows']:
            if not isinstance(row,dict) or 'use' not in row:
                line=expand(tokens(row))
            else:
                src=str(row['use']).lstrip('#');dst=str(row.get('as',src)).lstrip('#')
                op=row.get('op','show')
                before=resolve(src)
                after=before[:];line=before[:]
                if op in ('drop','keep'):
                    text=row.get('label') or ('kept' if op=='keep' else 'removed')
                    line+=['%'+('+' if op=='keep' else '-')+text]
                    if op=='drop':after=None
                elif op=='replace':
                    field=row['field'];new=str(row['to']).strip()
                    if type(field)==int:ix=field
                    else:
                        hits=[i for i,w in enumerate(before) if unpack(w)==unpack(field)]
                        need(len(hits)==1,'Field must identify one actual token: '+str(field))
                        ix=hits[0]
                    need(0<=ix<len(before) and new and unpack(new)!=unpack(before[ix]),'Replacement requires a changed operand')
                    val='transition'+str(len(history))
                    values[val]=dict(before=unpack(before[ix]),replacement=unpack(new))
                    line[ix:ix+1]=['$'+val,'->','~'+val]
                    after[ix]='~'+val
                else:need(op=='show','Use show, replace, keep or drop')
                if dst!=src:need(dst not in state,'Choose a fresh destination')
                state[dst]=after
                history.append(dict(source=src,target=dst,op=op,original=before,result=after,node=gid,row=len(out)+1))
            if line:out.append([actor(t) for t in line])
        node['rows']=out
        node.setdefault('color',raw.get('ink','#252526'))
    raw['object_history']=dict(original=initial,actions=history,live={k:v for k,v in state.items() if v is not None})
    raw['_process']=True
    return raw

def language(info):
    # Obtain the script from the actual manuscript, never the critique language.
    body=' '.join(str(x) for x in info.get('text',{}).values())[:12000]
    roman=sum(t.isascii() and t.isalpha() for t in body)
    han=sum('一'<=t<='鿿' for t in body)
    return ('Use the original Latin-script language of the manuscript throughout scene, including pieces, all fields, titles and labels. No Chinese translations in the drawing.' if roman>6*han and roman>80 else 'Use the language and notation of the manuscript for ALL visible fields.')

def objective(data,width):
    # The artist chooses the relationships. Compare usable ink, aspect and wiring.
    dist=0;turns=0
    for link in data['links']:
        q=data['groups']['Connections'][link['row']]
        pts=list(zip(q[3::2],q[4::2]))
        dist+=sum(math.dist(a,b) for a,b in zip(pts,pts[1:]))
        turns+=len(pts)-2
    return round(data['height']/width+dist/width*.15+turns*.031,5)

def candidates(scene,info,*,continuous=False):
    original=derive(scene);trees=scene.get('layouts') or [scene.get('layout')]
    if isinstance(trees,dict):trees=[trees]
    ok=[];fail=[]
    trees=trees[:3]
    plans=[(idx,tree,False) for idx,tree in enumerate(trees)]
    if continuous:
        plans.extend((idx,tree,True) for idx,tree in enumerate(trees))
        plans.extend((None,t,'dependencies') for t in alternatives(original))
    seen=set()
    typeset=compact(original) if continuous else original
    for idx,layout,pack in plans:
        key=(json.dumps(layout,sort_keys=True),pack)
        if key in seen and continuous:continue
        seen.add(key)
        if not layout and continuous:continue
        try:
            data=compose(dict(typeset,layout=layout,_bands=continuous,_pack=pack is True),info)
            data['object_history']=original['object_history']
            data['layout_choice']=idx
            score=objective(data,info['layout']['width_pt'])
            if continuous:
                data['reflow']=pack
                score+=route_cost(data)
            ok.append((score,len(ok),pack,data))
        except (ValueError,KeyError,TypeError,IndexError,ArithmeticError) as exc:
            fail.append(str(exc)[:110])
    need(ok,' / '.join(fail) or 'Provide an original composition')
    return [x[-1] for x in sorted(ok)]

def render(scene,info,alt,sheet,*,continuous=True,bank=None,edition=2):
    from .design_run import paint
    if bank is not None:
        from .visual_language import compile_art
        drawing=compile_art(scene,info,bank,illustrated=bool(sheet),edition=edition)
        files=paint(drawing,info,alt)
        if sheet:place(files,sheet,drawing['spots'])
        return files
    error=[]
    if not sheet:
        # No scientific input depends on any generated pixels.
        scene=deepcopy(scene)
        def native(item):
            if isinstance(item,list):
                return [native(t) for t in item if not (isinstance(t,str) and t.startswith('^'))]
            if isinstance(item,dict):return {k:native(v) for k,v in item.items()}
            return item
        scene=native(scene)
    for drawing in candidates(scene,info,continuous=continuous):
        try:
            f=paint(drawing,info,alt)
            if sheet:place(f,sheet,drawing['spots'])
            return f
        except (KeyError,IndexError,ValueError,TypeError) as exc:error.append(str(exc)[:230])
    raise ValueError(' / '.join(error))

def direct(info,study,critique,commission):
    p=witness(info,study['facts'],limit=8600) or json.dumps(info['text'],ensure_ascii=False)
    intro=DIRECT if commission else DIRECT.split('Medium is')[0]+' No commission. Use native @forms instead of ^, set spots to [].'
    guide=language(info)
    return guide+'\n'+intro+'\n'+BRIEF+'\nPrint width '+str(info['layout']['width_pt'])+'pt. Study facts, proposals and critique:\n'+json.dumps([study['facts'],study['ideas'],critique],ensure_ascii=False,separators=(',',':'))+'\nMethod evidence:\n'+p+'\n'+guide

def complete(base,chain,info,caller,chosen,sample,alternate):
    """The first real composition is already in the sealed art direction."""
    from .design_run import parse,store
    sheet=artwork(base)
    scene=chosen['scene']
    version=read(base/'source/run.json')
    continuous=version.get('continuous',False)
    edition=version.get('art_edition',1)
    bank=None;preflight=False
    if version.get('art_directed'):
        from .visual_language import catalog,grammar,revise,rough
        if edition>=3:
            from .art_direction import library,guides
            bank=library(base,read(base/'explore/ideas.json'),edition)
        else:bank=catalog(read(base/'explore/ideas.json')['studies'])
    draft=None;reason=''
    try:
        draft=render(scene,info,alternate,sheet,continuous=continuous,bank=bank,edition=edition)
    except (ValueError,KeyError,IndexError,AttributeError,TypeError,ArithmeticError) as exc:
        reason=str(exc)[:380]
        if getattr(chain,'saved_editor',None):
            need(read(base/'draft-issue.json')['issue']==reason,'First proof diagnostic changed during recovery')
        else:store(base/'draft-issue.json',dict(issue=reason))
    if draft:
        proof=base/'attempt-0.png'
        proof.write_bytes(draft['figure.png'])
        images=[proof]
        start="""Inspect this actual first print as a scientific illustrator. Return the whole corrected scene JSON only, or {"retain":true} to keep. Fix any scientific errors FIRST. Trace case identities through each transformation. Improve visual action, emphasis, unused space, and clarity. Keep strong art. If editing, return ALL scene fields. No captions or small explanations."""
    else:
        images=[sample]+([sheet] if sheet else [])
        start='Repair the drawing. The first proof could not compile: '+reason+'. Use the selected thumbnail. Return one complete corrected scene JSON only.'
    if edition>=5:
        start+='\nKeep the distinctive visual idea while editing. '+str(chosen.get('art',''))[:350]
        if not draft:start+='\nRepair ALL these specific print issues, keeping the working parts: '+reason
    source=witness(info,read(base/'explore/ideas.json')['facts'],limit=6700)
    brief=BRIEF
    if bank is not None:
        brief=guides(info,bank) if edition>=3 else grammar(info,bank,bool(sheet))
        if edition>=2:
            from .visual_language import source_spread
            facts=read(base/'explore/ideas.json')['facts']
            source=source_spread(info,facts,limit=6700)
            start+=' Restore any missing stage of the complete trace FIRST. Compare the role of every owner, effect and consumer with the actual geometry. '+json.dumps([[f.get('owner'),f['rule'],f.get('effect'),f.get('next')] for f in facts],ensure_ascii=False)
        if not draft:
            try:
                view=rough(scene,info,bank,edition=edition,sheet=sheet)
                images[0]=base/'preflight.png';images[0].write_bytes(view)
                preflight=True
                start=start.replace('selected thumbnail','provisional native geometry')
            except (KeyError,TypeError,ValueError,IndexError,AttributeError,ArithmeticError):pass
        start+=' Prefer a minimal JSON {"edits":{...}}. Only supply changed scene keys. For nodes and pieces supply only changed IDs with all their marks, null removes an ID. Supply the complete edges array if changing routes. Preserve the focal shape and improve its visible change, part ownership and print colour. Check branch direction against the paper.'
    if edition>=6:
        from .visual_studies import comparison
        strip=comparison(scene,info,bank,edition)
        if strip:
            proof=base/'working-states.png'
            proof.write_bytes(strip)
            images.append(proof)
            start+=' The LAST image extracts the same authored object at its actual successive appearances, aligned to its own origin. Study it before editing. Can a reader tell which participant changed or vanished, as distinct from a concealed value? Make the cause and the untouched evidence visible at the real site of action. Do not add the proof strip to the figure.'
        if preflight and sheet:start=start.replace('provisional native geometry','actual provisional print with the selected painting positions')
        start+=' Work locally within the existing extent. Keep the authored height. Do not replace a visual contrast with a list. Native information must be clear with or without the painting. No extra explanation stacks. Edit the marks responsible for confusion.'
    if edition>=7 and 'flow' in scene:
        from .spatial import proof
        view=proof(scene,info,bank,sheet)
        if view:
            path=base/'spatial.png'
            path.write_bytes(view)
            images.append(path)
            start=start.replace('The LAST image extracts','The penultimate image extracts')
            start+=' The last image compares executable spatial layouts numbered from 0. Trace each alternative from input to the real consumer including exceptions. Choose by legibility, density, emphasis and route quality. To choose another layout alone use {"edits":{"take":1}} with its actual number. For geometry changes leave take=0 for recomposition.'
    if edition>=8 and ('details' in scene or 'hand' in scene):
        start+=' Preserve the paper vocabulary. Amend a local study with edits.details and only its changed IDs. Keep the same contour and type roles. Test the decisive difference against the alternative, including untouched parts.'
    prompt=language(info)+'\n'+start+'\n'+brief+'\nSource facts: '+source+'\nScene: '+json.dumps(scene,ensure_ascii=False,separators=(',',':'))
    recovered=getattr(chain,'saved_editor',None)
    if recovered:
        from .design_run import tally
        sid,raw=recovered
        need([sha(im) for im in images]==next(r['images'] for r in tally(base)['entries'] if r['role']=='canvas1'),'Editorial proof changed on recovery')
        edition=max(edition,4)
    else:sid,raw=caller(base,'canvas1',prompt,images)
    status='revised' if draft else 'repaired'
    try:
        edit=parse(raw)
        if edit.get('retain') is True and draft:
            files=draft;status='retained'
        else:
            edit=revise(scene,edit['edits']) if bank is not None and 'edits' in edit else edit.get('scene',edit)
            files=render(edit,info,alternate,sheet,continuous=continuous,bank=bank,edition=edition)
            scene=edit
    except (ValueError,KeyError,IndexError,AttributeError,TypeError,ArithmeticError)as exc:
        store(base/'return-1.json',dict(issue=str(exc)[:260],worker=sid))
        if not draft:raise
        files=draft;status='initial_after_edit_error'
    if recovered:
        files['author-response.txt']=raw
        status='recompiled_exact_editor_reply'
    chain.seal('canvas',dict(files,**{'scene.json':scene,'maker.json':dict(worker=sid,attempt=1,mode=status,rough_proof=preflight,
        designer=read(base/'select/choice.json')['worker'],first_proof=bool(draft))}))

def ornament(rows,mod,style,head_size,measure):
    # Open paper, no four-sided enclosure. A single rule identifies the scope.
    x,y,w,h=[mod[k] for k in ('x','y','w','h')]
    col=palette(mod['col']);edge=col['line'];title=mod['title']
    if title:
        tx=measure(title,head_size,'bold')
        rows.append(['t',x+tx/2+13,y+head_size*.33,title,head_size,edge,'bold'])
        if w-tx>21:rows.append(['d',f'M{x+tx+17} {y}H{x+w-1}','none',edge,.9])


def paper_mark(rows,history,name,ri,cursor,cy,capacity,part,col,space):
    # A shared physical band belongs to an actual record, never an entire stage.
    record=next((r for r in history['actions'] if r['node']==name and r['row']==ri),None)
    if not record:return
    u=cursor-2.5;v=cursor+capacity+2.5
    bottom=cy+max(q['h'] for q in part)/2+1.1
    c=palette(col)
    if record['op']=='drop':
        path=f'M{u} {bottom} H{v-8} l4 -2 3 2'
    else:path=f'M{u} {bottom-2}V{bottom}H{v}v-2'
    rows.append(['d',path,'none',c['tone'],.88])


def contacts(raw,nodes,groups,routes,*,bands=False):
    """Connect the actual material rather than the empty edge of the packing cell."""
    shafts=routes['rows']
    for e in routes['links']:
        c=shafts[e['row']][1]
        for side in ('source','target'):
            n=e[side+'_object'].split('/')[0]
            if raw[n].get('boundary')=='scope':continue
            tag=e[side];x,y=routes['ports'][tag]
            m=nodes[n];w,h=m['w'],m['h'];old=[x,y]
            if bands and '/' not in e[side+'_object']:
                # A path for a whole group touches a continuous binding. Row
                # leads terminate at individual leaves, never at the binding.
                horizontal=abs(y-m['y'])<.01 or abs(y-m['y']-h)<.01
                if horizontal:
                    if y>m['y'] or not m['title']:
                        path=f"M{m['x']+1} {y}h{w-2}"
                    else:
                        a=m['x'] if x<m['x']+11 else x-5
                        path=f"M{a} {y}h10"
                else:
                    sign=1 if abs(x-m['x'])<.01 else -1
                    path=f"M{x+sign*4} {m['y']+1}H{x}v{h-2}h{sign*4}"
                groups[n].append(['d',path,'none',palette(m['col'])['line'],.86])
                groups[n].append(['c',x,y,1.62,'#FFFFFF',c])
                continue
            if abs(y-m['y'])<.01:
                # Upper shoulder joins the heading; the centre of its baseline is protected.
                if m['title']:
                    path=f'M{x-3} {y}h6'
                    if x<m['x']+w/2:path+=f'M{x} {y-2.3}v4.6'
                else:
                    path=f"M{m['x']+4} {y}h{w-8}"
            elif abs(y-m['y']-h)<.01:
                left=min(a for a,b,u,v,_ in m['rims'])
                right=max(u for a,b,u,v,_ in m['rims'])
                if bands and m.get('fanout'):
                    a=max(q[3] for q in m['rims'] if q[0]-.1<=x<=q[2]+.1)
                    path=f'M{x} {a+1.2}V{y}'
                else:path=f'M{min(left,x-3)} {y}H{max(right,x+3)}'
            else:
                sign=1 if abs(x-m['x'])<.01 else -1
                spans=[(a,u) for a,b,u,v,z in m['rims'] if b-2<y<v+2]
                if spans:
                    x=(min(a for a,u in spans)-4 if sign==1 else max(u for a,u in spans)+4)
                    routes['ports'][tag]=[x,y]
                    row=shafts[e['row']]
                    row[3 if side=='source' else -2]=x
                    for r in shafts[len(routes['links']):]:
                        if r[0]=='c' and r[1:3]==old:r[1]=x
                path=f'M{x+sign*1.7} {y-5}H{x}v10h{sign*1.7}'
            groups[n].append(['d',path,'none',c,.85])
            groups[n].append(['c',x,y,1.15,c,'none'])


def flag(rows,q,cx,cy,lt,rt,edge,body,sz):
    s=q['v'];positive=s[0]=='+'
    if positive:
        path=f'M{lt} {cy}l3.4 3.4 l6.3 -7'
    else:
        path=f'M{lt+1} {cy-4}l8 8 M{lt+1} {cy+4}l8 -8'
    rows.append(['d',path,'none',edge if positive else body,1.6])
    rows.append(['t',cx+7,cy+sz*.33,s[1:],sz,edge if positive else body,'bold'])

def route_cost(data):
    """Penalize crossings, repeated channels and long backwards detours."""
    segments=[];loss=0
    for link in data['links']:
        line=data['groups']['Connections'][link['row']]
        pts=list(zip(line[3::2],line[4::2]))
        for a,b in zip(pts,pts[1:]):
            i=int(a[0]==b[0]);j=1-i
            lo,hi=sorted((a[i],b[i]))
            for c,d in segments:
                if c[j]==d[j]:
                    if abs(c[j]-a[j])<2.5 and max(lo,min(c[i],d[i]))<min(hi,max(c[i],d[i])):
                        loss+=.9
                elif lo<c[i]<hi and min(c[j],d[j])<a[j]<max(c[j],d[j]):
                    loss+=.18
            segments.append((a,b))
        if pts[-1][1]+30<pts[0][1]:loss+=.08
    return loss

def pack_tree(tree,nodes,width,gap,block):
    """Rebreak the author's traversal at natural widths. No preset panel plan."""
    def leaves(t):
        return [t] if isinstance(t,str) else [n for q in t[1] for n in leaves(q)]
    order=leaves(tree)
    best={0:(0,[])}
    for i in range(len(order)):
        used=0
        for end in range(i+1,len(order)+1):
            name=order[end-1]
            used+=nodes[name]['mw']+(gap if end>i+1 else 0)
            if used>width+.001:break
            band=order[i:end]
            needs=[max(0,nodes[k]['ideal']-nodes[k]['mw']) for k in band]
            paid=min(width-used,sum(needs));spare=width-used-paid
            wt=sum(nodes[k]['weight'] for k in band)
            sizes=[nodes[k]['mw']+paid*d/max(.001,sum(needs))+spare*nodes[k]['weight']/wt
                   for k,d in zip(band,needs)]
            heights=[block(nodes[k],w)[0] for k,w in zip(band,sizes)]
            cost=best[i][0]+max(heights)+gap+sum((max(heights)-h)*w for h,w in zip(heights,sizes))/width*.4
            if end not in best or cost<best[end][0]:
                best[end]=cost,best[i][1]+[band[0] if len(band)==1 else ('across',band)]
        if i+1 not in best:return tree
    groups=best[len(order)][1]
    return groups[0] if len(groups)==1 else ('down',groups)

def bands_under(rows,history,name,line,exp,x,y,pad,col,space):
    """Keep wrapped records intact. Show a continuous or broken material edge.
    Key marks track identities by shape without introducing numeric measurements.
    """
    keys=list(history['original'])
    for r in history['actions']:
        if r['node']!=name:continue
        pieces=[]
        for n,(ri,part,cy,j,start,capacity,ordinal) in enumerate(line):
            if ri+1!=r['row']:continue
            mid=cy+y+exp*(n+.5)/len(line)
            h=max(q['h'] for q in part)/2
            pieces.append((mid-h,mid+h,start,capacity))
        if not pieces:continue
        a=min(q[0] for q in pieces)-1.4
        b=max(q[1] for q in pieces)+1.4
        u=x+pad+pieces[0][2]-3
        v=u+pieces[0][3]+6
        mid=(a+b)*.5
        tones=palette(col);edge=tones['line']
        stroke=tones['tone'];base=tones['wash']
        if r['op']=='drop':
            v-=4
            edgepath=f'M{u} {a}H{v}L{v-3} {mid-1}l3 3L{v-3} {b}H{u}Z'
            rows.append(['d',f'M{v+4} {a+1}l-3 {mid-a-2}l3 3L{v+1} {b+1}','none',edge,1])
        else:
            edgepath=f'M{u} {a}H{v}V{b}H{u}Z'
        rows.append(['d',edgepath,base,'none',0])
        # A visible torn end and separated offcut remain distinct in grey.
        if r['op']=='drop':
            rows.append(['d',f'M{v} {a}L{v-3} {mid-1}l3 3L{v-3} {b}','none',edge,1.1])
        rows.append(['d',f'M{u} {a}V{b}H{v-4}','none',stroke,.8])
        key=r['source']
        for z in reversed(history['actions']):
            if z['target']==key and z['source']!=key:key=z['source']
        index=keys.index(key) if key in keys else 0
        # Small binding marks are keyed to identity, not the operation.
        p=u-4
        for i in range(2):
            glyph=(index//(4**i))%4
            c=mid+3.1*(2*i-1)
            if glyph==0:rows.append(['c',p,c,1.8,edge,'none'])
            elif glyph==1:rows.append(['d',f'M{p-2} {c-2}h4v4h-4Z',edge,'none',0])
            elif glyph==2:rows.append(['d',f'M{p} {c-2.5}l2.5 2.5 -2.5 2.5 -2.5 -2.5Z',edge,'none',0])
            else:rows.append(['d',f'M{p-2} {c+2}l2 -4 2 4Z',edge,'none',0])

def compact(scene):
    """Index a repeated full record only when the visible handle is unambiguous.
    No information is cut from the first occurrence, changes, or resulting value.
    """
    s=deepcopy(scene)
    history=s['object_history']
    known={}
    for action in history['actions']:
        source=action['source'];before=action['original']
        if (action['op'] in ('keep','drop') and known.get(source)==before
                and len(before)>2 and all(t and t[0].isalnum() for t in before)):
            # The shortest distinguishing prefix is a key, not a new record.
            for end in range(1,len(before)):
                if any(k!=source and v[:end]==before[:end] for k,v in history['original'].items()):continue
                m=s['nodes'][action['node']]
                row=m['rows'][action['row']-1]
                m['rows'][action['row']-1]=before[:end]+['…',row[-1]]
                break
        known[action['target']]=action['result']
    return s

def alternatives(scene):
    """Build additional local candidates by folding a directed acyclic graph.
    Peel pendant leaves into their owner, align sibling paths at joins. Respect
    feedback loops and reference lines by retaining only the submitted trees.
    """
    order=list(scene['nodes'])
    pred={k:set() for k in order};succ=deepcopy(pred)
    for e in scene.get('edges',[]):
        if not isinstance(e,list) or len(e)<2 or len(e)>3:return
        u,v=(z.split('/')[0] for z in e[:2])
        if u not in succ or v not in pred or u==v:return
        succ[u].add(v);pred[v].add(u)
    if sum(not pred[k] for k in order)!=1:return
    rank={}
    while len(rank)<len(order):
        ready=[k for k in order if k not in rank and pred[k]<=rank.keys()]
        if not ready:return
        for k in ready:rank[k]=1+max((rank[p] for p in pred[k]),default=-1)
    def combine(axis,parts):
        return parts[0] if len(parts)==1 else {axis:parts}
    def variants(side):
        units={k:k for k in order}
        for u in order:
            leaves=[k for k in order if pred[k]=={u} and not succ[k]]
            if leaves and len(leaves)<len(succ[u]):
                units[u]={'down':[u,combine('across',leaves)]}
                for k in leaves:units.pop(k)
        levels=[[k for k in order if rank[k]==d and k in units] for d in range(max(rank.values())+1)]
        levels=[x for x in levels if x]
        layers=[]
        for keys in levels:
            group=combine('across',[units[z] for z in keys])
            if layers and len(keys)>1:
                prev=layers[-1]
                if isinstance(prev,str) and all(prev in pred[k] for k in keys):
                    if side and all(not succ[k] for k in keys) and any(len(pred[k])>1 for k in keys):
                        cut=len(keys)//2
                        layers[-1]={'across':keys[:cut]+[prev]+keys[cut:]}
                    else:layers[-1]=combine('down',[prev,group])
                    continue
            layers.append(group)
        return layers
    for side in (False,True):
        parts=variants(side)
        if len(parts)<2:continue
        # Break at the greatest fall in connectivity, not a preset number of panels.
        def ids(v):
            if isinstance(v,str):return [v]
            return [z for q in next(iter(v.values())) for z in ids(q)]
        span=max(1,sum(len(ids(v)) for v in parts)**.5)
        rows=[];line=[]
        for part in parts:
            if line and (len(ids(part))>=span or sum(len(ids(v)) for v in line)>=span):
                rows.append(combine('across',line));line=[]
            line.append(part)
        if line:rows.append(combine('across',line))
        yield combine('down',rows)
        for axis in ('across','down'):
            # Give each merge whose inputs fan out again its full working width.
            bands=[];run=[]
            for v in parts:
                if isinstance(v,str) and len(pred[v])>1:
                    if run:bands.append(combine(axis,run));run=[]
                    bands.append(v)
                else:run.append(v)
            if run:bands.append(combine(axis,run))
            if len(bands)>1:yield combine('down',bands)


def connections(scene):
    result=[]
    for edge in scene.get('edges',[]):
        if isinstance(edge,dict):
            pair=[edge.get('source',edge.get('from')),edge.get('target',edge.get('to'))]
        elif isinstance(edge,str):pair=[k.strip() for k in edge.replace('→','->').split('->')]
        else:pair=edge[:2]
        names=[str(k).split('/')[0] for k in pair]
        result.append(dict(edge=edge,at=[k+'/'+k for k in names]))
    return result
