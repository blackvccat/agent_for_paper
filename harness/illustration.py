"""Small, non-executing interpreter for original, data-bound vector illustrations."""
from __future__ import annotations
import ast
import math
import operator
import re
from .review_contracts import need

# No exec, imports, attributes, files, runtime objects or access to host globals.
OPS={ast.Add:operator.add,ast.Sub:operator.sub,ast.Mult:operator.mul,ast.Div:operator.truediv,
     ast.FloorDiv:operator.floordiv,ast.Mod:operator.mod,ast.Eq:operator.eq,ast.NotEq:operator.ne,
     ast.Lt:operator.lt,ast.Gt:operator.gt,ast.LtE:operator.le,ast.GtE:operator.ge,
     ast.In:lambda a,b:a in b,ast.NotIn:lambda a,b:a not in b}
FUN={'str':str,'int':int,'abs':abs,'round':round,'len':len,'min':min,'max':max,'sum':sum,
     'sin':math.sin,'cos':math.cos,'sqrt':math.sqrt,'range':range,'enumerate':enumerate,'zip':zip}
NAME=r'[A-Za-z][A-Za-z0-9_]{0,39}'


def ledger(spec):
    need(isinstance(spec,dict) and 2<=len(spec)<=24,'Name the input and all relevant outcomes')
    for name,ids in spec.items():
        need(re.fullmatch(NAME,name) and isinstance(ids,list) and 0<len(ids)<=48 and
             all(isinstance(i,str) and i.strip() and len(i)<40 for i in ids),
             'Require ordered identities for each depicted state')
    return spec


def attach_contours(groups,members,requests,links):
    """Recognize an authored enclosing silhouette adjacent to its first interior marks.

    Reparent only. Preserve *all* authored paths in their original painter order.
    A line, generic panel, disconnected neighbouring mark or a bare frame still fails.
    """
    import fitz
    from .atelier import shape
    from .concept_batch import svg
    order=list(groups)
    evidence=[]
    states={item[0] for item in members}
    involved={item[0] for item in requests}|{e['group'] for e in links}
    for idx,group in enumerate(order):
        if not idx or group not in states or group in involved:continue
        neighbor=order[idx-1]
        if neighbor in states|involved:continue
        indices=[m for m in members if m[0]==group]
        if indices[0][2] or len(indices)<2:continue
        marks=groups[group][:indices[1][2]]
        if len(marks)<2 or not all(row[0]=='l' and len(row)==7 for row in marks):continue
        rows=groups[neighbor]
        if not 2<=len(rows)<=24 or len(rows)+len(groups[group])>520:continue
        # A single custom cut shape, not a rectangle, title, wire or data series.
        first=rows[0]
        if first[0]!='d' or first[2]=='none' or not first[1].strip().upper().endswith('Z'):continue
        if any(row[0] not in ('t','l') for row in rows[1:]):continue
        if not any(row[0]=='t' for row in rows[1:]) or not any(row[0]=='l' for row in rows[1:]):continue
        raw=svg(1300,780,shape(first,[]))
        with fitz.open(stream=raw.encode(),filetype='svg') as doc:paths=doc[0].get_drawings()
        if len(paths)!=1 or len(paths[0]['items'])<6:continue
        box=paths[0]['rect']
        x,y,u,v=box
        if not (24<=box.width<=360 and 24<=box.height<=300):continue
        if any(not (x<row[1]<u and y<row[2]<v) for row in rows[1:] if row[0]=='t'):continue
        points=[p for row in rows[1:]+marks if row[0]=='l' for p in zip(row[3::2],row[4::2])]
        if not all(x<=a<=u and y<=b<=v for a,b in points):continue
        if not (max(a for a,b in points)-min(a for a,b in points)>.65*box.width and
                max(b for a,b in points)-min(b for a,b in points)>.4*box.height):continue
        groups[group][:0]=groups.pop(neighbor)
        for entry in indices[1:]:entry[2]+=len(rows)
        evidence.append(dict(layer=neighbor,owner=group,member=indices[0][1],count=len(rows)))
    return evidence


def program(source,inventory,profile=None,*,optical=False,rough=False):
    """Interpret whitelisted syntax with bounded steps; return editable drawing data."""
    ledger(inventory)
    need(isinstance(source,str) and 0<len(source)<45000,'Missing or oversized drawing source')
    source=re.sub(r'^\s*```(?:python|py)?\s*|\s*```\s*$','',source.strip())
    output={}; groups={}; members=[]; names={}; functions={}
    spots=[];bindings=[];layers={};aliases={}
    ports={};links=[];requests=[];continuity=[];junctions=[];frames=[]
    style=(profile or {}).get('style') or dict(title='texgyretermes',label='texgyreheros',body_pt=10)
    from .iconography import Identity
    from .pictorial import Subjects
    identity_kit=Identity(style)
    subjects=Subjects(identity_kit)
    current=None;fuel=90000;line=0
    def stamp(series,identity):
        nonlocal current
        need(series in inventory,'Unknown state '+str(series))
        current=series
        at=len(groups.setdefault(series,[]))
        members.append([series,str(identity),at])
    def command(key,args):
        nonlocal current
        if key=='t' and len(args)>=3 and isinstance(args[2],str) and not args[2].strip():
            # No marks and no scientific content; a placeholder cannot count as a label.
            return
        if key=='impress':
            from .pictorial import relief_layers
            for row in relief_layers(identity_kit,*args):command('d',row[1:])
            return
        if key=='carve':return subjects.carve(*args)
        if key=='depict':
            owner=[[current,aliases[current][1],0]] if current in aliases else members
            for row in subjects.add(groups,owner,current,*args):command(row[0],row[1:])
            return
        if key=='carry':
            from .iconography import carry
            need(current in inventory and members[-1][0]==current and len(groups[current])==members[-1][2],
                 'Use carry just after member')
            source,*shift=args
            identity=members[-1][1]
            need(source!=current and source in inventory,'Use a previous state')
            earlier=[m for m in members if m[0]==source]
            need([m[1] for m in earlier]==inventory[source] and inventory[source].count(identity)==1,
                 'Carry only a matching, unique identity from a finished state')
            at=inventory[source].index(identity)
            first=earlier[at][2]
            last=earlier[at+1][2] if at+1<len(earlier) else len(groups[source])
            subjects.move(source,first,last,current,identity,len(groups[current]),*shift[:2])
            for row in carry(groups[source][first:last],style,*shift):command(row[0],row[1:])
            continuity.append(dict(source=source,target=current,identity=identity,shift=shift[:2],
                                   edits=shift[2] if len(shift)>2 else {}))
            return
        if key=='junction':
            tag,x,y,color=args
            need(current and current not in inventory and color!='none','Use a visible junction in a connector group')
            command('port',[tag,x,y])
            command('c',[x,y,2.1,color,'none'])
            junctions.append(tag)
            return
        if key=='signatures':
            need(current and current not in inventory,'Put illustrated keys in a separate group')
            for row in identity_kit.signatures(*args):command(row[0],row[1:])
            identity_kit.events.append(['signatures',current,*args])
            return
        if key=='role':return identity_kit.role(*args)
        if key=='pigment':return identity_kit.pigment(*args)
        if key in ('motif','icon','field','pinpoint'):
            if key in ('field','pinpoint','icon'):
                need(current not in inventory,'Put role framing and pointers in a separate group, outside scientific members')
            for row in identity_kit.draw(key,current,*args):command(row[0],row[1:])
            return
        if key=='link':
            need(current and len(requests)<80 and len(groups[current])<520,'Open a connector group first')
            requests.append((current,len(groups[current]),args))
            groups[current].append(['link',*args])
            return
        if key in ('frame','relief','port','wire','measure','items'):
            from .print_design import frame,relief,wire,label_width
            if key=='port':
                tag,x,y=args
                need(isinstance(tag,str) and tag.strip() and len(tag)<=80 and tag not in ports and
                     all(type(v) in (int,float) for v in (x,y)) and len(ports)<400,'Use a unique port name and coordinates')
                ports[tag]=[x,y]
            elif key=='wire':
                row=wire(ports,*args)
                command(row[0],row[1:])
                links.append(dict(source=args[0],target=args[1],group=current,row=len(groups[current])-1))
            elif key=='measure':return label_width(style,*args)
            elif key=='items':return list(inventory[args[0]])
            else:
                if key=='frame' and current:frames.append((current,len(groups[current]),args))
                rows=frame(style,*args) if key=='frame' else relief(*args)
                for row in rows:command(row[0],row[1:])
            return
        if key=='etch':
            # An editable line family between two arbitrary edges chosen by the illustrator.
            colour,sw,count,x0,y0,x1,y1,x2,y2,x3,y3=args
            need(type(count)==int and 2<=count<=24,'Use 2 to 24 strokes in etch')
            for i in range(count):
                m=i/(count-1)
                command('l',[colour,sw,x0+(x1-x0)*m,y0+(y1-y0)*m,x2+(x3-x2)*m,y2+(y3-y2)*m])
        elif key in ('inlay','vignette'):
            name=args[1] if key=='inlay' and len(args)==5 else None
            if name is not None:
                need(isinstance(name,str),'inlay takes (index, group name, cx, cy, side)')
                args=[args[0],*args[2:]]
            bindings.append(name)
            need(len(args)==4 and all(type(u)in(int,float) for u in args) and len(spots)<8,'vignette(index,centerX,centerY,size)')
            spots.append(list(args))
        elif key=='group':
            current,=args
            need(isinstance(current,str) and re.fullmatch(NAME,current),'Invalid group '+str(current))
            # Annotations and member sequences occupy distinct namespaces.
            if current in inventory:
                if current not in layers:
                    n=len(layers)
                    while 'annotation'+str(n) in groups or 'annotation'+str(n) in inventory:n+=1
                    layers[current]='annotation'+str(n)
                current=layers[current]
            else:
                need(current not in layers.values(),'Annotation layer already in use')
            groups.setdefault(current,[])
        elif key=='member':
            sid,alias=args
            if (current and current not in inventory and not groups[current] and current not in aliases
                    and sid in inventory and alias not in inventory[sid]
                    and [k for g,k,_ in members if g==sid]==inventory[sid]):
                aliases[current]=(sid,alias)
            else:stamp(*args)
        elif key=='finish':
            h,focus,detail,retention,keys=args
            need(not output and focus in inventory and detail!=focus,'One finish with a visible focus and local detail')
            output.update(height=h,focus=focus,detail=detail,retention=retention,keys=keys)
        else:
            need(current and len(groups[current])<520 and len(groups)<150,'Call group or member before drawing')
            groups[current].append([key,*args])
    def checked(v):
        if isinstance(v,(int,float)):
            need(abs(v)<10000000 and math.isfinite(v),'Numeric range')
        if isinstance(v,(str,list,tuple,dict,range)):need(len(v)<=4096,'Expression too large')
        return v
    def bind(node,value,env):
        if isinstance(node,ast.Name):
            env[node.id]=value
        else:
            need(isinstance(node,(ast.Tuple,ast.List)) and len(node.elts)==len(value),'Bad assignment')
            for a,b in zip(node.elts,value):bind(a,b,env)
    def op(kind,a,b):
        need(kind in OPS,'Unknown operator')
        if kind==ast.Mult and (isinstance(a,(str,list,tuple)) or isinstance(b,(str,list,tuple))):
            need(isinstance(a,str) and isinstance(b,int) and 0<=b<=256 and len(a)*b<=4096,'Large repetition')
        if kind==ast.Mod:need(isinstance(a,(int,float)),'Numeric modulo only')
        if isinstance(a,(tuple,list)) or isinstance(b,(tuple,list)):
            need(kind in (ast.In,ast.NotIn,ast.Add),'Invalid list operation')
        return checked(OPS[kind](a,b))
    def expr(n,env):
        nonlocal fuel
        fuel-=1
        need(fuel>0,'Drawing operation limit')
        val=lambda e:expr(e,env)
        if isinstance(n,ast.Constant) and type(n.value) in (int,float,bool,str):return checked(n.value)
        if isinstance(n,ast.Name):return env[n.id] if n.id in env else names[n.id]
        if isinstance(n,(ast.Tuple,ast.List)):return checked([val(x) for x in n.elts])
        if isinstance(n,ast.Dict):return checked({val(k):val(v) for k,v in zip(n.keys,n.values)})
        if isinstance(n,ast.Subscript):return checked(val(n.value)[val(n.slice)])
        if isinstance(n,ast.Slice):return slice(*(None if e is None else val(e)for e in (n.lower,n.upper,n.step)))
        if isinstance(n,ast.JoinedStr):
            parts=[]
            for el in n.values:
                if isinstance(el,ast.Constant):parts.append(val(el))
                else:
                    v=val(el.value)
                    fmt=val(el.format_spec) if el.format_spec else ''
                    need(re.fullmatch(r'(?:\.\d[fg]|d)?',fmt) and type(v) in (int,float,str),'Unsupported format')
                    parts.append(format(v,fmt))
            return checked(''.join(parts))
        if isinstance(n,ast.BinOp):return op(type(n.op),val(n.left),val(n.right))
        if isinstance(n,ast.UnaryOp) and type(n.op) in (ast.Not,ast.USub,ast.UAdd):
            return {ast.Not:operator.not_,ast.USub:operator.neg,ast.UAdd:operator.pos}[type(n.op)](val(n.operand))
        if isinstance(n,ast.IfExp):return val(n.body if val(n.test) else n.orelse)
        if isinstance(n,ast.BoolOp):
            for e in n.values:
                x=val(e)
                if bool(x)==isinstance(n.op,ast.Or):break
            return x
        if isinstance(n,ast.Compare):
            x=val(n.left)
            for kind,m in zip(n.ops,n.comparators):
                y=val(m)
                if not op(type(kind),x,y):return False
                x=y
            return True
        if isinstance(n,ast.Call) and isinstance(n.func,ast.Name):
            key=n.func.id
            params=[]
            for a in n.args:
                if key=='role' and len(params)==2 and isinstance(a,ast.Constant) and a.value is None:
                    params.append(None)
                    continue
                if isinstance(a,ast.Starred):params.extend(val(a.value))
                else:params.append(val(a))
            if key in functions:
                fn=functions[key]
                args=[p.arg for p in fn.args.args]
                need(len(params)<=len(args),'Excess arguments to '+key)
                scope=dict(zip(args[len(args)-len(fn.args.defaults):],[val(d)for d in fn.args.defaults]))
                scope.update(zip(args,params))
                scope.update({p.arg:val(p.value) for p in n.keywords})
                need(set(scope)==set(args),'Missing argument in '+key)
                return block(fn.body,scope)
            need(not n.keywords,'Use positional arguments')
            if key in ('t','r','c','d','l','a','member','group','finish','vignette','inlay','etch','frame','relief','port','wire','measure','items','link','role','pigment','field','icon','motif','pinpoint','signatures','carry','junction','depict','carve'):return command(key,params)
            need(key in FUN,'Unsupported function '+key)
            if key== 'str':need(len(params)==1 and type(params[0]) in (int,float,str),'Use scalar strings')
            return checked(FUN[key](*params))
        raise ValueError('Unsupported expression '+type(n).__name__)
    def block(nodes,env):
        nonlocal line,fuel
        for n in nodes:
            line=n.lineno;fuel-=1
            need(fuel>0,'Program limit')
            if isinstance(n,ast.Assign):
                x=expr(n.value,env)
                for lhs in n.targets:bind(lhs,x,env)
            elif isinstance(n,ast.AugAssign) and isinstance(n.target,ast.Name):
                bind(n.target,op(type(n.op),expr(n.target,env),expr(n.value,env)),env)
            elif isinstance(n,ast.FunctionDef):
                need(not n.decorator_list and not n.args.vararg and not n.args.kwarg,'Simple functions only')
                functions[n.name]=n
            elif isinstance(n,ast.Expr):expr(n.value,env)
            elif isinstance(n,ast.If):
                out=block(n.body if expr(n.test,env) else n.orelse,env)
                if out is not None:return out
            elif isinstance(n,ast.For):
                for v in expr(n.iter,env):
                    fuel-=1;need(fuel>0,'Loop limit')
                    bind(n.target,v,env)
                    out=block(n.body,env)
                    if out is not None:return out
            elif isinstance(n,ast.Return):return expr(n.value,env) if n.value else None
            elif not isinstance(n,ast.Pass):raise ValueError('Unsupported statement '+type(n).__name__)
    try:
        names.update(pi=math.pi)
        block(ast.parse(source).body,names)
    except (TypeError,KeyError,IndexError,ValueError,SyntaxError,ArithmeticError,RecursionError) as e:
        raise ValueError('Drawing line '+str(getattr(e,'lineno',line))+': '+str(e)[:145]) from None
    for layer in set(layers.values())|{e[1] for e in identity_kit.events if e[0]=='icon'}:
        if not groups[layer]:del groups[layer]
    if optical and frames:
        from .print_design import frame
        for g,index,args in frames:
            x,y,w,h=args[:4]
            clear=[u for u,v in ports.values() if abs(v-y)<3 and x<=u<=x+w]
            if any(ref in (g,g+':T',g+':top') for _,_,r in requests for ref in r[:2]):clear.append(x+w/2)
            if clear:groups[g][index:index+2]=frame(style,*args,clear=clear)
    if rough:
        from .pictorial import schematic
        from .pictorial import triage
        rough_data=dict(groups=groups,states=list(inventory),members=members,sites=subjects.sites,
                        height=output.get('height',profile['layout']['width_pt']),junctions=junctions,links=links)
        image,issues=schematic(rough_data,profile['layout']['width_pt'],style)
        return image,' / '.join([issues,*triage(rough_data,profile)])
    need(output and groups,'Call finish after the drawing')
    if output['detail'] not in groups:
        # A unique member can be examined inside a larger focus, without a duplicate on paper.
        address=output['detail']
        matches=[(g,k) for g,k,_ in members if address in (k,g+'/'+k)]
        need(len(matches)==1,'Use a distinct existing group or unique member for finish detail: '+str(address))
        identifier='memberDetail'
        while identifier in groups:identifier+='X'
        output.update(detail=identifier,detail_member=matches[0])
    attached=attach_contours(groups,members,requests,links) if optical else []
    for series,expected in inventory.items():
        active=[(i,pos) for s,i,pos in members if s==series]
        need([i for i,_ in active]==expected,'Member mismatch '+series+' expected '+str(expected))
        for idx,(key,start) in enumerate(active):
            end=active[idx+1][1] if idx+1<len(active) else len(groups[series])
            body=groups[series][start:end]
            need(any(row[0] in ('d','c','r')for row in body) and sum(row[0]!='t' for row in body)>=2,
                 'Need an illustrated mark for '+series+' '+key)
    result=dict(output,groups=groups,states=list(inventory),members=members)
    if attached:result["contour_bindings"]=attached
    if ports or requests:result.update(ports=ports,links=links)
    if subjects.sites:
        need(not spots,'Keep the illustration in the process itself')
        subjects.finish(result)
        result['portrait_style']=style
    if requests:
        from .print_design import resolve_links
        if profile and profile.get('visual_profile',{}).get('edge_clearance'):
            result['_attached']=True
        resolve_links(result,profile or {'layout':{'width_pt':1300},'style':style},requests)
    if continuity:result['continuity']=continuity
    if junctions:
        for tag in junctions:
            incoming={item['source'] for item in links if item['target']==tag}
            outgoing={item['target'] for item in links if item['source']==tag}
            need(incoming and outgoing and len(incoming|outgoing)>=3,
                 'Connect each junction to distinct inputs and outputs: '+tag)
        result['junctions']=junctions
    if identity_kit.roles:
        result['identity']=dict(roles=identity_kit.roles,uses=identity_kit.events)
    if identity_kit.icons:
        need(not spots,'Use role icons or legacy inlays in one drawing')
        spots=identity_kit.icons
        result['identity']['icons']=spots
    if spots:result['spots']=spots
    if profile:
        if profile.get('visual_profile',{}).get('edge_clearance'):
            raised=[]
            for group,rows in groups.items():
                for i,row in enumerate(rows):
                    if row[0] in ('l','a') and len(row)>=7 and 0<row[2]<.4:
                        raised.append([group,i,row[2]])
                        row[2]=.4
            if raised:result['minimum_stroke']=raised
        if optical:result['clearance']=optical_fit(result,profile['style'],profile['layout']['width_pt'])
        result['_style']=profile['style']
        result['_precise']=profile.get('visual_profile',{}).get('edge_clearance',False)
        result['routes']=safe_paths(result,profile['layout']['width_pt'])
        result.pop('_style')
        result.pop('_precise')
        if any(bindings):
            from .concept_art import assign
            result['inlays']=assign(result,profile,bindings)
    if profile and profile.get('visual_profile',{}).get('art_study') and not result.get('spots'):
        result['reference_only']=True
    if aliases:
        from .pictorial import identify_insets
        identify_insets(result,aliases)
    if optical and profile:
        from .pictorial import trim_empty_footer
        trim_empty_footer(result,profile['layout']['width_pt'],style)
    if result.get('detail_member'):
        g,k=result['detail_member']
        start=next(i for a,b,i in members if a==g and b==k)
        end=min([i for a,b,i in members if a==g and i>start]+[len(groups[g])])
        result['detail_member']=[g,k]
        result['detail_range']=[g,start,end,result['detail']]
    subjects.align(result)
    for event in links:
        row=groups[event['group']][event['row']]
        need(row[0]=='a' and row[3:5]==ports[event['source']] and row[-2:]==ports[event['target']],
             'Connector lost a registered endpoint')
    return result


BRIEF="""Work as a scientific illustrator. Return ONLY a small drawing program. No markdown. This is a safe drawing language with Python syntax. It is NOT a Python runtime. No libraries, attributes, classes, comprehensions, while, lambdas, I/O or tools. Use ordinary assignments, list/tuple/dict literals, indexing, arithmetic, simple def with positional arguments, if/else, for and return. Functions available: range, enumerate, zip, min, max, abs, round, len, str, int, sin, cos, sqrt, pi, simple f-strings. No list mutation. Your own functions may use default arguments. No import. Every coordinate in print points, origin upper left.
group('uniqueName') switches drawing to a named layer. Names alphanumeric, begin with a letter. Groups paint in order first opened. member('stateName','identity') opens a member of the corresponding state group and switches drawing into that group. Draw EVERY listed identity exactly once in order for each named state (not just a word: two or more non-text marks including a shape, visually distinct). One member per object, not per subpart. Do not call group with a state name. You design the actual shape and location of each. Derive related states with shared drawing functions to conserve count and visual identity. Extra layers for local illustrations, frames, arrows or lettering need group, not member.
DRAW LIKE A SCIENTIFIC ILLUSTRATOR. Use generous lively color, visual depth only when meaningful and beautifully differentiated original contours; the scientific task governs style. Build a striking and detailed central object, with a clearly drawn internal operation, using your own reusable function. Make its change self-evident. Avoid interchangeable process cards, ribbons of tags and pale outlines. Link each claim to an actual visible operation. Frame related calculations or modules with short integral labels. No extra descriptive lines.
items('stateName') returns the ordered identities. measure('label',pt,face) measures type. Inside a drawing group, frame(x,y,w,h,'heading',ink,pt=11) gives an open frame with fitted heading in the top rule; allow 10pt free above. relief([x1,y1,x2,y2,x3,y3,...],dx,dy,faceColor,sideColor,ink) draws a cut form with the supplied original polygon. All built-ins positional.
For each meaningful arrow use link('groupOrState/identity:R','otherGroup:L',ink,1). A reference can be an actual group name or a specific state/identity. Suffix :L :R :T :B selects attachment side, e.g. 'lens:B'. The compiler derives endpoints from the drawn contours and routes between them. For a custom path first define port('ID',x,y) on each endpoint, then wire('fromID','toID',ink,width,optional intermediate x,y pairs). Name ports uniquely. A port ID can also be a link endpoint. Draw connectors in group('Wiring') or other dedicated groups. Keep 18pt clear for each arrow. Use actual member identity for individual transfers. Never draw a shaft by hand to an estimated location. Show branch membership with distinct ports and no crossings. Do not make one condition appear downstream of its alternative.
Only when a separate complete copy truly explains the change: immediately after member('newState',sameID), call carry('previousState',dx,dy) to reuse that complete illustrated object translated by dx,dy. Use only with a unique matching ID in a finished source state. Optional 4th argument maps exact old labels to replacements or ['cover',ink] to mask just that label. Split fields that change into separate t calls first. Carry includes shapes, labels, l and absolute M L H V Q C Z paths. Keep arrows separate. Explicitly show removed elements at the point of removal. In a connector group, junction(name,x,y,ink) creates a named, visible port. Wire it to multiple incoming and one outgoing port or vice versa. Use it for a real branch or rejoin; unrelated crossings remain unmarked. Place the bypass at its true re-entry, never at the end of the next operation. Keep all conditions on their exact path.
Make an original visual identity for this paper before placing marks. Reuse its silhouettes, strokes and inks at changes of scale. Place detail on actual objects, do not build a grid of cards. Use these native calls:
role(name,'#hex') once per semantic identity. pigment(name,key) returns 'accent' (your exact ink), 'line' (readable edge), 'ink' (text), 'tone' or 'wash'. Carry the same identity into local frames, ports and routes. Distinguish shape or texture too.
motif(name,cx,cy,side,'M...Z',face,edge) stamps a bespoke editable path in a local 0..100 square. Only absolute M L H V Q C Z. Face/edge are pigment keys or 'none'. Layer paths in your own function. Require a visible change at each operation.
In annotation group before its contents: field(name,x,y,w,h,'Title',cut) gives a tinted logic boundary, measured 11pt heading with a 21pt reserved head. Choose cut 'tab', 'arch' or 'rail' or draw your own contour. Never give each step a matching panel. In annotation group after objects: pinpoint(name,targetX,targetY,labelCenterX,labelCenterY,'short name') makes a fine non-causal leader to a physical feature. Keep labels clear. Transfer arrows use link/wire.
Six-digit hex colors with #, or 'none'. Drawing functions:
r(x,y,width,height,fill,stroke,cornerRadius=0)
c(cx,cy,radius,fill,stroke)
d('SVG path M...L...Z',fill,stroke,strokeWidth)
l(stroke,width,x1,y1,x2,y2,...) polyline
etch(ink,width,n,x0,y0,x1,y1,x2,y2,x3,y3) optional penwork: n fine lines joining corresponding points of two edges (0 to 1 and 2 to 3), 2–24 lines. Use only where this describes form and clear of labels.
t(centerX,baselineY,'short label',size,ink) optional sixth argument 'bold' or 'serif'. Centered, not left-aligned. Use 10–12pt direct labels. No TeX commands. Keep every label clear of strokes, with room for 0.54em/letter and 1.4em line height. Each label AT MOST six words or 39 characters. No footnotes, sentence stacks, explainer bars or title+subtitle.
End with finish(height,'focusStateName','detailGroupName','short visual choice','how to read marks'). Focus must be one of the named states. Detail must be a DIFFERENT compact group or exact unique member name containing a visible local illustration, not the entire drawing or text.
End with an informative print-width composition. Place actual inputs, active decisions and outputs. Spend the most room on one decisive act, including its mechanics. Use an enlarged inset when justified. Choose every direction, colour and shape from the mechanism. Attach outcomes and exceptions unambiguously. Use terse labels at source size. No headers followed by captions. No empty links. Verify the worked example, exceptions and each endpoint before submitting."""


def illustrate(base,chain,info,caller,parent,selected,sample,alternative,critique,*,rejected=None):
    import json
    from .design_run import paint,read,store,parse,sha
    from .atelier import draw
    from .communication import png
    from .divergence import raster,vector
    records=ledger(selected['inventory'])
    study=read(parent/'explore/ideas.json')
    facts=study['facts']
    from .concept_art import artwork,place,witness
    from .pictorial import directions,compact_editor,canvas_contract
    evidence=witness(info,facts)
    from .print_design import brief,build_guide
    from .iconography import commission_roles,bind_roles
    sheet=artwork(parent)
    prepared=commission_roles(selected,sheet is not None)
    context=brief(selected,study,info,sheet)
    prompt=BRIEF+'\n'+build_guide(context)+'\nManuscript facts: '+json.dumps(facts,ensure_ascii=False)+'\nSupporting passages: '+evidence
    images=[sample]
    if critique:
        reference=rejected or parent
        images.append(reference/'canvas/figure.png')
        prompt+='\nThe second image is the rejected drawing from this study. Resolve every issue from both readers. Use the original ledger. Keep its successful visual language. Rework the specific misunderstood actions. Every distinct signal needs its own local source and destination. A box perimeter is insufficient for a connection to an individual member. Recompose any part necessary but do not restart thoughtlessly.\n'+json.dumps(critique,ensure_ascii=False)
        prompt+='\nKeep the verified objects, freely recompose the identified trouble spots. Give alternatives the correct consumers and let the difficult action occupy the working area. Reuse the art family.'
    from .pictorial import action_brief,editor_notes
    prompt+='\n'+action_brief(selected,info['layout']['width_pt'])
    prompt+='\nOptional impress(role,x,y,width,height,[[path,fill,edge,width],...]) draws a bespoke layered scene inside the CURRENT member at (left,top) in a local 0..100 square stretched to any ratio. Absolute M L H V Q C Z paths. Fill/edge are local pigment keys or hex or none. Stroke width stays in print points. Use your own silhouette, interior constructions and layers. Leave a blank white opening for any depict. Free to draw directly in page units instead.'
    if sheet:images.append(sheet)
    if prepared:prompt+='\n'+directions(prepared,sheet is not None)
    elif sheet:prompt+='\n'+directions('Declare role(name,ink,tile) first.',True)
    else:prompt+='\nNo commissioned art available. Draw with native ink.'
    prompt+='\n'+canvas_contract(info['layout']['width_pt'])
    start,previous=getattr(chain,'restore',(0,''))
    code=previous
    if start:
        # The existing artists and their cost remain in the ledger. Send one corrected
        # proof to a print editor; do not restart selection or commission a new asset.
        try:
            proof,issues=program(previous,records,info,rough=True)
            path=base/('attempt-'+str(start)+'.png')
            path.write_bytes(proof)
            images=[path]
        except (ValueError,KeyError,IndexError,TypeError,SyntaxError) as error:
            issues=str(error); images=[]
        try:
            trial=program(previous,records,info,optical=True)
            rendered=paint(trial,info,alternative)
            if sheet:place(rendered,sheet,trial.get('spots'))
            path=base/('attempt-'+str(start)+'.png')
            path.write_bytes(rendered['figure.png'])
            images=[path]
        except (ValueError,KeyError,IndexError,TypeError,SyntaxError) as error:
            issues=str(error)+' / '+issues
        prompt=compact_editor(info['layout']['width_pt'],selected,facts,previous,issues)
        prompt+='\nCorrected compiler accepts both mappings and ordered edit pairs for carry. Inspect the diagnostic plate. Pending link() routes are omitted there. Keep the actual source object identities. Do not create new evidence. Check the full method and fix disconnected consumers.\n'+BRIEF+'\n'+evidence
    from .design_run import LIMITS,tally
    attempts=min(6,start+LIMITS['calls']-tally(base)['calls']-4) if not critique else 3
    if start:attempts=min(attempts,start+3)
    if (base/'brief/origin.json').exists():
        attempts=min(attempts,LIMITS['calls']-tally(parent)['calls']-2)
    need(attempts>=2,'Reserve the independent reader budget first')
    for i in range(start,attempts):
        chain.next('canvas')
        if i>=2 and (base/('return-'+str(i)+'.json')).exists():
            repeated=read(base/('return-'+str(i)+'.json'))['issue']
            if repeated==read(base/('return-'+str(i-1)+'.json'))['issue']:
                prompt+='\nLast two attempts failed identically. Give one COMPLETE replacement program. Resolve the root cause before adding detail. No new scientific objects or notes.\n'+BRIEF
        if i and sheet:
            prompt+='\nKeep commissioned subjects in the process. carve(role,outline,detail) uses absolute 0..100 M L Q C H V Z. depict(role,cx,cy,side) inside member. Roles already bound: '+prepared
        sid,raw=caller(base,'canvas'+str(i+1),prompt,images)
        files=None;candidate=None
        try:
            if previous and raw.strip().removeprefix('```json').strip().startswith('{'):
                changes=parse(raw).get('replace',[])
                need(isinstance(changes,list),'Expected replacement pairs')
                work=previous
                for old,new in changes:
                    if old and old not in work and new and new in work:continue
                    need(old and work.count(old)==1,'Patch must match one source fragment: '+old[:90])
                    work=work.replace(old,new,1)
                code=work
            else:
                code=raw
            code=bind_roles(code,prepared)
            candidate=program(code,records,info,optical=True)
            files=paint(candidate,info,alternative)
            if sheet and candidate.get('spots') and not candidate.get('subjects'):
                raise ValueError('Move generated illustrations into participating members using carve and depict. Never attach them to an external legend.')
            if sheet:
                place(files,sheet,candidate.get('spots'))
            else:need(not candidate.get('spots'),'No sheet available')
            if i==0:
                from .pictorial import print_delta
                print_facts=print_delta(candidate,selected)
                raise ValueError('Inspect the proof. Check each action against original. Repair unchanged copies that should show a change. Repeats: '+
                    str(print_facts['unchanged_copies'])[:140]+' Counts by subject: '+str(print_facts['cast'])[:140])
            chain.seal('canvas',dict(files,**{'illustration.txt':code,'maker.json':dict(worker=sid,attempt=i+1)}))
            return
        except (ValueError,KeyError,IndexError,TypeError,SyntaxError) as exc:
            issue=str(exc)[:540]
            if issue.startswith('Drawing line'):
                line=re.search(r'line (\d+)',issue)
                if line:
                    n=int(line[1])
                    issue+=' near '+str(code.splitlines()[max(n-2,0):n+1])[:220]
            store(base/('return-'+str(i+1)+'.json'),dict(issue=issue,worker=sid))
            if i==attempts-1:raise
            previous=code
            images=[]
            try:
                try:
                    candidate=program(code,records,info,optical=True)
                except (ValueError,KeyError,IndexError,TypeError):
                    candidate=program(code,records)
                picture=draw(info['layout']['width_pt'],candidate['height'],candidate['groups'],info['style'],sketch=True)[0]
                path=base/('attempt-'+str(i+1)+'.png')
                if files and 'placement.json' in files:
                    preview=files['figure.png']
                else:
                    preview=png(raster(vector(picture),1120))
                    if sheet and candidate.get('spots'):
                        from .concept_art import proof
                        try:preview=proof(picture,sheet,candidate['spots'],candidate)
                        except ValueError as err:issue+='; illustration preview: '+str(err)[:150]
                path.write_bytes(preview)
                images=[path]
            except (ValueError,KeyError,IndexError,TypeError,SyntaxError):
                try:
                    preview,report=program(code,records,info,rough=True)
                    path=base/('attempt-'+str(i+1)+'.png')
                    path.write_bytes(preview)
                    images=[path]
                    issue+=' / diagnostic only (before routing): '+report
                except (ValueError,KeyError,IndexError,TypeError,SyntaxError):
                    pass
            prompt=compact_editor(info['layout']['width_pt'],selected,facts,previous,issue)+editor_notes(selected,candidate)


def safe_paths(data,width):
    """Detour occluded shafts, preserving endpoints and scientific membership."""
    import heapq
    from .atelier import shape,label
    import fitz
    groups=data['groups']
    bounds=[]
    seq=data['members']
    for i,(sid,identity,start) in enumerate(seq):
        rows=groups[sid]
        end=next((p for name,_,p in seq[i+1:] if name==sid),len(rows))
        boxes=[]
        for item in rows[start:end]:
            if item[0]=='r' and item[5]!='none':
                _,x,y,w,h,*_=item
                boxes.append((x,y,x+w,y+h))
            elif item[0]=='c' and item[4]!='none':
                _,x,y,r,*_=item
                boxes.append((x-r,y-r,x+r,y+r))
            elif item[0]=='d' and item[2]!='none':
                raw=shape(item,[])
                svg=f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{data["height"]}">{raw}</svg>'
                with fitz.open(stream=svg.encode(),filetype='svg') as d:
                    boxes.extend(tuple(p['rect']) for p in d[0].get_drawings())
        for box in boxes:
            x,y,u,v=box
            if u-x>=8 and v-y>=8 and not any(b[0]<=x and b[1]<=y and b[2]>=u and b[3]>=v and b!=box for b in boxes):
                bounds.append((box,sid+'/'+identity))
    for tile,x,y,side in data.get('identity',{}).get('icons',[]):
        d=side/2+1
        bounds.append(((x-d,y-d,x+d,y+d),'role icon '+str(tile)))
    # A label on an unrelated passage is also an obstacle. Endpoints remain fixed.
    from .atelier import ink
    style=data.get('_style')
    if style:
        for rows in groups.values():
            for row in rows:
                if row[0]=='t':
                    _,x,y,s,pt,col,*w=row
                    record=label(s,style,pt,x,y,w[0] if w else 'normal',0,ink(col),True)[2]
                    x,y,u,v=record['box']
                    pad=1.8 if data.get('subjects') and not any(x-2 <= a <= u+2 and y-2 <= b <= v+2 for a,b in data.get('ports',{}).values()) else 0
                    bounds.append(((x-pad,y-pad,u+pad,v+pad),'label '+s))
    def contains(b,p,eps=0):
        return b[0]+eps<p[0]<b[2]-eps and b[1]+eps<p[1]<b[3]-eps
    def intersects(b,a,z):
        lo,hi=0.,1.
        for j in (0,1):
            step=z[j]-a[j]
            if abs(step)<1e-8:
                if not b[j]<a[j]<b[j+2]:return False
                continue
            t,u=(b[j]-a[j])/step,(b[j+2]-a[j])/step
            lo=max(lo,min(t,u));hi=min(hi,max(t,u))
        return lo<hi-1e-6
    def edge_cost(a,b,prior):
        cost=0
        for p,q in prior:
            for i in (0,1):
                j=1-i
                if a[i]==b[i] and p[i]==q[i] and abs(p[i]-a[i])<3:
                    if min(max(a[j],b[j]),max(p[j],q[j]))>max(min(a[j],b[j]),min(p[j],q[j])):
                        cost+=90
                if a[i]==b[i] and p[j]==q[j] and min(a[j],b[j])<p[j]<max(a[j],b[j]) and min(p[i],q[i])<a[i]<max(p[i],q[i]):
                    cost+=45
        return cost
    def reroute(a,z,obs,prior,pts,*,spacing=3,turns=False,free=False):
        padded=[]
        for b in obs:
            outer=(b[0]-spacing,b[1]-spacing,b[2]+spacing,b[3]+spacing)
            padded.append(b if contains(outer,a) or contains(outer,z) else outer)
        obs=padded
        nudge=7
        def axes(i,lim):
            if turns:
                points={float(a[i]),float(z[i]),1.,lim-1.}
                for c in (a,z):
                    points.update((c[i]-6,c[i]+6))
                points.update(v for b in obs for v in (b[i]-.4,b[i+2]+.4))
                return sorted(x for x in points if 0<=x<=lim)
            return sorted(x for x in {a[i],z[i],*[v for b in obs for v in (b[i]-nudge,b[i+2]+nudge)]} if 0<=x<=lim)
        xs,ys=axes(0,width),axes(1,data['height'])
        need(len(xs)*len(ys)<=65000 and len(obs)<=500,'Route search too large')
        root=(xs.index(a[0]),ys.index(a[1]))
        visit=[(0,0,root,-1,[a])];costs={};steps=0
        while visit:
            _,g,pos,axis,path=heapq.heappop(visit)
            if g>=costs.get((pos,axis),float('inf')):continue
            costs[pos,axis]=g
            steps+=1
            if steps>20000:break
            pt=path[-1]
            if pt==z:
                if len(path)>1 and math.dist(path[-2],pt)>=5:return path
                continue
            for i,sign in [(0,1),(0,-1),(1,1),(1,-1)]:
                q=list(pos);q[i]+=sign
                if not (0<=q[0]<len(xs) and 0<=q[1]<len(ys)):continue
                b=(xs[q[0]],ys[q[1]])
                if not free and b==z and (z[i]-pts[-2][i])*sign<=0:continue
                if not free and pt==a and (pts[1][i]-a[i])*sign<=0:continue
                if any(intersects(rect,pt,b) for rect in obs):continue
                if i==axis and (pt[i]-path[-2][i])*sign<=0:continue
                add=math.dist(pt,b)+(14 if axis not in (-1,i) else 0)+edge_cost(pt,b,prior)
                if g+add>=costs.get((tuple(q),i),float('inf')):continue
                ext=(path[:-1] if axis==i else path)+[b]
                if b==z and math.dist(ext[-2],b)<5:continue
                heapq.heappush(visit,(g+add+abs(b[0]-z[0])+abs(b[1]-z[1]),g+add,tuple(q),i,ext))
        raise ValueError('Reposition arrow endpoints to clear obstacles '+str((a,z)))
    actions=[];prior=[]
    for group,rows in groups.items():
        for k,row in enumerate(rows):
            if row[0]!='a':continue
            pts=list(zip(row[3::2],row[4::2]))
            need(len(pts)>1,'Empty arrow')
            a,z=pts[0],pts[-1]
            # Do not move arrows drawn inside one inventoried detail.
            relevant=[(b,n) for b,n in bounds if not (contains(b,a,.8) or contains(b,z,.8))]
            hit=[n for b,n in relevant if any(intersects((b[0]+.6,b[1]+.6,b[2]-.6,b[3]-.6),v,w) for v,w in zip(pts,pts[1:]))]
            if hit:
                obstacles=[b for b,_ in relevant]
                try:new=reroute(a,z,obstacles,prior,pts)
                except ValueError:
                    if not data.get('_precise'):raise
                    try:new=reroute(a,z,obstacles,prior,pts,spacing=1.25,turns=True)
                    except ValueError:
                        # Try a tangential exit, keeping both terminal marks fixed. Include
                        # both terminal bodies so that no alternative can cut back into them.
                        terminals=[b for b,_ in bounds if any(contains(b,p,-.8) for p in (a,z))]
                        need(not any(contains(b,p,.8) for b in terminals for p in (a,z)),
                             f'Move port to visible edge at {a} or {z}')
                        new=reroute(a,z,obstacles+terminals,prior,pts,spacing=1.25,turns=True,free=True)
                rows[k]=row[:3]+[x for pair in new for x in pair]
                actions.append(dict(group=group,index=k,blocked=hit,before=[list(p)for p in pts],after=[list(p)for p in new]))
                pts=new
            prior.extend(zip(pts,pts[1:]))
    return actions


def align_headers(rows,labels,style):
    """Centre a title between an actual flat shoulder and the closest lower hairline."""
    import fitz
    from .atelier import shape
    from .concept_batch import svg
    if not rows or rows[0][0]!='d' or rows[0][2]=='none':return []
    with fitz.open(stream=svg(1300,780,shape(rows[0],[])).encode(),filetype='svg') as doc:
        paths=doc[0].get_drawings()
    if len(paths)!=1 or len(paths[0]['items'])<6:return []
    box=paths[0]['rect']
    if box.width<64 or box.height<40:return []
    headers=[]
    for edge in paths[0]['items']:
        if edge[0]!='l':continue
        a,b=edge[1:3]
        if a.y!=b.y or a.y>box.y0+.22*box.height or abs(a.x-b.x)<.55*box.width:continue
        for idx,rec,rect in labels:
            if not (min(a.x,b.x)<rect.x1 and max(a.x,b.x)>rect.x0 and
                    rect.y0-1<=a.y<rect.y1 and rect.width<box.width-6):continue
            dividers=[r[4] for r in rows if r[0]=='l' and len(r)==7 and r[4]==r[6] and
                      r[3]<rect.x0<rect.x1<r[5] and a.y<r[4]<a.y+2*rec['pt']]
            if not dividers:continue
            bottom=min(dividers)
            dy=(a.y+bottom-rect.y0-rect.y1)*.5
            if bottom-a.y<rect.height+1.6 or not 0<dy<=rec['pt']*.45:continue
            moved=rect+(0,dy,0,dy)
            if any(moved.intersects(r) for j,_,r in labels if idx!=j):continue
            rows[idx][2]+=dy
            rect.y0+=dy
            rect.y1+=dy
            headers.append(dict(index=idx,baseline=round(dy,3)))
    return headers


def fit_rules(rows,labels,bodies,group):
    """Fit thin interior rulings only, never leaders, arrows, ports or outlines."""
    import fitz
    edits=[]
    for idx,row in enumerate(rows):
        if row[0]!='l' or len(row)!=7:continue
        _,_,thick,x,y,u,v=row
        if y!=v or u-x<15 or thick>.75:continue
        hosts=[b for b in bodies if b.x0<x<u<b.x1 and b.y0<y<b.y1 and
               .68*b.width<u-x and b.width<310]
        if not hosts:continue
        frame=min(hosts,key=lambda b:b.width*b.height)
        local=[r for _,_,r in labels if r.x0<u and x<r.x1 and r.intersects(frame)]
        if not any(b.y0-.4<y<b.y1+.4 for b in local):continue
        def free(pos):
            if not frame.y0+1.2<=pos<=frame.y1-1.2:return False
            if any(r.y0-1<pos<r.y1+1 for r in local):return False
            if any(b.y0-1<pos<b.y1+1 and b.x0<u and x<b.x1 for b in bodies
                   if b!=frame and frame.contains(b)):return False
            return not any(other[0]=='l' and len(other)==7 and j!=idx and
                           other[4]==other[6] and abs(other[4]-pos)<2 and
                           other[3]<u and x<other[5] for j,other in enumerate(rows))
        # A move may clear the incoming overlap, but never cross an unrelated label.
        options=[y+sign*step/4 for step in range(1,25) for sign in (-1,1)]
        for pos in options:
            if not free(pos):continue
            if any(min(y,pos)<(r.y0+r.y1)/2<max(y,pos) and not r.y0<=y<=r.y1 for r in local):continue
            row[4]=row[6]=pos
            edits.append(dict(group=group,index=idx,rule_shift=pos-y))
            break
    return edits


def optical_fit(data,style,width):
    """Preserve short local cancellation marks with glyph clearance. Never cut a connector."""
    import fitz
    from .atelier import shape,label,ink
    from .pictorial import run_in_heading
    edits=run_in_heading(data,style,width) if data.get('subjects') else []
    for group,rows in data['groups'].items():
        labels=[];bodies=[]
        for idx,row in enumerate(rows):
            if row[0]=='t':
                _,x,y,s,size,col,*rest=row
                spec=label(s,style,size,x,y,rest[0] if rest else 'normal',0,ink(col),True)[2]
                labels.append((idx,spec,fitz.Rect(spec['box'])))
            elif row[0] in ('d','r','c'):
                mark=shape(row,[])
                markup=f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{data["height"]}">{mark}</svg>'
                with fitz.open(stream=markup.encode(),filetype='svg') as doc:
                    bodies.extend(p['rect'] for p in doc[0].get_drawings() if p['rect'].width>=10 and p['rect'].height>=10)
        for idx,rec,rect in labels:
            if len(rec['text'])<3:continue
            # Small overhang of a long label into an adjacent object, never a label within it.
            for box in bodies:
                if rect.intersects(box) and rect.x0>box.x0 and rect.x1>box.x1:
                    dx=box.x1+2.5-rect.x0
                    if 0<dx<=rec['pt']*1.5 and rect.x1+dx<width-1:
                        moved=rect+(dx,0,dx,0)
                        if any(moved.intersects(other)for j,_,other in labels if j!=idx):continue
                        rows[idx][1]+=dx
                        rect=moved
                        edits.append(dict(group=group,index=idx,shift=dx))
        edits.extend(dict(group=group,**v) for v in align_headers(rows,labels,style))
        edits.extend(fit_rules(rows,labels,bodies,group))
        for idx in range(len(rows)-1,-1,-1):
            row=rows[idx]
            if row[0]!='l' or len(row)!=7:continue
            _,_,thick,x,y,u,v=row
            dx,dy=u-x,v-y
            if not 0.55<=abs(dx)/max(.01,abs(dy))<=1.8:continue
            for _,rec,r in labels:
                if len(rec['text'])>2 or not 1.3*rec['pt']<=math.hypot(dx,dy)<=4*rec['pt']:continue
                mid=fitz.Point((x+u)/2,(y+v)/2)
                if not (mid in r+(-1,-1,1,1) and any(
                    fitz.Point(x,y) in b+(-1,-1,1,1) and fitz.Point(u,v) in b+(-1,-1,1,1)
                    and b.width<5*rec['pt'] and b.height<5*rec['pt'] for b in bodies)):continue
                lo,hi=0.,1.
                for start,step,left,right in ((x,dx,r.x0,r.x1),(y,dy,r.y0,r.y1)):
                    a,b=sorted(((left-1.5-start)/step,(right+1.5-start)/step))
                    lo=max(lo,a);hi=min(hi,b)
                if not .12<lo<hi<.88:continue
                rows[idx:idx+1]=[row[:5]+[x+lo*dx,y+lo*dy],row[:3]+[x+hi*dx,y+hi*dy,u,v]]
                for entry in data['members']:
                    if entry[0]==group and entry[2]>idx:entry[2]+=1
                edits.append(dict(group=group,index=idx,knockout=rec['text']))
                break
    return edits
