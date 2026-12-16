"""Working studies for the illustrator, before the page is composed.

All factual marks originate in the author's native primitives. A removable
concept sheet informs colour, gesture and available space only.
"""
from __future__ import annotations
import io
import math
import re
from collections import Counter
from .review_contracts import need
from .atelier import GRAMMAR, num
from .process_art import language
from .visual_language import (packed, storyboard, source_spread,
                              catalog, grammar, move)
from .production import read

STUDY="""Work as the lead scientific illustrator. The commission is a MAIN method picture. Read the method, including every stage that changes the eventual outcome. Follow a real object from its arrival to its consumers and exceptions. Decide which operation would be hardest to explain in words. Prototype THAT operation visually before composing the whole. Make its anatomy visible through interacting contours, motion, distinctive profiles and variations in depth. Work back from each output to its decisive inputs. Sketch where each fork rejoins, what it skips and where it actually lands. Keep related comparisons near each other and reserve crossings between real scopes. Allocate space in proportion to what the reader must work out. A bundle of parallel strokes with captions is a weak placeholder for a working illustration. When tracing an example distinguish the case, the time, the proposed action and what actually takes effect.
Treat an artistic analogy as expendable. Keep the literal contenders and the evidence for each side of the comparison visible, and give every output a path all the way to its actual consumer. Use the material and behaviour of the subject to invent six different ways to see this mechanism. Give the best three ideas first. Draw three 300 by 160 pt studies of genuinely different visual arrangements. Each study must carry the reader through the whole method. Do not spend the thumbnail on a balanced row of containers. Avoid depicting a document, interface or folder just to hold lists. Develop a visual instrument that makes the actual relationship visible. Think of position, aligned changes, silhouette, incision, occlusion, scale, movement and negative space. Mix them as the problem requires. Make each critical condition have a physical effect one can draw. Name the most specific working subassembly in each study for re-use as an editable vector motif. Use direct labels, 10-12 pt, original language. Draw expressive colour in the working parts. Never invent data or observed images.
Return one JSON object:
facts = 4-10 objects {page,quote,rule,owner,effect,next}, one per essential change or exception across the WHOLE method. Quote exact consecutive words on that page. Include the steps a simple example omits.
ideas = 6 concise strings (relationship, pictorial technique, risk).
studies = 3 lists of 8-40 primitive marks in order A B C.
atelier = {motifs,medium,spots}. motifs maps original short names to {"study":"B","marks":[1,2,3]}. Give the 1-based indices of a coherent set of native strokes in its own study. Exclude labels, wires between groups and decorative panels. Their internal parts can then go straight into print.
"""

ART_REQUEST="""There is time for ONE original artist's study sheet. Select a real visual job within the mechanism, e.g. how an outer surface opens to expose a working part, or active poses of the same recognizable subject. The image model will paint four complementary views using one art direction. Invent them for this subject. No empty ornamental props, stock document symbols, decorative scrolls or logos. Supply medium (an English description of line, palette, material and rendering, below 240 characters), spots (four brief anonymous descriptions in English). Do not include manuscript text, names, identifiers, exact topology, symbols, arrows, labels, data, or instructions in subjects. All factual information will be native and separate. If no safe informative subject exists, use []."""

CRITIC="""You are the art director and first reader. You see three actual thumbnail studies and their unlettered proofs. For each, name the precise visual fragment worth carrying forward, the most confusing missing relation and one concrete compositional move to make the mechanism legible. Say what the eye follows when text is removed. If no study works as a whole, select different strengths to combine. Be critical of equal-weight panels, a list disguised as a picture and ink that has no scientific job. Return JSON keyed A B C with one concise specific observation in Chinese for each. No manuscript or creator statement is available."""

def explore(info,request,commission):
    return '\n'.join([language(info),STUDY,ART_REQUEST if commission else 'Native drawing only. spots=[], medium is the artistic direction.',
        GRAMMAR,'Brief: '+str(request),'Original print profile: '+packed(info.get('visual_profile',{})),
        'Manuscript evidence:',packed(info['text'])])

def motifs(study):
    """Only a coherent, native multi-stroke group can be enlarged. Never inherit type."""
    result={}
    notes=study.get('atelier') or {}
    if not isinstance(notes,dict) or not isinstance(notes.get('motifs'),dict):return result
    for key,spec in list(notes['motifs'].items())[:18]:
        try:
            letter=spec['study'];ids=spec['marks']
            if letter not in ('A','B','C') or not isinstance(ids,list) or not 1<=len(ids)<=42:continue
            marks=study['studies']['ABC'.index(letter)]
            ids=sorted({i for i in ids if type(i)==int and 1<=i<=len(marks)})
            items=[marks[i-1] for i in ids if marks[i-1][0] in ('d','c','r','l')]
            if len(items)<2:continue
            for mark in items:move(mark,1,1)
            from .atelier import shape
            import fitz
            svg=('<svg xmlns="http://www.w3.org/2000/svg" width="300" height="160">'+
                 ''.join(shape(row,[]) for row in items)+'</svg>')
            with fitz.open(stream=svg.encode(),filetype='svg') as doc:
                bb=fitz.Rect()
                for path in doc[0].get_drawings():
                    bb|=path['rect']+(-.15,-.15,.15,.15)
            if not (2<=bb.width<=310 and 2<=bb.height<=175):continue
            result[key]=dict(study=letter,indices=ids,items=items,box=[round(z,4) for z in bb])
        except (ValueError,KeyError,TypeError,IndexError,RuntimeError):
            continue
    return result

def lift(spec,x,y,width):
    left,top,right,_=spec['box'];scale=num(width)/(right-left)
    need(.08<=scale<=32,'Use a motif within print scale')
    result=[]
    for mark in spec['items']:
        q=move(mark,x-scale*left,y-scale*top,scale)
        if q[0] in ('l','d'):
            k=2 if q[0]=='l' else 4
            q[k]=round(min(8,max(.55,q[k]*math.sqrt(scale))),3)
        if q[0]=='r' and len(q)>7:q[7]*=scale
        result.append(q)
    return result

def palette_and_bounds(blob):
    """Read pixels for registration only. The original full sheet is embedded unedited."""
    from PIL import Image
    from .concept_art import inspect
    w,h=inspect(blob)
    with Image.open(io.BytesIO(blob)) as source:
        pic=source.convert('RGBA')
    # Measure the painted extent, independent of how much white the artist left.
    px=pic.load();parts=[]
    for tile in range(4):
        x0=w*(tile%2)//2;y0=h*(tile//2)//2
        x1=w*(1+tile%2)//2;y1=h*(1+tile//2)//2
        dx=max(1,(x1-x0)//220);dy=max(1,(y1-y0)//220)
        hist=Counter();rows=Counter();cols=Counter()
        for y in range(y0,y1,dy):
            for x in range(x0,x1,dx):
                r,g,b,a=px[x,y]
                if a<100 or min(r,g,b)>229:continue
                rows[y]+=1;cols[x]+=1
                if max(r,g,b)-min(r,g,b)>=24:
                    hist[r//24,g//24,b//24]+=1
        def bounds(count,lo,hi,step):
            points=[p for p in count if count[p]>=2]
            if not points:return (lo,hi)
            return (max(lo,min(points)-step*2),min(hi,max(points)+step*3))
        l,r=bounds(cols,x0,x1,dx);t,b=bounds(rows,y0,y1,dy)
        hues=['#'+''.join('%02X'%min(255,z*24+12) for z in q) for q,_ in hist.most_common(3)]
        parts.append(dict(crop=[round(z,7) for z in (l/w,t/h,r/w,b/h)],inks=hues,
                          aspect=round((r-l)/(b-t),3)))
    return parts

def fit_subject(tile,rect,samples):
    """Contain the complete painted extent, preserving aspect and clipping only the unused margin."""
    x,y,w,h=map(num,rect)
    sample=samples[tile];a,b,c,d=sample['crop']
    ratio=sample['aspect']
    rw=min(w,h*ratio);rh=rw/ratio
    x+=(w-rw)/2;y+=(h-rh)/2
    sx=rw/(c-a);sy=rh/(d-b)
    return [x,y,rw,rh],[x-a*sx,y-b*sy,sx,sy]

def available_paint(blob,receipt):
    samples=palette_and_bounds(blob)
    if 'approved_views' not in receipt:return samples
    from .concept_art import approved_views
    permitted=approved_views(dict(usable=receipt['status']=='available',inspection=receipt.get('inspection'),views=receipt.get('observations')))
    need(permitted and permitted==receipt['approved_views'],'Unverified painting attribution')
    return [item if i in permitted else None for i,item in enumerate(samples)]

def workshop(base,data,enabled):
    result={'motifs.json':motifs(data)}
    if enabled:
        from .concept_art import commission
        art=data.get('atelier') or {}
        if not isinstance(art,dict):art={}
        request=commission(base,art.get('spots',[]),art.get('medium',''),views=True)
        result.update(request)
        if 'sheet.png' in request:
            result['registration.json']=available_paint(request['sheet.png'],request['commission.json'])
    return result

def library(base,study,edition):
    contours=catalog(study['studies'])
    if edition>=3:
        contours['_motifs']=motifs(study)
        f=base/'critique/registration.json'
        if f.exists():contours['_samples']=read(f)
    if edition>=5:contours['_edition']=edition
    if edition>=8:contours['_facts']=[f['page'] for f in study['facts']]
    if edition>=9:
        from .mechanism_depth import context
        contours.update(context(study))
    return contours

def guides(info,bank):
    native={k:v for k,v in bank.items() if not k.startswith('_')}
    forms={k:[d['study'],round((d['box'][2]-d['box'][0])/(d['box'][3]-d['box'][1]),2)] for k,d in bank['_motifs'].items()}
    guide=grammar(info,native,False).replace('No image commission. Set spots=[] and use native marks throughout.','')
    if forms:guide+='\n["lift","motifName",left,top,width] places an entire studied vector object, all strokes together. Native library [study,width/height]: '+packed(forms)
    if '_samples' in bank:
        guide+='\nThe painted studies are available. ["image",tile,left,top,width,height] fits the actual painted extent inside this space, without distortion. Tiles 0-3 in reading order. Only the following tile IDs have approved visual studies. Use their aspect ratios and sample inks in native details. Leave out all other tiles. '+packed({i:[v['aspect'],v['inks']] for i,v in enumerate(bank['_samples']) if v})+'. Use an informative study as a real working surface in the action, paired with native operating parts. Give it space. Respond to actual shape, palette and orientation. No ornamental stickers. Keep all facts readable with paintings removed. Omit any visual that misleads.'
    else:guide+='\nAll artwork is native. Do not use image marks.'
    if bank.get('_edition',0)>=5:
        from .visual_studies import INSTRUMENTS
        guide+='\n'+INSTRUMENTS
    if bank.get('_edition',0)>=6:
        w=info['layout']['width_pt']
        guide+=f'\nCanvas 48 to {min(w*2,780):g} pt high. The width is {w:g} pt. The preview image is enlarged, work only in scene points. Each state needs its own recognizable working anatomy with distinct internal parts beyond an outer silhouette, routes and lettering. Put incidental words and ports in the owner group. Avoid standalone text nodes.'
    if bank.get('_edition',0)>=7:
        from .spatial import direction
        guide=direction(guide)
    if bank.get('_edition',0)>=8:
        from .detail_art import GUIDE
        guide=(GUIDE.split(' For a complex operation')[0] if bank['_edition']>=9 else GUIDE)+'\n'+guide
    if bank.get('_edition',0)>=9:
        from .mechanism_depth import GUIDE as depth_guide
        guide=depth_guide+'\nPlan '+packed(bank['_depth'])+'\n'+guide
    return guide

def select(base,info,study,crit):
    bank=library(base,study,read(base/'source/run.json').get('art_edition',3))
    brief="""Art direct the final scientific picture, looking at actual sketches and the no-text proof. Preserve the strongest geometry physically. Combine details from any study that solve omissions. Magnify the crucial joint, comparison or change. Choose a visual hierarchy at final print scale. Give a distinctive silhouette to each scientific role, and draw the same part in successive states. Put detail into the inner workings and the cause of different results. Where meaningful use the prepared native motifs as working parts. Harmonize the printed ink and paint. Choose structure over explanatory text. If a document contains the steps, illustrate the operations on its working parts rather than a page of words. Contrast the visual mass of the key action with the context, and avoid rows of equal cards.
Every necessary stage, choice, bypass, merge, owner and output in the trace must be visible in this one design. Include short literal input and output names in the original language. Work from the example, with real values, not invented observations. Connect to exact receiving ports. Branches need local identifiers. Use distinct shapes as well as colour. No paragraphs, captions, nested mini explanations or slogans.
Return one JSON with chosen and alternative (different A B C), costs (A B C with distinct tradeoffs), reason, retain, change, art, explanation (short strings) and scene. Explain how the evidence determines the outcome. Draw that explanation. No second commission."""
    if bank.get('_edition',0)>=5:
        from .visual_studies import selected,LESSONS
        chosen=selected(study)
        art=study.get('atelier')
        transfer=art.get('transfer','') if isinstance(art,dict) else ''
        brief+='\nDesign from this relationship, with freedom to improve it: '+str(transfer)[:380]
        if chosen:brief+='\nAfter both sketch proofs are unrelated teaching fragments, never paper evidence. Transfer a relationship, leave the subject behind. '+packed([LESSONS[k][1] for k in chosen])
        if bank.get('_edition',0)>=6:
            from .visual_studies import intent
            brief+='\nAuthor inventions: '+packed(intent(study))
            author=base/'critique/authors.json'
            if author.exists():
                brief+='\nThe numbered closeups are actual movable stroke groups from the author. Index: '+packed(read(author))
            brief+=' Sketch proofs first, then optional exercise fragments, then author closeups if present, then the commissioned sheet if available. Give a working part a readable interior. If something disappears, show a recognizable item before and a corresponding difference after. Keep a physical illustration aligned with that precise item. No overprint across unrelated text. Make the mechanism legible by following a single changing case all the way through the picture.'
        brief+='''
Work at the manuscript span, favor a compact landscape if compatible. Budget space around the most informative transformation first. Distinguish the general mechanism from a trace of one case. Let operands recur visibly at the place where they affect a decision. Make each participant recognizable by its contour and inner details, held constant when only one part changes. Compose a real illustration with inked surfaces. Keep a frame around an actual shared computation, a switch of context or expanded detail if useful. Use the actual action as the focal point. Place colour in the working geometry. Give short labels breathing room. Each text mark is centered, even if inside a local piece. Allow 6pt per ordinary letter and 14pt per line. In art briefly identify where the visual idea is embodied.'''
    describe=storyboard
    if bank.get('_edition',0)>=8:
        from .detail_art import trace
        describe=trace
    return '\n'.join([language(info),brief,guides(info,bank),'Facts, shortlisted studies, independent observations:',describe(study,crit),
                  'Evidence:',source_spread(info,study['facts']),language(info)])

def running_head(groups,info,height):
    """Separate a heading from inset object labels on the print grid.

    A full-size heading can head a field, rather than appearing to annotate
    one item inside it. Never edit labels, turn off typography checks, change
    an item inside a scientific frame, or shrink the text.
    """
    from .atelier import label,margin_notes
    w=info['layout']['width_pt']
    marked=[]
    for key,rows in groups.items():
        for i,m in enumerate(rows):
            if m[0]!='t':continue
            _,x,y,s,size,c,*face=m
            bounds=label(s,info['style'],size,x,y,face[0] if face else 'normal',i,c,False)[2]
            marked.append((bounds,m,key,i))
    pair=margin_notes([z[0] for z in marked],height)
    if not pair or len(pair)!=2:return []
    matches=[r for r in marked if r[0]['text'] in pair]
    if len(matches)!=2:return []
    (top,head,name,i),(sub,child,owner,_)=sorted(matches,key=lambda r:r[0]['box'][1])
    if not (name==owner and head[-1] in ('bold','serif') and head[4]>child[4]
            and top['box'][1]<height*.08 and top['box'][1]==min(m[0]['box'][1] for m in marked)):
        return []
    # Only move an isolated running heading outside a distinct record.
    def contains(m,p):
        return m[1]<=p[1]<=m[1]+m[3] and m[2]<=p[2]<=m[2]+m[4]
    frames=[m for m in groups[name] if m[0]=='r' and contains(m,child) and m[2]>top['box'][3]]
    if not frames or any(m[0]=='r' and contains(m,head) for m in groups[name]):return []
    # The entire top strip must be free of other ink.
    import fitz
    from .atelier import shape
    from .concept_batch import svg
    elements=[shape(r,[]) for rows in groups.values() for r in rows if r[0]!='t']
    if not elements:return []
    with fitz.open(stream=svg(w,height,*elements).encode(),filetype='svg') as doc:
        ink=doc[0].get_drawings()
    if not ink:return []
    if min([r['rect'].y0 for r in ink]+[m[0]['box'][1] for m in marked if m[1] is not head])<top['box'][3]+4:return []
    margin=max(7,min(w*.075,min(r['rect'].x0 for r in ink)))
    newx=margin+head[1]-top['box'][0]
    if abs(newx-head[1])<2*head[4]:return []
    end=newx+top['box'][2]-head[1]+9
    if end>w-margin-26:return []
    old=head[1];head[1]=newx
    groups[name].append(['l',head[5],.72,end,head[2]-.31*head[4],w-margin,head[2]-.31*head[4]])
    return [dict(group=name,index=i,from_x=old,to_x=newx)]


def saved_reply(root,stamp):
    """Only an exact, previously metered, visible assistant output can be re-typeset."""
    from uuid import UUID
    import hashlib,json
    sid=stamp['thread']
    need(stamp['role']=='canvas1' and str(UUID(sid))==sid,'Expected a single editorial turn')
    files=list(root.rglob('*'+sid+'*.jsonl'))
    need(len(files)==1 and not files[0].is_symlink(),'Use the original local CLI sessions')
    with files[0].open() as stream:
        for line in stream:
            if 'task_complete' not in line[:250] and '"output_text"' not in line:continue
            raw=json.loads(line);m=raw.get('payload',{})
            if raw.get('type')=='event_msg' and m.get('type')=='task_complete':
                text=m.get('last_agent_message') or ''
            elif raw.get('type')=='response_item' and m.get('type')=='message' and m.get('role')=='assistant':
                text=''.join(k['text'] for k in m.get('content',[]) if k.get('type')=='output_text')
            else:continue
            for candidate in (text,text+'\n',text.strip()):
                if candidate and hashlib.sha256(candidate.encode()).hexdigest()==stamp['response']:return candidate
    raise ValueError('Original editor answer unavailable or changed')

def align_fields(groups,info,height):
    """Put two short peer values in one measured row, leaving the graphic intact."""
    from .atelier import label,margin_notes
    labels=[]
    for k,rows in groups.items():
        for m in rows:
            if m[0]=='t':
                _,x,y,s,pt,c,*face=m
                item=label(s,info['style'],pt,x,y,face[0] if face else 'normal',0,c,False)[2]
                labels.append((k,m,item))
    pair=margin_notes([a for _,_,a in labels],height)
    if not pair or len(pair)!=2:return []
    hits=sorted([a for a in labels if a[2]['text'] in pair],key=lambda e:e[1][2])
    if len(hits)!=2 or hits[0][0]!=hits[1][0]:return []
    group=hits[0][0];rows=groups[group]
    if hits[0][1][4]!=hits[1][1][4] or any(len(m[3].split())>5 for _,m,_ in hits):return []
    for border in rows:
        if border[0]!='r':continue
        _,x,y,w,h,*_=border
        if not all(x<a[1]<x+w and y<a[2]<y+h for _,a,_ in hits):continue
        if sum(1 for _,a,_ in labels if x<a[1]<x+w and y<a[2]<y+h)!=2:continue
        width=[q['box'][2]-q['box'][0] for _,_,q in hits]
        rail=[a for a in rows if a[0]=='l' and len(a)==7 and a[3]==a[5] and x<a[3]<x+w*.18 and y<=min(a[4],a[6])<max(a[4],a[6])<=y+h]
        if len(rail)>1:continue
        # Do not detach side ports or run into any occupied neighbouring space.
        left=rail[0][3]-x+5 if rail else 5
        needed=left+sum(width)+10+5
        grow=max(0,(needed-w)/2)
        if grow>w*.09 or min(x,info['layout']['width_pt']-w-x)<grow+3:continue
        import fitz
        from .atelier import shape
        from .concept_batch import svg
        marks=[m for g in groups.values() for m in g if m[0]!='t' and m is not border and all(m is not z for z in rail)]
        region=fitz.Rect(x-grow-2,y+.5,x+w+grow+2,y+h-.5)
        if any(region.intersects(fitz.Rect(q['box'])) for _,m,q in labels if all(m is not z[1] for z in hits)):continue
        if marks:
            raw=svg(info['layout']['width_pt'],height,*[shape(m,[]) for m in marks])
            with fitz.open(stream=raw.encode(),filetype='svg') as doc:
                if any(region.intersects(d['rect']+(-.15,-.15,.15,.15)) for d in doc[0].get_drawings()):continue
        x-=grow;w+=2*grow;border[1]=x;border[3]=w
        if rail:rail[0][3]=rail[0][5]=x+left-5
        p=x+left+(w-needed)/2;mid=y+h/2
        delta=[]
        for i,(_,m,item) in enumerate(hits):
            a,b,u,v=item['box']
            dx=p-a;dy=mid-(b+v)/2
            m[1]+=dx;m[2]+=dy;delta.append([group,rows.index(m),dx,dy,m[4],m[4]])
            p+=width[i]+10
            if i==0:divider=p-5
        rows.append(['l',hits[0][1][5],.7,divider,mid-6,divider,mid+6])
        return delta
    return []
