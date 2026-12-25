"""Reproducible method-figure geometry and area-ordered ink on uncoated paper.

Only named structural scopes enter the tone curve. Evidence, glyphs and data marks
retain their authored colours. No reference image or manuscript is retrieved here.
"""
from __future__ import annotations

from functools import lru_cache
from math import isfinite
import re

from .review_contracts import need
from .scientific_color import contrast, digest, hexcolor, luminance, rgb


def _frame(mark):
    _, name, x, y, w, h, *_ = mark
    need(all(isinstance(t, (int, float)) and not isinstance(t, bool) and isfinite(t)
             for t in (x, y, w, h)) and w > 0 and h > 0, 'Invalid anchor frame')
    slot = [name, x, y, w, h]
    style = _structure(mark[6] if len(mark) > 6 else {})
    return slot + ([style] if style else [])


def _structure(style):
    # Copy only geometry. Never place another paper's words into a new study.
    result = {k: style[k] for k in ('cut', 'taper') if k in style}
    nested = [_frame(m) for m in style.get('inside', []) if m[0] == 'scope']
    if nested:
        result['inside'] = [['scope', *child[:5], child[5] if len(child) > 5 else {}]
                            for child in nested]
    if style.get('transfers'):
        result['transfers'] = [{k: step[k] for k in ('from','to','via') if k in step}
                               for step in style['transfers']]
    return result


def _route(v, signals):
    spec = {**v, **signals.get(v.get('signal'), {})}
    if 'carry' in spec:
        route = {'carry': spec['carry']}
    else:
        route = spec.get('via', 'default')
    return [v['from'], v['to'], route]


def _layout(node):
    if isinstance(node, str):
        return node
    result = {k: node[k] for k in ('axis', 'gap', 'pad', 'align') if k in node}
    result['items'] = [_layout(child) for child in node['items']]
    for field in ('under', 'over'):
        marks = [_frame(m) for m in node.get(field, []) if m[0] == 'scope']
        if marks:
            result[field] = [['scope', *m[:5], m[5] if len(m)>5 else {}] for m in marks]
    if 'scope' in node:
        s = node['scope']
        result['scope'] = dict(_structure(s), id=s['id'], header=s.get('header', s.get('pt', 10)+3 if s.get('title') else 0))
    return result


def geometry(data):
    """Extract a reusable scaffold. No labels, example text, source quotes or assets."""
    figures = {}
    for name, parts in data['figures'].items():
        layout = data.get('layout', {}).get(name)
        need(layout, 'Anchor needs a composed layout for '+name)
        slots = {}
        for key, part in parts.items():
            scopes = [_frame(m) for row in ('under', 'marks') for m in part.get(row, []) if m[0] == 'scope']
            slots[key] = dict(size=[part['w'], part['h']], scopes=scopes)
            under = sum(m[0]=='scope' for m in part.get('under', []))
            if under:
                slots[key]['under_count'] = under
        plan = data.get('academic', {}).get(name) or {}
        signals = data.get('logic', {}).get(name, {}).get('signals', {})
        routes = {key: _route(v, signals)
                  for key, v in data.get('logic', {}).get(name, {}).get('facts', {}).items()
                  if 'at' not in v and 'from' in v and 'to' in v}
        need(any(s['scopes'] for s in slots.values()), 'Anchor needs named scopes for '+name)
        figures[name] = dict(layout=_layout(layout), parts=slots, routes=routes,
                             stages=sorted(plan.get('groups', [])),
                             secondary=sorted(plan.get('secondary_groups', [])))
    need(figures, 'An empty drawing cannot be a reference')
    return figures


def validate(anchor):
    need(isinstance(anchor, dict) and anchor.get('format') == 'method-anchor-v1'
         and isinstance(anchor.get('geometry'), dict) and anchor['geometry']
         and digest({k: v for k, v in anchor.items() if k != 'sha256'}) == anchor.get('sha256'),
         'Invalid or modified geometry anchor')
    return anchor['geometry']


def changes(old, new):
    """Describe differences at frame and connection granularity for explicit forks."""
    delta = []
    for name in sorted(set(old) | set(new)):
        if name not in old or name not in new:
            delta.append(name)
            continue
        a, b = old[name], new[name]
        for field in ('layout', 'stages', 'secondary'):
            if a[field] != b[field]:
                delta.append(name+'/'+field)
        for key in sorted(set(a['parts']) | set(b['parts'])):
            x, y = [o['parts'].get(key, {}) for o in (a, b)]
            prefix = name+'/'+key+'/'
            if x.get('under_count') != y.get('under_count'):
                delta.append(prefix+'under')
            if x.get('size') != y.get('size'):
                delta.append(prefix+'size')
            if [m[0] for m in x.get('scopes', [])] != [m[0] for m in y.get('scopes', [])]:
                delta.append(prefix+'order')
            left, right = [{m[0]: m[1:] for m in z.get('scopes', [])} for z in (x, y)]
            delta.extend(prefix+k for k in sorted(set(left) | set(right)) if left.get(k) != right.get(k))
        delta.extend(name+'/port/'+k for k in sorted(set(a['routes']) | set(b['routes']))
                     if a['routes'].get(k) != b['routes'].get(k))
    return delta


def freeze(data, parent=None):
    if 'data' in data and 'figures' not in data:
        data = data['data']  # compiled studies/<id>/source.json
    drawing = geometry(data)
    result = dict(format='method-anchor-v1', geometry=drawing)
    if parent is not None:
        result.update(changes=changes(validate(parent), drawing), parent=parent['sha256'])
    result['sha256'] = digest(result)
    return result


def bind(data, anchor):
    original = validate(anchor)
    previous = data.get('geometry_anchor')
    if previous and previous['sha256'] != anchor['sha256']:
        need(anchor.get('parent') == previous['sha256'],
             'Fork the previously pinned anchor before changing geometry')
    current = geometry(data)
    delta = changes(original, current)
    need(current == original, 'Anchor mismatch; review the layout and explicitly fork if intended: '+', '.join(delta))
    data['geometry_anchor'] = dict(sha256=anchor['sha256'], geometry_hash=digest(current),
                                   changes=anchor.get('changes', []), parent=anchor.get('parent'))


def scaffold(anchor):
    """Editable slots only. Re-author scientific facts and objects before rendering."""
    output = dict(figures={}, layout={}, academic={}, port_guides={})
    for name, spec in validate(anchor).items():
        plan = dict(groups=spec['stages'], secondary_groups=spec['secondary'])
        output['academic'][name] = plan
        output['layout'][name] = spec['layout']
        output['port_guides'][name] = spec['routes']
        parts = output['figures'][name] = {}
        for key, part in spec['parts'].items():
            marks = [['scope', *s[:5], dict(s[5] if len(s)>5 else {},
                           role='group' if key+'_'+s[0] in plan['groups'] else 'plain')]
                     for s in part['scopes']]
            split = part.get('under_count', 0)
            parts[key] = dict(w=part['size'][0], h=part['size'][1], under=marks[:split], marks=marks[split:])
    return output


@lru_cache(maxsize=4096)
def face(base, ink, area):
    """A large backing receives less pigment. Use a continuous curve in square points."""
    need(isfinite(area) and area > 0, 'Invalid area for relief')
    floor = 4.5*(luminance(ink)+.05)-.05
    need(floor < .98, 'Relief needs darker text ink for 4.5:1 contrast')
    target = min(.955, .565 + .430*area/(area+6300))
    target = max(target, floor+.004)
    # Stay on the original pigment-to-paper ray, including when the swatch
    # supplied by the author is itself a very light dilution.
    pigment = [1-v for v in rgb(base)]
    if min(pigment) == max(pigment) == 0:
        pigment = [1-v for v in rgb(ink)]
    lo, hi = 0., 1/min(v for v in pigment if v)
    for _ in range(20):
        mid = (lo+hi)*.5
        candidate = hexcolor(1-mid*v for v in pigment)
        if luminance(candidate) < target:
            hi = mid
        else:
            lo = mid
    # Recover sub-step lightness lost in 8-bit rounding without a hue jump.
    seed = [round(v*255) for v in rgb(hexcolor(1-lo*v for v in pigment))]
    options = []
    for r in range(-2, 3):
        for g in range(-1, 2):
            for b in range(-2, 3):
                c = hexcolor((v+d)/255 for v, d in zip(seed, (r, g, b)))
                if contrast(ink, c) >= 4.5:
                    options.append((abs(luminance(c)-target)+.00013*(abs(r)+abs(g)+abs(b)), c))
    need(options, 'Relief contrast below 4.5:1')
    return min(options)[1]


def card_surface(score, name, level, bounds, contour):
    """Editable print layers, back to front. Ports always refer to the front face.

    A short coloured edge and a fainter contact footprint model paper thickness.
    Use no blur, gradient or off-slide duplicate. Stages and supporting groups stay
    flat. A directional silhouette keeps its authored edge instead of a box.
    """
    p = score.p
    taper, paper, ink, weight, dash, cut, radius = contour
    x, y, w, h = bounds.x, bounds.y, bounds.w, bounds.h
    token = name if re.fullmatch('[A-Za-z0-9_-]+', name) and '--' not in name else digest(name)[:16]
    group = 'relief-' + token
    if group in p.ids:
        group += '-' + str(len(p.ids))
    depth = dict(group=group, layers=['face'])
    # Confine the footprint to the actual canvas and any nested local frame.
    # In a tight slot, remove the backing before touching the front geometry.
    right = min(score.area[0], p.w-p.dx) - x - w
    below = min(score.area[1], p.h-p.dy) - y - h
    scale = min(1., w/22, h/22, (right-.35)/1.46, (below-.35)/2.52)
    raised = level == 'L2' and scale >= .6 and not (cut or taper or dash)
    with p.group(group):
        for parent in p.parents:
            parent.set('data-level', level)
        if raised:
            def shade(amount):
                return hexcolor(a+(b-a)*amount for a,b in zip(rgb(paper),rgb(ink)))
            depth.update(layers=['contact', 'edge', 'face', 'light'],
                         contact=shade(.12), edge=shade(.43), light='#FFFFFF',
                         dx_pt=round(1.46*scale,3), dy_pt=round(2.52*scale,3))
            for layer, ratio in (('contact',1.), ('edge',.71)):
                p.rect(x+depth['dx_pt']*ratio, y+depth['dy_pt']*ratio,
                       w, h, depth[layer], None, 0, radius)
        score.outline(bounds, *contour)
        if raised:
            # The single inset glint follows the upper-left corner, never
            # encircles the card or enters the connector registry.
            u, v = x+1., y+1.
            r = max(0., radius-1.)
            p.path(f'M{u} {y+h-2.8} V{v+r} Q{u} {v} {u+r} {v} H{x+w-2.8}',
                   None, depth['light'], .72)
        for parent in p.parents:
            need(len(parent)==len(depth['layers']), 'Unexpected relief layer count')
            for node, layer in zip(parent,depth['layers']):
                node.set('id', group+'--'+layer)
    return depth


def audit(scopes, ink):
    rows = []
    for key, slot in scopes.items():
        if 'pigment' not in slot:
            continue
        area = slot['bounds'][2]*slot['bounds'][3]
        color = slot['fill']
        rows.append(dict(frame=key, area_pt2=area, original=slot['pigment'], fill=color,
                         luminance=round(luminance(color), 6), contrast=round(contrast(ink, color), 4)))
    rows.sort(key=lambda row: (row['area_pt2'], row['frame']))
    # A tolerance below one sRGB step is for nearly identical frame sizes.
    inversions = [[a['frame'], b['frame']] for i, a in enumerate(rows) for b in rows[i+1:]
                  if a['area_pt2'] < b['area_pt2'] and a['luminance'] > b['luminance']+.002]
    need(not inversions, 'Larger relief faces must be lighter: '+str(inversions))
    need(all(r['contrast'] >= 4.5 for r in rows), 'Relief text contrast below 4.5:1')
    report = dict(version=1, frames=rows, inversions=inversions, tolerance=.002)
    depths = {k: v['card_surface'] for k,v in scopes.items() if 'card_surface' in v}
    if depths:
        raised = []
        for k, depth in depths.items():
            if depth['layers'] == ['face']:
                continue
            need(scopes[k]['level']=='L2' and depth['layers']==['contact','edge','face','light'],
                 'Reserve the raised edge for the main operation')
            need(luminance(depth['edge']) < luminance(depth['contact']) <
                 luminance(scopes[k]['fill']) < luminance(depth['light']),
                 'Check paper edge and highlight contrast')
            raised.append(k)
        report['card_depth'] = dict(version=1, raised=raised, surfaces=len(depths))
    return report
