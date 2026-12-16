"""Mechanism-first authoring. The paper supplies the operations, never a layout."""
from __future__ import annotations

import re
from .method_reading import clean
from .review_contracts import need

BRIEF = """Before sketching, trace the whole path from a real input to each output. For each distinct core mechanism, work out what the reader must see INSIDE it. Use the paper's rule to separate two plausible readings. Follow the same object before, during and after, including exceptions and what stays fixed. Show the actual operation in your thumbnails, no text substitute. Add atelier.depth as a map of your own short operation IDs to [[1-based fact numbers],input state,decisive visual action,output state]. Use compact phrases. Cover every fact, group related evidence, keep distinct mechanisms distinct. Never invent data or branches."""

GUIDE = """The operation plan predates the layout. Implement each ID once in its owner's marks with ["unfold",id,x,y] and scene.details[id]={"marks":[local native marks]}. Source and purpose for these IDs are automatic. Show the input, working rule and changed object reaching its consumer. Invent geometry and composition. For stateful pieces you can draw both states with ["turn",piece,x1,y1,x2,y2,"veil",field,ink] (or select/replace with usual arguments). For a selection use ["sift",track,dx,dy,[pieceIDs],[x,y],[x,y,[retainedIDs],optionalEmptySlotMarks],...] to draw the original and successive subsets on the same pitch. Slots stay registered. No fabricated measurements. Use other native geometry freely. These operations are local marks inside an unfold only. Changing the rendition must preserve the plan."""

BLIND = '只看匿名图，不看正文与图注，不猜论文题目。沿每条路径复述输入到输出。对各核心操作说出依据、对象前后、保持不变的部分与去向。看不出的地方记入 uncertainty，不补猜。'
CRITIC = ' For each study name an internal operation the eye can follow and the most consequential missing intermediate state. Suggest a visual solution, not more notes.'


def plan(study,info=None):
    """Only the author partitions evidence. Order and repeated owners are significant."""
    facts=study.get('facts')
    need(isinstance(facts,list) and facts,'Supply quoted manuscript facts')
    for f in facts:
        need(isinstance(f,dict) and all(isinstance(f.get(k),str) and f[k].strip()
             for k in ('quote','rule','owner','effect','next')),'Give each fact an owner, rule, effect and consumer')
        if info is not None:
            page=str(f.get('page'))
            norm=lambda s:re.sub(r'\s+','',clean(s)).casefold()
            excerpt=norm(f['quote'])
            need(page in info['text'] and len(excerpt)>=7 and excerpt in norm(info['text'][page]),
                 'Unknown manuscript evidence on page '+page)
    notes=study.get('atelier')
    units=notes.get('depth') if isinstance(notes,dict) else None
    need(isinstance(units,dict) and units,'Plan the internal operations before composition')
    covered=set()
    for key,item in units.items():
        need(isinstance(key,str) and key.strip() and isinstance(item,list) and len(item)==4,
             'Each operation needs [fact IDs, input, visual action, output]')
        ids,*parts=item
        need(isinstance(ids,list) and ids and all(type(i)==int and 1<=i<=len(facts) for i in ids)
             and len(ids)==len(set(ids)),'Invalid fact IDs for '+key)
        need(all(isinstance(s,str) and s.strip() for s in parts) and len(set(parts))==3,
             'Describe the visible change in '+key)
        covered.update(ids)
    missing=set(range(1,len(facts)+1))-covered
    need(not missing,'Unassigned manuscript facts '+str(sorted(missing)))
    return units


def context(study,info=None):
    return dict(_edition=9,_depth=plan(study,info),_facts=[f['page'] for f in study['facts']])


def bind(studies,bank):
    """Compile the brief into the actual local drawing, including after an edit."""
    depth=bank.get('_depth',{})
    missing=depth.keys()-studies.keys()
    need(not missing,'Missing internal drawings '+str(sorted(missing)))
    bound=dict(studies)
    for key,(refs,before,act,after) in depth.items():
        row=studies[key]
        need(isinstance(row,dict) and row.get('source',refs)==refs,'Changed evidence for '+key)
        bound[key]=dict(row,source=refs,shows=act)
    return bound


def views(row,x,y):
    """Two views share data, never an inferred semantic edit."""
    if row[0]=='turn':
        _,piece,a,b,c,d,op,*args=row
        need(op in ('veil','select','replace') and (a,b)!=(c,d),'Show distinct views of the live piece')
        yield ['show',piece,x+a,y+b]
        yield [op,piece,x+c,y+d,*args]
    else:
        _,key,dx,dy,order,start,*stages=row
        need(stages and len(start)==2,'Show the source and the actual selection')
        yield ['register',key,x+start[0],y+start[1],dx,dy,order]
        previous=order
        for a,b,kept,*blank in stages:
            need(isinstance(kept,list) and set(kept)<=set(previous),'Cannot restore a removed item within a selection')
            yield ['subset',key,x+a,y+b,kept,*blank]
            previous=kept


def audit_prompt(depth,recheck=False):
    if not depth:return ''
    # No excerpts, cues or expected answers are provided before the blind read.
    basis='按本次新画面独立核对，不冒充盲读。' if recheck else '第一项须逐字摘自你已封存的 recall，首读未见则留空。'
    fields='[具体图上位置和变化,是否清楚]' if recheck else '[首读原话,具体图上位置和变化,是否清楚]'
    return ('\n在 JSON 中另加 mechanisms，逐项按编号填写'+fields+'，末项为布尔值。'+basis+
        '独立反查正文中遗漏的机制。核对每处作用依据、前后状态、保留对象、分支和去向。任何一处靠读正文才猜出都要 REVISE。操作编号与核对范围 '+
        ' | '.join(k+' '+v[2] for k,v in depth.items())+'\n')


def reconcile(record,depth,blind=None):
    if not depth:return
    checks=record.get('mechanisms')
    if blind is not None:need(isinstance(blind.get('recall'),str),'Need the sealed free reading')
    need(isinstance(checks,dict) and checks.keys()==depth.keys(),'Read every planned operation independently')
    for key,row in checks.items():
        need(isinstance(row,list) and len(row)==(2 if blind is None else 3),'Incomplete mechanism reading '+key)
        cue,ok=row[-2:]
        need(isinstance(cue,str) and cue.strip() and type(ok)==bool,'Locate the operation '+key)
        if blind is not None:
            excerpt=row[0]
            need(isinstance(excerpt,str) and excerpt in blind['recall'] and (not ok or excerpt.strip()),
                 'Unsupported first-read attribution '+key)
        need(ok or record['decision']=='REVISE','Unresolved mechanism '+key)


def prior(base):
    from .production import read
    src=base/'source/run.json'
    if not src.exists() or read(src).get('art_edition',0)<9:return {}
    return plan(read(base/'explore/ideas.json'))
