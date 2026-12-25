"""Bind a pre-drawing scientific plan to resolved named routes, independently of geometry."""
from collections import defaultdict
import re
from .review_contracts import need
from .scientific_color import digest


def validate(plan):
    need(isinstance(plan, dict) and plan.get('version') == 1, 'Expected flow version 1')
    edges = plan.get('edges')
    need(isinstance(edges, dict) and edges, 'Plan each cross-card edge first')
    nodes = set()
    for key, row in edges.items():
        need(isinstance(key, str) and re.fullmatch(r'[A-Za-z0-9_-]+', key)
             and isinstance(row, dict), 'Invalid flow edge id')
        for field in ('from', 'to', 'signal', 'when'):
            val = row.get(field)
            need(isinstance(val, str) and val.strip(), f'{key}: missing {field}')
        need(type(row.get('page')) is int and row['page'] > 0, f'{key}: expected PDF page')
        need(row['from'] != row['to'], f'{key}: give separate source and destination nodes')
        nodes.update((row['from'], row['to']))
    for field in ('terminal', 'emphasis'):
        names = plan.get(field, [])
        need(isinstance(names, list) and all(isinstance(n,str) and n in nodes for n in names),
             'Unknown flow node in '+field)
    blocked = plan.get('forbid', [])
    need(isinstance(blocked, list) and all(isinstance(p,list) and len(p)==2 and
         all(isinstance(n,str) and n in nodes for n in p) for p in blocked), 'Invalid forbidden path')
    if 'illustration' in plan:
        from .interior import validate as check_interior
        check_interior(plan['illustration'],plan)
    return plan


def trace(plan, rows):
    """Require actual directed end objects and evidence pages, not merely an edge count."""
    validate(plan)
    edges = plan['edges']
    by_id = {r['id']:r for r in rows}
    need(len(by_id)==len(rows), 'More than one line for the same flow ID')
    need(set(by_id)==set(edges), 'Unplanned or missing routes: '+', '.join(sorted(set(edges)^set(by_id))))
    graph = defaultdict(set)
    for key, spec in edges.items():
        row = by_id[key]
        a,b = spec['from'],spec['to']
        need([port.split('.')[0] for port in row['ports']]==[a,b], 'Changed endpoints: '+key)
        need(str(row.get('page'))==str(spec['page']), 'Changed source page: '+key)
        graph[a].add(b)
        row.update(signal=spec['signal'], when=spec['when'])
    for stop in plan.get('terminal', []):
        need(not graph[stop], 'Terminal has an outgoing edge: '+stop)
    for first, last in plan.get('forbid', []):
        pending, seen = [first], set()
        while pending:
            node = pending.pop()
            if node in seen:
                continue
            need(node != last, f'Forbidden dependency: {first} to {last}')
            seen.add(node)
            pending.extend(graph[node])
    return dict(version=1, sha256=digest(plan), checked=len(rows),
                terminal=plan.get('terminal',[]), forbid=plan.get('forbid',[]))


def reading_warnings(rows, scopes):
    """Review cues, not a straight-line quota. Do not count an intended turn as a failure."""
    out = []
    incoming, outgoing = defaultdict(list), defaultdict(list)
    for r in rows:
        key = r['id']
        p = r['points']
        source, target = [x.split('.')[0] for x in r['ports']]
        outgoing[source].append(p[0])
        incoming[target].append(p[-1])
        if p[-1][0]+5 < p[0][0] or p[-1][1]+5 < p[0][1]:
            out.append([key,'check reading direction'])
        if r.get('length_pt',0)>150:
            out.append([key,'long path: check salience'])
        for name,frame in scopes.items():
            if name in (source,target) or frame.get('level')=='L1':
                continue
            x,y,w,h = frame['bounds']
            for (a,b),(c,d) in zip(p,p[1:]):
                dx = max(0,x-max(a,c),min(a,c)-x-w)
                dy = max(0,y-max(b,d),min(b,d)-y-h)
                if (a==c or b==d) and dx*dx+dy*dy<2.25:
                    out.append([key,'near adjacent card',name])
                    break
    for name, fan in incoming.items():
        exits = outgoing[name]
        if len(fan)>1 and len(exits)>1:
            for axis in (0,1):
                hits = {v[axis] for v in fan if any(abs(v[axis]-o[axis])<3 for o in exits)}
                if len(hits)>1:
                    out.append([name,'parallel lanes: confirm merge before decision'])
                    break
    return out
