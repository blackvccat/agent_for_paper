"""Print-sized graphic scores. A selected object remains live in the final vector scene."""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from PIL import Image

from . import dividers
from .figure_studio import Bounds, Plate, elbow_route
from .production import read, store
from .method_reading import clean, sha
from .review_contracts import need
from .editorial_color import plate_palette, print_inks, ACADEMIC, academic_frame, JADE, JADE_MAP, JADE_INKS, method_style


def tint(color, amount=.12):
    return '#'+''.join(f'{round(255+(int(color[k:k+2],16)-255)*amount):02x}' for k in [1,3,5])


def icon(p,w,h,kind,color,ink,letter=''):
    """Media and geometry, not a lookup from a paper topic to a layout."""
    stock=getattr(p,'stock',None)
    pale=stock['tint' if color==stock['focus'] else 'wash'] if stock else tint(color,.17)
    m=w/2
    if kind=='leaf':
        for i in range(2,-1,-1):
            x=2*i
            y=4-2*i
            p.rect(x,y,w-4,h-4,pale if i else '#ffffff',color,.7,1)
        p.rect(0,4,2.6,h-4,color)
        for j in range(3):
            p.line([(4,h*(.65+.12*j)),(w-(7 if j==2 else 6),h*(.65+.12*j))],color,.65)
        if letter:p.text((w-1)/2,h*.55,letter,8.3,ink,True,'middle')
        return
    if kind=='sheet':
        k=w*.27
        p.path(f'M0 0H{w-k}L{w} {k}V{h}H0Z',pale,color,.8)
        p.path(f'M{w-k} 0V{k}H{w}Z',color)
        p.line([(w*.18,h*.84),(w*.78,h*.84)],color,.85)
    elif kind=='slab':
        for i in (2,1,0):
            y=i*h*.2
            p.path(f'M0 {y+h*.28} L{m} {y} {w} {y+h*.28} {m} {y+h*.56}Z',
                   pale if i==0 else (stock['paper'] if stock else tint(color,.8-.19*i)),color,.75)
        h*=.56
    elif kind in ('disc','ring'):
        p.dot(m,h/2,m-.4,pale if kind=='ring' else color,color,.8)
        if kind=='disc':
            p.dot(m,h/2,m-2.3,None,'#ffffff',.52)
    elif kind=='cut':
        k=w*.22
        p.path(f'M{k} 0H{w}V{h-k}L{w-k} {h}H0V{k}Z',color)
    elif kind=='lozenge':
        p.path(f'M0 {h/2}L{m} 0 {w} {h/2} {m} {h}Z',pale,color,.92)
    elif kind=='hole':
        p.rect(0,0,w,h,'#ffffff',color,.7,1.5)
        p.line([(1,h-1),(w-1,1)],color,.8)
    elif kind=='grain':
        p.path(f'M{w*.5} 0 Q{w*1.35} {h*.32} {w*.58} {h} Q{-w*.38} {h*.65} {w*.5} 0Z',pale,color,.95)
        p.line([(w*.5,h*.09),(w*.58,h*.9)],color,.7)
    else:
        raise ValueError('Unknown mark '+kind)
    if letter:
        fill='#ffffff' if kind in ('cut','disc') else ink
        p.text(m,h*.5+2.95,letter,8.2,fill,True,'middle')


def book(desk):
    sheet=read(desk/'paper.json')
    if sheet['style'].get('venue')=='acl':
        from .scientific_typesetting import _check_style
        _check_style(sheet['style'])
    return dict(style=sheet['style'],layout=sheet['layout'],width=sheet['layout'].get('width_pt'),
                source=sheet['style']['source_sha256'],press=sheet.get('press'))


def structural_stroke(level,ink,weight):
    """New method frames only. Use physical dashes for L1 even on PDF backends."""
    if level=='L1':
        return tint(ink,.62),.55,'3.2 2.1'
    if level=='L3':
        return '#B8C0C8',.4,None
    return ink,max(1.125,weight),None


class Score:
    def __init__(self,style,palette,w,h,assets=None):
        self.assets=assets or {}
        self.imprint=None
        self.redraw={}
        self.palette=palette
        self.academic=None
        self.relief=False
        self.card_depth=False
        self.interior=None
        self.structural_frames=False
        self.secondary_groups=set()
        self.ink=self.color('ink')
        self.p=Plate(w,h,self.ink,style['label'],style['title'])
        self.style=style
        self.refs={}
        self.used=[]
        self.pending=[]
        self.copy_edits=[]
        self.paths=[]
        self.illustrations=[]
        self.grounds=[]
        self.tracks={}
        self.frames={}
        self.contours={}
        self.motifs={}
        self.finishes={}
        self.glyphs={}
        self.details=[]
        self.measurements=[]
        self.area=(w,h)
        self.symbols={}
        self.legends=[]
        self.transitions=[]
        self.scales={}
        self.extents=[]
        self.frame_roles=None
        self.legacy_frames=False
        self.physical_frames=False
        self.focus_face='paper'
        self.glyph_runs=[]
        self.sites=[]
        self.operations=[]
        self.prefix=''
        self.sources={}
        self.primitives=[]
        self.strokes=[]
        self.check_dividers=False
        self.in_glyph=False
        self.letter_spaces={}
        self.miniatures={}
        self.interiors={}
        self.local_steps=[]
        self.witnesses={}
        self.local_module=None

    def studio(self,data,name):
        apply_lettering(self,data,name)
        self.p.editable_version=data.get('editable_version')
        self.check_dividers=data.get('divider_version') == 1
        self.interiors=data.get("modules",{}).get(name,{})
        self.node_sources=data.get('method',{}).get('node_sources',{})
        self.p.prepare_runs(self.style,[self.interiors,data.get('figures',{}).get(name),
                                        data.get('glyphs'),data.get('motifs')])
        self.physical_frames=data.get('frame_version',1)>=4
        if not data.get('directed') or name in data['directed']:
            self.imprint=data.get('press',{}).get('imprint')
            # Only replays of the original v2 imprint use tinted focus frames.
            if data.get('frame_version')==2:self.focus_face='tint'
            if data.get('frame_version')==2 and self.imprint and name in self.imprint.get('scopes',{}):
                self.imprint=dict(self.imprint,modules=self.imprint['scopes'][name])
        self.redraw=data.get('redraw',{})
        if self.imprint is not None:
            self.ink=self.p.ink=self.palette['print.text']
            self.p.stock=data['print_profile']['inks']
        self.method_flow=data.get('method_flow',{}).get(name)
        self.interior=(self.method_flow or {}).get('illustration')
        self.academic=data.get('academic',{}).get(name)
        self.structural_frames=bool(data.get('structure_version') and
                                    (data.get('method') or name in data.get('directed',[])))
        if self.structural_frames:
            plan=self.academic or {}
            self.secondary_groups=set(plan.get('secondary_groups',[]))
            need(not self.secondary_groups.intersection(plan.get('groups',[])),
                 'A stage cannot also be a secondary group')
        if self.academic is not None:
            self.relief=bool(data.get('relief_version')==1 and self.academic.get('layered_cards')
                             and self.academic.get('relief',True))
            self.card_depth=data.get('card_depth_version',0) if self.relief else 0
            self.p.round_caps=self.academic.get('round_caps',False)
            self.p.icon_cutout=self.academic.get('cutout',False)
            self.p.photo_mount=self.academic.get('depth',True) and not self.p.icon_cutout
            self.swatches=JADE_INKS if self.academic.get('profile')==JADE else ACADEMIC
            self.remap=JADE_MAP if self.swatches is JADE_INKS else {}
            override=self.academic.get('card_inks')
            if override:
                colors=set(self.academic['card_rgb'])|{'#FFFFFF'}
                need(all(re.fullmatch(r'#[A-F0-9]{6}',v) for v in colors),'Expected exact RGB swatches')
                need(set(override.values())<=colors and set(self.academic['card_fills'].values())<=colors,'Unknown swatch')
                self.swatches={**self.swatches,**override}
            if self.card_depth==2:
                from .relief import plate_ink
                self.swatches=dict(self.swatches,ink=plate_ink(self.swatches['ink']))
            self.ink=self.p.ink=self.swatches['ink']
            if self.remap:
                self.p.stock=dict(paper='#FFFFFF',focus=self.swatches['rose.line'],
                                  tint=self.swatches['pink.outer'],wash=self.swatches['sky.outer'])
            self.physical_frames=True
            self.palette.update({'print.'+k:self.ink for k in ('text','line','focus','main','rule')})
            self.palette.update({'print.paper':'#FFFFFF','print.ground':'#C4D4DD','ink':self.ink})
        if self.structural_frames and data.get('hybrid_version'):
            from .hybrid import pigments
            from .editorial_color import method_icon_inks
            colors=data.get('hybrid_palette') or (self.academic or {}).get('card_rgb')
            self.p.hybrid_palette=pigments(colors or method_icon_inks(data,[]) or
                [self.ink,'#9EB8CF','#C9DEDA','#E5DDC8','#E8C9CE'])
            self.p.hybrid_assets={}
        self.symbols=data.get('logic',{}).get(name,{}).get('signals',{})
        self.motifs=data.get('motifs',{})
        self.glyphs=data.get('glyphs',{})
        self.miniatures=data.get('miniatures',{})
        self.finishes=data.get('finishes',{})
        if 'print_profile' in data:
            self.frame_roles=data.get('press',{}).get('frames',{}).get(name,{})

    def detail(self,role,name,x,y,w,h):
        rows=self.primitives if role in ('line','dot','panel') else self.details
        rows.append((role,str(name),[x+self.p.dx,y+self.p.dy,w,h]))

    def glyph(self,kind,w,h,color,letter='',*,site='mark'):
        """A paper-specific original at print size. The key uses the same drawing."""
        if self.academic and self.remap and kind=='step' and kind not in self.glyphs:
            family=next((k.split('.')[0] for k,v in self.swatches.items()
                         if v==color and k.endswith(('.core','.outer','.line'))
                         and k.split('.')[0] not in ('positive','negative')),'sky')
            self.p.rect(0,0,w,h,self.swatches[family+'.core'],self.swatches[family+'.line'],.7,min(w,h)*.2)
            size=(getattr(self.p,'lettering',None) or {}).get('body',9)
            self.p.text(w/2,h/2+.34*size,str(letter),size,self.ink,True,'middle')
            return
        if self.academic and self.remap and kind in ('affirm','deny') and kind not in self.glyphs:
            # Only an explicit truth value earns a symbol. Never infer it from colour.
            key='positive' if kind=='affirm' else 'negative'
            line=self.swatches[key+'.line']
            r=min(w,h)/2
            self.p.dot(w/2,h/2,r-.4,self.swatches[key+'.fill'],line,.8)
            paths=[[(-.5,0),(-.14,.37),(.53,-.4)]] if kind=='affirm' else [
                [(-.39,-.39),(.39,.39)],[(-.39,.39),(.39,-.39)]]
            for path in paths:
                self.p.line([(w/2+x*r,h/2+y*r) for x,y in path],line,.95)
            return
        self.glyph_runs.append(kind)
        self.sites.append(dict(family=kind,at=[self.p.dx,self.p.dy,w,h],site=site,path=self.prefix+site.partition(':')[2],
                               ink=color,label=str(letter)))
        if kind not in self.glyphs:
            return icon(self.p,w,h,kind,color,self.ink,letter)
        shape=self.glyphs[kind]
        need((w,h)==(shape['w'],shape['h']),'Use the glyph at its authored point size')
        need(all(m[0] in ('line','path','dot','box','t','appearance') for m in layers(shape)),
             'Use native ink and lettering in a glyph')
        local=Score.__new__(Score)
        local.__dict__={**self.__dict__,'refs':{},'extents':[],'scales':{},'in_glyph':True}
        palette={'$ink':color,'$letter':letter}
        def draw(rows):
            local.draw([[op,*[palette.get(a,a) if isinstance(a,str) else a for a in args]]
                        for op,*args in rows])
        start=len(self.p.labels)
        marks=layers(shape)
        proposal=self.miniatures.get(kind,{})
        asset=self.assets.get(kind)
        if proposal.get('part') and asset and asset.get('component')==proposal['part']:
            # Register the actual trimmed master against the author's contact point.
            # Lettering, signals and all external ports are independent of this layer.
            from .concept_art import fit_miniature
            fit=fit_miniature(proposal,asset)
            if fit['use']:
                with self.p.native_carrier():draw(shape['under'])
                local.draw([['art','surface',kind,*fit['bounds']]])
                marks=shape.get('marks',[])
        draw(marks)
        if shape.get('surface'):
            for _,_,(a,b,u,v) in self.p.labels[start:]:
                x,y=self.p.dx,self.p.dy
                self.letter_spaces.setdefault(kind,[]).append((a-x,b-y,u-x,v-y))

    def color(self,name):
        if not name or name=='-':return None
        # A calibrated input, independent of the decorative palette.
        if name=='reference.gray128':return '#808080'
        if self.academic is not None:
            if name in self.swatches:return self.swatches[name]
            value=self.palette.get(name,name).upper()
            if value in self.remap:return self.remap[value]
            if value in self.swatches.values():return value
            if name.startswith('~') or name in ('print.tint','print.wash'):return ACADEMIC['slate.outer']
            if name in self.palette or re.fullmatch('#[A-F0-9]{6}',value):return self.ink
            raise ValueError('Unknown academic ink '+name)
        if self.imprint is not None and name.startswith('~'):return self.palette['print.ground']
        if name.startswith('~'):return tint(self.color(name[1:]))
        value=self.palette.get(name,name)
        need(re.fullmatch('#[0-9a-fA-F]{6}',value),'Define ink '+name)
        if self.imprint is not None and value not in self.p.stock.values():
            from .editorial_color import spot_colour
            return spot_colour(value,self.p.stock)
        return value

    def register(self,name,x,y,w,h):
        if name!='-':
            need(name not in self.refs and '.' not in name,'Unique object id required: '+name)
            self.refs[name]=Bounds(x,y,w,h)
        self.extents.append((name,x,y,x+w,y+h))

    def port(self,code):
        name,side,*t=code.split('.',2)
        r=self.refs[name]
        f=float(t[0]) if t else .5
        pt=r.port(side,f,self.frames.get(name,{}).get('taper'))
        cut=self.frames.get(name,{}).get('cut',0)
        if cut:
            from dataclasses import replace
            inset=max(0,cut-min(f,1-f)*(r.h if pt.dx else r.w))
            pt=replace(pt,x=pt.x-inset*pt.dx,y=pt.y-inset*pt.dy)
        return pt

    def enclosure(self,key,x,y,w,h,style):
        """Use the visible stroke itself for ports. A frame can enclose other frames."""
        self.p.physical_dashes=True
        self.register(key,x,y,w,h)
        if 'finish' in style:style={**self.finishes[style['finish']],**style}
        role=None
        if self.frame_roles is not None:
            # Keep authored scientific frames unless deliberately assigned a paper role.
            role=self.frame_roles.get(key,style.get('role',self.frame_roles.get('*')))
            if not role and not ('fill' in style or 'ink' in style):role='plain'
            if role and role!='preserve':
                rules={'plain':('line','paper',.75),'group':('rule','ground',.72),
                       'main':('main','paper',.95),
                       'focus':('focus','tint' if self.legacy_frames else 'paper',1.08),
                       'aside':('rule','paper',.72)}
                need(role in rules,'Unknown print frame role '+str(role))
                edge,face,sw=rules[role]
                style=dict(style,ink='print.'+edge,fill='print.'+face,weight=sw,
                           radius=min(2,style.get('radius',1.5)))
        if self.imprint is not None:
            design=self.imprint
            role=design.get('modules',{}).get(self.prefix+key,
                 design.get('containers',{}).get(self.prefix+key,role or style.get('role','plain')))
            edge,face,weight={
                'main':('main','paper',.95),'group':('rule','ground',.75),
                'focus':('focus',self.focus_face,1),'outline':('focus','paper',1),'aside':('line','paper',.75)
            }.get(role,('text','paper',.75))
            style=dict(style,ink='print.'+edge,fill='print.'+face,weight=weight,
                       radius=design.get('radius',0) if design.get('radius') in (2,2.5,3) else 0,
                       dash='3 2' if role=='aside' or (role=='group' and design.get('group_dash')) else None)
        ink=self.color(style.get('ink','ink'))
        heading='print.text' if role in ('group','aside') else style.get('ink','ink')
        paper=self.color(style.get('fill','-'))
        p=self.p
        cut=style.get('cut',0)
        weight=style.get('weight',.92)
        dash=style.get('dash','3 2' if role=='aside' else None) if role else None
        taper=style.get('taper')
        need(not taper or not (cut or style.get('inlay')),'Keep the tapered outline intact')
        group=role=='group'
        secondary=self.prefix+key in self.secondary_groups
        if self.academic is not None:
            paper,group=academic_frame(self.academic,self.prefix+key,role)
            if self.academic.get('card_inks'):
                paper=self.academic['card_fills'][self.prefix+key]
            ink=self.ink
            weight=.78 if group else .7
            style=dict(style,radius=3 if group else 2)
            dash='3.2 2.1' if group else None
            if self.academic.get('layered_cards'):
                if paper.upper() == '#FFFFFF':
                    paper = self.swatches['sky.outer' if group else 'sky.core']
                need(paper.upper() != '#FFFFFF', 'Layered method cards require a tinted face')
                if self.relief:
                    from .relief import face, plate_face
                    pigment=paper
                    if self.method_flow:
                        from .relief import print_face
                        emphasis=self.prefix+key in self.method_flow.get('emphasis',[])
                        quiet=bool(self.interior and self.prefix+key in self.interior.get('quiet',[]))
                        peer=bool(self.interior and any(self.prefix+key in pair for pair in self.interior.get('peers',[])))
                        paper=print_face(pigment,ink,w*h,group,secondary,emphasis,
                                         interior=bool(self.interior),quiet=quiet,peer=peer)
                    else:
                        paper=(plate_face(pigment,ink,w*h,group) if self.card_depth==2
                               else face(pigment,ink,w*h))
                if self.academic.get('card_inks'):
                    from .scientific_color import contrast
                    need(contrast(ink,paper)>=4.5,'Method card text contrast below 4.5:1')
                if not self.card_depth and not (taper or cut) and not (self.structural_frames and (group or secondary)):
                    scale = .72 if group else 1
                    steps=(((.62,1.03,.23),) if self.relief else
                           ((1.5,2.1,.10),(1.1,1.7,.13),(.8,1.33,.16),(.5,.95,.18)))
                    for dx,dy,opacity in steps:
                        p._mark('rect',ink,None,0,x=x+dx*scale,y=y+dy*scale,
                                width=w,height=h,rx=style['radius'],fill_opacity=opacity)
            elif not (group or secondary or taper or cut) and self.academic.get('depth',True):
                p.relief(x,y,w,h,2,ACADEMIC['slate.core'])
            # Independent stroke roles leave the approved face and live ports intact.
            rules=self.academic.get('strokes',{})
            stroke=rules.get(self.prefix+key,rules.get('group' if group else 'card',{}))
            weight=stroke.get('pt',weight)
            ink=stroke.get('color',ink)
            ink=self.remap.get(ink.upper(),ink)
            dash=stroke.get('dash',dash)
            style['radius']=stroke.get('radius',style['radius'])
        if self.structural_frames:
            level='L3' if secondary else 'L1' if group else 'L2'
            ink,weight,dash=structural_stroke(level,self.ink,weight)
        if self.relief:
            # A bare stage, a hairline for supporting material, one keyline for operations.
            if group:
                ink,weight,dash=paper,0,None
            elif secondary:
                ink,weight,dash=tint(self.ink,.38),.38,None
            else:
                ink,weight,dash=self.ink,1.06 if self.card_depth else .94,None
            style['radius']=4.5 if group else 1.65 if secondary else 2.5 if self.card_depth else 2
            if self.card_depth==2 and not group:
                ink,weight,dash=self.ink,(.91 if secondary else 1.14),None
                style['radius']=2.65 if secondary else 3.1
                if self.method_flow:
                    weight=1.22 if emphasis else .81 if secondary else 1.02
                    if self.interior:
                        weight=.74 if quiet else 1.06 if emphasis or peer else .72 if secondary else .87
        contour=(taper,paper,ink,weight,dash,cut,style.get('radius',3))
        self.contours[self.prefix+key]=contour
        if self.card_depth:
            from .relief import card_surface
            level='L3' if secondary else 'L1' if group else 'L2'
            surface=card_surface(self,self.prefix+key,level,Bounds(x,y,w,h),contour)
        else:
            self.outline(Bounds(x,y,w,h),*contour)
        # A short operator belongs on its silhouette. Use the real type size
        # and the centre of the usable face, independent of orientation.
        if 'caption' in style:
            dx,dy=w/2,h/2
            if taper:
                edge,inset=taper
                dx+=({'W':1,'E':-1}.get(edge,0))*inset*w/6
                dy+=({'N':1,'S':-1}.get(edge,0))*inset*h/6
            pt=getattr(p,'lettering',{}).get('body',style.get('pt',9))
            self.draw([['t',x+dx,y+dy+pt*.32,style['caption'],pt,
                        style.get('caption_ink','print.text' if self.imprint else 'ink'),'r','m']])
        # An author can quote a material or a visual hierarchy at the corners,
        # leaving the long edges (and the live ports) clear.
        if 'inlay' in style:
            pigment,inset,run,sw=style['inlay']
            for a,b,i,j in ((x,y,1,1),(x+w,y,-1,1),(x,y+h,1,-1),(x+w,y+h,-1,-1)):
                p.line([(a+i*run,b+j*inset),(a+i*inset,b+j*inset),(a+i*inset,b+j*run)],
                       self.color(pigment),sw)
        if 'index' in style:
            kind,label=style['index']
            g=self.glyphs[kind]
            self.draw([['mark',key+'_index',x+style.get('margin',3),y+(style['header']-g['h'])/2,
                        kind,g['w'],g['h'],heading,label]])
        title=style.get('title')
        if title:
            size=style.get('pt',10)
            inset=style.get('inset',6)
            if isinstance(title,dict) and 'label' in title:
                module=title.get('module',style.get('module',self.local_module))
                title={**self.interiors[module]['labels'][title['label']],**title}
            if isinstance(title,dict) and 'runs' in title:
                p.typeset(title,size,True,(x+inset,y+size+1.5,self.color(heading),'start'))
                title=p.readings[-1]['printed']
            else:
                if isinstance(title,dict):title=self.caption(title,size,'hb')
                p.text(x+inset,y+size+1.5,title,size,self.color(heading),
                       True,serif=style.get('serif',True))
        self.frames[key]=dict(title=title or '',ink=ink)
        if self.relief:
            self.frames[key].update(pigment=pigment,fill=paper)
            if self.method_flow:
                if self.interior:
                    self.frames[key].update(interior_version=1)
                self.frames[key].update(tone='stage' if group else 'quiet' if quiet else 'peer' if peer else 'focus' if emphasis else
                                        'support' if secondary else 'operation')
        if self.card_depth:
            self.frames[key].update(card_surface=surface,level=level)
        if self.structural_frames:
            self.frames[key].update(level=level,fill=paper,weight=weight,dash=dash)
        if role:self.frames[key].update(role=role,fill=paper,weight=weight,dash=dash)
        if taper:self.frames[key].update(taper=taper,fill=paper,weight=weight,dash=dash)
        if cut:self.frames[key]['cut']=cut
        if self.legacy_frames and 'opening' in style:
            gap,paper=style['opening']
            self.frames[key]['opening']=[gap,self.color(paper),weight]
        if style.get('art'):
            asset=style['art']
            u,v,a,b=style['window']
            self.draw([['art',key+'_art',asset,x+u,y+v,a,b]])
            self.frames[key]['material']=asset
        for design,u,v in style.get('views',[]):
            # The illustration travels with this operation, including its live ports.
            obj=self.motifs[design]
            need(0<=u<=w-obj['w'] and 0<=v<=h-obj['h'],f'{design} needs room inside {key}')
            self.draw([['item',key+'_'+design,design,x+u,y+v,{}]])
            self.frames[key].setdefault('views',[]).append(design)

    def outline(self,bounds,taper,paper,ink,weight,dash,cut,radius):
        p=self.p
        x,y,w,h=bounds.x,bounds.y,bounds.w,bounds.h
        if dash and self.physical_frames:
            # The PDF backend may drop SVG dashes. Paint the same physical
            # strokes for the module and its key, including oblique sides.
            u,v=x+w,y+h
            if taper:pts=bounds.corners(taper)
            elif cut:
                need(0<cut<min(w,h)/2,'Cut inside the frame')
                pts=[(x+cut,y),(u-cut,y),(u,y+cut),(u,v-cut),(u-cut,v),(x+cut,v),(x,v-cut),(x,y+cut)]
            else:pts=[(x,y),(u,y),(u,v),(x,v)]
            if self.academic is not None and radius and not (cut or taper):
                import math
                r=min(radius,w/2,h/2)
                pts=[(cx+r*math.cos(angle),cy+r*math.sin(angle))
                     for j,(cx,cy) in enumerate(((u-r,y+r),(u-r,v-r),(x+r,v-r),(x+r,y+r)))
                     for angle in [(j-1+t/8)*math.pi/2 for t in range(9)]]
            p.path('M'+' L'.join(f'{a} {b}' for a,b in pts)+' Z',paper)
            p.line([*pts,pts[0]],ink,weight,0,dash)
        elif taper:
            d='M'+' L'.join(f'{a} {b}' for a,b in bounds.corners(taper))+' Z'
            p.path(d,paper,ink,weight,dash)
        elif cut:
            need(0<cut<min(w,h)/2,'Cut inside the frame')
            u,v=x+w,y+h
            p.path(f'M{x+cut} {y} H{u-cut} L{u} {y+cut} V{v-cut} L{u-cut} {v} H{x+cut} L{x} {v-cut} V{y+cut} Z',paper,ink,weight,dash)
        elif dash:p.path(f'M{x} {y} h{w} v{h} h{-w} Z',paper,ink,weight,dash)
        else:p.rect(x,y,w,h,paper,ink,weight,radius)

    def hierarchy(self):
        """Smallest enclosing frame owns a child, regardless of drawing order."""
        parents={}
        for name in self.frames:
            b=self.refs[name]
            options=[(r.w*r.h,k) for k in self.frames for r in [self.refs[k]]
                     if r.w*r.h>b.w*b.h and r.x<=b.x and r.y<=b.y
                     and r.x+r.w>=b.x+b.w and r.y+r.h>=b.y+b.h
                     and (not self.frames[k].get('taper') or
                          r.encloses(b,self.frames[k]['taper'],self.frames[name].get('taper')))]
            parents[name]=min(options)[1] if options else None
        return parents

    def key(self,x,y,signal):
        """A swatch and its signal share the same style. No generated legend pixels."""
        s=self.symbols[signal]
        color=self.color(s.get('ink','ink'))
        h=12
        if 'frame' in s:
            # Use the actual local frame's press ink and proportions, even after recolouring.
            name=self.prefix+s['frame']
            taper,paper,ink,weight,dash,cut,radius=self.contours[name]
            length=19
            source=self.refs[s['frame']]
            scale=min(1,h/source.h,length/source.w)
            self.outline(Bounds(x,y-3-h/2,length,h),taper,paper,ink,weight,dash,cut*scale,radius*scale)
        elif 'shape' in s:
            g=self.glyphs.get(s['shape'],{})
            length,h=g.get('w',12),g.get('h',12)
            top=y-3-h/2 if g else y-9
            with self.p.group('key'+str(len(self.p.ids)),x,top):
                self.glyph(s['shape'],length,h,color,s.get('letter',''),site='key:'+signal)
        else:
            length=20
            self.p.line([(x,y-3),(x+length,y-3)],color,s.get('weight',1),s.get('tip',4),s.get('dash'))
        self.p.text(x+length+4,y,s['label'],s.get('pt',8.5),self.ink)
        self.legends.append(signal)
        self.detail('legend',signal,x,y-3-h/2,length+4+self.p.width(s['label'],s.get('pt',8.5)),h)

    def ruler(self,axis,scale,at,reach,ticks,style):
        """Keep reference rules and labels on the same projection as the observations."""
        need(axis in ('x','y') and reach!=0,'Choose a direction and a signed tick or guide length')
        size=style.get('pt',8.5)
        sign=1 if reach>0 else -1
        gap=style.get('gap',3)
        for tick in ticks:
            v,label=tick if isinstance(tick,list) else (tick,str(tick))
            u=self.scales[scale](v)
            tx,ty=(u,at) if axis=='x' else (at,u)
            end=(u,at+reach) if axis=='x' else (at+reach,u)
            self.p.line([(tx,ty),end],self.color(style['ink']),style.get('weight',.65))
            if label:
                if axis=='x':
                    ty+=-gap if sign>0 else gap+.72*size
                    align='middle'
                else:
                    tx-=sign*gap
                    ty+=.34*size
                    align='end' if sign>0 else 'start'
                self.p.text(tx,ty,label,size,self.color(style.get('text','ink')),align=align)
            self.detail('tick',str(scale)+' · '+str(v),tx-6,ty-size,12,size+3)

    def interval(self,key,axis,scale,at,low,high,depth,style):
        """Draw signed spans, ranges and deltas in data space, on either axis."""
        import math
        a,b=(self.scales[scale](v) for v in (low,high))
        need(axis in ('x','y') and all(map(math.isfinite,(a,b,depth,at))) and depth>0,
             'Use a finite interval on x or y')
        def xy(u,v):return (u,v) if axis=='x' else (v,u)
        x,y=xy(min(a,b),at-depth/2)
        w,h=xy(abs(b-a),depth)
        self.register(key,x,y,w,h)
        self.detail('range',key,x,y,w,h)
        self.measurements.append(dict(id=key,axis=axis,scale=scale,values=[low,high],
                                      bounds=self.details[-1][2]))
        c,p=self.color,self.p
        if style.get('fill'):p.rect(x,y,w,h,c(style['fill']))
        if 'hatch' in style:
            ink,pitch,sw=style['hatch']
            need(pitch>=.5 and (w+h)/pitch<10000,'Use printable hatch spacing')
            # Intersect each diagonal with the actual data rectangle.
            for i in range(1,math.ceil((w+h)/pitch)):
                t=i*pitch
                p.line([(x+max(0,t-h),y+min(h,t)),(x+min(w,t),y+max(0,t-w))],c(ink),sw)
        if style.get('ink'):
            ink=c(style['ink'])
            sw=style.get('weight',.85)
            if a!=b:p.line([xy(a,at),xy(b,at)],ink,sw,0,style.get('dash'))
            if style.get('caps'):
                for u in set((a,b)):
                    p.line([xy(u,at-depth/2),xy(u,at+depth/2)],ink,sw)
        for end,pos in (('start',a),('end',b)):
            if end not in style:continue
            kind,col,*letter=style[end]
            g=self.glyphs[kind]
            u,v=xy(pos,at)
            self.draw([['mark',key+'_'+end,u-g['w']/2,v-g['h']/2,kind,g['w'],g['h'],col,*letter]])

    def automatic(self,a,b,tip):
        ends=[c.split('.')[0] for c in (a,b)]
        parents=self.hierarchy()
        ancestors=set()
        for name in ends:
            while parents.get(name):
                name=parents[name]
                ancestors.add(name)
        obstacles=[]
        for key in self.frames:
            if key in ancestors:continue
            r=self.refs[key]
            pad=0 if key in ends else 2
            obstacles.append((r.x-pad,r.y-pad,r.x+r.w+pad,r.y+r.h+pad))
        for _,_,(x,y,u,v) in self.p.labels:
            obstacles.append((x-self.p.dx-1,y-self.p.dy-1,u-self.p.dx+1,v-self.p.dy+1))
        def outside(code):
            # Route outside the bounding box. Extend the same final straight
            # segment to its real port on the sloping edge during painting.
            from dataclasses import replace
            name,side,*_=code.split('.',2)
            p=self.port(code)
            if not self.frames.get(name,{}).get('taper'):return p
            edge=self.refs[name].port(side)
            return replace(p,x=edge.x) if p.dx else replace(p,y=edge.y)
        return elbow_route(outside(a),outside(b),*self.area,obstacles,tip)

    def strip(self,name,x,y,axis,unit,depth,parts):
        """A cut through a measured population. Every part gets its own geometric address."""
        need(axis in ('x','y') and unit>0 and depth>0 and parts,'Use a positive shared unit')
        u,v=x,y
        for key,value,col in parts:
            need(value>0,'Omit zero-width parts')
            w,h=(value*unit,depth) if axis=='x' else (depth,value*unit)
            self.register(name+'_'+key,u,v,w,h)
            self.detail('range',name+' · '+key,u,v,w,h)
            self.p.rect(u,v,w,h,self.color(col))
            if axis=='x':u+=w
            else:v+=h
        self.register(name,x,y,u-x or depth,v-y or depth)

    def stream(self,src,dst,col):
        """Join matching cuts, with no implied rounding or adjustment of observations."""
        a,b=self.refs[src],self.refs[dst]
        trim=None
        if isinstance(col,dict):
            edge,weight=col['trim']
            trim=(self.color(edge),weight)
            col=col['fill']
        if a.x+a.w<b.x and abs(a.h-b.h)<1e-6:
            self.p.band(a.x+a.w,a.y,b.x,b.y,a.h,self.color(col),trim=trim)
        elif a.y+a.h<b.y and abs(a.w-b.w)<1e-6:
            self.p.band(a.x,a.y+a.h,b.x,b.y,a.w,self.color(col),vertical=True,trim=trim)
        else:
            raise ValueError('Place matching cuts left to right or top to bottom, same thickness')

    def flow(self,name,x,y,u,v,axis,unit,depth,gap,rows):
        """Lay out both margins and the matching ribbons from a single observed cross-tab."""
        horizontal=axis=='x'
        need(axis in ('x','y') and rows and gap>=0 and
             (u-x if horizontal else v-y)>depth,'Place the second margin downstream')
        order=[list(dict.fromkeys(r[i] for r in rows)) for i in (0,1)]
        totals={}
        for side,(a,b,label) in enumerate(((x,y,'in'),(u,v,'out'))):
            totals[label]={}
            opposite={k:i for i,k in enumerate(order[1-side])}
            groups={key:[] for key in order[side]}
            for idx,row in enumerate(rows):
                groups[row[side]].append((opposite[row[1-side]],str(idx),row[2],row[3]))
            for key,cuts in groups.items():
                parts=[(idx,n,ink) for _,idx,n,ink in sorted(cuts)]
                self.strip(name+'_'+label+'_'+key,a,b,'y' if horizontal else 'x',unit,depth,parts)
                total=sum(n for _,n,_ in parts)
                totals[label][key]=total
                if horizontal:b+=unit*total+gap
                else:a+=unit*total+gap
        for idx,(src,dst,n,ink,*wash) in enumerate(rows):
            self.stream(name+'_in_'+src+'_'+str(idx),name+'_out_'+dst+'_'+str(idx),
                        wash[0] if wash else '~'+ink)
        self.transitions.append(dict(flow=name,margins=totals,observations=len(rows)))

    def transfer(self,owner,step,objects=None):
        """Trace a change *within* a mechanism node, in its own coordinates."""
        a,b=step['from'],step['to']
        u,v=(port.split('.')[0] for port in (a,b))
        targets=self.frames if objects is None else objects
        need(u in targets and v in targets and u!=v,'Connect two distinct local objects')
        if self.node_sources:
            if owner not in self.node_sources:
                candidates=[k for k in self.node_sources if k.endswith('_'+owner)]
                need(len(candidates)==1,'Choose an unambiguous local owner for '+owner)
                owner=candidates[0]
            source=self.node_sources[owner][step['anchor']]
        else:
            source=step.get('source') or self.interiors.get(self.local_module,{}).get('source')
        need(source and step['action'].strip(),'Describe the observed transfer and its manuscript source')
        self.pending.append([a,b,step.get('ink','print.line' if self.imprint else 'ink'),
                             step.get('weight',.85),step.get('tip',3.1),step.get('via',[]),step.get('dash')])
        self.route()
        trace=self.paths.pop()
        if objects:
            trace['objects']=[[self.p.dx+r.x,self.p.dy+r.y,r.w,r.h] for r in (self.refs[u],self.refs[v])]
        trace['ports']=[self.prefix+a,self.prefix+b]
        self.local_steps.append(dict(owner=owner,action=step['action'],source=source,**trace))

    def place(self,key,study,x,y,aliases):
        """Reuse the actual drawing, varying local pigments and short labels by instance."""
        p=self.p
        def apply(v):
            if isinstance(v,list):return [apply(item) for item in v]
            return aliases.get(v,v) if isinstance(v,str) else v
        with p.group('part'+str(len(p.ids)),x,y):
            sub=Score.__new__(Score)
            sub.__dict__={**self.__dict__,'refs':{},'pending':[],'scales':{},'extents':[],'tracks':{},
                          'paths':[],'prefix':self.prefix+key+'_',
                          'frames':{},'area':(study['w'],study['h'])}
            sub.local_module=study.get("module",self.local_module)
            rows=layers(study)
            if study.get('replace_under') and study.get('actor'):
                n=len(study['under'])
                with p.native_carrier():
                    sub.draw([[op,*apply(args)] for op,*args in rows[:n]])
                rows=rows[n:]
            sub.draw([[op,*apply(args)] for op,*args in rows])
            # A silhouette can own ports without adding a rectangular enclosure.
            bodies=study.get('bodies',{})
            for name,body in bodies.items():
                bx,by,bw,bh=body['at']
                sub.register(name,bx,by,bw,bh)
                marks=study.get('symbols',{}).get(body.get('use'),body.get('marks'))
                with p.group('body'+str(len(p.ids)),bx,by):
                    sub.draw(marks)
            sub.route()
            for step in study.get('transfers',[]):
                sub.transfer(study['owner'],step,bodies or None)
        for path in sub.paths:
            if sub.frames or self.frames:path['ports']=[key+'_'+port for port in path['ports']]
            self.paths.append(path)
        for name,b in sub.refs.items():
            self.register(key+'_'+name,b.x+x,b.y+y,b.w,b.h)
        for name,items in sub.tracks.items():
            self.tracks[key+'_'+name]=items
        for name,meta in sub.frames.items():
            self.frames[key+'_'+name]=meta
        self.register(key,x,y,study['w'],study['h'])

    def accent(self,tracks,signal,mode='shared',anchor=(.5,0),offset=(0,0)):
        """Place an authored symbol by identity, even after tracks change order."""
        from collections import Counter
        need(len(tracks)>=2 and len(set(tracks))==len(tracks),'Compare distinct tracks')
        groups=[self.tracks[k] for k in tracks]
        counts=Counter(k for row in groups for k in row)
        if mode in ('shared','unique'):
            matches=[(name,k) for name,row in zip(tracks,groups) for k in row
                     if (counts[k]>1)==(mode=='shared')]
        else:
            need(len(groups)==2 and mode in ('removed','introduced','retained'),
                 'Compare two ordered tracks for a change of state')
            i=int(mode!='removed')
            matches=[(tracks[i],k) for k in groups[i] if (k in groups[1-i])==(mode=='retained')]
        shape=self.glyphs[self.symbols[signal]['shape']]
        w,h=shape['w'],shape['h']
        for name,k in matches:
            ref=self.refs[name+'_'+k]
            x=ref.x+ref.w*anchor[0]+offset[0]-w/2
            y=ref.y+ref.h*anchor[1]+offset[1]-h/2
            self.draw([['symbol',name+'_'+k+'_'+signal,x,y,w,h,signal]])

    def draw(self,rows,studies=None):
        p=self.p
        c=self.color
        for j,row in enumerate(rows):
            try:
                op,*args=row
                if op=='pen':
                    if self.check_dividers:
                        dividers.collect(self.strokes,op,args,p.dx,p.dy)
                    # Local linework. The stroke is independent of the fill palette.
                    x,y,commands,ink,pt=args
                    if ink in ACADEMIC or ink in JADE_INKS:ink=c(ink)
                    elif self.academic:ink=self.remap.get(ink.upper(),ink)
                    need(re.fullmatch('#[0-9a-fA-F]{6}',ink) and 0<pt<=3,'Use a valid detail stroke')
                    with p.group('pen'+str(len(p.ids)),x,y):
                        p.path(commands,None,ink,pt)
                    continue
                if op=='scale':
                    from .figure_studio import scale
                    key,domain,extent=args
                    self.scales[key]=scale(domain,extent)
                    continue
                if self.scales:
                    def project(v):
                        if isinstance(v,list):return [project(i) for i in v]
                        if isinstance(v,str) and v.startswith('@') and ':' in v:
                            name,n=v[1:].split(':',1)
                            return self.scales[name](float(n))
                        return v
                    args=project(args)
                if self.check_dividers:
                    dividers.collect(self.strokes,op,args,p.dx,p.dy)
                if op=='variant':
                    module,branch,x,y=args
                    view=self.interiors[module]['variants'][branch]
                    # Inherit evidence only when the exact excerpt singles out a
                    # unique scientific operation. Never infer it from a name.
                    if view.get('transfers') and self.node_sources:
                        matches=[(node,k) for node,refs in self.node_sources.items()
                                 for k,quote in refs.items() if quote==view['source']]
                        if len(matches)==1:
                            node,k=matches[0]
                            view=dict(view,owner=view.get('owner',node),transfers=[
                                {'anchor':k,**step} for step in view['transfers']])
                    self.place(branch,dict(view,module=module),x,y,{})
                    self.operations.append(dict(name=branch,site=self.prefix+branch,
                        source=view['source'],at=[p.dx+x,p.dy+y,view['w'],view['h']]))
                elif op=='witness':
                    module,obj,field,state,x,y=args
                    record=self.interiors[module]['witnesses'][obj]
                    view=record['fields'][field][state]
                    need(all(m[0] in ('box','pen','path','t','dot','mark','stack','line')
                             for m in view['marks']), 'Use native marks for an evidenced field')
                    key=(module,obj,field)
                    trace=self.witnesses.setdefault(key,dict(module=module,object=obj,
                        field=field,question=record['question'],sites=[]))
                    trace['sites'].append(dict(state=state,at=[p.dx+x,p.dy+y,view['w'],view['h']],
                                               scope=self.prefix,source=view['source']))
                    with p.group('witness'+str(len(p.ids)),x,y):
                        self.draw(view['marks'])
                elif op=='state':
                    # Named pieces keep their exact local coordinates across views.
                    module,model,x,y,replace=args
                    pieces=self.interiors[module]['states'][model]
                    need(set(replace)<=set(pieces),'Replace only a named part of the source object')
                    marks=[m for name,base in pieces.items() for m in replace.get(name,base)]
                    need(all(m[0] in ('path','dot','box','t','line','mark') for m in marks),
                         'Use native scientific marks in a state')
                    with p.group('state'+str(len(p.ids)),x,y):
                        self.draw(marks)
                elif op=='use':
                    key,x,y,*opts=args
                    need(studies is not None and key in studies,'Choose a real object study')
                    self.used.append(key)
                    instance,aliases=(opts+ [key,{}][len(opts):])
                    self.place(instance,studies[key],x,y,aliases)
                elif op=='item':
                    key,design,x,y,aliases=args
                    motif=self.motifs[design]
                    self.operations.append(dict(name=design,site=self.prefix+key,
                        at=[p.dx+x,p.dy+y,motif['w'],motif['h']]))
                    need(all(mark[0]!='item' for mark in layers(motif)),'A motif must be a leaf')
                    self.place(key,motif,x,y,aliases)
                    self.detail('object',key,x,y,motif['w'],motif['h'])
                elif op=='interval':
                    self.interval(*args)
                elif op=='ruler':
                    self.ruler(*args)
                elif op=='appearance':
                    # No semantics travel with the raster. All ports, data,
                    # labels and state marks are drawn by the enclosing score.
                    key,x,y,w,h,under,*matte=args
                    # Keep the original coordinate system of a reusable native
                    # miniature when a tight caption changes its available slot.
                    native=under if isinstance(under,dict) else None
                    if native:under=native['marks']
                    need(under and all(m[0]=='path' or (m[0]=='line' and not m[3]) or
                         (m[0] in ('dot','box') and m[1]=='-') for m in under),
                         'Keep labels and relationships outside the replaceable appearance')
                    def draw_native():
                        if not native:return self.draw(under)
                        a,b=native['w'],native['h']
                        need(min(a,b,w,h)>0,'Use positive miniature dimensions')
                        scale=min(w/a,h/b)
                        with p.group('miniature'+str(len(p.ids))):
                            for layer in p.parents:
                                layer.set('transform',f'translate({(w-a*scale)/2} {(h-b*scale)/2}) scale({scale})')
                            self.draw(under)
                    with p.group('appearance'+str(len(p.ids)),x,y):
                        if key in self.assets:
                            with p.native_carrier():draw_native()
                            self.draw([['art','-',key,0,0,w,h,*matte]])
                        else:draw_native()
                elif op=='art':
                    name,key,x,y,w,h,*matte=args
                    need(key in self.assets,'Mount the concept material first: '+str(key))
                    recut=self.redraw.get(key)
                    if recut:
                        # The agent draws a new, editable silhouette from an inspected anonymous
                        # reference. No automatic trace, imported lettering or raster evidence.
                        with p.group('recut'+str(len(p.ids)),x,y):
                            for layer in p.parents[:2]:layer.set('data-concept',key)
                            need(all(m[0] in ('box','line','path','dot','mark') and
                                     (m[0]!='line' or not m[3]) for m in recut['marks']),
                                 'Keep type and directed relations in the scientific layer')
                            self.draw(recut['marks'])
                        u,v,a,b=x,y,w,h
                    else:
                        u,v,a,b=p.illustration(self.assets[key],x,y,w,h)
                    self.register(name,u,v,a,b)
                    # An anonymous inner card may be in front of its owning scope.
                    # Keep the matte local to this placement, not the reused master.
                    ground=None
                    if getattr(p,'icon_cutout',False):
                        ground=c(matte[0]) if matte else next((fill for X,Y,W,H,fill in reversed(self.grounds)
                            if X<=u+p.dx and Y<=v+p.dy and u+p.dx+a<=X+W and v+p.dy+b<=Y+H),None)
                    self.illustrations.append(dict(material=key,at=[u+p.dx,v+p.dy,a,b],
                         **({'ground':ground} if ground else {}),
                         **({'vector_from_concept':recut['feature']} if recut else {})))
                elif op=='strip':
                    self.strip(*args)
                elif op=='stream':
                    self.stream(*args)
                elif op=='flow':
                    self.flow(*args)
                elif op=='scope':
                    self.enclosure(*args)
                    key,x,y,w,h,style=args
                    if style.get('inside'):
                        # Children share the drawing's identity and route registry.
                        # Keep the parent fixed while editing its local coordinates.
                        self.place(key+'_in',dict(w=w,h=h,marks=style['inside'],
                                   owner=self.prefix+key,transfers=style.get('transfers',[]),
                                   module=style.get('module',self.local_module)),x,y,{})
                elif op=='key':
                    self.key(*args)
                elif op=='symbol':
                    name,x,y,w,h,signal,*badge=args
                    s=self.symbols[signal]
                    self.draw([['mark',name,x,y,s['shape'],w,h,s['ink'],*badge]])
                elif op=='track':
                    # Name each item, so deleting or reordering neighbours cannot change its identity.
                    name,x,y,kind,w,h,dx,dy,items=args
                    need(name not in self.tracks,'Duplicate track '+name)
                    self.tracks[name]=series={}
                    for i,item in enumerate(items):
                        if item is None:continue
                        key,col,*label=item
                        need(key not in series,'Use a distinct identity per occurrence')
                        series[key]=col
                        self.draw([['mark',name+'_'+key,x+i*dx,y+i*dy,kind,w,h,col,*label]])
                elif op=='accent':
                    self.accent(*args)
                elif op=='carry':
                    left,right,depart,arrive,*opts=args
                    before,after=self.tracks[left],self.tracks[right]
                    self.sources.setdefault(self.prefix+left,[]).append(self.prefix+right)
                    keep=[k for k in before if k in after]
                    self.transitions.append(dict(stages=[left,right],retained=keep,
                        removed=[k for k in before if k not in after],
                        introduced=[k for k in after if k not in before]))
                    for key in keep:
                        self.pending.append([left+'_'+key+'.'+depart,right+'_'+key+'.'+arrive,
                                             before[key],*opts])
                elif op=='t':
                    x,y,s,*o=args
                    o+= [9,'ink','r','s'][len(o):]
                    size,col,mode,align=o
                    if isinstance(s,dict) and 'label' in s:
                        module=s.get('module',self.local_module)
                        s={**self.interiors[module]['labels'][s['label']],**s,'module':module}
                    if isinstance(s,dict) and 'runs' in s:
                        p.typeset(s,size,'h' in mode,(x,y,c(col),dict(s='start',m='middle',e='end')[align]))
                        continue
                    if isinstance(s,dict):
                        s=self.caption(s,size,mode)
                    p.text(x,y,s,size,c(col),'b' in mode,dict(s='start',m='middle',e='end')[align],'h' in mode)
                elif op=='path':
                    d,fill,*o=args
                    o+=['-',.8][len(o):]
                    p.path(d,c(fill),c(o[0]),o[1])
                elif op=='line':
                    col,sw,tip,pts,*dash=args
                    need(not tip or not getattr(p,'method',False),'Assign a named dependency to this arrow')
                    p.line(pts,c(col),sw,tip,*dash)
                    if not self.in_glyph and pts:
                        xs,ys=zip(*pts)
                        self.detail('line',col,min(xs),min(ys),max(xs)-min(xs),max(ys)-min(ys))
                    if tip:
                        for u,v in (pts[0],pts[-1]):
                            self.detail('tip',col,u-6,v-6,12,12)
                elif op=='stack':
                    # The stated count is explicit, independent of the paper's topic.
                    name,x,y,w,h,dx,dy,count,face,side,top=args
                    need(min(w,h)>0 and dx>=0 and dy>=0 and isinstance(count,int) and count>0,
                         'Positive stack dimensions and layer count required')
                    self.register(name,x,y,w+dx*count,h+dy*count)
                    if self.academic is not None and self.academic.get('depth',True):
                        p.relief(x,y+dy*count,w,h,0,ACADEMIC['slate.core'])
                    for z in reversed(range(count)):
                        a,b=x+z*dx,y+(count-z)*dy
                        p.path(f'M{a} {b} l{dx} {-dy} h{w} l{-dx} {dy} Z',c(top),self.ink,.5)
                        p.path(f'M{a+w} {b} l{dx} {-dy} v{h} l{-dx} {dy} Z',c(side),self.ink,.5)
                        p.rect(a,b,w,h,c(face),self.ink,.55)
                elif op=='band':
                    role,*g=args
                    p.band(*g,fill=c(role))
                elif op=='link':
                    self.pending.append(args)
                elif op in ('box','frame','port'):
                    name,x,y,w,h,*o=args
                    self.register(name,x,y,w,h)
                    if op=='box':
                        o+=['-','-',.8,0][len(o):]
                        p.rect(x,y,w,h,c(o[0]),c(o[1]),o[2],o[3])
                        if getattr(p,'icon_cutout',False) and c(o[0]):
                            self.grounds.append((x+p.dx,y+p.dy,w,h,c(o[0])))
                        if name!='-':self.detail('box',name,x,y,w,h)
                        elif not self.in_glyph:self.detail('panel',name,x,y,w,h)
                    if op=='frame':
                        col,title=o
                        p.rect(x,y,w,h,None,c(col),.84,4)
                        tw=p.width(title,11,True,True)
                        p.rect(x+8,y-4,tw+9,9,'#ffffff')
                        p.text(x+12,y+3.5,title,11,c(col),True,serif=True)
                elif op=='dot':
                    name,x,y,r,col,*o=args
                    self.register(name,x-r,y-r,2*r,2*r)
                    p.dot(x,y,r,c(col),c(o[0]) if o else None,o[1] if len(o)>1 else .8)
                    if not self.in_glyph:self.detail('dot',name,x-r,y-r,2*r,2*r)
                elif op in ('mark','row'):
                    name,x,y,kind,w,h,*rest=args
                    if op=='mark':
                        col,*label=rest
                        slots=[[col,*label]]
                        dx=dy=0
                    else:
                        dx,dy,slots=rest
                    for i,values in enumerate(slots):
                        col,*label=values if isinstance(values,list) else [values]
                        u,v=x+i*dx,y+i*dy
                        key=name+str(i+1) if op=='row' and name!='-' else name
                        self.register(key,u,v,w,h)
                        self.detail('glyph',kind+' · '+key,u,v,w,h)
                        with p.group('m'+str(len(p.ids)),u,v):
                            self.glyph(kind,w,h,c(col),*label,site=op+':'+str(key))
                else:
                    raise ValueError('Unknown brush '+str(op))
            except (IndexError,KeyError,TypeError,ValueError,AttributeError) as e:
                raise ValueError('Mark '+str(j+1)+' '+str(row)[:100]+': '+str(e)) from e

    def caption(self,copy,size,mode):
        """Typeset author-approved alternatives, preserving quantities at a fixed point size."""
        if hasattr(self.p,'lettering'):
            size=self.p.lettering['title' if 'h' in mode else 'body']
        forms=copy['forms']
        need(forms and all(isinstance(s,str) and s.strip() for s in forms),'Supply label forms')
        tokens=lambda s:re.findall(r'[≤≥<>±=×%−+]|(?<!\w)-?\d+(?:[.,]\d+)*',s)
        for text in forms:
            if tokens(text)!=tokens(forms[0]):continue
            width=self.p.width(text,size,'b' in mode,'h' in mode)
            if width<=copy['width']:
                self.copy_edits.append(dict(original=forms[0],printed=text,pt=size,width=round(width,2)))
                return text
        raise ValueError('Widen label or provide a faithful shorter form: '+forms[0])

    def frame_crossings(self,points):
        """Index perpendicular crossings for inspection without erasing the frame."""
        for key,meta in self.frames.items():
            if self.legacy_frames and 'opening' not in meta:continue
            gap,ground,weight=meta.get('opening',(0,None,0))
            rect=self.refs[key]
            for (x,y),(u,v) in zip(points,points[1:]):
                if x!=u and y!=v:continue
                vertical=x==u
                a,b,lo,span=(y,v,rect.x,rect.w) if vertical else (x,u,rect.y,rect.h)
                along=x if vertical else y
                if min(along-lo,lo+span-along)<meta.get('cut',0)+gap/2:continue
                if meta.get('taper'):
                    t=(along-lo)/span
                    edges=[rect.port(side,t,meta['taper']).at()[int(vertical)]
                           for side in ('NS' if vertical else 'WE')]
                else:edges=(rect.y,rect.y+rect.h) if vertical else (rect.x,rect.x+rect.w)
                for edge in edges:
                    if min(a,b)<edge<max(a,b):
                        if self.legacy_frames:
                            pts=[(t,edge) if vertical else (edge,t) for t in (along-gap/2,along+gap/2)]
                            self.p.line(pts,ground,weight+.55)
                        i,j=(x,edge) if vertical else (edge,y)
                        self.detail('crossing',key,i-6,j-6,12,12)

    def route(self):
        for a,b,*o in self.pending:
            o+=['ink',1,4,None,None][len(o):]
            color,sw,tip,via,dash=o
            start,end=self.port(a),self.port(b)
            if via=='auto':
                try:via=self.automatic(a,b,tip)
                except ValueError as e:raise ValueError(f'{a} → {b}: {e}') from e
            if isinstance(via,dict):
                # Bend positions are relative to the ports, not the old canvas.
                x,y=start.at()
                u,v=end.at()
                axis,fraction=next(iter(via.items()))
                need(axis in ('x','y') and 0<=fraction<=1,'Use x or y and a fractional turn')
                mid=x+(u-x)*fraction if axis=='x' else y+(v-y)*fraction
                via=([(mid,y),(mid,v)] if axis=='x' else [(x,mid),(u,mid)])
                via=[pt for pt in via if pt not in ((x,y),(u,v))]
                if len(via)==2 and via[0]==via[1]:via=[]
            if via is not None or not self.legacy_frames:
                self.frame_crossings([start.at(),*(via or []),end.at()])
            self.p.connect(start,end,self.color(color),sw,tip,via,dash)
            self.paths.append(dict(ports=[a,b],ends=[[z.x+self.p.dx,z.y+self.p.dy] for z in (start,end)]))
            if (self.frames or self.refs) and via is not None:
                self.paths[-1]['bends']=[[x+self.p.dx,y+self.p.dy] for x,y in via]
        self.pending.clear()

    def export(self,path):
        self.route()
        result=self.p.export(path,216)
        result['outside']=[k for k,x,y,u,v in self.extents if min(x,y)<-.2 or u>self.p.w+.2 or v>self.p.h+.2]
        return result


def identity(obj):
    return hashlib.sha256(json.dumps(obj,sort_keys=True,ensure_ascii=False).encode()).hexdigest()


def _designs(data):
    drawings=data['figures']
    need(isinstance(drawings,dict) and 1<=len(drawings)<=8,'Name one to eight figures')
    for name in drawings:
        need(re.fullmatch('[a-zA-Z0-9_-]{1,60}',name),'Choose a short figure identifier')
    return drawings


def editable(desk,spec,study=False):
    """Expand a sparse edit over an immutable edition. Store a self-contained new source."""
    patch=spec if isinstance(spec,dict) else read(spec)
    draft=study and isinstance(patch,dict) and 'from_study' in patch
    if not draft and (not isinstance(patch,dict) or 'from' not in patch):
        return patch
    if draft:
        need('from' not in patch,'Select one parent study or edition')
        data=dict(study=patch['from_study'])
    else:
        key=patch['from']
        need(re.fullmatch('[0-9a-f]{16}',key),'Choose an edition to edit')
        base=read(desk/'editions'/key/'edition.json')
        data=base['source']
        need(identity(data)[:16]==key and base['paper']==book(desk)['source'],'Unrelated edition')
    if study:
        key=data['study']
        need(re.fullmatch('[0-9a-f]{16}',key),'Invalid study reference')
        saved=read(desk/'studies'/key/'source.json')
        data=saved['data']
        need(identity(data)[:16]==key and saved['paper']==book(desk)['source'],'Unrelated studies')
        if 'academic' in patch:data['academic']=patch['academic']
        if 'hybrid_palette' in patch:data['hybrid_palette']=patch['hybrid_palette']
        data['palette'].update(patch.get('palette',{}))
        for field in ('details','motifs','finishes','glyphs','redraw'):
            for key,value in patch.get(field,{}).items():
                if value is None:
                    data[field].pop(key)
                    if field=='details':data.get('detail_hashes',{}).pop(key,None)
                else:data.setdefault(field,{})[key]=value
        for field in ('ports','lettering'):
            if field in patch:data.setdefault(field,{}).update(patch[field])
        for field in ('layout','logic','publication','modules'):
            for name,delta in patch.get(field,{}).items():
                need(name in data['figures'],'Unknown figure '+name)
                target=data.setdefault(field,{}).setdefault(name,{})
                for attr,value in delta.items():
                    if field=='logic' and attr=='facts':
                        facts=target.setdefault('facts',{})
                        for fact,relation in value.items():
                            if relation is None:del facts[fact]
                            else:facts[fact]=relation
                    else:target[attr]=value
    elif 'study' in patch:
        data['study']=patch['study']
    for name,edits in patch.get('figures',{}).items():
        need(name in data['figures'],'Edit an existing figure')
        if study:
            for part,delta in edits.items():
                # Marks are an ordered drawing. Changing them does not discard the actor,
                # its viewing window, or the underpainting. An explicit null retires it.
                obj=data['figures'][name].setdefault(part,{})
                # Address paint only. Never replace the coordinates or the rest of a scope.
                if 'reink' in delta:
                    delta=dict(delta)
                    for change in delta.pop('reink'):
                        row=obj
                        for item in change['at']:row=row[item]
                        slots={'box':{'fill':6,'stroke':7},'dot':{'fill':5,'stroke':6},
                               'pen':{'stroke':4},'t':{'fill':5},'path':{'fill':2,'stroke':3}}
                        for role,col in change['paint'].items():
                            j=slots[row[0]][role]
                            need(j<len(row),'Recolour only a present paint channel')
                            row[j]=col
                obj.update({k:v for k,v in delta.items() if k!='wording'})
                # Address existing labels simultaneously, before typesetting and without
                # requiring the author to reissue unchanged geometry or the illustration.
                wording=delta.get('wording',{})
                if wording:
                    matches={k:[] for k in wording}
                    for row in layers(obj):
                        if row[0]!='t':continue
                        key=row[3] if isinstance(row[3],str) else row[3].get('label') or row[3].get('forms',[None])[0]
                        if key in matches:matches[key].append(row)
                    for key,found in matches.items():
                        need(len(found)==1,'Choose a unique label in '+part+': '+key)
                        found[0][3]=wording[key]
        else:
            data['figures'][name].update(edits)
    return data


def layers(part):
    """An illustrated object can carry arbitrary data, geometry and named ports in its own coordinates."""
    if not part.get('actor'):
        return [*part.get('under',[]),*part.get('marks',[])]
    window=part.get('window',[0,0,part['w'],part['h']])
    return [*part.get('under',[]),['art','face',part['actor'],*window],*part.get('marks',[])]


def arrange(node,parts):
    """Intrinsic sizing. The author supplies the composition tree and every relation."""
    if isinstance(node,str):
        part=parts[node]
        return part['w'],part['h'],[['use',node,0,0]]
    axis=node.get('axis','x')
    need(axis in ('x','y') and node['items'],'Use a row or column of studies')
    i=int(axis=='y')
    items=[arrange(it,parts) for it in node['items']]
    gap=node.get('gap',12)
    pad=node.get('pad',0)
    cross=max(it[1-i] for it in items)
    alignment={'start':0,'center':.5,'end':1}[node.get('align','center')]
    primary=pad
    marks=[]
    for item in items:
        shift=[primary,pad+(cross-item[1-i])*alignment]
        for op,name,x,y,*args in item[2]:
            marks.append([op,name,x+shift[i],y+shift[1-i],*args])
        primary+=item[i]+gap
    extent=[primary-gap+pad,cross+2*pad]
    w,h=extent[i],extent[1-i]
    if 'scope' in node:
        frame=node['scope']
        dy=frame.get('header',frame.get('pt',10)+3 if frame.get('title') else 0)
        h+=dy
        for row in marks:row[3]+=dy
        marks.insert(0,['scope',frame['id'],0,0,w,h,frame])
    return w,h,marks


def spread_lock(layout, width, height, sizes, minimum, body):
    """Validate the actual composed canvas and its size across both text columns."""
    from math import isfinite
    need(all(isinstance(x,(int,float)) and not isinstance(x,bool) and isfinite(x) and x>0
             for x in (width,height,layout.get('width_pt'))), 'Invalid spread dimensions')
    need(abs(width*9-height*16)<.001, 'Double-column methods require 16:9. Reflow the marks without stretching.')
    scale=layout['width_pt']/width
    need(sizes and min(sizes)*scale>=minimum-.001 and max(sizes)*scale<body,
         'Recompose labels for the full text width')
    return dict(aspect=[16,9],mode='spread',width_pt=layout['width_pt'],
                height_pt=layout['width_pt']*9/16,scale=scale)


def spread(data):
    plates={}
    for key,layout in data['layout'].items():
        width,height,marks=arrange(layout,data['figures'][key])
        plates[key]=dict(w=width,h=height,marks=[*layout.get('under',[]),*marks,*layout.get('over',[])])
    return plates


def excerpt(desk,pages,source,what):
    def norm(s):
        return re.sub(r'[\s\u00ad-]+','',clean(s)).casefold()
    page,quote=source
    page=str(int(page))
    if page not in pages:
        pages[page]=norm((desk/f'p{page}.txt').read_text(encoding='utf8'))
    need(norm(quote) and norm(quote) in pages[page],f'{what}: missing excerpt on p{page}')
    return page,quote


def compose(desk,data,name,scene,settings,assets,*,legacy_frames=False):
    """Compile one source-backed drawing for both the proof and the final print."""
    score=Score(settings['style'],plate_palette(data),scene['w'],scene['h'],assets)
    score.legacy_frames=legacy_frames
    graph=data.get('logic',{}).get(name,{})
    score.studio(data,name)
    score.draw(scene['marks'],data['figures'][name])
    if score.p.method:
        need(not score.pending and not score.paths,'Author the transfer in the mechanism, then assign its ports')
        need(set(data.get('method',{}).get('nodes',{}).values())<=score.frames.keys(),'Every method node needs a visible scope')
    facts=[]
    arcs=[]
    routes={}
    inherited={}
    pages={}
    for key,entry in graph.get('facts',{}).items():
        page,quote=excerpt(desk,pages,entry['source'],name+'/'+key)
        item=dict(id=key,page=page,quote=quote,meaning=entry['meaning'])
        if 'at' in entry:
            need(entry['at'] in score.refs,'Unknown visible object '+entry['at'])
            item['at']=entry['at']
        else:
            a,b=entry['from'],entry['to']
            if 'signal' in entry:
                item['signal']=entry['signal']
                entry={**entry,**score.symbols[entry['signal']]}
            ends=[port.split('.')[0] for port in (a,b)]
            route='auto' if all(k in score.frames for k in ends) else None
            if 'carry' in entry:
                inherited[key]=entry['carry']
                item['carry']=entry['carry']
            else:
                if score.academic is not None and key in score.academic.get('auxiliary',[]):
                    entry=dict(entry,dash='2.5 1.8',ink='print.line')
                routes[key]=[len(score.paths)+len(score.pending)]
                score.draw([['link',a,b,entry.get('ink','ink'),entry.get('weight',1),
                             entry.get('tip',4),entry.get('via',route),entry.get('dash')]])
            item.update(ports=[a,b])
            arcs.append((a.split('.')[0],b.split('.')[0],key))
        facts.append(item)
    score.route()
    # A bundle of actual item transfers already IS the connection between its two frames.
    # Index those strokes rather than superimposing a second summary arrow.
    for k,(left,right) in inherited.items():
        pairs={(left+'_'+n,right+'_'+n) for n in score.tracks[left] if n in score.tracks[right]}
        routes[k]=[i for i,row in enumerate(score.paths)
                   if tuple(p.split('.')[0] for p in row['ports']) in pairs]
        need(routes[k],'No shared item is carried for '+k)
    # Walk in both directions. Loops and merging paths need no special layout.
    origins=set(graph.get('inputs',[]))
    exits=set(graph.get('outputs',[]))
    need((origins|exits)<=score.refs.keys(),'Unknown input or output object')
    def reach(seeds,back=False):
        result=set(seeds)
        pending=list(seeds)
        while pending:
            node=pending.pop()
            for u,v,_ in arcs:
                if back:u,v=v,u
                if node==u and v not in result:
                    result.add(v)
                    pending.append(v)
        return result
    forward=reach(origins)
    backward=reach(exits,True)
    live={node for u,v,_ in arcs for node in (u,v)}
    dimensions=score.p.labels
    roles=dict(
        researcher=dict(sources=facts,scope='excerpt located, meaning needs independent reading'),
        reviewer=dict(inputs=sorted(origins),outputs=sorted(exits),unreachable=sorted(exits-forward),
                      dead_ends=sorted((live|origins)-backward),
                      off_path=[k for u,v,k in arcs if u not in forward or v not in backward],
                      independent=False),
        artist=dict(objects=score.used,art=score.illustrations,connections=score.paths,
                    transitions=score.transitions,
                    print_pt=[score.p.w,score.p.h]),
        copyeditor=dict(labels=len(dimensions),edits=score.copy_edits,
                        longest=sorted((s for s,_,_ in dimensions),key=len,reverse=True)[:3],
                        smallest_pt=min((z[1] for z in dimensions),default=None)))
    if score.check_dividers:
        roles['reviewer']['dividers']=dividers.audit(score.strokes,graph.get('facts',{}),score.refs)
    if score.p.readings:
        roles['copyeditor']['readings']=score.p.readings
        for item in score.p.readings:
            if item.get('thread'):
                if item.get('source'):excerpt(desk,pages,item['source'],item['thread'])
                roles['reviewer'].setdefault('threads',{}).setdefault(item['thread'],[]).append(item)
    if score.witnesses:
        roles['reviewer']['witnesses']=list(score.witnesses.values())
        for trace in score.witnesses.values():
            for site in trace['sites']:
                excerpt(desk,pages,site['source'],trace['field'])
    if score.local_steps:
        for step in score.local_steps:
            excerpt(desk,pages,step['source'],step['owner'])
        roles['reviewer']['local_steps']=score.local_steps
    if score.measurements:roles['researcher']['intervals']=score.measurements
    if 'print_profile' in data:roles['artist']['press']=data['print_profile']
    if score.academic is not None:
        roles['artist']['press']=dict(style=score.academic.get('profile','Clean Academic Diagram'),palette=score.swatches,plan=score.academic)
    if score.imprint is not None:roles['artist']['imprint']=score.imprint
    if score.miniatures:
        from collections import Counter
        appearances=Counter(score.glyph_runs)
        placed=Counter(x['material'] for x in score.illustrations)
        roles['artist']['miniatures']={k:dict(plan,uses=appearances[k],mounted=placed[k])
            for k,plan in score.miniatures.items() if appearances[k]}
        for k,plan in roles['artist']['miniatures'].items():
            if plan.get('part'):
                from .concept_art import fit_miniature
                if k in assets and plan['part']==assets[k].get('component'):
                    plan['fit']=fit_miniature(plan,assets[k])
                    plan['reason']=plan['fit']['reason']
                else:plan['reason']='native without master'
    if name in data.get('modules',{}):
        roles['artist']['modules']=data['modules'][name]
    if name in data.get('precedents',{}):
        roles['artist']['precedents']=data['precedents'][name]
    if score.frames or score.symbols:
        parents=score.hierarchy()
        roles['artist'].update(scopes={k:dict(v,parent=parents[k],bounds=list(vars(score.refs[k]).values()))
                                       for k,v in score.frames.items()},
                               legend=score.legends)
        if score.relief:
            from .relief import audit
            roles['artist']['relief']=audit(roles['artist']['scopes'],score.ink)
        if data.get('geometry_anchor'):
            roles['artist']['anchor']=data['geometry_anchor']
        roles['artist']['objects_in_use']=[]
        for item in score.illustrations:
            x,y,w,h=item['at']
            r=[(b.w*b.h,k) for k in score.frames for b in [score.refs[k]]
               if b.x<=x+.01 and b.y<=y+.01 and b.x+b.w>=x+w-.01 and b.y+b.h>=y+h-.01]
            tag=item['material']
            roles['artist']['objects_in_use'].append(dict(material=tag,
                in_frame=min(r)[1] if r else None,print_pt=[round(w,2),round(h,2)],
                purpose=data.get('bindings',{}).get(tag)))
        # Resolve each placement independently: one glyph may sit on several inks.
        if score.academic and (score.p.icon_cutout or (score.academic.get('opaque_print') and not score.academic.get('depth', True))):
            score.p.print_mounts=[
                (site['material'],image.get('ground') or score.frames.get(site['in_frame'],{}).get('fill') or '#FFFFFF')
                for image,site in zip(score.illustrations,roles['artist']['objects_in_use'])
                if 'vector_from_concept' not in image and not getattr(score.p,'hybrid_palette',None)]
        # Each fork is read from the same origin. Re-entry closes an existing loop.
        from collections import deque
        queue=deque(graph.get('inputs',[]))
        visited=set(queue)
        walk=[]
        while queue:
            origin=queue.popleft()
            for u,v,k in arcs:
                if u!=origin:continue
                walk.append(dict(step=k,start=u,end=v,owner=parents.get(v),connections=routes[k],
                                 framed=v in score.frames,revisit=v in visited))
                if v not in visited:
                    visited.add(v)
                    queue.append(v)
        roles['reviewer']['walk']=walk
    checked = score.p.method and data.get('method_quality_version') == 1
    if 'type_height' in settings['layout']:
        from .composition import print_choices
        options=dict(data.get('publication',{}).get(name) or {})
        if data.get('method',{}).get('slot_pt'):
            options['slot_pt']=data['method']['slot_pt']
        if checked:
            options['largest_pt']=max((pt for _,pt,_ in dimensions),default=None)
        if settings['style'].get('venue')=='acl':
            options.setdefault('minimum_pt',settings['style']['figure_body_pt'])
            roles['copyeditor']['text_basis']=settings['style']['text_basis']
        roles['copyeditor']['fit']=print_choices(settings['layout'],[score.p.w,score.p.h],
              roles['copyeditor']['smallest_pt'],settings['style']['body_pt'] or 10,options)
    if checked:
        from .method_quality import inspect_method
        roles['method_quality']=inspect_method(graph,roles,dimensions,settings['style']['body_pt'],
                                               data.get('method',{}).get('slot_pt') or
                                               (data.get('publication',{}).get(name) or {}).get('slot_pt'))
    if checked and data.get('visual_plan_version') == 1:
        from .method_quality import representation_audit
        plans, gaps = representation_audit(roles['artist'].get('modules'), roles['artist'])
        roles['method_quality']['visual_plans'] = plans
        roles['method_quality']['gaps'].extend(gaps)
        if data.get('frame_review_version') == 1:
            from .method_quality import frame_audit
            frames, issues = frame_audit(graph, roles['artist'], roles['reviewer'], dimensions)
            if data.get('primitive_version'):
                from .method_quality import primitive_gaps, stage_card_gaps
                plan=(score.academic or {})
                issues.extend(stage_card_gaps(roles['artist'].get('scopes',{}),
                                              plan.get('groups',[]),graph.get('atomic_reason')))
                mapping=graph.get('primitive_map')
                if data.get('hybrid_version') and mapping:
                    from .hybrid import route_frames
                    hybrid_routes,missing=route_frames(mapping,{a['material'] for a in score.illustrations})
                    roles['method_quality']['hybrid_routes']=hybrid_routes
                    issues.extend(missing)
                issues.extend(primitive_gaps(mapping,frames))
                roles['method_quality']['primitive_map']=mapping
            roles['method_quality']['frames'] = frames
            roles['method_quality']['gaps'].extend(issues)
    if score.card_depth==2 and score.frames:
        from .route_audit import report
        issues=report(score,roles,routes,data.get('task_prompt_sha256',{}).get(name))
        roles['reviewer']['routing']['issues']=issues
        if 'method_quality' in roles:
            roles['method_quality']['gaps'].extend(issues)
    if score.p.method:
        label_routes(score)
        need(not any(roles['reviewer'][k] for k in ('unreachable','dead_ends','off_path')),
             'A dependency is disconnected from the reader path')
    return score,roles


def detail_proof(path,score):
    """Show every instance in context, including both ends of each live connection."""
    from html import escape
    from xml.etree import ElementTree as ET
    rows=list(score.details)
    for key in score.frames:
        rows.append(('frame',key,list(vars(score.refs[key]).values())))
    for item in score.illustrations:rows.append(('art',item['material'],item['at']))
    for edge in score.paths+score.local_steps:
        for name,(x,y) in zip(edge['ports'],edge['ends']):
            rows.append(('port',name,[x-6,y-6,12,12]))
        for x,y in edge.get('bends',[]):
            rows.append(('turn',' → '.join(edge['ports']),[x-5,y-5,10,10]))
    if not rows:return
    w,h=score.area
    # Reuse the trusted in-memory outline, including path lettering. A magnified
    # print PNG makes fine line joins and small glyphs look artificially blurry.
    outline=''.join(ET.tostring(el,encoding='unicode') for el in score.p.layers[1])
    body=['''<!doctype html><meta charset=utf-8><meta name=viewport content="width=device-width">
<title>Print details</title><style>
body{font:15px system-ui;color:#193342;margin:auto;padding:1em;max-width:1140px}
nav{position:sticky;top:0;background:white;z-index:2;padding:.6em 0}
button{font:inherit;border:1px solid #b1c2c8;border-radius:4px;padding:.35em .6em;background:white}
button:focus{background:#def0ec} main{display:grid;grid-template-columns:repeat(auto-fill,minmax(min(100%,256px),1fr));gap:14px}
figure{margin:0;border:1px solid #d0d9dc;padding:.5em;overflow-wrap:anywhere}
figure svg{width:100%;height:180px} body>svg{max-width:100%}
figure{content-visibility:auto;contain-intrinsic-size:auto 214px;scroll-margin-top:6em}
figure:target{border-color:#127463} .mono svg{filter:grayscale(1)}
figcaption{font-size:.9em;padding-top:.4em}
</style>''',f'<svg width="{w}pt" viewBox="0 0 {w} {h}"><g id="im">{outline}</g></svg>',
        '<nav><button id="gray">Grayscale</button> <button data-filter="">All</button> ']
    for kind in sorted({r[0] for r in rows}):
        body.append(f'<button data-filter="{kind}">{kind} · {sum(r[0]==kind for r in rows)}</button> ')
    body.append('</nav><main>')
    for i,(kind,name,(x,y,a,b)) in enumerate(rows,1):
        pad=max(5,min(a,b)*.12)
        view=f'{x-pad} {y-pad} {a+2*pad} {b+2*pad}'
        body.append(f'<figure id="d{i}" data-kind="{kind}"><svg viewBox="{view}"><use href="#im"/></svg>'
                    f'<figcaption>{i} · {kind} · {escape(str(name))}</figcaption></figure>')
    body.append('''</main><script>
document.querySelector('#gray').onclick=()=>document.body.classList.toggle('mono')
document.querySelectorAll('[data-filter]').forEach(b=>b.onclick=()=>{
const k=b.dataset.filter
document.querySelectorAll('figure').forEach(f=>f.hidden=!!k&&f.dataset.kind!==k)
document.querySelector('nav').scrollIntoView()})
</script>''')
    path.with_suffix('.details.html').write_text(''.join(body),encoding='utf8')


def focus_proof(path,roles):
    """Reveal an edge at a time on the actual print. Never give this author view to blind readers."""
    walk=roles['reviewer'].get('walk')
    if not walk:return
    import base64
    art=roles['artist']
    labels={item['id']:item['meaning'] for item in roles['researcher']['sources']}
    rows=[]
    # Show the actual printed evidence together. Do not invent a flow edge between
    # alternatives or disjoint examples that answer the same question.
    for trace in roles['reviewer'].get('witnesses',[]):
        sites=trace['sites']
        rows.append([trace['question']+' / '+trace['field'],[s['at'] for s in sites],[]])
    for question,items in roles['reviewer'].get('threads',{}).items():
        boxes=[]
        for item in items:
            x,y,u,v=item['bounds']
            boxes.append([x-3,y-2,u-x+6,v-y+4])
        rows.append([question,boxes,[]])
    inside={}
    for trace in roles['reviewer'].get('local_steps',[]):
        a,b=trace['ends']
        scopes=trace.get('objects') or [art['scopes'][port.split('.')[0]]['bounds'] for port in trace['ports']]
        inside.setdefault(trace['owner'],[]).append(
            [trace['action'],scopes,[[a,*trace.get('bends',[]),b]]])
    for step in walk:
        rows.extend(inside.pop(step['start'],[]))
        lines=[]
        for idx in step['connections']:
            route=art['connections'][idx]
            a,b=route['ends']
            lines.append([a,*route.get('bends',[]),b])
        frames=[art['scopes'][k]['bounds'] for k in (step['start'],step['end']) if k in art['scopes']]
        text=labels[step['step']]
        for part in art.get('modules',{}).values():
            if part.get('device') and any(edge['id']==step['step']
                    for edges in part.get('ports',{}).values() for edge in edges):
                text+='  ·  '+part['device']
        rows.append([text,frames,lines])
        rows.extend(inside.pop(step['end'],[]))
    for local in inside.values():rows.extend(local)
    pixels=base64.b64encode(path.with_suffix('.png').read_bytes()).decode()
    w,h=art['print_pt']
    content="""<!DOCTYPE html><meta charset=utf-8><meta name=viewport content="width=device-width">
<title>Reading proof</title><style>
body{max-width:970px;margin:16px auto;padding:0 14px;color:#182f41;font:16px/1.35 system-ui}
header{display:flex;align-items:center;gap:8px}button{font:inherit;background:#edf2f2;color:inherit;
border:1px solid #abc3c8;border-radius:6px;padding:5px 13px;cursor:pointer}
svg{width:100%;max-height:78vh}output{font-variant-numeric:tabular-nums}p{min-height:2.7em}
</style><header><button id="prev">←</button><output></output><button id="next">→</button>
<button id="all">Overview</button></header><p></p><svg viewBox="0 0 WIDTH HEIGHT">
<image height="HEIGHT" width="WIDTH" href="data:image/png;base64,PIXELS"/>
<defs><mask id="light"><rect width="100%" height="100%" fill="white"/><g id="clear"/></mask></defs>
<rect width="100%" height="100%" fill="white" fill-opacity=".85" mask="url(#light)"/></svg>
<script>const rows=ROWS,sel=x=>document.querySelector(x);let index=0;
function show(i){index=(i+rows.length+1)%(rows.length+1);const [label,frames,line]=rows[index-1]||['',[],[]];
sel('output').value=index+' / '+rows.length;sel('p').textContent=label;
const layer=sel('#clear');layer.replaceChildren();
function draw(tag,attrs){const e=document.createElementNS('http://www.w3.org/2000/svg',tag);
for(const [key,value] of Object.entries(attrs))e.setAttribute(key,value);layer.append(e)}
if(!index)draw('rect',{width:'100%',height:'100%'});
for(const [x,y,w,h] of frames)draw('rect',{x:x-1,y:y-1,width:w+2,height:h+2});
for(const pts of line)draw('polyline',{points:pts.join(' '),fill:'none',stroke:'black','stroke-width':9});}
sel('#next').onclick=()=>show(index+1);sel('#prev').onclick=()=>show(index-1);
sel('#all').onclick=()=>show(0);
document.onkeydown=e=>{if(e.key==='ArrowRight')show(index+1);if(e.key==='ArrowLeft')show(index-1)};show(0)</script>"""
    path.with_suffix('.walk.html').write_text(content.replace('WIDTH',str(w)).replace('HEIGHT',str(h))
        .replace('ROWS',json.dumps(rows).replace('<','\\u003c')).replace('PIXELS',pixels),encoding='utf8')


def artwork_scope(score,box):
    """Smallest enclosing operation, including nested motifs and panel headings."""
    x,y,w,h=box
    choices=[(b.w*b.h,k) for k in score.frames for b in [score.refs[k]]
             if b.x<=x+.05 and b.y<=y+.05 and b.x+b.w>=x+w-.05 and b.y+b.h>=y+h-.05]
    return min(choices)[1] if choices else 'page'


def plan_page_art(desk,data,settings,assets,patch):
    """Find carriers in actual page uses, even outside commissioned objects."""
    from .concept_art import miniature_plan,component
    shapes={k for k,g in data.get('glyphs',{}).items() if g.get('surface')}
    if not shapes:return False
    refs,owners,spaces={},{},{}
    pages=spread(data) if data.get('layout') else {}
    for name,parts in data['figures'].items():
        scenes={'layout':pages[name]} if name in pages else parts
        for group,scene in scenes.items():
            q=Score(settings['style'],plate_palette(data),scene['w'],scene['h'],assets)
            q.studio(data,name)
            q.draw(layers(scene),parts)
            for site in q.sites:
                key=site['family']
                if key not in shapes or key in owners:continue
                refs[key]=dict(part=name,node=artwork_scope(q,site['at']),
                               action='Shared visual carrier in '+group)
                owners[key]=[key]
            for k,boxes in q.letter_spaces.items():spaces.setdefault(k,[]).extend(boxes)
    plans=data.get('miniatures',{})
    fresh={k:v for k,v in owners.items() if k not in plans and k not in data.get('details',{})}
    if fresh:
        # Late discoveries still belong to the same art direction. Inherit only
        # visual choices, never the manuscript, evidence notes or layout.
        style={}
        if (desk/'direction.json').is_file():
            original=read(desk/'direction.json')
            style={k:original[k] for k in ('medium','inks') if k in original}
            style['palette']={**original.get('palette',{}),**data.get('palette',{})}
        brief={**style,**data,'objects':refs}
        if 'palette' in style:brief['palette']=style['palette']
        if 'imprint' in brief.get('press',{}):
            from .editorial_color import imprint_plan
            imprint_plan(desk,brief)
        plans.update(miniature_plan(desk,brief,fresh,spaces))
        data['miniatures']=plans
    changed=False
    for k,plan in plans.items():
        if k not in owners or not plan.get('part'):continue
        if k in assets:assets[k].pop('mini_fit',None)
        if spaces.get(k):
            plan['letter_space']=[round(f(v),4) for f,v in
                                  zip((min,min,max,max),zip(*spaces[k]))]
        else:plan.pop('letter_space',None)
        if k in patch.get('details',{}):
            plan['withdrawn']=patch['details'][k] is None
        if k not in assets and not plan.get('withdrawn') and (component(
                desk,plan['part'])/'art/index.json').exists():
            data.setdefault('details',{})[k]=plan['part']
            changed=True
    return changed


def illustration_plan(desk,data,views,summary,prompts):
    """Locate important operations from actual endpoints, independent of subject or layout."""
    from collections import Counter
    objects={v['study_object']:k for k,v in data.get('glyphs',{}).items() if v.get('study_object')}
    choices=[]
    for fig,(score,_) in views.items():
        arrivals,departures=Counter(),Counter()
        for path in score.paths:
            src,dst=[p.partition('.')[0] for p in path['ports']]
            departures[src]+=1
            arrivals[dst]+=1
        for obj in score.operations:
            if "source" in obj:continue  # A sourced mechanism is native. Its nested actors are recorded separately.
            owner=artwork_scope(score,obj['at'])
            name=obj['name']
            art=objects.get(name)
            motif=data['motifs'][name]
            if motif.get('role','carrier')!='carrier' or motif.get('native_only') or not motif.get('allow_generation',True):continue
            status=summary.get(art,{}).get('route','explore')
            if motif.get('actor'):status='on sheet'
            choices.append(dict(figure=fig,object=name,scope=owner,at=obj['at'],
                                incoming=arrivals[owner],outgoing=departures[owner],
                                route=status,material=art))
    # Surface an interaction before a freestanding decoration. Order is a
    # starting point for the author, never permission to send local text.
    choices.sort(key=lambda z:(not(z['incoming'] and z['outgoing']),
                               -z['incoming']-z['outgoing'],-z['at'][2]*z['at'][3]))
    from .concept_art import host_requests
    return choices,host_requests(desk,prompts,[s['material'] for s in choices if s['material']])


def compare_illustrations(target,views,families,summary,data):
    """Matched contextual crops. Preserve neighboring ink, labels, scale and ports."""
    import fitz
    from contextlib import ExitStack
    from .scientific_typesetting import font_path
    rows=[]
    for tag,items in families.items():
        if summary[tag]['route']!='mounted':continue
        # One view per ink state in the body, before secondary examples in keys.
        seen=set()
        for s in sorted(items,key=lambda r:r['site'].startswith('key:')):
            state=s['figure'],s['ink']
            if state in seen:continue
            seen.add(state)
            rows.append((tag,s))
    if not rows:return {}
    with ExitStack() as stack:
        book=stack.enter_context(fitz.open())
        sources={}
        for i,(tag,s) in enumerate(rows):
            name=s['figure']
            score,path=views[name]
            if name not in sources:
                tags={k for k,r in rows if r['figure']==name}
                with fitz.open(stream=score.p.withdrawn(tags),filetype='svg') as doc:
                    native=stack.enter_context(fitz.open(stream=doc.convert_to_pdf(),filetype='pdf'))
                sources[name]=native,stack.enter_context(fitz.open(path.with_suffix('.pdf')))
            if i%6==0:
                page=book.new_page(width=504,height=34+88*min(6,len(rows)-i))
                for x,label in [(9,'Object'),(121,'Native'),(313,'Illustrated')]:
                    page.insert_text((x,18),label,fontname='Label',
                        fontfile=str(font_path('SourceSans3-Bold')),fontsize=10,color=(.08,.25,.3))
            y=26+88*(i%6)
            page.draw_line((8,y),(496,y),width=.5,color=(.82,.84,.85))
            display=data['glyphs'][tag].get('study_object',tag)
            page.insert_text((9,y+32),display[:21],fontname='Label',fontsize=8)
            page.insert_text((9,y+46),s['scope'][:23],fontname='Label',fontsize=7)
            x,t,w,h=s['at']
            pad=max(4,min(w,h)*.19)
            clip=fitz.Rect(x-pad,t-pad,x+w+pad,t+h+pad)&sources[name][1][0].rect
            if clip.is_empty:continue
            for left,doc in zip((116,308),sources[name]):
                page.show_pdf_page(fitz.Rect(left,y+4,left+180,y+84),doc,0,clip=clip)
        book.save(target/'trials.pdf',garbage=3,deflate=True)
        book[0].get_pixmap(matrix=fitz.Matrix(2,2)).save(target/'trials.png')
    return dict(comparison=str(target/'trials.pdf'))


def art_overview(desk,target,data,views):
    """One cross-figure view of the actual marks. No author-supplied hit list."""
    import fitz
    from collections import Counter
    from .concept_art import component
    from .scientific_typesetting import font_path
    families,other,stats={},{},{}
    for name,(q,path) in views.items():
        seen={}
        for k in q.sources:
            for identity in q.tracks[k]:seen.setdefault(identity,[]).append(k)
        stats[name]=dict(frames=list(q.frames),labels=len(q.p.labels),links=len(q.paths),
                         changes=q.transitions,legend=q.legends,tracks=q.tracks,
                         carried_to=q.sources,repeated_in={k:v for k,v in seen.items() if len(v)>1})
        for s in q.sites:
            groups=families.setdefault(s['family'],[])
            groups.append(dict(s,figure=name,scope=artwork_scope(q,s['at'])))
        def add(role,key,b):
            other.setdefault(role,[]).append(dict(figure=name,scope=artwork_scope(q,b),
                                                 site=key,at=b))
        for kind,k,b in q.details+q.primitives:
            if kind!='glyph':add(kind,k,b)
        for label,pt,(x,y,u,v) in sorted(q.p.labels,key=lambda entry:entry[1]):
            add('lettering',str(label),[x,y,u-x,v-y])
            other['lettering'][-1]['pt']=pt
        for e in q.paths:
            for port,(x,y) in zip(e['ports'],e['ends']):add('port',port,[x-5,y-5,10,10])
        for k in q.frames:
            r=q.refs[k]
            add('frame',k,[r.x,r.y,r.w,r.h])
        for a in q.illustrations:add('material',a['material'],a['at'])
        # The PDF also contains text converted to outlines. Index the known
        # bounds once, so a word does not show up as a row of unrelated icons.
        masks={}
        def cover(x,y,u,v):
            for i in range(int((x-.6)//16),int((u+.6)//16)+1):
                for j in range(int((y-.6)//16),int((v+.6)//16)+1):
                    masks.setdefault((i,j),[]).append((x-.6,y-.6,u+.6,v+.6))
        for _,_,box in q.p.labels:cover(*box)
        for s in q.sites:
            x,y,w,h=s['at']
            cover(x,y,x+w,y+h)
        # Include freehand silhouettes and data bands with no named object.
        with fitz.open(path.with_suffix('.pdf')) as doc:
            for drawing in doc[0].get_cdrawings():
                rect=fitz.Rect(drawing['rect'])
                if max(rect.width,rect.height)<1 or rect.is_infinite:continue
                if len(drawing['items'])==1 and drawing['items'][0][0] in ('l','re'):continue
                cell=(int(rect.x0//16),int(rect.y0//16))
                if any(x<=rect.x0 and y<=rect.y0 and rect.x1<=u and rect.y1<=v
                       for x,y,u,v in masks.get(cell,())):continue
                add('contour',drawing['type'],[round(z,3) for z in (rect.x0,rect.y0,rect.width,rect.height)])
    def rank(k):
        rows=families[k]
        return -len({(s['figure'],s['scope']) for s in rows}),-len(rows),k
    families=dict(sorted(families.items(),key=lambda a:rank(a[0])))
    summary={}
    prompts={}
    for k,items in families.items():
        plan=data.get('miniatures',{}).get(k,{})
        item=summary[k]=dict(uses=len(items),contexts=len({(s['figure'],s['scope']) for s in items}),
                             labels=dict(Counter(s['label'] for s in items if s['label'])),
                             in_key=any(s['site'].startswith('key:') for s in items),
                             route='native')
        part=plan.get('part')
        if part and not plan.get('withdrawn'):
            root=component(desk,part)
            if k not in data.get('details',{}):
                item['route']='optional'
                prompts[k]=dict(part=part,prompt=read(root/'direction.json')['prompt'])
            else:
                item['route']='mounted' if any(a['material']==k for q,_ in views.values()
                                               for a in q.illustrations) else 'native fallback'
    # Sample different contexts first. Exact locations stay in the index for local edits.
    rows=[(k,ss) for k,ss in families.items()]+[('/'+k,ss) for k,ss in other.items()]
    operations,calls=illustration_plan(desk,data,views,summary,prompts)
    icons=[k for k in summary if k not in prompts and k not in data.get('miniatures',{})
           and data.get('glyphs',{}).get(k,{}).get('role','carrier')=='carrier'
           and data.get('glyphs',{}).get(k,{}).get('allow_generation',True)]
    requests=([data['pending_sheet']] if data.get('pending_sheet') else [])+calls
    record=dict(figures=stats,families=summary,instances=families,details=other,commissions=prompts,
                operations=operations,icon_studies=icons,image_requests=requests)
    (target/'overview.json').write_text(json.dumps(record,ensure_ascii=False,indent=1),encoding='utf8')
    if not rows:return dict(index=str(target/'overview.json'),image_requests=requests)
    docs={}
    try:
        book=fitz.open()
        for i,(k,items) in enumerate(rows):
            if i%10==0:
                page=book.new_page(width=552,height=32+48*min(10,len(rows)-i))
                page.insert_text((10,16),'Artwork    /    '+str(i//10+1),fontsize=11,
                    fontname='Label',fontfile=str(font_path('SourceSans3-Bold')),color=(.12,.25,.29))
            y=25+i%10*48
            page.draw_line((10,y),(542,y),width=.5,color=(.80,.82,.81))
            page.insert_text((10,y+17),k[:21],fontsize=8.4,fontname='Label',color=(.12,.25,.29))
            page.insert_text((10,y+31),str(len(items))+' uses',fontsize=8,fontname='Label')
            picks={}
            for s in items:
                context=(s['figure'],s['scope'],s['site'].split(':')[0]=='key')
                picks.setdefault(context,s)
            chosen=sorted(picks.values(),key=lambda s:not s['site'].startswith('key:'))
            chosen.extend(s for s in items[:6] if s not in chosen)
            for j,s in enumerate(chosen[:5]):
                n=s['figure']
                if n not in docs:docs[n]=fitz.open(views[n][1].with_suffix('.pdf'))
                doc=docs[n]
                x,z,w,h=s['at']
                clip=fitz.Rect(x-4,z-4,x+w+4,z+h+4)&doc[0].rect
                if clip.is_empty:continue
                left=107+j*88
                page.show_pdf_page(fitz.Rect(left,y+3,left+80,y+34),doc,0,clip=clip)
                label=n+' / '+('key' if s['site'].startswith('key:') else s['scope'])
                page.insert_text((left,y+43),label[:22],fontname='Label',fontsize=7.3,color=(.21,.25,.27))
        book.save(target/'overview.pdf',deflate=True,garbage=3)
        book[0].get_pixmap(matrix=fitz.Matrix(2,2)).save(target/'overview.png')
        book.close()
    finally:
        for doc in docs.values():doc.close()
    comparison=compare_illustrations(target,views,families,summary,data)
    return dict(index=str(target/'overview.json'),sheet=str(target/'overview.pdf'),**comparison,
                preview=str(target/'overview.png'),pages=(len(rows)+9)//10,
                explore=list(dict.fromkeys(s['object'] for s in operations if s['route']=='explore')),
                icon_studies=icons,
                image_requests=requests,
                shared={k:m['uses'] for k,m in list(summary.items())[:10] if m['uses']>1},
                optional=list(prompts))


def studies(desk,spec,edition=None,*,draft=None,anchor=None,match=None):
    """Build a physical catalog of actual, relocatable relations before page design."""
    settings=book(desk)
    from .concept_art import palette_assets, component
    if not (edition or draft):
        spec=spec if isinstance(spec,dict) else read(spec)
        draft=spec.get('from_study')
    revised=edition or draft
    previous_drawing=None
    if revised:
        patch=spec if isinstance(spec,dict) else read(spec)
        field='from' if edition else 'from_study'
        need(not (edition and draft) and patch.get(field,revised)==revised,'Conflicting parent')
        patch[field]=revised
        if anchor is not None:
            from .relief import geometry
            prior=editable(desk,{field:revised},study=True)
            if prior.get('geometry_anchor'):
                previous_drawing=geometry(prior)
        data=editable(desk,patch,study=True)
        if patch.get('objects'):
            from .concept_art import assemble_objects
            assemble_objects(data,patch,replace=True)
        # Replacing a glyph must not silently inherit the preceding object's art.
        # A fresh direct commission can be attached to this edit without copying the page.
        if patch.get('glyphs'):
            brief=read(desk/'direction.json') if (desk/'direction.json').is_file() else {}
            for key,shape in patch['glyphs'].items():
                old=data.get('miniatures',{}).pop(key,None)
                if old and old.get('part') and old['part']==data.get('details',{}).get(key):
                    for field in ('details','detail_hashes','bindings'):data.get(field,{}).pop(key,None)
                new=brief.get('miniatures',{}).get(key)
                if new and shape and shape==brief.get('glyphs',{}).get(key):
                    data.setdefault('miniatures',{})[key]=new
                    part=new.get('part')
                    if part and key not in patch.get('details',{}) and (component(desk,part)/'art/index.json').exists():
                        data.setdefault('details',{})[key]=part
    else:
        data=editable(desk,spec,study=True)
        # Import only decisions made by the local author, never gallery geometry.
        # Freeze them on first composition. Edits remain specific to this study.
        for name in data['figures']:
            if not re.fullmatch('[A-Za-z0-9_-]+',name):continue
            card=desk/'references'/(name+'.json')
            if not card.exists():continue
            design=read(card)
            for key,part in design.get('modules',{}).items():
                # Preserve the approved decisions only, not unrelated gallery leads.
                data.setdefault('modules',{}).setdefault(name,{}).setdefault(key,
                    {k:v for k,v in part.items() if k not in ('examples','widths_pt')})
            if design['use']:
                data.setdefault('precedents',{}).setdefault(name,design['use'])
                for key,finish in design['finishes'].items():
                    data.setdefault('finishes',{}).setdefault(name+'_'+key,finish)
    path=desk/'art'/'index.json'
    if not revised and (desk/'direction.json').is_file():
        brief=read(desk/'direction.json')
        if 'method_style' in brief:data.setdefault('method_style',brief['method_style'])
        if brief.get('hybrid_palette'):
            need(data.setdefault('hybrid_palette',brief['hybrid_palette'])==brief['hybrid_palette'],
                 'Use the commissioned paper palette in the study')
        for key,plan in brief.get('academic',{}).items():
            if key in data['figures']:
                data.setdefault('academic',{}).setdefault(key,plan)
        if brief.get('objects'):
            from .concept_art import assemble_objects
            assemble_objects(data,brief)
            if 'print_profile' in brief:
                need(data.get('press',brief.get('press',{}))==brief.get('press',{}),
                     'Set shared print inks in direct before drawing the objects')
                data['press']=brief.get('press',{})
        if brief.get('details'):
            data['details']={**brief['details'],**data.get('details',{})}
        if brief.get('miniatures'):
            data['miniatures']=brief['miniatures']
            for key,plan in brief['miniatures'].items():
                part=plan.get('part')
                if part and (component(desk,part)/'art/index.json').exists():
                    data.setdefault('details',{}).setdefault(key,part)
        if brief.get('bindings'):
            if not path.is_file() and brief.get('image_request'):
                data['pending_sheet']=brief['image_request']
            else:
                need(path.is_file(),'Mount the commissioned concept sheet before composing')
                need(read(path)['direction']==sha(desk/'direction.json'),'The mounted direction changed')
            data['bindings']=brief['bindings']
    choices=patch.get('illustrate',{}) if revised else data.pop('illustrate',{})
    if choices:
        from .concept_art import illustrate_objects
        illustrate_objects(data,choices)
    from .concept_art import icon_directions
    icon_directions(data)
    # Freeze the drawing convention with the study. Old editions remain
    # reproducible, while any new study or revision uses continuous rules.
    data['frame_version']=4
    data['divider_version']=1
    method_score(desk,data,settings)
    if data.get('directed') or data.get('method'):
        data['method_quality_version']=1
        data['visual_plan_version']=1
        data['frame_review_version']=1
        data['primitive_version']=1
        data['structure_version']=1
        data['hybrid_version']=1
        from .method_quality import primitive_gaps
        for figure in (data['figures'] if data.get('method') else data['directed']):
            logic=data.get('logic',{}).get(figure,{})
            missing=primitive_gaps(logic.get('primitive_map'),logic.get('frame_review',{}))
            need(not missing,figure+' | '+' | '.join(missing))
        if len(settings.get('layout',{}).get('columns',[]))==2:
            data['double_column_version']=1
    # Freeze the companion contract in the study id. Older receipts replay unchanged.
    data['editable_version']=1
    if not revised or 'method_style' in patch:
        if revised:data['method_style']=patch['method_style']
        method_style(data,data['figures'] if data.get('method') else data.get('directed',[]))
    if any((v or {}).get('layered_cards') for v in data.get('academic',{}).values()):
        data['relief_version']=1
        data['relief_curve']='paper-2'
        data['card_depth_version']=2
        from .figure_brief import bind_prompts
        bind_prompts(desk,data)
        if data.get('method_flow'):
            data['relief_curve']='paper-4' if any('illustration' in f for f in data['method_flow'].values()) else 'paper-3'
            for item in data['method_flow']:
                plan=data.get('academic',{}).get(item) or {}
                need(plan.get('layered_cards') and plan.get('relief',True),
                     'A flow plan requires a composed layered method figure')
    if anchor is not None:
        from .relief import bind,changes
        bind(data,anchor)
        if previous_drawing and anchor['sha256'] != prior['geometry_anchor']['sha256']:
            need(anchor.get('changes')==changes(previous_drawing,anchor['geometry']),
                 'Incorrect parent-to-child geometry changes')
    elif data.get('geometry_anchor'):
        from .relief import geometry,digest
        need(digest(geometry(data))==data['geometry_anchor']['geometry_hash'],
             'The locked layout changed. Review it and supply a new --anchor.')
    if 'figure_title_pt' in settings['style']:
        if 'lettering' in data:data['lettering']=type_roles(settings)
    data.setdefault('palette',{})
    if revised and 'press' in patch:
        data['press']=patch['press']
    from .editorial_color import imprint_plan
    if data.get('directed'):
        data.setdefault('press',{}).setdefault('imprint',{})
    if data.get('directed'):
        # Drop per-layout colour budgets inherited from a pre-v3 study.
        data['press']['imprint'].pop('scopes',None)
    imprint_plan(desk,data)
    if settings.get('press') or 'press' in data:
        # Older desks carry no trusted hue. A deliberate revision can still pick one.
        anchor=settings.get('press') or data.get('print_profile',{}).get('anchor')
        if not anchor:
            from .editorial_color import paper_ink
            anchor=paper_ink(None)
        data['print_profile']=print_inks(anchor,data.get('press',{}))
    if path.is_file() and 'materials' not in data:
        if data.pop('pending_sheet',None):
            need(read(path)['direction']==sha(desk/'direction.json'),'The mounted direction changed')
        data['materials']=sha(path)
        for i,ink in enumerate(read(path)['pigments'],1):
            data['palette'].setdefault('pigment'+str(i),ink)
    assets=palette_assets(desk,data,draft=True)
    if plan_page_art(desk,data,settings,assets,patch if revised else {}):
        assets=palette_assets(desk,data,draft=True)
    for key,part in data.get('details',{}).items():
        root=component(desk,part)
        need(sha(root/'direction.json')==read(root/'art/index.json')['direction'],'Replaced detail brief')
        data.setdefault('bindings',{})[key]=read(root/'direction.json')['bindings'][key]
    catalog={}
    thumbs=[]
    for name,items in _designs(data).items():
        need(isinstance(items,dict) and items,'Supply visual studies for '+name)
        catalog[name]={}
        for key,s in items.items():
            need(re.fullmatch('[a-zA-Z0-9_-]{1,48}',key),'Invalid study id')
            score=Score(settings['style'],plate_palette(data),s['w'],s['h'],assets)
            score.studio(data,name)
            score.draw(layers(s))
            score.route()
            catalog[name][key]=score
    target=desk/'studies'/identity(data)[:16]
    target.mkdir(parents=True,exist_ok=True)
    for name,items in catalog.items():
        for key,score in items.items():
            path=target/(name+'-'+key)
            score.p.export(path,144)
            panels=[]
            proofs=['.ink.png','.vector.png','.png']
            if 'print_profile' in data:proofs.insert(-1,'.gray.png')
            for ext in proofs:
                f=path.with_suffix(ext)
                if f.exists():
                    with Image.open(f) as im:
                        panels.append(im.copy())
            thumbs.append((name+' / '+key,panels))
    from PIL import ImageDraw
    columns=max(len(panels) for _,panels in thumbs)
    width=min(1130//columns,max(thumb.width for _,panels in thumbs for thumb in panels))
    for _,panels in thumbs:
        limit=min(width,*(im.width for im in panels)) if 'print_profile' in data else width
        for im in panels:im.thumbnail((limit,225))
    height=sum(max(im.height for im in panels)+30 for _,panels in thumbs)
    board=Image.new('RGB',(columns*(width+10)+8,height),'white')
    pen=ImageDraw.Draw(board)
    y=0
    for label,panels in thumbs:
        for i,im in enumerate(panels):
            x=8+(width+10)*(columns-1 if i==len(panels)-1 else i)
            tag=label if i==0 else ('Print' if i==len(panels)-1 else 'Science alone')
            if 'print_profile' in data and i==len(panels)-2:tag='Grayscale'
            pen.text((x,y+2),tag,fill='black')
            board.paste(im,(x,y+21))
        y+=max(im.height for im in panels)+30
    board.save(target/'board.png')
    if not (target/'source.json').exists():
        store(target/'source.json',dict(data=data,paper=settings['source'],board=sha(target/'board.png')))
    result=dict(status='pass',board=str(target/'board.png'),study=target.name,
                next='View the studies, then compose with use or select this layout.')
    views={name+'_'+key:(score,target/(name+'-'+key)) for name,items in catalog.items()
           for key,score in items.items()}
    if data.get('layout'):
        layout=spread(data)
        views={}
        result['print_pt']={k:[v['w'],v['h']] for k,v in layout.items()}
        # Keep cross-part geometry live while exploring. Never create a final edition here.
        notes={}
        for key,scene in layout.items():
            pilot,notes[key]=compose(desk,data,key,scene,settings,assets)
            result.setdefault('dividers',{})[key]=notes[key]['reviewer']['dividers']
            views[key]=pilot,target/('proof-'+key)
            proof=pilot.p.export(target/('proof-'+key),108)
            from .editable_figure import export_figure
            result.setdefault('powerpoint',{})[key]=export_figure(target/('proof-'+key+'.svg'),
                        allow_raster=bool(assets),body_pt=settings['style'].get('figure_body_pt',8.5))
            detail_proof(target/('proof-'+key),pilot)
            focus_proof(target/('proof-'+key),notes[key])
            notes[key]['copyeditor']['collisions']=proof['collisions']
            if pilot.interior:
                from .interior import inspect_proof
                local=inspect_proof(pilot.interior,notes[key]['artist'],target/('proof-'+key+'.ink.png'))
                notes[key]['reviewer']['interior']=local
                result.setdefault('interior',{})[key]=local
                # Advisory only. Keep this out of both archived editions and their digests.
                from .motif_review import inspect as inventory
                result.setdefault('motifs',{})[key]=inventory(target/('proof-'+key+'.svg'), pilot.interior)
        (target/'editorial.json').write_text(json.dumps(notes,ensure_ascii=False,indent=2),encoding='utf8')
        result['editorial']=str(target/'editorial.json')
        from .method_quality import review_gaps
        result['method_gaps']={k:review_gaps(v) for k,v in notes.items() if 'method_quality' in v}
        for k,v in notes.items():
            if 'routing' in v['reviewer']:
                routing=v['reviewer']['routing']
                result.setdefault('routing',{})[k]={field:routing[field] for field in
                    ('straight','bends','warnings','issues','visual_sha256')}
        if result.get('routing'):
            from .route_audit import compare, replay_record
            record=replay_record(notes,settings['source'],target)
            if match is not None:
                compare(match, record)
                result['matched']=True
            if (target/'replay.json').is_file():
                compare(read(target/'replay.json'),record)
            else:
                store(target/'replay.json',record)
            result['replay']=str(target/'replay.json')
        result['fit']={k:v['copyeditor']['fit']['recommend'] for k,v in notes.items()
                       if 'fit' in v['copyeditor']}
        result['proofs']=[str(target/('proof-'+key+'.png')) for key in layout]
        result['details']=[str(p) for p in sorted(target.glob('proof-*.details.html'))]
        result['walks']=[str(target/('proof-'+k+'.walk.html')) for k,v in notes.items()
                         if v['reviewer'].get('walk')]
        result['next']='Read the print, details, grayscale, ink and route proofs. Refine the drawing before committing with paint --study '+target.name
    need(match is None or result.get('matched'), 'Replay requires a composed layered method figure')
    result['overview']=art_overview(desk,target,data,views)
    if data.get('hybrid_version'):
        result['hybrid']=dict(native='text, math, dimensions, frames, ports, matrices and operators',
            commissions=len(result['overview'].get('image_requests',[])),
            mounted=sorted(assets),output='hybrid/<figure>/4_final.svg')
    result['next']='Inspect overview.png across all panels. Resolve shared designs with revise --study '+target.name+' --spec EDIT before paint. '+result['next']
    if result['overview'].get('image_requests'):
        result['next']=('Inspect the native proof. For each safe, authorized trial use the host image_gen '
                        'with only its arguments. Inspect and mount (omit --part for the main sheet), then revise --study '
                        +target.name+' --spec EMPTY_JSON_OBJECT to compare the assembled alternatives.')
    elif result['overview'].get('explore') or result['overview'].get('icon_studies'):
        result['next']=('Explore both body actions and small carriers in overview.explore and icon_studies. '
                        'Give eligible objects and icons anonymous illustrate concepts and native under layers. '
                        'Keep exact information native. '+result['next'])
    if 'comparison' in result['overview']:
        result['next']+=' Read trials.pdf and the whole figure. Keep only the clearer variants.'
    return result


def page_study(desk,directory):
    """A private print proof, never an approved insert or part of the blind packet."""
    import fitz
    plan=desk/'issue'/'plan.json'
    if not plan.exists():return {}
    data=read(plan)
    base=data['scope']['protected_inputs'][1]
    pages={}
    for item in data['figures']:
        name=item['id']
        figure=directory/(name+'.pdf')
        if not figure.exists():continue
        target=desk/'proofs'/directory.name/(name+'.png')
        target.parent.mkdir(exist_ok=True,parents=True)
        with fitz.open(base['path']) as paper,fitz.open(figure) as art:
            page=paper[item['page']-1]
            page.show_pdf_page(fitz.Rect(item['roi_pt']),art,0,keep_proportion=True)
            page.get_pixmap(dpi=135).save(target)
        pages[name]=str(target)
    return dict(page_studies=pages)


def paint(desk,spec):
    plan=editable(desk,spec)
    token=plan['study']
    need(re.fullmatch('[0-9a-f]{16}',token),'Use an existing study id')
    target=desk/'studies'/token
    saved=read(target/'source.json')
    data=saved['data']
    settings=book(desk)
    need(identity(data)[:16]==token and saved['paper']==settings['source'] and
         saved['board']==sha(target/'board.png'),'Study or source changed')
    if data.get('geometry_anchor') and 'figures' in plan:
        need(plan['figures']==spread(data),'Compose the pinned layout without overriding scenes')
    if 'figures' not in plan and data.get('layout'):
        plan['figures']=spread(data)
    need(_designs(plan).keys()==_designs(data).keys(),'Keep the studied figure set')
    from .concept_art import palette_assets
    assets=palette_assets(desk,data)
    scenes,notes={},{}
    for name,plate in plan['figures'].items():
        score,notes[name]=compose(desk,data,name,plate,settings,assets,
                                  legacy_frames=data.get('frame_version',1)==1)
        need(score.used,'Compose from a selected object for '+name)
        if data.get('double_column_version') == 1 and 'method_quality' in notes[name]:
            opts=data.get('publication',{}).get(name,{})
            size=notes[name]['artist']['print_pt']
            quality=notes[name]['method_quality']
            quality['spread_lock']=spread_lock(settings['layout'],*size,quality['native_pt'],
                opts.get('minimum_pt',settings['style'].get('figure_body_pt',8.5)),quality['body_pt'])
            need(notes[name]['copyeditor']['fit']['recommend']=='spread',
                 'Double-column method figure needs a full-width slot')
        if data.get('frame_review_version') == 1 and 'method_quality' in notes[name]:
            issues=notes[name]['method_quality']['gaps']
            need(not issues,'Resolve method artwork before paint: '+' | '.join(issues))
        routing=notes[name]['reviewer'].get('routing')
        if routing:
            need(not routing['issues'],'Resolve before paint: '+' | '.join(routing['issues']))
        scenes[name]=score
    revision=identity(plan)[:16]
    directory=desk/'editions'/revision
    def manual_overview():
        # Manual composition can add new sites after the object studies. Keep
        # this author view out of anonymous editions and deterministic replay.
        if data.get('layout') or not (target/'overview.json').exists():return {}
        dest=target/revision
        dest.mkdir(exist_ok=True)
        return dict(overview=art_overview(desk,dest,data,{k:(s,directory/k) for k,s in scenes.items()}))
    if (directory/'edition.json').exists():
        d=read(directory/'edition.json')
        need(d['paper']==settings['source'] and d['source']==plan and all(
            Path(k).name==k and sha(directory/k)==h for k,h in d['files'].items()),'Changed existing edition')
        return dict(status='pass',edition=revision,folder=str(directory),figures=d['figures'],
                    approved=False,**page_study(desk,directory),**manual_overview())
    report={}
    for name,score in scenes.items():
        proof=score.export(directory/name)
        if data.get('editable_version')==1:
            from .editable_figure import export_figure
            proof['powerpoint']=export_figure(directory/(name+'.svg'),allow_raster=bool(assets),
                                             body_pt=settings['style'].get('figure_body_pt',8.5))
        if getattr(score.p,'hybrid_palette',None):
            from .hybrid import export_desk
            export_desk(directory,name,score.p,assets)
            proof['hybrid']='hybrid/'+name
        if notes[name].get('method_quality',{}).get('spread_lock'):
            import fitz
            from xml.etree import ElementTree
            with fitz.open(directory/(name+'.pdf')) as doc:
                rect=doc[0].rect
                need(abs(rect.width*9-rect.height*16)<.01,'PDF aspect drift')
            for ext in ('.svg','.outline.svg'):
                root=ElementTree.parse(directory/(name+ext)).getroot()
                _,_,w,h=map(float,root.get('viewBox').split())
                need(abs(w*9-h*16)<.001 and root.get('preserveAspectRatio','xMidYMid meet')!='none','SVG aspect drift')
            with Image.open(directory/(name+'.png')) as preview:
                need(preview.width*9==preview.height*16,'Use a 16:9 canvas that yields whole pixels at 216 dpi')
            need(not proof['outside'] and not proof['collisions'],'Reflow the spread to avoid clipping or overlaps')
        detail_proof(directory/name,score)
        focus_proof(directory/name,notes[name])
        report[name]=dict(proof,studies=score.used)
        notes[name]['copyeditor']['collisions']=proof['collisions']
    overview=manual_overview()
    store(directory/'editorial.json',notes)
    receipt=dict(paper=settings['source'],edition=revision,study=token,source=plan,
                 files={p.name:sha(p) for p in sorted(directory.iterdir())
                        if p.suffix in ('.png','.pdf','.svg','.html') or p.name=='editorial.json' or
                        (p.suffix=='.pptx' and p.stem in report and 'powerpoint' in report[p.stem])},
                 figures=report)
    if (directory/'hybrid').is_dir():
        receipt['hybrid_files']={str(p.relative_to(directory)):sha(p) for p in
                                 sorted((directory/'hybrid').rglob('*')) if p.is_file()}
    if (directory/'edition.json').exists():
        # PDF trailer IDs may be regenerated. Immutable editions are replayed in memory at selection.
        raise ValueError('Write a fresh edition')
    store(directory/'edition.json',receipt)
    need(read(directory/'edition.json')==receipt,'Changed artwork in an existing edition')
    return dict(status='pass',edition=revision,folder=str(directory),figures=report,approved=False,**page_study(desk,directory),**overview)


def selected(desk,edition,source):
    need(re.fullmatch('[0-9a-f]{16}',edition or ''),'Provide the selected edition id')
    path=desk/'editions'/edition
    d=read(path/'edition.json')
    need(d['paper']==sha(source) and identity(d['source'])[:16]==edition,'Wrong artwork or paper')
    for name,expected in d['files'].items():
        need(Path(name).name==name and sha(path/name)==expected,'Artwork changed: '+name)
    for name,expected in d.get('hybrid_files',{}).items():
        item=path/name
        need((path/'hybrid').resolve() in item.resolve().parents and sha(item)==expected,
             'Changed hybrid component: '+name)
    # Never accept arbitrary previews, including a swapped PNG with a refreshed file index.
    # Recompose the selected marks without executing any designer-supplied code.
    import tempfile
    import shutil
    token=d['source']['study']
    need(re.fullmatch('[0-9a-f]{16}',token),'Unknown study')
    with tempfile.TemporaryDirectory() as tmp:
        clean=Path(tmp)
        shutil.copyfile(desk/'paper.json',clean/'paper.json')
        study=Path('studies')/token
        (clean/study).mkdir(parents=True)
        for f in ('source.json','board.png'):
            shutil.copyfile(desk/study/f,clean/study/f)
        data=read(clean/study/'source.json')['data']
        if data.get('materials'):
            shutil.copytree(desk/'art',clean/'art')
        from .concept_art import component
        for part in set(data.get('details',{}).values()):
            shutil.copytree(component(desk,part),component(clean,part))
        pages={str(int(f['source'][0])) for g in data.get('logic',{}).values()
               for f in g.get('facts',{}).values()}
        for anchors in data.get('method',{}).get('node_sources',{}).values():
            pages.update(str(int(loc[0])) for loc in anchors.values())
        for report in read(path/'editorial.json').values() if (path/'editorial.json').exists() else []:
            pages.update(str(int(row['source'][0])) for row in report.get('reviewer',{}).get('local_steps',[]))
        if pages:
            from .figures import manuscript
            for page,text in manuscript(source,','.join(sorted(pages))).items():
                (clean/f'p{page}.txt').write_text(text,encoding='utf8')
        store(clean/'selection.json',d['source'])
        demo=paint(clean,clean/'selection.json')
        if 'editorial.json' in d['files']:
            need(sha(path/'editorial.json')==sha(Path(demo['folder'])/'editorial.json'),
                 'Replayed editorial record disagrees')
        need(demo['figures']==d['figures'],'Study or measured edition changed')
        for name in _designs(d['source']):
            if data.get('editable_version')==1:
                companion=name+'.pptx'
                need(d['files'].get(companion)==sha(Path(demo['folder'])/companion),
                     'Replayed PowerPoint does not match the selected edition')
            detail=name+'.details.html'
            if detail in d['files']:
                need(sha(path/detail)==sha(Path(demo['folder'])/detail),'Changed detail proof')
            for ext in ('.png','.svg','.outline.svg','.gray.png','.ink.png','.vector.png','.walk.html'):
                if ext in ('.vector.png','.walk.html') and not (Path(demo['folder'])/(name+ext)).exists():continue
                need(sha(path/(name+ext))==sha(Path(demo['folder'])/(name+ext)),'Replayed marks disagree')
    return [path/(name+'.png') for name in d['figures']]

def handoff(desk,edition,out):
    """The author gets editable inputs for one selected proof, never reader transcripts."""
    d=read(desk/'editions'/edition/'edition.json')
    obj=read(desk/'studies'/d['study']/'source.json')
    # Return editable intent. The frozen inks travel in source.json and editorial.json.
    store(out/'studies.json',{k:v for k,v in obj['data'].items()
                              if k not in ('print_profile','frame_version','divider_version','editable_version','card_depth_version','task_prompt_sha256')})
    store(out/'plates.json',d['source'])
    store(out/'edit.json',{'from':edition,'figures':{}})
    # Preserve the selected composition, not just two unrelated arrays of drawing commands.
    path=desk/'editions'/edition/'editorial.json'
    if path.exists():
        import shutil
        shutil.copyfile(path,out/'editorial.json')
    if (desk/'direction.json').exists():
        store(out/'direction.json',read(desk/'direction.json'))
    if (out/'redesign.md').exists():
        with (out/'redesign.md').open('a',encoding='utf8') as f:
            f.write('\nEdit the selected objects in edit.json. Omitted layers and illustration windows '
                    'are inherited. Use figures revise --desk DIR --spec edit.json. Read editorial.json '
                    'for the current traces, type and image placements. Compare the revised and prior '
                    'proofs before committing. Keep reader observations out of the printed labels.\n')


def method_score(desk,data,settings):
    """Compile approved topology into native, editable routes. Layout owns only the ports."""
    from .figures import _gate
    from .mechanism_contracts import validate_blueprint
    plan=desk/'issue/plan.json'
    if not plan.exists():
        # Ordinary, unsigned desks also get two print roles and registered
        # transfers. Infographics without directional logic retain their scales.
        directed=[k for k,fig in data['figures'].items() if
                  any(r[0]=='scope' for obj in fig.values() for r in layers(obj)) and
                  (data.get('logic',{}).get(k,{}).get('inputs') or
                   any(r[0]=='line' and r[3] for obj in fig.values() for r in layers(obj)))]
        for name in data['figures']:
            if name not in directed and ((desk/'references'/(name+'.json')).exists() or
                    data.get('logic',{}).get(name,{}).get('chains') or
                    data.get('logic',{}).get(name,{}).get('atomic_reason') or
                    any(r[0]=='scope' and r[6].get('transfers') for part in data['figures'][name].values()
                        for r in layers(part))):
                directed.append(name)
        if not directed:
            if settings['style'].get('venue')=='acl':data.setdefault('lettering',type_roles(settings))
            return
        data['directed']=directed
        data.setdefault('lettering',type_roles(settings))
        return
    # A commissioned full-face image replaces the preliminary silhouette.
    # Preserve that silhouette in the withdrawal proof only, even for a non-square crop.
    for motif in data.get('motifs',{}).values():
        if (motif.get('actor') and motif.get('under') and
                motif.get('window')==[0,0,motif['w'],motif['h']]):
            motif.setdefault('replace_under',True)
    gate=_gate(plan)
    gate.verify_passed(gate.steps['mechanism'])
    gate.verify_passed(gate.steps['blueprint'])
    need(gate.steps['canvas']['status']=='in_progress','Begin the canvas before drawing')
    bp=plan.with_name('blueprint.json')
    b,m=validate_blueprint(bp)
    name=m['figure_id']
    nodes={r['id']:r['scene_ids'][0] for r in b['node_bindings']}
    links={r['id']:r for r in b['dependency_bindings']}
    anchors={r['id']:r for r in m['source_anchors']}
    x,y,r,bottom=gate.plan['figures'][0]['roi_pt']
    data['method']={'blueprint':sha(bp),'mechanism':b['mechanism']['sha256'],'nodes':nodes,
                    'slot_pt':[round(r-x,5),round(bottom-y,5)]}
    data['method']['node_sources']={
        nodes[n['id']]:{k:[anchors[k]['page'],anchors[k]['quote']] for k in n['source_anchors']}
        for n in m['nodes']}
    data.setdefault('lettering',type_roles(settings))
    graph=data.setdefault('logic',{}).setdefault(name,{})
    facts={k:v for k,v in graph.get('facts',{}).items() if 'at' in v}
    routes=data.get('ports',{})
    need(set(routes)<=links.keys(),'Choose ports by dependency ID')
    left,right=set(),set()
    for edge in m['dependencies']:
        key=edge['id']
        a=anchors[edge['source_anchors'][0]]
        u,v=nodes[edge['source']],nodes[edge['target']]
        left.add(u);right.add(v)
        need(links[key].get('connector_ids')==[key] and
             links[key].get('connector_directions',['forward'])==['forward'],'Use a forward connector named '+key)
        option=routes.get(key,{})
        def address(node,side):
            need(re.fullmatch(r'[NSEW](?:\.(?:0(?:\.\d+)?|1(?:\.0+)?))?',side),'Use a frame side and optional fraction')
            return node+'.'+side
        facts[key]={'from':address(u,option.get('exit','E')),'to':address(v,option.get('enter','W')),
                    'source':[a['page'],a['quote']],'meaning':edge['signal']+' → '+edge['action'],
                    'ink':option.get('ink','print.line'),
                    **{k:option[k] for k in ('via','weight','tip','dash') if k in option}}
    graph.update(facts=facts,inputs=graph.get('inputs',sorted(left-right)),outputs=graph.get('outputs',sorted(right-left)))
    need(graph['inputs'] and graph['outputs'],'Name the reader entry and exit for cyclic methods')


def type_roles(settings):
    if 'figure_title_pt' in settings['style']:
        return dict(body=settings['style']['figure_body_pt'],title=settings['style']['figure_title_pt'])
    from .scientific_typesetting import figure_sizes
    return figure_sizes(settings['style']['body_pt'])


def apply_lettering(score,data,name):
    if data.get('method_quality_version') and (data.get('method') or name in data.get('directed',[])):
        from .scientific_typesetting import figure_sizes
        score.p.lettering=figure_sizes(score.style.get('body_pt'))
    elif 'figure_title_pt' in score.style:
        score.p.lettering=type_roles(dict(style=score.style))
    elif 'lettering' in data and (not data.get('directed') or name in data['directed']):
        score.p.lettering=data['lettering']
    score.p.method=bool(data.get('method') or name in data.get('directed',[]))


def label_routes(score):
    """Keep scientific strokes clear of actual printed glyphs, including raw divider rules."""
    for line in getattr(score.p,'rules',[]):
        for (x,y),(u,v) in zip(line,line[1:]):
            for word,_,(l,t,r,b) in score.p.labels:
                if max(x,u)<l or min(x,u)>r or max(y,v)<t or min(y,v)>b:continue
                cross=[(i-x)*(v-y)-(j-y)*(u-x) for i in (l,r) for j in (t,b)]
                need(min(cross)*max(cross)>=0,f'Route intersects printed label {word!r} at {(x,y),(u,v)}')
