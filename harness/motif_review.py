"""Local art direction and a read-only review of the native SVG proof.

Report where a silhouette recurs. Counts alone cannot distinguish an identity
or a data encoding from a generic illustration. Never delete or recolor marks.
"""
from __future__ import annotations

from collections import Counter, defaultdict
import hashlib
import re
from xml.etree import ElementTree as ET

from .review_contracts import need


def validate(records, nodes):
    need(isinstance(records, list) and records, 'motifs must be a nonempty array')
    for item in records:
        need(isinstance(item, dict) and item.get('role') in ('identity', 'count', 'operation'),
             'Use identity, count or operation for each motif')
        for field in ('family', 'reason'):
            need(isinstance(item.get(field), str) and item[field].strip(), 'Missing motif '+field)
        ids = item.get('cards')
        need(isinstance(ids, list) and ids and all(isinstance(n, str) and n in nodes for n in ids)
             and len(set(ids)) == len(ids), 'Bind each motif to distinct real flow nodes')


def instructions(plan, quote):
    lines = ['','## 卡内插画与跨图复用','',
             '先回答哪一个物件在何处发生变化。试画同位对照、载体细节和算子结构三种局部，'
             '在实印尺寸选择最不易误读的画法。不要把通用文件、机器人或齿轮当成算法。',
             '用轮廓和负形区别动作，用定位点保持身份，细节只解释状态。计数序列简化重复单元，展开一个关键操作。'
             '让最小差异在去字和灰度稿里仍能找到。科学几何、数量、文字、符号和箭头用原生可编辑图元。',
             '分别填写 illustration.cards 与 flow.emphasis，插画覆盖范围不等于重点。'
             '同物件可重复，异义同形需复看，换色或缩放不算新的表达。'
             '读 study.motifs。多篇用 figures motifs --svg 汇总实际轮廓，结合原稿与去字稿逐项判断。']
    if plan:
        lines.extend(['- 本稿对象 '+quote(plan['object']), '- 局部变化 '+quote(plan['change'])])
        for record in plan.get('motifs', []):
            lines.append('- 复用说明 '+quote(record))
    return lines


def _silhouette(path):
    """Describe a multi-segment outline in its own local bounding box."""
    from fontTools.pens.recordingPen import RecordingPen
    from fontTools.svgLib.path import parse_path
    pen = RecordingPen()
    parse_path(path, pen)
    data = pen.value
    points = [point for _, args in data for point in args]
    if len(points) < 5:
        return
    xs, ys = zip(*points)
    x, y, w, h = min(xs), min(ys), max(xs)-min(xs), max(ys)-min(ys)
    if min(w, h) < 1.5:
        return
    def unit(p):
        return round((p[0]-x)/w*16), round((p[1]-y)/h*16)
    # Recognize the clipped corner even when the paper size or cut varies.
    polygon = {unit(p) for p in points}
    corners = {(0,0), (0,16), (16,16)}
    if (len(polygon) == 5 and corners <= polygon and
            any(0 < a < 16 and b == 0 for a,b in polygon) and
            any(a == 16 and 0 < b < 16 for a,b in polygon) and
            all(op in ('moveTo','lineTo','closePath','endPath') for op,_ in data)):
        family = 'cut-top-right'
    else:
        if len(polygon) <= 4:
            return
        key = [(op, [unit(p) for p in args]) for op, args in data]
        family = 'path-'+hashlib.sha256(repr(key).encode()).hexdigest()[:12]
    return family, (x+w/2, y+h/2)


def inspect(svg, plan=None):
    """Inspect generated native proofs only. Skip unsupported subtrees explicitly."""
    try:
        root = ET.parse(svg).getroot()
    except ET.ParseError as e:
        raise ValueError('Invalid SVG XML') from e
    need(root.tag.split('}')[-1] == 'svg', 'Expected SVG root')
    cards, objects, repeated = {}, [], defaultdict(Counter)
    omitted = Counter()
    heavy = []
    def visit(el, x, y):
        tag = el.tag.split('}')[-1]
        if tag in ('text','defs','clipPath','metadata','title','desc') or 'data-latex' in el.attrib:
            return
        if tag in ('image','use','foreignObject'):
            omitted[tag] += 1
            return
        if el.get('transform'):
            tr = re.fullmatch(r'\s*translate\(([^()]+)\)\s*', el.get('transform'))
            if not tr:
                omitted['transform'] += 1
                return
            shift = [float(s) for s in re.split(r'[,\s]+', tr[1].strip())]
            x += shift[0]
            y += shift[1] if len(shift)>1 else 0
        ident = el.get('id','')
        if tag=='g' and ident.startswith('relief-'):
            if el.get('data-level') != 'L1':
                face = next((r for r in el if r.get('id') == ident+'--face'),None)
                if face is not None and face.tag.split('}')[-1] == 'rect':
                    name = ident[len('relief-'):]
                    cards[name] = (x+float(face.get('x',0)), y+float(face.get('y',0)),
                                   float(face.get('width')),float(face.get('height')))
                    if float(face.get('stroke-width',0)) >= 1:
                        heavy.append(name)
            return
        if tag=='path' and el.get('d'):
            try:
                shape = _silhouette(el.get('d'))
            except (ValueError,TypeError,IndexError,NotImplementedError,ZeroDivisionError,AssertionError):
                omitted['path'] += 1
                return
            if shape:
                key,(mx,my) = shape
                objects.append((key,x+mx,y+my))
        if tag in ('rect','circle','ellipse'):
            if tag=='rect':
                w,h = float(el.get('width')),float(el.get('height'))
                mx,my = float(el.get('x',0))+w/2,float(el.get('y',0))+h/2
            else:
                w,h = 2*float(el.get('rx',el.get('r'))),2*float(el.get('ry',el.get('r')))
                mx,my = float(el.get('cx',0)),float(el.get('cy',0))
            if min(w,h)>=1 and max(w,h)<=28:
                objects.append((f'unit/{tag}/{round(w,1)}x{round(h,1)}',x+mx,y+my))
        for child in el:
            visit(child,x,y)
    visit(root,0,0)
    regions = sorted(cards,key=lambda k:cards[k][2]*cards[k][3])
    for family,x,y in objects:
        slot = next((k for k in regions if cards[k][0]<=x<=cards[k][0]+cards[k][2]
                     and cards[k][1]<=y<=cards[k][1]+cards[k][3]),None)
        if slot is not None or not cards:
            repeated[family][slot or 'unbound'] += 1
    families = {k:dict(v) for k,v in sorted(repeated.items()) if not k.startswith('unit/')}
    units = [{'card':c,'unit':k,'count':v} for k,counts in sorted(repeated.items())
             if k.startswith('unit/') for c,v in counts.items() if v>=6]
    warnings = []
    if len(cards)>=4 and len(heavy)*2>len(cards):
        warnings.append('Check competing outlines at print size. Separate focal cards from illustrated cards.')
    if any(len(counts)>1 for counts in families.values()):
        warnings.append('Compare recurring silhouettes across cards with identity and count evidence.')
    if omitted:
        warnings.append('Inspect unsupported elements visually. This inventory is partial.')
    return dict(version=1, scope='native SVG paths and repeated small units, not a semantic verdict',
                cards=len(cards),heavy_cards=heavy, silhouettes=families,
                repeated_units=units, omitted=dict(omitted), declarations=(plan or {}).get('motifs',[]),
                warnings=warnings)


def compare(paths):
    """Report common silhouettes across the explicitly supplied set, never a global store."""
    need(paths and len(set(p.resolve() for p in paths)) == len(paths),
         'Provide one or more distinct native SVG proofs with --svg')
    files, shared = [], defaultdict(dict)
    for i,path in enumerate(paths,1):
        need(path.is_file() and path.suffix.lower()=='.svg', 'Expected native .svg proof')
        report = inspect(path)
        files.append(dict(index=i, file=path.name, **report))
        for family,cards in report['silhouettes'].items():
            shared[family][str(i)] = cards
    return dict(status='pass', decision='review', approved=False, files=files,
                cross_figure={k:v for k,v in sorted(shared.items()) if len(v)>1},
                next='Check repeated shapes in the text-free figures. Retain identity and count encodings. '
                     'Reconsider generic stand-ins for unrelated actions. An empty list does not certify originality.')
