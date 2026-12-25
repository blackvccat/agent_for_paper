"""A manuscript-bound drawing prompt and checks on the actual text-free proof."""
from math import ceil, floor
from .review_contracts import need

FIELDS = (('mechanism','解释的动作'), ('object','跟踪的对象与识别特征'),
          ('invariant','并排对照时保留什么'), ('change','画出改变结论的细节'),
          ('test','去字后请另一位读者回答'))


def validate(plan, flow):
    need(isinstance(plan,dict) and plan.get('version')==1, 'Invalid illustration plan')
    nodes = {edge[port] for edge in flow['edges'].values() for port in ('from','to')}
    for key,_ in FIELDS:
        need(isinstance(plan.get(key),str) and plan[key].strip(), 'Missing illustration.'+key)
    def group(keys):
        return (isinstance(keys,list) and all(isinstance(k,str) and k in nodes for k in keys)
                and len(keys)==len(set(keys)))
    need(group(plan.get('cards')) and plan['cards'], 'Identify the illustrated cards in the flow')
    need(group(plan.get('quiet',[])), 'Unknown quiet card')
    if 'motifs' in plan:
        from .motif_review import validate as validate_motifs
        validate_motifs(plan['motifs'], nodes)
    pairs=plan.get('peers',[])
    need(isinstance(pairs,list) and all(group(pair) and len(pair)==2 for pair in pairs),
         'Each peer pair requires two different flow nodes')
    return plan


def prepare(brief, reading):
    """Derive a first pass only from the author's reading. Never infer new results."""
    if (not isinstance(brief,dict) or brief.get('mode','draw') not in ('draw','revise')
            or 'flow' not in brief or brief.get('interior_version')==0):
        return brief
    from .method_flow import validate as check_flow
    flow=check_flow(brief['flow'])
    plan=brief.get('illustration',flow.get('illustration'))
    if plan is None:
        modules=list(reading.get('modules',{}).values())
        parts=[m.get('visual_plan') or {} for m in modules]
        def join(items, default):
            return ' / '.join(str(t) for t in items if t) or default
        first=next(iter(flow['edges'].values()))
        plan=dict(version=1,mechanism=reading['profile']['purpose'],
                  object=join([s.get('retain') for s in parts],first['signal']),
                  invariant=join([m.get('invariant') for m in modules],'对照原文标清不变部分'),
                  change=join([s.get('depict') for s in parts],first['when']),
                  test='能否指出变化发生处，排除误读？'+join([s.get('avoid') for s in parts],'从结果回溯每个必要输入。'),
                  cards=list(dict.fromkeys(flow.get('emphasis') or [first['to']])),draft=True)
    return dict(brief,flow=dict(flow,illustration=validate(plan,flow)))


def prompt(plan,quote):
    lines=['','## 画前先确定同一对象怎样变化','']
    lines.extend('- '+title+' '+quote(plan[key]) for key,title in FIELDS)
    lines.extend(['- 首批去字校样 '+quote(plan['cards']),
                  '- 收减卡面彩度 '+quote(plan.get('quiet',[])),
                  '- 对齐视觉权重 '+quote(plan.get('peers',[])), '',
                  '比较三种构图。先做一处实宽局部，固定对象轮廓和参照，只改变有证据的字段。'
                  '让原生图形讲清输入、动作和结果。精确数学和触发条件就地标注。避免把术语换成通用图标。'
                  '图例、符号和色相都不能单独承担判定。不要添加虚构样本、测量值或无依据的连线。',
                  '沿用同稿锚点。依次对照卡内插画、纸面明暗、端口汇合。分区最浅，功能卡都有短纸边和贴影，'
                  '内槽用细边、对齐和遮挡，最强局部对比留给证据。先看实际栏宽去字与灰度，再核对公式和出口。'
                  '记录实际读图分歧。检查 PPTX 的分组、可编辑文字、卡内物件和跨卡连接。'])
    # Old readings must render the original byte-for-byte brief for replay.
    if 'motifs' in plan:
        from .motif_review import instructions
        lines.extend(instructions(plan, quote))
    if plan.get('draft'):
        lines.append('以上为从阅读记录提取的初稿。按原文明确关键卡片和变化部位，必要时补写 brief.illustration 再生成。')
    return lines


def inspect_proof(plan, artist, path):
    """Measure visible interior contrast, excluding the rim. Never score scientific truth."""
    from PIL import Image
    scopes=artist['scopes']
    cards={}
    warnings=[]
    with Image.open(path) as im:
        pixels=im.convert('RGB')
        sx,sy=[s/t for s,t in zip(im.size,artist['print_pt'])]
        for key in plan['cards']:
            slot=scopes.get(key)
            need(slot and slot.get('level')!='L1','Missing illustrated card '+key)
            x,y,w,h=slot['bounds']
            inset=min(2.5,min(w,h)*.22)
            rect=(max(0,ceil((x+inset)*sx)),max(0,ceil((y+inset)*sy)),
                  min(im.width,floor((x+w-inset)*sx)),min(im.height,floor((y+h-inset)*sy)))
            need(rect[0]<rect[2] and rect[1]<rect[3],'No visible interior on '+key)
            fill=bytes.fromhex(slot['fill'][1:])
            count=sum(1 for p in range(rect[0],rect[2]) for q in range(rect[1],rect[3])
                      if max(a-b for a,b in zip(fill,pixels.getpixel((p,q))))>=36)
            cards[key]=dict(interior_px=list(rect),dark_px=count)
            if count<4:
                warnings.append(key+': inspect the text-free proof for a missing operation')
    tones={r['frame']:r for r in artist['relief']['frames']}
    peers=[]
    for a,b in plan.get('peers',[]):
        delta=abs(tones[a]['oklab_chroma']-tones[b]['oklab_chroma'])
        peers.append(dict(pair=[a,b],delta_C=round(delta,5)))
        if delta>.012:
            warnings.append(a+' / '+b+': compare peer salience at print size')
    return dict(version=1,cards=cards,peers=peers,warnings=warnings,question=plan['test'])
