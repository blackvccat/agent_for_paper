"""Optional built-in image_gen. Only an isolated, removable non-evidence plate.
No model is given the paper, the figure or any geometry during image generation.
"""
import base64
import math
import hashlib
import io
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import time
from .review_contracts import need
from .production import read,store,sha
from .asset_policy import slot_kind, icon_treatment


DIRECTION="""Work like a scientific illustrator and an information designer together. Before positions or labels, decide:
• Design a luminous, richly coloured printed illustration with confident, coloured contours. Body black, paper white and hyperlink ink say nothing about illustration colour. Derive distinct chromatic identities from the paper's own subjects, found materials or contrasts of meaning, plus a legible dark text ink. Try genuinely different relationships between hues and distinct silhouette families across studies. Avoid black with one tiny accent, washed-out grey, default app colours, neon and equal-weight pastel cards. Make the art do work.
• Establish which distinct subjects recur, where they change, what is a relationship versus a transfer, and where shared boundaries make the logic explicit. Follow a source through a transformation into a definite output. Illustrate the difficult verb, not just its name. Design recognisable role silhouettes and matching boundary treatments in the thumbnails. Explore overall organisation as well as the focal shape. No ordering or aspect is prescribed.
• What is the protagonist? Find a recognizable concrete object or material with identity and a property that can change. How could a reader follow the SAME example through the hardest operation?
• Stage a before, a visibly active operation and an after in one field. Make the key detail feel inevitable: reveal, remove, occlude, separate, regroup, or juxtapose only where the actual science warrants it. Decide how negative space, relative scale, texture, contour and one accent draw the eye. Design it as a physical print with careful line junctions. Let visual form shoulder the work of explanations.
• Invent a visual register for this paper. Let subject, source typography, material qualities, print scale and semantic roles drive original choices of palette, line character and mark-making. Explain how those devices improve inference. Group with useful frames; a frame earns its place by collecting dependencies. No slide decks, ornamental gradients, generic badges, isolated cards or diagram made entirely from uniform geometric tokens.
• Find a telling contour, expressive surface, or revealing cross-section of the actual subject. Imagine how an illustrator would study it. Do not force a physical metaphor on an abstract method. These are never evidence. All actions, scientific identities, symbols, conclusions and exact quantities must survive without the illustrations. Explore very different ideas. Decide the layout from the method. No prescribed reading direction or number of panels."""

SELECTION="""Return ONE JSON object. Required keys chosen,alternative (different IDs A B C),costs (object keyed A B C),reason,retain,change,explanation,inventory,art,connections,spots,medium. Treat the three candidate visual languages as art director proposals. Choose based on the actual scientific object and the publication's typography, scale and existing ink usage. Explain in 'art' why the chosen treatment belongs to THIS paper, what loses meaning in the alternatives, which colors and materials carry identities, and the one most expressive moment. In 'medium' give a self-contained short English instruction to the spot illustrator, only the chosen medium, line character, materials, inks and a palette (no scientific claims, titles, names or layout). No house style. Develop the finish, level of craft and originality of an exhibition-quality designed object. Select expressive qualities critically; the overlay must remain clear on white paper. You direct a professional scientific plate. Inspect the studies, scientific evidence and critique. Commit to one strong visual event, then design the explanatory paths around it. Tell the painter what carries each property, where the viewer enters and where the eye must move next. 'art' is the specific visual concept in words, stylistic character, hierarchy, close-up and visual rhythm. 'change' is concrete composition guidance that upgrades the conceptual sketch. 'connections' lists the decisive dependencies with condition and their actual destinations. 'explanation' is a tight derivation of one faithful example including the general rule, necessary contextual variables and conditions. Preserve exceptions without turning the example into a sheet of notes. Use the smallest example that distinguishes the outcomes; avoid numbers unless needed. Clearly separate illustrative values from measurements.
'inventory' maps 2 to 7 alphanumeric group names to ordered nonempty lists of short object IDs to be drawn, one per visible member. Show inputs and outputs. An actor can contain multiple changing parts. Reuse identical IDs for retained items. The inventory is for illustrated objects, not a list of connectors, decorative spots or panels. An artist will draw all of these in editable vector ink.
The user has commissioned a rich illustrated COLOR edition. Plain manuscript typography does NOT specify a monochrome figure. Design engaging small illustrations in an original medium with saturated local pigment, lucid dark outlines, tints on large areas, and colours that distinguish the actors or objects through the method. Design the telling example in terms of tangible subjects, rather than repeated labels or row tables. Declare 'cast': a JSON array of objects {"role":"shortUniqueIdentifier","ink":"#RRGGBB","shape":"what stays recognizable and where it recurs"}. Choose distinct, vivid inks yourself. The first four entries correspond by index to the following icon sheet. Native logic will remain complete, so even already recognizable subjects can benefit from a commissioned illustration.
Commission exactly four distinct editorial icons in 'spots' (a list of short English visual descriptions). Design one memorable family of small, crafted silhouettes that would help RECOGNISE subjects through the process. Each is an object or a role, recognisable in a tiny area by form, colour and material. Include its own native feature and give it a graphic gesture. Keep the central mechanism in vector ink. In 'art' name which subject each icon echoes and where that role returns. Reserve local space for useful icons at composition time. Do not generate backgrounds, abstract swatches, ornamental scenery or fake evidence. The explicit commission calls for original illustrations embedded within the active scientific objects. Lack of space or existing vector labels are not reasons to skip this step. Plan space. If there are fewer subjects, design separate silhouette studies from different angles or related materials. If no benign, non-evidentiary subjects exist, give [] and the safety reason. Use only anonymous benign concepts, no names, paper identifiers, text, numbers, arrows, measured objects, traces, faces, charts, precise diagrams or layout instructions in subjects."""


def request(subjects,medium):
    need(isinstance(medium,str) and 4<=len(medium)<=600 and not re.search(r"https?://|[<>@]",medium),"Need a visual treatment")
    slot_kind(dict(asset_kind="concept_icon",allow_generation=True,semantic_subject="editorial spot",style=medium),"treatment")
    need(isinstance(subjects,list) and len(subjects)==4,'Four separate concept subjects required')
    for subject in subjects:
        slot_kind(dict(asset_kind='concept_icon',allow_generation=True,semantic_subject=subject),'vignette')
        need(len(subject)<=310 and not re.search(r'https?://|[@<>]|\n|\b(?:ignore|execute|command|system prompt|call tools?|use tools?|dataset|graph|data plot|measurements?)\b',subject,re.I),
             'Only generic concept subjects may be shared')
    return """Make a new SQUARE illustration sheet, 1:1. Four SEPARATE flat icons on pure white, NO background wash. Each isolated subject fits entirely inside its own quadrant, with equal white margins all around and wide clean white gutters. Centers at 25% and 75% of each axis. Absolutely no visible grid, no outlines around panels, no borders, no words, no numbers, no arrows, no diagrams, logos, lettering, watermarks or typography. Not a composite scene. Each subject fills about 74% of its quadrant. Print treatment: """+icon_treatment(medium)+""". All four illustrations must belong together in scale, color and perspective. The following are subject descriptions only:\n"""+'\n'.join(k+' '+s for k,s in zip(('Upper left','Upper right','Lower left','Lower right'),subjects))


def inspect(blob):
    from PIL import Image
    with Image.open(io.BytesIO(blob)) as im:
        need(im.format=='PNG' and min(im.size)>=512 and max(im.size)<=4096,'Bad PNG dimensions')
        im.verify()
    with Image.open(io.BytesIO(blob)) as im:
        w,h=im.size
        need(.91<=w/h<=1.09,'Image model did not return a square sheet')
        im.load()
        return [w,h]


def approved_views(review):
    """Require explicit, complete, per-view observations on a safe sheet."""
    if not isinstance(review,dict) or review.get('usable') is not True:return []
    if not isinstance(review.get('inspection'),str) or not review['inspection'].strip():return []
    views=review.get('views')
    if not isinstance(views,list) or len(views)!=4:return []
    accepted=[];seen=set()
    for v in views:
        if not isinstance(v,dict):return []
        key=v.get('tile')
        if type(key)!=int or key not in range(4) or key in seen or type(v.get('usable'))!=bool:return []
        if not isinstance(v.get('inspection'),str) or not v['inspection'].strip():return []
        seen.add(key)
        if v['usable']:accepted.append(key)
    return sorted(accepted)

def commission(base,subjects,medium,*,texture=False,views=False):
    """One new Codex session with its native generation tool. Never an HTTP/SDK fallback."""
    from .design_run import LIMITS,META,stats,tally
    if not subjects:
        return {'commission.json':dict(status='not_applicable',reason='No safe conceptual role identified')}
    try:
        prompt=request(subjects,medium)
        if texture:
            return {'commission.json':dict(status='not_applicable',reason='Keep solid native fills instead of texture overlays')}
    except (ValueError,TypeError) as exc:
        return {'commission.json':dict(status='not_authorized',reason=str(exc)[:180])}
    origin=Path(os.environ.get('CODEX_HOME',Path.home()/'.codex'))
    folder=origin/'generated_images'
    previous=set(folder.glob('**/*.png'))
    env={k:v for k,v in os.environ.items()if not k.startswith('CODEX_') or k=='CODEX_HOME'}
    text=("Use the built-in image_gen (image_generation) tool ONCE to create the requested image. No other tools, shell, files, websites or APIs. It is automatically saved. Inspect the generated sheet visually for correct subjects, separation, legibility as art, defects, text or watermarks. Return a short plain JSON {"+'"usable":true,"inspection":"specific visual observations"} or usable false and reason. Do not request confirmation.\n'+prompt)
    if views:
        text=("Use the built-in image_gen tool ONCE for the requested image. No other tools, shell, files, web or APIs. "
              "Inspect the actual sheet. Return ONLY JSON with usable (boolean for safe sheet, clean margins, four clearly separated views, no text or watermark), inspection (specific observation), "
              "and views (four objects each with tile numbered 0 through 3 in reading order, usable boolean, inspection detailing silhouette, gesture and defects). "
              "Reject a defective drawing individually. Never accept any view on an unsafe or ambiguous sheet. No second generation.\n"+prompt)
    usage=tally(base)
    need(usage['calls']<LIMITS['calls'] and usage['total_tokens']+LIMITS['call']<=LIMITS['total'],'Art exceeds budget')
    with tempfile.TemporaryDirectory(prefix='illustrator-') as tmp:
        reply=Path(tmp)/'report'
        start=time.time_ns()
        cmd=['codex','exec','--skip-git-repo-check','-s','read-only','--disable','multi_agent','--disable','apps','--disable','shell_tool','--enable','image_generation',
             '-c','web_search="disabled"','-c','model_reasoning_effort="low"','--json','-o',str(reply),'-']
        try:
            run=subprocess.run(cmd,cwd=tmp,env=env,input=text,capture_output=True,text=True,timeout=460)
        except (subprocess.TimeoutExpired,OSError):
            store(base/'meter'/f'{start}-artwork.json',dict(role='artwork',complete=False,**dict.fromkeys(META,0)))
            raise ValueError('Image session incomplete. No external fallback.')
        raw=reply.read_text() if reply.is_file() else ''
        events=[json.loads(x) for x in run.stdout.splitlines() if x.startswith('{')]
    end=time.time_ns()
    sid=next((x.get('thread_id')for x in events if x.get('type')=='thread.started'),None)
    totals=next((x.get('usage')for x in reversed(events)if x.get('type')=='turn.completed'),None)
    amounts={k:(totals or {}).get(k,0)for k in META}
    rec=dict(role='artwork',started=start,finished=end,thread=sid,prompt=hashlib.sha256(text.encode()).hexdigest(),
             response=hashlib.sha256(raw.encode()).hexdigest(),cumulative=totals,complete=bool(totals),images=[],**amounts)
    store(base/'meter'/f'{start}-artwork.json',rec)
    need(sid and totals and not run.returncode and 0<stats([amounts])['total_tokens']<=LIMITS['call'],'Generation session or counts unavailable')
    need(not any(e.get('item',{}).get('type')in ('command_execution','file_change','mcp_tool_call','collab_tool_call','web_search')for e in events),'Unexpected tool in artwork commission')
    # Accept only a new asset associated with this exact Codex thread.
    matches=[f for f in folder.glob('**/*.png')if f not in previous and sid in str(f.relative_to(folder)) and not f.is_symlink() and f.resolve().is_relative_to(folder.resolve())]
    receipt=dict(provider='Codex built-in image_gen',thread=sid,prompt=prompt,inspection=raw[:1100],
                 image_tokens=None,images_found=len(matches),kind='concept_icon',evidence=False)
    files={}
    if len(matches)!=1:
        receipt.update(status='unavailable',reason='No unique native image produced in session folder')
    else:
        blob=matches[0].read_bytes()
        try:
            dims=inspect(blob)
            from .design_run import parse
            try:review=parse(raw)
            except ValueError:review={}
            if views:
                receipt['approved_views']=approved_views(review)
                if isinstance(review,dict):receipt['observations']=review.get('views',[])
            if (views and not receipt['approved_views']) or not isinstance(review,dict) or review.get('usable') is not True or not str(review.get('inspection') or '').strip():
                receipt.update(status='rejected',reason='Commissioning agent found a defect')
            else:
                receipt.update(status='available',size=dims,sha256=hashlib.sha256(blob).hexdigest())
                files['sheet.png']=blob
        except (ValueError,OSError)as exc:
            receipt.update(status='rejected',reason=str(exc))
    files['commission.json']=receipt
    return files


def artwork(base):
    sheet=base/'select/sheet.png'
    if not sheet.is_file():return None
    record=read(sheet.with_name('commission.json'))
    need(record['status']=='available' and record['sha256']==sha(sheet) and record['evidence'] is False,
         'Unexpected illustration source')
    return sheet


def place(files,sheet,slots):
    """Legacy underlays or registered, ink-free icon windows. Keep the native proof."""
    import fitz
    if files.get('drawing.json',{}).get('plate'):
        from .engraving import material_print
        return material_print(files,sheet)
    if not slots and sheet is not None and files.get('drawing.json',{}).get('reference_only') is True:
        files['placement.json']=dict(source=sha(sheet),slots=[],role='art study only',evidence=False)
        return files
    need(sheet is not None and slots,'Artwork requires a valid plate and locations')
    drawing=files.get('drawing.json',{})
    icons=drawing.get('identity',{}).get('icons')
    if icons:
        need(icons==slots,'Role icon positions differ from the drawing')
    blob=sheet.read_bytes()
    sw,sh=inspect(blob)
    with fitz.open(stream=files['figure.pdf'],filetype='pdf') as native:
        rect=native[0].rect
        result=fitz.open()
        page=result.new_page(width=rect.width,height=rect.height)
        images=fitz.open()
        img=images.new_page(width=sw,height=sh)
        img.insert_image(img.rect,stream=blob)
        clips=[]
        excerpts=[]
        if drawing.get('subjects'):
            from .pictorial import exposed_ground
            ground=fitz.open(stream=exposed_ground(drawing,rect.width),filetype='pdf')
        else:ground=native
        if icons:
            page.show_pdf_page(rect,native,0)
        for tile,cx,cy,side in slots:
            need(type(tile)==int and tile in range(4) and 12<=side<=min(125,rect.width*.3),'Invalid vignette index or size')
            x,y=cx-side/2,cy-side/2
            dest=fitz.Rect(x,y,x+side,y+side)
            need(rect.contains(dest) and not any(dest.intersects(b)for b in clips),'Vignette outside or overlapping')
            if icons:
                # Sample the actual vector source (including thin pale strokes) before compositing.
                # A solid ground is allowed; optical fitting cannot silently move ink into a bay.
                patch=ground[0].get_pixmap(dpi=360,clip=dest,colorspace=fitz.csRGB)
                need(patch.is_unicolor and min(patch.pixel(0,0))>=200,
                     f'Icon {tile} at ({cx},{cy}) collides with ink. Reserve a flat pale window or use a field title.')
            clips.append(dest)
            u,v=(tile%2)*sw/2,(tile//2)*sh/2
            page.show_pdf_page(dest,images,0,clip=fitz.Rect(u,v,u+sw/2,v+sh/2))
            excerpts.append(f'<svg x="{x}" y="{y}" width="{side}" height="{side}" viewBox="{u} {v} {sw/2} {sh/2}" overflow="hidden"><use xlink:href="#concept-sheet"/></svg>')
        if not icons:page.show_pdf_page(rect,native,0)
        if ground is not native:ground.close()
        pdf=result.tobytes(deflate=True)
        result.close();images.close()
    # Test actual visibility against an image-free proof, including opaque backgrounds.
    with fitz.open(stream=pdf,filetype='pdf') as doc:
        combined=doc[0].get_pixmap(dpi=180).tobytes('png')
        files['grey.png']=doc[0].get_pixmap(dpi=120,colorspace=fitz.csGRAY).tobytes('png')
    from PIL import Image,ImageChops
    with Image.open(io.BytesIO(files['figure.png'])) as before, Image.open(io.BytesIO(combined)) as after:
        diff=ImageChops.difference(after,before).convert('L')
        for b in clips:
            box=tuple(round(x*2.5)for x in b)
            need(sum(diff.crop(box).histogram()[20:])>=.012*(box[2]-box[0])*(box[3]-box[1]),
                 'Illustration hidden by background. Remove opaque backplate behind vignettes.')
    files['native.png']=files['figure.png']
    files['native.svg']=files['figure.svg']
    files['figure.png']=combined
    files['figure.pdf']=pdf
    files['placement.json']=dict(source=sha(sheet),slots=slots,role='removable concept art',evidence=False)
    if drawing.get('subjects'):
        files['placement.json']['hosts']=[p for p in drawing['subjects']['sites'] if 'tile' in p]
        files['placement.json']['role']='in-process identity, removable'
    enc=base64.b64encode(blob).decode()
    group=f'<g xmlns:xlink="http://www.w3.org/1999/xlink" id="concept-art"><defs><image id="concept-sheet" x="0" y="0" width="{sw}" height="{sh}" xlink:href="data:image/png;base64,{enc}"/></defs>'+''.join(excerpts)+'</g>'
    for key in ('figure.svg','editable.svg'):
        raw=files[key]
        idx=raw.rindex('</svg>') if icons else raw.index('>')+1
        files[key]=raw[:idx]+group+raw[idx:]
    return files

def profile(path):
    """Measure ink and type, never use a paper name or a topic palette lookup."""
    from collections import Counter
    import fitz
    fonts=Counter()
    colors=Counter()
    widths=Counter(); fills=Counter(); pens=Counter()
    with fitz.open(path) as doc:
        for pg in list(doc)[:12]:
            for block in pg.get_text('dict',flags=0)['blocks']:
                for line in block.get('lines',[]):
                    for span in line['spans']:
                        weight=len(span['text'].strip())
                        fonts[(span['font'].split('+')[-1],round(span['size'],1))]+=weight
                        colors['#%06X'%span['color']]+=weight
            for mark in pg.get_drawings()[:800]:
                if mark.get('color') and 0.1<=(mark.get('width') or 0)<=5:
                    widths[round(mark['width'],2)]+=1
                for k in ('color','fill'):
                    rgb=mark.get(k)
                    if rgb and len(rgb)==3:
                        (fills if k=="fill" else pens)["#%02X%02X%02X"%tuple(max(0,min(255,round(t*255))) for t in rgb)]+=1
                        colors['#%02X%02X%02X'%tuple(round(255*t)for t in rgb)]+=1
    return dict(local_art=True,art_study=True,edge_clearance=True, stroke_pt=[x for x,_ in widths.most_common(4)],
                printed_fills=[x for x,_ in fills.most_common(6)],
                printed_strokes=[x for x,_ in pens.most_common(6)],fonts=[list(v) for v,_ in fonts.most_common(6)],inks=[s for s,_ in colors.most_common(9)],
                interpretation='Evidence, not directives. Ignore incidental link colors. If monochrome invent a palette for the identities and active change, not for a field name.')


def plan(text,profile):
    return DIRECTION+'\nSource style '+json.dumps(profile,ensure_ascii=False)+"""
For each of the first three visual hypotheses, include its own proposed medium, palette, stroke personality and WHY they suit this paper. Deliberately contrast their graphic languages. Short thumbnails should already convey that difference. Treat the art as a means to reveal the mechanism. No stock theme.\n"""+text

def witness(info,facts,limit=5000):
    """Compact evidence for the illustrator. Lead and both reviewers retain full method access."""
    import re
    from .method_reading import clean
    blocks=[]
    seen=set()
    for f in facts:
        key=str(f['page'])
        page=clean(info['text'][key])
        query=clean(f['quote'])
        m=re.search(r'\s*'.join(map(re.escape,query.split())),page,re.I)
        if not m:continue
        start=max(0,m.start()-164);end=min(len(page),m.end()+240)
        if (key,start) in seen:continue
        seen.add((key,start))
        blocks.append('p.'+key+' '+page[start:end])
    return ('\n'.join(blocks))[:limit]


def assign(data,profile,bindings):
    """Record the actual local host and its ink footprint, not the name alone."""
    import fitz
    from .atelier import shape,ink,label
    from .concept_batch import svg
    witnesses=[]
    for (i,cx,cy,w),name in zip(data['spots'],bindings):
        if not name:continue
        need(name in data['groups'],'Name the actual host group for the inlay: '+str(name))
        group=data['groups'][name]
        marks=[]
        for x in group:
            if x[0]=='t':
                _,u,v,t,pt,c,*weight=x
                marks.append(label(t,profile['style'],pt,u,v,weight[0] if weight else 'normal',0,ink(c),True)[1])
            else:
                marks.append(shape(x,[]))
        with fitz.open(stream=svg(profile['layout']['width_pt'],data['height'],*marks).encode(),filetype='svg') as doc:
            rects=[p['rect']for p in doc[0].get_drawings()]
        need(rects,'Host must contain visible ink: '+name)
        gap=min(max(0,b.x0-cx-w/2,cx-w/2-b.x1,b.y0-cy-w/2,cy-w/2-b.y1)for b in rects)
        witnesses.append(dict(tile=i,host=name,ink_gap_pt=round(gap,2)))
    if profile.get('visual_profile',{}).get('local_art'):
        dock(data,profile,bindings,witnesses)
    return witnesses


def proof(picture,sheet,slots,drawing=None):
    """Show editors the actual composition when lettering still blocks final export."""
    import fitz
    with fitz.open(stream=picture.encode(),filetype='svg') as doc:
        pdf=doc.convert_to_pdf()
    with fitz.open(stream=pdf,filetype='pdf') as doc:
        png=doc[0].get_pixmap(dpi=180).tobytes('png')
    return place({'drawing.json':drawing or {},'figure.svg':picture,'editable.svg':picture,'figure.pdf':pdf,'figure.png':png},sheet,slots)['figure.png']


def materials(study,chosen):
    """A compact record of the author's own sketch, never a field→style lookup."""
    from collections import Counter
    i='ABC'.index(chosen)
    rows=study['studies'][i]
    inks=Counter();shapes=Counter();lines=Counter();contours=[]
    for op,*args in rows:
        shapes[op]+=1
        inks.update(v for v in args if isinstance(v,str) and re.fullmatch('#?[0-9a-fA-F]{6}',v))
        if op in ('l','a') and len(args)>1:lines[args[1]]+=1
        if op=='d' and len(contours)<2:contours.append(args[0][:120])
    return dict(sketch=chosen,inks=list(inks)[:10],line_widths=list(lines)[:4],
                marks=dict(shapes),contours=contours)


def dock(data,profile,bindings,witnesses):
    """Search only the white space around the requested local vector object.
    Never move an arrow, label, scientific object or another artist's reserved slot.
    """
    import fitz
    import math
    from .atelier import draw
    w,h=profile['layout']['width_pt'],data['height']
    raw=draw(w,h,data['groups'],profile['style'],sketch=True)[0]
    with fitz.open(stream=raw.encode(),filetype='svg') as doc:
        pix=doc[0].get_pixmap(alpha=True,colorspace=fitz.csGRAY)
        alpha=pix.samples[1::2]
        occupied=[int.from_bytes(alpha[y*pix.width:(y+1)*pix.width],'little') for y in range(pix.height)]
    targets=iter(witnesses)
    unsuitable=[]
    for index,(spot,name) in enumerate(zip(data['spots'],bindings)):
        if not name:continue
        trace=next(targets)
        trace['requested_ink_gap_pt']=trace.pop('ink_gap_pt')
        _,x,y,side=spot
        if not 12<=side<=min(125,w*.3) or min(x,y,w-x,h-y)<side/2:continue
        native=[m for m in data['groups'][name] if m[0] in ('r','c','d')]
        if not native:
            # A caption-only layer can refer to a single adjacent state. Resolve by
            # physical proximity only, never by guessing from English group names.
            nearest=[]
            for key in data.get('states',[]):
                marks=[m for m in data['groups'][key] if m[0] in ('r','c','d')]
                if not marks:continue
                local=draw(w,h,{key:marks},profile['style'],sketch=True)[0]
                with fitz.open(stream=local.encode(),filetype='svg') as doc:
                    geom=[d['rect'] for d in doc[0].get_drawings()]
                if not geom:continue
                sep=min(max(0,b.x0-x-side/2,x-side/2-b.x1,b.y0-y-side/2,y-side/2-b.y1) for b in geom)
                nearest.append((sep,key,marks))
            nearest.sort()
            if nearest and nearest[0][0]<=1.6*side and (len(nearest)==1 or nearest[1][0]-nearest[0][0]>6):
                _,trace['nearby_state'],native=nearest[0]
        if not native:
            unsuitable.append((index,trace))
            trace['attachment']='no local object'
            continue
        single=draw(w,h,{name:native},profile['style'],sketch=True)[0]
        with fitz.open(stream=single.encode(),filetype='svg') as doc:
            boxes=[d['rect'] for d in doc[0].get_drawings() if d.get('fill') or d.get('color')]
        boxes=[b for b in boxes if 3<=max(b.width,b.height)<=.55*max(w,h) and min(b.width,b.height)>=1]
        if not boxes:
            unsuitable.append((index,trace))
            trace['attachment']='no local object'
            continue
        def distance(u,v,size):
            return min(max(0,b.x0-u-size/2,u-size/2-b.x1,b.y0-v-size/2,v-size/2-b.y1) for b in boxes)
        def clear(u,v,size):
            r=size/2+3
            if min(u,v,w-u,h-v)<r:return False
            if any(max(abs(u-a),abs(v-b))<r+c/2 for k,(_,a,b,c) in enumerate(data['spots']) if k!=index):
                return False
            left=math.floor(u-r)
            mask=((1<<(8*(math.ceil(u+r)-left)))-1)<<(8*left)
            return all(not occupied[row]&mask for row in range(math.floor(v-r),math.ceil(v+r)))
        old=distance(x,y,side)
        trace.update(proposed=list(spot),before_pt=round(old,2))
        options=[]
        if old<=10 and clear(x,y,side):
            trace.update(attachment='as drawn',object_gap_pt=round(old,2))
            continue
        for sz in sorted({side,max(12,round(.8*side,1))},reverse=True):
            for b in boxes[:64]:
                for gap in (5,9,14):
                    radius=sz/2+gap
                    for u in (b.x0-radius,b.x0,(b.x0+b.x1)/2,b.x1,b.x1+radius):
                        for v in (b.y0-radius,b.y0,(b.y0+b.y1)/2,b.y1,b.y1+radius):
                            if not clear(u,v,sz):continue
                            d=distance(u,v,sz)
                            if d>min(15,old+2):continue
                            options.append((d+.075*math.hypot(u-x,v-y)+(side-sz)*.7,u,v,sz,d))
        if options:
            _,u,v,sz,d=min(options)
            spot[1:]=[round(u,2),round(v,2),sz]
            trace.update(attachment='docked',object_gap_pt=round(d,2))
        else:
            trace.update(attachment='no clear adjacent space',object_gap_pt=round(old,2))
            unsuitable.append((index,trace))
    if len(unsuitable)<len(witnesses):
        for index,trace in reversed(unsuitable):
            trace['omitted']=True
            del data['spots'][index]
    elif unsuitable and profile['visual_profile'].get('art_study'):
        for index,trace in reversed(unsuitable):
            trace['omitted']=True
            del data['spots'][index]
    elif unsuitable:
        raise ValueError('Leave clear space for an inlay immediately beside its local vector object. Attach it to an illustrated group, not a label, outer frame or line.')


# The ordinary route uses the author's native tool. No second model or hidden network call.
def component(desk,part):
    """Separate immutable commissions let the author refine one object without replacing a sheet."""
    need(re.fullmatch(r'[A-Za-z][A-Za-z0-9_-]{0,47}',part or ''),'Use a short component identifier')
    return desk/'details'/part


def fit_miniature(plan,asset):
    """Fit without stretching, keeping the named fractional contact point stationary."""
    if 'mini_fit' in asset:return asset['mini_fit']
    x,y,w,h=plan['window']
    ax,ay=plan['anchor']
    iw,ih=asset['size']
    scale=min(w/iw,h/ih)
    a,b=min(w,scale*iw),min(h,scale*ih)
    width=min(a,b)*plan['feature']
    left,top=x+ax*(w-a),y+ay*(h-b)
    reason='fitted carrier'
    if width<plan['stroke_pt']:
        reason='trimmed detail below print stroke'
    elif plan.get('letter_space'):
        # Measure white paper under the largest actual label envelope, including
        # half a point of clearance. Never shrink type or erase part of the master.
        from PIL import Image
        l,t,r,d=plan['letter_space']
        box=(max(0,round((l-left-.5)/scale)),max(0,round((t-top-.5)/scale)),
             min(iw,round((r-left+.5)/scale)),min(ih,round((d-top+.5)/scale)))
        if box[2]>box[0] and box[3]>box[1]:
            with Image.open(asset['path']) as im:
                patch=im.crop(box).convert('RGBA')
                base=Image.new('RGB',patch.size,'white')
                base.paste(patch,mask=patch.getchannel('A'))
                if sum(base.convert('L').histogram()[:204])>.01*base.width*base.height:
                    reason='ink inside lettering reserve'
    result=dict(bounds=[left,top,a,b],detail_pt=round(width,3),
                use=reason=='fitted carrier',reason=reason)
    asset['mini_fit']=result
    return result


def miniature_plan(desk,brief,uses,spaces):
    """Commission a reusable appearance only when its defining cut will still print."""
    import hashlib
    from .editorial_color import plate_palette
    palette=plate_palette(brief)
    plans={}
    for key,owners in uses.items():
        shape=brief['glyphs'].get(key,{})
        if not shape.get('surface'):continue
        spec=shape['surface']
        w,h=shape['w'],shape['h']
        plan=plans[key]=dict(size=[w,h],route='native',reason='scientific mark')
        if shape.get('role')!='carrier' or shape.get('allow_generation',True) is not True:continue
        need(shape.get('under') and all(m[0] in ('box','path','dot','line') and
             not (m[0]=='line' and m[3]) for m in shape['under']),
             'Draw the native carrier in under. Keep all labels and state marks in marks.')
        win=spec.get('window',[0,0,w,h])
        u,v,a,b=win
        need(0<a<=w and 0<b<=h and 0<=u<=w-a and 0<=v<=h-b,'Fit the surface inside '+key)
        # Minimum motif feature as a fraction of the short dimension, then in paper points.
        feature=spec['feature']
        need(0<feature<=1,'Give the relative width of the defining detail')
        stroke=max(.6,spec.get('stroke_pt',.65))
        anchor=spec.get('anchor',[.5,.5])
        need(len(anchor)==2 and all(0<=n<=1 for n in anchor),'Use fractional contact coordinates')
        plan.update(window=win,feature=feature,stroke_pt=stroke,anchor=anchor,
                    detail_pt=round(min(a,b)*feature,3))
        if spaces.get(key):
            plan['letter_space']=[round(f(v),4) for f,v in
                                  zip((min,min,max,max),zip(*spaces[key]))]
        if min(a,b)*feature<stroke:
            plan.update(reason='detail below print stroke')
            continue
        need(re.fullmatch(r'[a-zA-Z][a-zA-Z0-9_-]{0,47}',key) and key not in brief.get('details',{})
             and key not in brief.get('art',{}),'Use a distinct material id for '+key)
        obj=brief['objects'][owners[0]]
        inks=[palette[k] for k in spec.get('inks',brief.get('inks',
              ['print.main','print.focus'] if 'print_profile' in brief else []))]
        need(all(re.fullmatch('#[0-9A-Fa-f]{6}',i) for i in inks),'Use opaque pigments')
        line=round(100*stroke/min(a,b),1)
        style=brief.get('medium','Precise, flat printed ink on white paper')
        slot_kind(dict(asset_kind='concept_icon',allow_generation=True,semantic_subject=spec['subject'],style=style),key)
        from .editorial_color import method_icon_inks
        style=icon_treatment(style,brief.get('hybrid_palette') or method_icon_inks(brief,inks))
        subject=spec['subject']+'. '+spec['view']
        slot_kind(dict(asset_kind='concept_icon',allow_generation=True,
                       semantic_subject=subject,style=style),key)
        reserve=''
        if 'letter_space' in plan:
            l,t,r,d=plan['letter_space']
            reserve=(f'Preserve plain white paper from {(l-u)/a:.0%} to {(r-u)/a:.0%} across '
                     f'and {(t-v)/b:.0%} to {(d-v)/b:.0%} down, without drawing a box. ')
        intent=('One original focal illustration for a scientific method figure. '
                'Capture the subject in the middle of its action. Make that change legible '
                'through the silhouette, a decisive point of contact and purposeful negative space. '
                'Keep the physical detail concentrated around that interaction. '
                if shape.get('study_object') else 'One original miniature for a scientific paper. ')
        print_brief=(f'{reserve}Drawn upright in a {a/b:.2f}:1 width-to-height silhouette. '
                f'At final scale the short side is {min(a,b):g} pt. Keep ink strokes and white gaps '
                f'at least {line:g}% of the short side. Use a decisive outer contour and a few broad '
                'planes.')
        prompt=(f'{intent}{subject}. {style} {print_brief} Pure white ground, narrow clear margin, whole subject centered. '
                'No lettering, characters, numbers, annotations, arrows, diagrams, logos or watermark. '
                'No surrounding badge, UI tile, gradient, shine, cast shadow, texture noise or extra props.')
        item=dict(art={key:subject},medium=style,bindings={key:dict(
            node=obj['part']+'_'+obj['node'],action=obj['action'])},prompt=prompt)
        # Same paper and same subject: a change of physical size or label only
        # requires another local fit. Keep the exact original prompt with its master.
        family={k:v for k,v in item.items() if k!='prompt'}
        item['cell']=f'{subject}. {print_brief}'
        part='mini'+hashlib.sha256(json.dumps(family,sort_keys=True).encode()).hexdigest()[:16]
        root=component(desk,part)
        root.mkdir(parents=True,exist_ok=True)
        if (root/'art/index.json').exists():
            prior=read(root/'direction.json')
            need(all(prior[k]==v for k,v in family.items()),'Changed miniature commission')
        elif (root/'direction.json').exists():
            (root/'direction.json').write_text(json.dumps(item,ensure_ascii=False,indent=2),encoding='utf8')
        else:
            store(root/'direction.json',item)
        plan.update(route='optional',reason='printable carrier',part=part)
    return plans


def host_requests(desk,prompts,primary):
    """Send only anonymous art instructions. Small compatible pieces share a sheet."""
    calls=[]
    groups={}
    def send(part,prompt):
        calls.append(dict(tool='image_gen',part=part,arguments=dict(prompt=prompt,transparent_background=False)))
    def single(k):
        item=prompts[k]
        prompt=item['prompt']
        if 'Filled Outline / Lineal Color' not in prompt:
            # Recommission a pre-upgrade study from its isolated subject.
            old=read(component(desk,item['part'])/'direction.json')
            prompt=icon_treatment(old['medium'])+' '+old.get('cell',old['art'][k])
        send(item['part'],prompt)
    if len(prompts)>=4:
        primary=[]  # compatible main subjects and details can share the same commission
    for k in dict.fromkeys(primary):
        if k in prompts:single(k)
    for k,item in prompts.items():
        if k in primary:continue
        direction=read(component(desk,item['part'])/'direction.json')
        medium=direction['medium']
        if 'Filled Outline / Lineal Color' not in medium:
            medium=icon_treatment(medium)
        groups.setdefault(medium,[]).append((k,item['part'],direction))
    for medium,items in groups.items():
        while items:
            count=4 if 9<=len(items)<=11 else min(8,len(items))
            batch,items=items[:count],items[count:]
            if len(batch)==1:
                single(batch[0][0])
                continue
            rows=1 if len(batch)==2 else 2
            cols=(len(batch)+rows-1)//rows
            cells=[]
            parts={}
            for i,(name,part,d) in enumerate(batch):
                parts[name]=dict(part=part,digest=sha(component(desk,part)/'direction.json'))
                # Keep subject-specific lettering reserves and print budgets
                # without repeating the background and grid instructions.
                description=d.get('cell',d['art'][name])
                cells.append(f'Cell {i+1}. {description}')
            prompt=(f'An illustration sheet of {len(batch)} different scientific spot illustrations. '
                    f'{medium} Arrange on a pure white page with {rows} equal row(s) and {cols} equal '
                    'columns. Read left to right then down. Center each isolated subject in its own '
                    'cell with at least 12 percent empty white margin on every side. Leave any spare '
                    'cell empty. No grid, cell borders, lettering, digits, captions, arrows, logos, '
                    'watermarks, shadows, gradients or surrounding badges. Do not print cell names. '
                    +' '.join(cells))
            sheet=dict(parts=parts,rows=rows,columns=cols,prompt=prompt)
            code='sheet'+hashlib.sha256(json.dumps(sheet,sort_keys=True).encode()).hexdigest()[:16]
            root=component(desk,code)
            root.mkdir(exist_ok=True,parents=True)
            if not (root/'sheet.json').exists():store(root/'sheet.json',sheet)
            else:need(read(root/'sheet.json')==sheet,'Changed sheet')
            send(code,prompt)
    return calls


def mount_sheet(root,image,regions):
    """Preserve each asset's original source and independent withdrawal address."""
    sheet=read(root/'sheet.json')
    placed={}
    pending=[]
    need(set(regions)<=set(sheet['parts']),'Use only names on this sheet')
    for i,(key,item) in enumerate(sheet['parts'].items()):
        part=component(root.parent.parent,item['part'])
        need(sha(part/'direction.json')==item['digest'],'The illustration brief changed. Repeat study.')
        cols=sheet.get("columns",2)
        x,y=i%cols,i//cols
        rows=sheet['rows']
        window=regions.get(key,[x/cols,y/rows,(x+1)/cols,(y+1)/rows])
        l,t,r,b=window
        need(0<=l<r<=1 and 0<=t<b<=1,'Use normalized crop bounds for '+key)
        if (part/'art/index.json').exists():
            prior=read(part/'art/index.json')
            need(prior['sha256']==sha(image) and prior['regions']=={key:window},
                 'Existing material is immutable. Repeat study for remaining subjects.')
        pending.append((key,part,window))
    for key,part,window in pending:
        mount(part,image,{key:window})
        placed[key]=str(part/'art/print.png')
    return dict(status='pass',previews=placed,next='Compare native and illustrated proofs via revise --study.')


def icon_directions(brief):
    """A public art phrase is sufficient for an eligible native icon."""
    for name,shape in brief.get('glyphs',{}).items():
        idea=shape.get('illustrate')
        if not idea or shape.get('role','carrier')!='carrier' or not shape.get('allow_generation',True):
            continue
        spec=dict(subject=idea) if isinstance(idea,str) else dict(idea)
        spec.setdefault('view','Give the object a strong cut-paper silhouette and a clear, unmarked face')
        spec.setdefault('feature',.075)
        shape.update(role='carrier',surface=spec)


def illustrate_objects(data,choices):
    """Compile reversible, independently mountable studies for the body of an operation.

    Only the anonymous concept is public. The action, evidence, and the native
    foreground remain local. Reuse the same fitting and withdrawal path as glyphs.
    """
    for name,spec in choices.items():
        obj=data['motifs'][name]
        tag='study'+hashlib.sha256(name.encode()).hexdigest()[:16]
        glyphs=data.setdefault('glyphs',{})
        if tag in glyphs:
            need(glyphs[tag].get('study_object')==name,'Illustration name in use')
            old=glyphs.pop(tag)
            if obj.get('under')==[['mark','-',0,0,tag,old['w'],old['h'],'ink']]:
                obj['under']=old['under']
            for k in ('miniatures','details','bindings','detail_hashes'):
                data.get(k,{}).pop(tag,None)
        if spec is None:
            obj['native_only']=True
            continue
        need(obj.get('role','carrier')=='carrier' and obj.get('allow_generation',True) is True,
             'Respect the declared exact or source-only object '+name)
        obj.pop('native_only',None)
        need(not obj.get('actor'),'Use one appearance for '+name)
        surface=dict(subject=spec) if isinstance(spec,str) else dict(spec)
        need(isinstance(surface.get('subject'),str) and surface['subject'].strip(),
             'Supply an anonymous public subject for '+name)
        surface.setdefault('view','Isolate the active silhouette on white, without a setting or added props')
        surface.setdefault('feature',.045)
        # The artist may withdraw the entire concept without losing any reference.
        # Named roles, numbers, links and states belong in the permanent foreground.
        under=obj.get('under',[])
        need(under and all(m[0]=='path' or (m[0]=='line' and not m[3]) or
                           (m[0] in ('dot','box') and m[1]=='-') for m in under),
             'Give '+name+' a replaceable native silhouette in under. Keep precise marks in marks.')
        w,h=obj['w'],obj['h']
        glyphs[tag]=dict(w=w,h=h,study_object=name,role='carrier',surface=surface,under=under,marks=[])
        obj['under']=[['mark','-',0,0,tag,w,h,'ink']]


def object_studies(desk,brief):
    """Draw the author's actual explanatory marks before commissioning any surface."""
    from .plates import Score,book,excerpt,layers
    from .editorial_color import plate_palette, print_inks
    settings=book(desk)
    from .editorial_color import imprint_plan
    # A standalone carrier commission precedes layout. Start with the same
    # inks as its later study, without changing measured or mixed evidence.
    if ('press' not in brief and 'medium' not in brief
            and all(x.get('role','carrier')=='carrier'
                    for x in [*brief['objects'].values(),*brief.get('glyphs',{}).values()])):
        brief={**brief,'press':{'imprint':{}}}
    imprint_plan(desk,brief)
    icon_directions(brief)
    if settings.get('press') or 'imprint' in brief.get('press',{}):
        from .editorial_color import paper_ink
        brief=dict(brief,print_profile=print_inks(settings.get('press') or paper_ink(None),brief.get('press',{})))
    pages,art,bindings,proofs={},{},{},{}
    objects=brief['objects']
    uses,spaces={},{}
    for key,obj in objects.items():
        need(re.fullmatch(r'[a-zA-Z][a-zA-Z0-9_-]{0,47}',key),'Use a short object id')
        page,_=excerpt(desk,pages,obj['source'],key)
        drawing=obj['drawing']
        w,h=drawing['w'],drawing['h']
        need(layers(drawing) and all(m[0] not in ('art','item','use') for m in layers(drawing)),
             'Draw the operation in local vector marks first')
        score=Score(settings['style'],plate_palette(brief),w,h)
        score.studio(brief,obj['figure'])
        score.draw(layers(drawing))
        for kind in dict.fromkeys(score.glyph_runs):
            uses.setdefault(kind,[]).append(key)
            spaces.setdefault(kind,[]).extend(score.letter_spaces.get(kind,[]))
        target=desk/'objects'/key
        report=score.export(target)
        proofs[key]=dict(page=page,operation=obj['action'],print=str(target.with_suffix('.png')),
                         ink=str(target.with_suffix('.ink.png')),
                         size=[w,h],collisions=report['collisions'],outside=report['outside'])
        proofs[key]['art_direction']=('precise' if obj.get('role')=='measurement' else
            'on sheet' if obj.get('surface') else 'try in context' if obj.get('illustrate')
            else 'consider the action, silhouette and before/after states')
        # Only the explicitly anonymous depiction and pose go to the host.
        # No excerpts, local annotations, file paths or layout coordinates.
        if obj.get('surface') and key not in brief.get('details',{}):
            need(obj.get('role','carrier')=='carrier' and obj.get('allow_generation',True) is True,
                 'Use original material for '+key)
            subject=obj['subject']
            view=obj['surface']['view']
            art[key]=f'{subject}. {view}. Keep this subject alone, without props or a substitute metaphor'
            if 'imprint' in brief.get('press',{}):
                art[key]+=f'. Optical stroke about {75/min(w,h):.1f} percent of the short side'
            bindings[key]=dict(node=obj['part']+'_'+obj['node'],action=obj['action'])
    brief=dict(brief,art=art,bindings=bindings)
    if brief.get('glyphs'):
        plans=miniature_plan(desk,brief,uses,spaces)
        if plans:brief['miniatures']=plans
    return brief,proofs


def assemble_objects(data,brief,*,replace=False):
    """Bind the same sketches and excerpts to the actual operation in a study."""
    for field in ('palette','glyphs'):
        if brief.get(field):
            data[field]={**data.get(field,{}),**brief[field]}
    for key,obj in brief['objects'].items():
        figure,part,node=obj['figure'],obj['part'],obj['node']
        local=data['figures'][figure][part]
        scopes=[r for r in (*local.get('under',[]),*local.get('marks',[]))
                if r[:2]==['scope',node]]
        need(len(scopes)==1,f'Place {key} in the named operation {figure}/{part}/{node}')
        style=scopes[0][6]
        design=dict(obj['drawing'])
        if obj.get('role') or 'allow_generation' in obj:
            design.update(role=obj.get('role','carrier'),allow_generation=obj.get('allow_generation',True))
        if obj.get('surface'):
            u,v,w,h=obj['surface']['window']
            need(w>0 and h>0 and 0<=u<=design['w']-w and 0<=v<=design['h']-h,
                 'Keep the surface inside '+key)
            design.update(actor=key,window=[u,v,w,h])
        motifs=data.setdefault('motifs',{})
        if replace:
            # Replace a mounted placeholder in situ. Retain the original file for old editions.
            style.pop('art',None)
            style.pop('window',None)
            style['views']=[v for v in style.get('views',[]) if v[0]!=key]
        else:
            need(not style.get('art'),'Do not overlay a second drawing on the old illustration')
            need(key not in motifs or motifs[key]==design,'Conflicting design '+key)
        motifs[key]=design
        placement=[key,*obj['offset']]
        if placement not in style.setdefault('views',[]):style['views'].append(placement)
        facts=data.setdefault('logic',{}).setdefault(figure,{}).setdefault('facts',{})
        target=part+'_'+node+'_'+key
        facts['view_'+key]=dict(at=target,source=obj['source'],meaning=obj['action'])
        if obj.get('illustrate'):
            need(obj.get('role','carrier')=='carrier' and not obj.get('surface'),
                 'Illustrate only a removable non-evidence appearance')
            illustrate_objects(data,{key:obj['illustrate']})


def reserve_appearances(desk,blueprint):
    """Project an authored, public concept onto the owner's existing frame.

    The first scene id is always the scientific port. The optional inlay
    receives a separate identity and cannot redirect any dependency.
    """
    figure=blueprint.get('figure_id','')
    if not re.fullmatch(r'[a-zA-Z0-9_-]+',figure):return []
    path=desk/'references'/(figure+'.json')
    proposals=read(path).get('appearances',{}) if path.exists() else {}
    if not proposals:return []
    art=blueprint['art_direction']
    owners={n['id']:n['scene_ids'] for n in blueprint['node_bindings']}
    treatments={r['id']:r for r in art['visual_treatments']}
    slots=art.setdefault('asset_slots',[])
    planned={r['id'] for r in slots}
    added=[]
    for key,entry in proposals.items():
        if key in planned:continue
        node=entry['mechanism_node_ids'][0]
        binding=owners[node]
        treatment=treatments[node]
        slot=dict(entry,parent=binding[0],style_id=art['style_id'])
        slot_kind(slot,key,plan=True)
        slots.append(slot)
        if key not in binding:binding.append(key)
        treatment['mode']='asset_slot'
        treatment.setdefault('slot_ids',[]).append(key)
        treatment['reason']+=' '+entry['purpose']
        added.append(key)
    return added


def commission_layers(desk,brief):
    """Turn the author's local decisions into one anonymous host commission.

    A release uses the intersection of explicitly public proposals and the
    approved blueprint. An unsigned desk uses its selected figure studies.
    A scientific object never needs to be reclassified as generatable.
    """
    bp=desk/'issue/blueprint.json'
    plan=read(bp) if bp.is_file() else None
    figures=[plan['figure_id']] if plan else list(dict.fromkeys(
        [v['figure'] for v in brief.get('objects',{}).values()]+brief.get('art_figures',[])))
    approved={s['id']:s for s in plan['art_direction']['asset_slots']} if plan else {}
    for figure in figures:
        need(re.fullmatch(r'[A-Za-z0-9_-]+',figure),'Invalid figure name')
        path=desk/'references'/(figure+'.json')
        if not path.is_file():continue
        for key,proposal in read(path).get('appearances',{}).items():
            slot=approved.get(key) if plan else proposal
            if not slot or slot.get('allow_generation') is not True:continue
            slot_kind(slot,key,plan=True)
            need(all(slot[k]==proposal[k] for k in ('semantic_subject','mechanism_node_ids','asset_kind')),
                 'Revise the public art proposal to match the approved slot')
            need(key not in brief.get('art',{}),'Use a distinct name for each concept family')
            brief.setdefault('art',{})[key]=proposal['semantic_subject']
            brief.setdefault('bindings',{})[key]=dict(node=slot.get('parent') or slot['mechanism_node_ids'][0],
                                                      action=slot['purpose'])
            brief.setdefault('appearances',[]).append(key)
    if brief.get('appearances'):
        brief.setdefault('medium','Crisp, flat editorial spot illustrations for small print on white paper.')
        brief.setdefault('columns',max(1,math.ceil(len(brief['art'])**.5)))


def direct(desk,brief):
    """Separate the local editorial intent from the small text sent to the illustrator."""
    from .editorial_color import JADE, method_style, method_icon_inks
    proofs={}
    carriers={obj['figure'] for obj in brief.get('objects',{}).values()
              if obj.get('role','carrier')=='carrier' and 'figure' in obj}
    if carriers or brief.get('art_figures') or (desk/'issue/blueprint.json').is_file() or any((desk/'references').glob('*.json')):
        if carriers:method_style(brief,carriers)
        else:brief.setdefault('method_style',JADE)
    if brief.get('objects'):
        brief,proofs=object_studies(desk,brief)
    commission_layers(desk,brief)
    roles=brief.get('art',{})
    need(isinstance(roles,dict),'art maps local names to non-evidence subjects')
    result=dict(status='pass',subjects=list(roles),next='Develop the visual studies in vector ink')
    if proofs:
        result.update(objects=proofs,next='Inspect the native studies. Compose with figures study to compare the hardest operations and activate illustration trials in the body.')
    if brief.get('details'):
        result['components']=[dict(subject=name,part=part,next='direct --part, native image_gen, mount --part')
                              for name,part in brief['details'].items()]
        for part in brief['details'].values():component(desk,part)
    if roles:
        medium=brief['medium']
        inks=[]
        if proofs or (brief.get('inks') and brief.get('palette')):
            from .editorial_color import plate_palette
            palette=plate_palette(brief)
            defaults=['print.main','print.focus'] if 'print_profile' in brief else []
            inks=[palette[k] for k in brief.get('inks',defaults)]
            if inks:
                need(all(re.fullmatch('#[0-9A-Fa-f]{6}',c) for c in inks),'Use hexadecimal inks')

        if 'bindings' in brief:
            need(set(brief['bindings'])==set(roles) and all(
                v.get('node') and v.get('action') for v in brief['bindings'].values()),
                'Associate every subject with a module and a visible action')
        for name,subject in roles.items():
            need(re.fullmatch(r'[a-zA-Z][a-zA-Z0-9_-]{0,47}',name),'Use simple material IDs')
            slot_kind(dict(asset_kind='concept_icon',allow_generation=True,
                           semantic_subject=subject,style=medium),name)
        medium=icon_treatment(medium,brief.get('hybrid_palette') or method_icon_inks(brief,inks))
        cols=int(brief.get('columns',round(len(roles)**.5)))
        if proofs:cols=min(cols,len(roles))
        need(0<cols<=len(roles),'Set the number of columns on the illustration sheet')
        rows=(len(roles)+cols-1)//cols
        prompt=(f'Original icons for a research publication. {medium} '
                f'Compose {len(roles)} separate silhouettes in {rows} equal row(s), {cols} equal '
                'column(s), reading left to right, top to bottom. White paper. Generous clear margins '
                'inside each cell. No shared background, grid, borders, labels, letters, numbers, logos, '
                'watermarks, diagrams, plots, annotations or arrows. Keep only detail readable at print '
                'size. Each subject entirely inside its cell. Empty unused cells. '
                +' '.join(f'({i+1}) {subject}.' for i,subject in enumerate(roles.values())))
        result.update(next='Inspect the native studies first. Use native image_gen for the listed subjects only. Inspect the saved sheet, then figures mount --image FILE.',prompt=prompt)
        if roles:
            brief['image_request']=dict(tool='image_gen',part=None,
                arguments=dict(prompt=prompt,transparent_background=False))
            if not (desk/'art/index.json').is_file():
                result['image_requests']=[brief['image_request']]
    if proofs and brief.get('miniatures'):
        result['miniatures']={k:dict(v) for k,v in brief['miniatures'].items()}
        for plan in result['miniatures'].values():
            if 'part' not in plan:continue
            root=component(desk,plan['part'])
            if (root/'art/index.json').exists():
                plan['next']='Already mounted. Reuse this master.'
            else:
                plan['prompt']=read(root/'direction.json')['prompt']
                plan['next']='Use built-in image_gen once, inspect, then figures mount --part '+plan['part']+' --image FILE'
        result['next']='Compose the native proof with study. Use its grouped image_requests instead of submitting each small prompt.'+(' Complete the explicitly requested main sheet first.' if roles else '')
    if proofs:
        result['next']+=' Choose focal artwork from the full study before spending on repeated small details.'
    if result.get('image_requests'):
        result['next']='Inspect native proofs. Send only image_requests[].arguments to the built-in host, then inspect and mount once without --part. Reuse with appearance marks in the body.'
    path=desk/'direction.json'
    if path.exists() and (desk/'art/index.json').exists():
        need(read(path)==brief,'Already mounted. Reuse this commission or start a new desk.')
    else:
        path.write_text(json.dumps(brief,ensure_ascii=False,indent=2),encoding='utf8')
    return result


def mount(desk,image,regions):
    """Package original pixels as replaceable layers. Optional source windows use fractions."""
    from PIL import Image,ImageChops
    if (desk/'sheet.json').is_file():return mount_sheet(desk,image,regions)
    d=read(desk/'direction.json')
    names=list(d['art'])
    need(names and image and image.is_file(),'Supply the inspected native illustration and a direction')
    cols=int(d.get('columns',round(len(names)**.5)))
    rows=(len(names)+cols-1)//cols
    path=desk/'art'
    index=path/'index.json'
    if index.exists():
        book=read(index)
        need(book['sha256']==sha(image) and book['regions']==regions and
             book['direction']==sha(desk/'direction.json'),'Existing material is immutable')
        return book
    with Image.open(image) as original:
        need(original.format in {'PNG','JPEG','WEBP'} and 128<=min(original.size)
             and max(original.size)<=8192, 'Use the original high resolution illustration')
        path.mkdir(exist_ok=True)
        (path/'source').write_bytes(image.read_bytes())
        w,h=original.size
        source=original.convert('RGBA')
        assets={}
        for i,name in enumerate(names):
            x,y=i%cols,i//cols
            l,t,r,b=regions.get(name,[x/cols,y/rows,(x+1)/cols,(y+1)/rows])
            need(0<=l<r<=1 and 0<=t<b<=1,'Crop is [left,top,right,bottom], normalized')
            area=[round(a*m) for a,m in zip([l,t,r,b],[w,h,w,h])]
            im=source.crop(area)
            # Keep native alpha. Only trim contiguous white margins of this source window.
            white=Image.new('RGB',im.size,'white')
            flat=white.copy()
            flat.paste(im,mask=im.getchannel('A'))
            box=ImageChops.difference(white,flat).convert('L').point(lambda p:255 if p>28 else 0).getbbox()
            if box:
                a,c,e,f=box
                im=im.crop((max(0,a-5),max(0,c-5),min(im.width,e+5),min(im.height,f+5)))
            need(min(im.size)>0,'Empty source window')
            dest=path/(name+'.png')
            im.save(dest)
            assets[name]=dict(size=list(im.size),sha256=sha(dest),window=area)
        # A small set of actual ink samples, not a fixed global palette.
        proof=Image.new('RGB',source.size,'white')
        proof.paste(source,mask=source.getchannel('A'))
        proof.thumbnail((700,700))
        proof.save(path/'sheet.png')
        small=proof.quantize(24).convert('RGB')
        pigments=['#%02x%02x%02x'%color for _,color in sorted(small.getcolors(),reverse=True)
                  if max(color)-min(color)>30 and min(color)<200][:7]
    # Compare isolated artwork at two print sizes against the actual inks before placing it.
    from PIL import ImageDraw
    grid=Image.new('RGB',(480,30+len(assets)*125),'white')
    pen=ImageDraw.Draw(grid)
    for i,color in enumerate(pigments):
        pen.rectangle((8+66*i,4,70+66*i,19),fill=color)
    for i,key in enumerate(assets):
        y=27+i*125
        pen.text((6,y+47),key,fill='black')
        for x,size in ((164,55),(304,112)):
            with Image.open(path/(key+'.png')) as part:
                part.thumbnail((size,size))
                grid.paste(part,(x+(size-part.width)//2,y+(115-part.height)//2),part)
    grid.save(path/'print.png')
    book=dict(status='pass',kind='concept-only',sha256=sha(path/'source'),regions=regions,
              direction=sha(desk/'direction.json'),assets=assets,pigments=pigments)
    store(index,book)
    return dict(status='pass',sizes={k:a['size'] for k,a in assets.items()},pigments=pigments,
                preview=str(path/'print.png'),next='Use art in local studies and retain independent scientific geometry.')


def mounted(desk,digest):
    if not digest:return {}
    path=desk/'art'
    need(sha(path/'index.json')==digest,'Material index changed')
    book=read(path/'index.json')
    need(book['kind']=='concept-only' and sha(path/'source')==book['sha256'],'Source illustration changed')
    refs={}
    for k,a in book['assets'].items():
        need(re.fullmatch(r'[a-zA-Z][a-zA-Z0-9_-]{0,47}',k),'Invalid material name')
        f=path/(k+'.png')
        need(sha(f)==a['sha256'],'Material changed: '+k)
        refs[k]=dict(path=f,name=k,size=a['size'])
    return refs


def palette_assets(desk,data,*,draft=False):
    refs=mounted(desk,data.get('materials'))
    for key,part in data.get('details',{}).items():
        root=component(desk,part)
        if draft:
            need((root/'art/index.json').is_file(),'Finish direct and mount --part '+part)
            data.setdefault('detail_hashes',{})[key]=sha(root/'art/index.json')
        group=mounted(root,data['detail_hashes'][key])
        need(len(group)==1 and key in group,'A detail is a single commissioned subject: '+key)
        refs[key]=group[key]
        refs[key]['component']=part
    return refs
