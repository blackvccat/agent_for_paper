"""Check the actual connected polylines, after layout and local transforms.

This is not a scientific validator. The edge register keeps the meaning and
source next to the measured path for the reader who will do that check.
"""
from __future__ import annotations

from itertools import combinations
from math import hypot

from .scientific_color import digest

EPS = .001  # pt


def _sub(a, b):
    return a[0]-b[0], a[1]-b[1]


def _cross(a, b):
    return a[0]*b[1]-a[1]*b[0]


def _contact(a, b, c, d):
    """Do not count two paths merely ending at the same port as a crossing."""
    u, v, w = _sub(b,a), _sub(d,c), _sub(c,a)
    lu, lv = hypot(*u), hypot(*v)
    if min(lu,lv) <= EPS:
        return
    det = _cross(u,v)
    if abs(det) <= EPS*max(lu,lv):
        if abs(_cross(u,w)) <= EPS*lu:
            axis = int(abs(u[1]) > abs(u[0]))
            x,y = sorted([a[axis],b[axis]])
            p,q = sorted([c[axis],d[axis]])
            if min(y,q)-max(x,p) > EPS:
                return 'overlap'
        return
    t, s = _cross(w,v)/det, _cross(w,u)/det
    if -EPS <= t*lu <= lu+EPS and -EPS <= s*lv <= lv+EPS:
        if EPS < t*lu < lu-EPS or EPS < s*lv < lv-EPS:
            return 'crossing'


def _inside(a, b, box):
    """Clip to the rectangle interior. Ports on its boundary are legal."""
    lo, hi = 0., 1.
    for p,q,l,r in zip(a,b,box[:2],box[2:]):
        low, high = l+EPS, r-EPS
        if abs(q-p) < EPS:
            if not low < p < high:
                return False
        else:
            left, right = sorted([(low-p)/(q-p),(high-p)/(q-p)])
            lo, hi = max(lo,left), min(hi,right)
    return hi > lo+1e-8


def audit(routes, scopes, labels=(), owners=None):
    """Inspect resolved paths, not the requested 'auto' or relative bend recipe."""
    owners = owners or {}
    failures, warnings, rows, lines = [], [], [], []
    for i, path in enumerate(routes):
        name = owners.get(i, 'path-'+str(i))
        a,b = path['ends']
        pts = [a,*path.get('bends',[]),b]
        row = dict(id=name, ports=path['ports'], points=pts)
        rows.append(row)
        if 'bends' not in path:
            warnings.append([name,'curve: inspect manually'])
            continue
        segments = list(zip(pts,pts[1:]))
        lines.append((name,segments))
        direct = hypot(*_sub(a,b))
        length = sum(hypot(*_sub(x,y)) for x,y in segments)
        row.update(bends=len(pts)-2, length_pt=round(length,3))
        if len(pts)>4 or length > 1.65*direct:
            warnings.append([name,'review bypass'])
        if any(min(abs(x[0]-y[0]),abs(x[1]-y[1]))>EPS for x,y in segments):
            warnings.append([name,'oblique'])
        for key, frame in scopes.items():
            if frame.get('level')=='L1':
                continue
            x,y,w,h = frame['bounds']
            box = (x,y,x+w,y+h)
            # A real internal port or a port nested in a parent may leave that
            # parent. A boundary port must still point outward.
            if any(x+EPS<q[0]<x+w-EPS and y+EPS<q[1]<y+h-EPS for q in (a,b)):
                continue
            if any(_inside(p,q,box) for p,q in segments):
                issue = [name,'through card',key]
                # A cut-away corner is not a solid rectangle.
                (warnings if frame.get('taper') or frame.get('cut') else failures).append(issue)
        for text,_,box in labels:
            if any(_inside(p,q,box) for p,q in segments):
                failures.append([name,'through label',text])
        for j,(x,y) in enumerate(segments):
            for p,q in segments[j+1:]:
                if _contact(x,y,p,q):
                    failures.append([name,'self-intersection'])
    for (k,lhs),(other,rhs) in combinations(lines,2):
        hits = {_contact(x,y,p,q) for x,y in lhs for p,q in rhs}
        for hit in sorted(hits-{None}):
            failures.append([k,hit,other])
    return dict(version=1, paths=rows, sha256=digest(rows),
                bends=sum(r.get('bends',0) for r in rows),
                straight=sum(r.get('bends')==0 for r in rows),
                warnings=warnings, failures=failures)


def report(score, roles, routes, prompt_hash=None):
    """Include a portable visual fingerprint and named actions for the author."""
    artist = roles['artist']
    refs = {i:k for k,indices in routes.items() for i in indices}
    check = audit(score.paths, artist['scopes'], score.p.labels, refs)
    faces = artist['relief']
    evidence = {x['id']:x for x in roles['researcher']['sources']}
    for row in check['paths']:
        fact = evidence.get(row['id'])
        if fact:
            row.update(page=fact['page'], meaning=fact['meaning'])
    plan = getattr(score,'method_flow',None)
    if plan:
        from .method_flow import trace, reading_warnings
        check['flow'] = trace(plan,check['paths'])
        check['warnings'].extend(reading_warnings(check['paths'],artist['scopes']))
    check['visual_sha256'] = digest(dict(routes=check['sha256'], relief=faces,
                                          scopes=artist['scopes'], size=artist['print_pt']))
    if prompt_hash:
        check['task_prompt_sha256'] = prompt_hash
    roles['reviewer']['routing'] = check
    issues = ['Resolve route: '+' / '.join(map(str,x)) for x in check['failures']]
    for key in faces['card_depth']['flat_cards']:
        issues.append('Reserve right and bottom paper space for '+key)
    if routes:
        for k in ('unreachable','dead_ends','off_path'):
            if roles['reviewer'][k]:
                issues.append('Trace '+k+': '+', '.join(roles['reviewer'][k]))
    return issues


def replay_record(notes, source_sha256, folder):
    """Versioned, path-free proof hashes. Only the author should keep this sidecar."""
    from hashlib import sha256
    items = {}
    for key, note in notes.items():
        check = note['reviewer'].get('routing')
        if check:
            files = {ext:sha256((folder/f'proof-{key}.{ext}').read_bytes()).hexdigest()
                     for ext in ('svg','png','pptx')}
            items[key] = dict(visual=check['visual_sha256'],
                              prompt=check.get('task_prompt_sha256'), files=files)
    return dict(format='method-replay-v1', paper=source_sha256, figures=items)


def compare(expected, result):
    """Report differences by figure and layer. Do not silently update the control."""
    from .review_contracts import need
    need(isinstance(expected,dict) and expected.get('format')=='method-replay-v1',
         'Use the saved replay.json, not a geometry anchor')
    need(expected.get('paper')==result['paper'], 'Replay source PDF changed')
    figures = expected.get('figures')
    need(isinstance(figures,dict) and figures and figures.keys()==result['figures'].keys(),
         'Replay figure selection changed')
    changes = []
    for k, item in result['figures'].items():
        old = figures[k]
        need(isinstance(old,dict) and isinstance(old.get('files'),dict),'Invalid replay file set')
        changes.extend(k+'/'+name for name in ('visual','prompt') if old.get(name)!=item[name])
        changes.extend(k+'/'+ext for ext,val in item['files'].items() if old['files'].get(ext)!=val)
    need(not changes, 'Replay mismatch: '+', '.join(changes))
