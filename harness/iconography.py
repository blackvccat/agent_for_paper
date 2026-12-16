"""Author-defined visual identities, independent of page layout and subject matter.

All coordinates are print points. Only an optional, redundant icon is raster.
A leader identifies a location; it never constitutes an execution edge.
"""
import math
import re
from .review_contracts import need
from .print_design import label_width


def palette(seed):
    """Preserve chosen accent. Derive print inks, never pick a domain palette."""
    need(isinstance(seed,str) and re.fullmatch('#?[a-fA-F0-9]{6}',seed),'Use a six-digit role colour')
    color=bytes.fromhex(seed.lstrip('#'))
    def tint(target,t):
        return bytes(round(v+(target-v)*t) for v in color)
    def ink(target):
        for step in range(101):
            shade=tint(0,step/100)
            lum=sum(w*((c/255+.055)/1.055)**2.4 if c>10 else w*c/3294.6
                    for w,c in zip((.2126,.7152,.0722),shade))
            if 1.05/(.05+lum)>=target:return shade
    colors=dict(accent=color,ink=ink(7),line=ink(3.6),tone=tint(255,.65),wash=tint(255,.91))
    return {k:'#'+v.hex().upper() for k,v in colors.items()}


def numbers(*vs):
    need(all(type(v) in (int,float) and abs(v)<10000 for v in vs),'Invalid print coordinates')


def translate(path,cx,cy,size,*,height=None):
    """Scale a small original outline, retaining authored Bezier curves."""
    numbers(cx,cy,size)
    need(3<=size<=(600 if height is None else 1300) and isinstance(path,str) and 0<len(path)<=1100 and
         re.fullmatch(r'\s*M[MLHVQCZ0-9.,\s]+',path),'Use absolute M L H V Q C Z within 0..100')
    tokens=re.findall(r'[MLHVQCZ]|\d+(?:\.\d*)?|\.\d+',path)
    need(re.sub(r'[\s,]','',path)==''.join(tokens),'Invalid contour syntax')
    out=[]
    arity={'M':2,'L':2,'Q':4,'C':6,'H':1,'V':1,'Z':0}
    op='Z'
    n=0
    for token in tokens+['Z']:
        if token in arity:
            need((not arity[op] and not n) or (n and arity[op] and n%arity[op]==0),'Incomplete contour '+op)
            op=token
            n=0
            out.append(op)
        else:
            need(arity[op] and 0<=float(token)<=100,'Keep each motif inside its 100-unit square')
            vertical=op=='V' or (op!='H' and n%2)
            origin=cy if vertical else cx
            scale=height if vertical and height is not None else size
            out.append(str(round(origin+scale*(float(token)/100-.5),4)))
            n+=1
    return ' '.join(out[:-1])


class Identity:
    """Compiler state scoped to one drawing. No global icon library or implied roles."""
    def __init__(self,style):
        self.style=style
        self.roles={}
        self.events=[]
        self.icons=[]

    def role(self,name,seed,tile=None):
        need(isinstance(name,str) and 0<len(name)<=48 and name.strip() and name not in self.roles and
             len(self.roles)<32,'Define each role once')
        if tile is not None:
            need(type(tile)==int and 0<=tile<=3 and all(r['tile']!=tile for r in self.roles.values()),
                 'A sheet icon belongs to one role. Reuse that role wherever it recurs.')
        self.roles[name]=dict(tile=tile,colors=palette(seed))

    def pigment(self,name,key='line'):
        need(name in self.roles,'Define role before using '+str(name))
        colors=self.roles[name]['colors']
        need(key in colors or key=='none','Use accent, ink, line, tone, wash or none')
        return colors.get(key,'none')

    def draw(self,key,layer,name,*args):
        need(layer and len(self.events)<500,'Choose a layer for the motif')
        self.pigment(name)
        self.events.append([key,layer,name,*args])
        return getattr(self,key)(name,*args)

    def icon(self,name,x,y,side):
        numbers(x,y,side)
        tile=self.roles[name]['tile']
        need(tile is not None and 12<=side<=125 and len(self.icons)<16,'Use a commissioned role and 12–125pt icon')
        self.icons.append([tile,x,y,side])
        return []

    def signatures(self,x,y,width,side,entries):
        """One or more inline illustrated keys. Artwork may be removed without losing the text."""
        numbers(x,y,width,side)
        need(18<=side<=55 and isinstance(entries,(list,tuple)) and 1<=len(entries)<=12,
             'Use a side of 18–55pt and pairs of role and short label')
        cells=[]
        for pair in entries:
            need(isinstance(pair,(list,tuple)) and len(pair)==2,'Expected (role, short label)')
            name,title=pair
            ink=self.pigment(name,'ink')
            weight=label_width(self.style,title,11,'bold')
            cells.append((name,title,ink,weight))
        required=sum(side+7+v[-1] for v in cells)
        gaps=len(cells)-1
        need(width>=required+6*gaps,
             f'Give this illustrated key {math.ceil(required+6*gaps)}pt, or split the entries')
        gap=(width-required)/gaps if gaps else 0
        rows=[]
        for role,title,ink,weight in cells:
            self.icon(role,x+side/2,y+side/2,side)
            left=x+side+4
            rows.append(['t',left+weight/2,y+side/2+3.4,title,11,ink,'bold'])
            rows.append(['d',f'M{left} {y+side/2+7}h{weight}','none',self.pigment(role,'line'),1])
            x=left+weight+gap+3
        return rows

    def motif(self,name,x,y,size,path,face='accent',edge='ink',weight=.75):
        numbers(weight)
        need(.35<=weight<=6,'Use print-weight motif outlines')
        return [['d',translate(path,x,y,size),self.pigment(name,face),self.pigment(name,edge),weight]]

    def field(self,name,x,y,w,h,title,cut='tab',side=0):
        """Contours collect dependencies. A separate clear bay houses the recurring icon."""
        numbers(x,y,w,h,side)
        need(cut in ('tab','rail','arch') and 0<=side<=54,'field cut: tab, rail or arch. Icon side 0 or 12–54.')
        depth=max(21,side+6)
        left=x+8+(side+4 if side else 0)
        label=label_width(self.style,title,11,'bold')
        stop=left+label+8
        need(w>=stop-x and h>depth+6,'Widen field '+title+' to '+str(math.ceil(stop-x))+'pt or shorten title')
        u,v=x+w,y+h
        mid=y+depth/2
        b=y+depth
        c=self.roles[name]['colors']
        if side:self.icon(name,x+5+side/2,mid,side)
        rows=[]
        if cut=='rail':
            rows.append(['d',f'M{x} {v}V{y}H{u}V{v}Z',c['wash'],'none',.5])
            rows.append(['d',f'M{x} {y}V{v}M{x} {y}H{u}','none',c['line'],1.3])
        else:
            if cut=='tab':
                z=min(stop,u-9)
                path=f'M{x} {y}H{z}L{z+8} {y+6}H{u}V{v}H{x}Z'
            else:
                path=f'M{x} {v}V{y+10}Q{x} {y} {x+10} {y}H{u-10}Q{u} {y} {u} {y+10}V{v}Z'
            rows.append(['d',path,c['wash'],c['line'],.8])
            rows.append(['d',f'M{x} {b}H{u}','none',c['line'],.55])
        # A reserved white bay is part of the ground, not an eraser over later objects.
        if side:rows.append(['r',x+4,mid-side/2-1,side+2,side+2,'#FFFFFF','none',1])
        rows.append(['d',f'M{left} {b}H{left+label}','none',c['line'],1.65])
        rows.append(['t',left+label/2,mid+3.6,title,11,c['ink'],'bold'])
        return rows

    def pinpoint(self,name,x,y,tx,ty,text):
        """Leader runs from object point to the exact short label boundary, no arrow."""
        numbers(x,y,tx,ty)
        c=self.roles[name]['colors']
        half=label_width(self.style,text,10,'bold')/2+4
        dx,dy=x-tx,y-ty
        ratio=max(abs(dx)/half,abs(dy)/8)
        need(ratio>1 and math.hypot(dx,dy)*(1-1/ratio)>4,'Leave space for leader '+text)
        return [['l',c['line'],.7,x,y,tx+dx/ratio,ty+dy/ratio],
                ['c',x,y,2.3,c['accent'],c['ink']],
                ['r',tx-half,ty-8,2*half,16,c['wash'],c['line'],2],
                ['t',tx,ty+3.4,text,10,c['ink'],'bold']]

    def fragment(self,layer,key,name,*args):
        """Editable, named SVG for the regular compose/lock_design path before typesetting."""
        from .atelier import shape
        from .concept_batch import group,label
        need(key in ('motif','field','pinpoint') and not (key=='field' and len(args)>6 and args[6]),
             'Supply images separately through the production asset policy')
        need(isinstance(layer,str) and re.fullmatch('[A-Za-z][A-Za-z0-9_-]{0,60}',layer)
             and not any(e[1]==layer for e in self.events),'Use distinct editable group IDs')
        elements=[]
        for row in self.draw(key,layer,name,*args):
            if row[0]=='t':
                _,x,y,text,_,ink,*_=row
                elements.append(label(layer,x,y,text,anchor='middle',fill=ink))
            else:
                elements.append(shape(row,[]))
        return group(layer,*elements)


def commission_roles(choice,available):
    """Bind the illustrator's own roles before drawing. Nothing is inferred from keywords."""
    cast=choice.get('cast')
    if not isinstance(cast,list) or len(cast)>12:return ''
    names=set()
    lines=[]
    for tile,item in enumerate(cast):
        if not isinstance(item,dict):continue
        name,seed=item.get('role'),item.get('ink')
        if not (isinstance(name,str) and re.fullmatch('[a-zA-Z][a-zA-Z0-9_]{0,36}',name)
                and name not in names and isinstance(seed,str) and re.fullmatch('#?[a-fA-F0-9]{6}',seed)):continue
        names.add(name)
        slot=f',{tile}' if available and tile<4 else ''
        lines.append(f'role({name!r},{seed!r}{slot})')
    return '\n'.join(lines)


def bind_roles(code,prepared):
    """Keep explicit author overrides. Save a standalone, fully replayable drawing program."""
    import ast
    if not prepared:return code
    text=re.sub(r'^\s*```(?:python|py)?\s*|\s*```\s*$','',code.strip())
    if len(text)>45000:return code
    try:
        nodes=ast.parse(text).body
    except (SyntaxError,RecursionError,ValueError):return code
    # A role built in an author loop or function could conflict. Never overwrite it.
    calls=[n for node in nodes for n in ast.walk(node) if isinstance(n,ast.Call)
           and isinstance(n.func,ast.Name) and n.func.id=='role']
    if any(not n.args or not isinstance(n.args[0],ast.Constant) or
           not isinstance(n.args[0].value,str) for n in calls):return code
    explicit={n.args[0].value for n in calls}
    # An explicit pigment choice should not erase an already commissioned subject.
    # Keep the author's source coordinates and print a reproducible declaration in full.
    slots={}
    for line in prepared.splitlines():
        decl=ast.parse(line).body[0].value.args
        if len(decl)==3:slots[decl[0].value]=decl[2].value
    assigned={n.args[2].value for n in calls if len(n.args)==3 and isinstance(n.args[2],ast.Constant)}
    parts=text.splitlines(keepends=True)
    for n in sorted(calls,key=lambda n:(n.end_lineno,n.end_col_offset),reverse=True):
        tile=slots.get(n.args[0].value)
        if len(n.args)==2 and tile is not None and tile not in assigned and not n.keywords:
            j=n.end_lineno-1
            b=parts[j].encode()
            k=n.end_col_offset-1
            start=b[:k].rstrip().rstrip(b',')
            parts[j]=(start+f',{tile}'.encode()+b[k:]).decode()
    text=''.join(parts)
    missing=[s for s in prepared.splitlines() if ast.parse(s).body[0].value.args[0].value not in explicit]
    return '\n'.join([*missing,text])

def recover_key(authored,replacement):
    """Recover an authored key after a lost asset binding, with an identical body.

    Never take objects, wires, words or decisions from another design. Only the key
    may differ, and its replacement must name the same roles and labels in order.
    """
    import ast
    def names(nodes):
        return [n.value for n in nodes if isinstance(n,ast.Expr) and isinstance(n.value,ast.Call)
                and isinstance(n.value.func,ast.Name)]
    try:
        if len(authored)>45000 or len(replacement)>45000:return replacement
        a,b=ast.parse(authored).body,ast.parse(replacement).body
        hits=[i for i,n in enumerate(a) if names([n]) and n.value.func.id=='signatures']
        if len(hits)!=1:return replacement
        start=hits[0]
        end=start+len(b)-len(a)+1
        if end<=start or [ast.dump(n) for n in a[:start]+a[start+1:]]!=[ast.dump(n) for n in b[:start]+b[end:]]:return replacement
        seq=names(b[start:end])
        if len(seq)!=end-start or not all(n.func.id in ('motif','t') for n in seq):return replacement
        keys=ast.literal_eval(a[start].value.args[4])
        subjects=list(dict.fromkeys(ast.literal_eval(n.args[0]) for n in seq if n.func.id=='motif'))
        titles=[ast.literal_eval(n.args[2]) for n in seq if n.func.id=='t']
        if subjects==[k[0] for k in keys] and titles==[k[1] for k in keys]:return authored
    except (ValueError,IndexError,KeyError,SyntaxError,TypeError,RecursionError):
        pass
    return replacement


def offset_path(path,dx,dy):
    """Translate absolute paths without changing curves or rounding measured geometry."""
    need(isinstance(path,str) and len(path)<=4096 and re.fullmatch(r'\s*M[MLHVQCZ0-9.,+\s-]+',path),
         'For carry, use absolute M L H V Q C Z contours')
    axis=0
    op=None
    shifted=[]
    for token in re.findall(r'[MLHVQCZ]|[-+]?(?:\d+(?:\.\d*)?|\.\d+)',path):
        if token.isalpha():
            op=token
            shifted.append(op)
            axis=0
        else:
            need(op and op!='Z','Invalid absolute path')
            step=dy if op=='V' or (axis and op!='H') else dx
            shifted.append(str(float(token)+step))
            axis=1-axis
    return ' '.join(shifted)


def carry(rows,style,dx,dy,changes=None):
    """Repeat an authored member, replacing only explicit, unique label operands."""
    from .atelier import label,ink
    numbers(dx,dy)
    if changes is None:changes={}
    if isinstance(changes,(list,tuple)):
        need(len(changes)<=48 and all(isinstance(item,(list,tuple)) and len(item)==2 and
             isinstance(item[0],str) for item in changes),'Use a mapping or [unique label, edit] pairs')
        need(len(dict(changes))==len(changes),'Only one edit per unique label')
        changes=dict(changes)
    need(isinstance(changes,dict) and len(changes)<=48 and len(rows)<=128,'Use a compact member and label edits')
    original=[row[3] for row in rows if row[0]=='t']
    need(all(original.count(k)==1 for k in changes),'Specify one unique source label for each edit')
    out=[]
    for row in rows:
        op,*a=row
        if op in ('r','c','t'):
            a[0]+=dx
            a[1]+=dy
            if op=='t' and a[2] in changes:
                new=changes[a[2]]
                if isinstance(new,str):
                    need(new.strip(),'Use an explicit cover for a hidden operand')
                    a[2]=new
                else:
                    need(isinstance(new,(tuple,list)) and len(new)==2 and new[0]=='cover' and
                         new[1]!='none','For a redaction use [“cover”, ink]')
                    x,y,text,pt,color,*face=a
                    l,t,r,b=label(text,style,pt,x,y,face[0] if face else 'normal',0,ink(color),False)[2]['box']
                    # The removed text is absent from both editable and outlined art.
                    op='r'
                    a=[l-.4,t-.3,r-l+.8,b-t+.6,ink(new[1]),'none']
        elif op=='d':
            a[0]=offset_path(a[0],dx,dy)
        elif op=='l':
            a[2:]=[v+(dy if i%2 else dx) for i,v in enumerate(a[2:])]
        else:raise ValueError('Keep connectors in their own group, outside carried objects')
        out.append([op,*a])
    return out
