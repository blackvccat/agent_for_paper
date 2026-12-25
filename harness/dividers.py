"""Identify isolated partition rules among authored marks in print coordinates.

Generated lettering, mathematical glyphs, card relief, rulers and routed dependencies
are deliberately outside this pass. It cannot judge scientific meaning unaided.
"""
from __future__ import annotations

from typing import NamedTuple


class Stroke(NamedTuple):
    axis: int                  # 0 horizontal, 1 vertical
    fixed: float
    start: float
    end: float
    fact: str


def _paths(d):
    from fontTools.pens.recordingPen import RecordingPen
    from fontTools.svgLib.path import parse_path
    pen = RecordingPen()
    parse_path(d, pen)
    points = []
    for command, args in pen.value:
        if command == 'moveTo' and points:
            yield points
            points = []
        points.extend(p for p in args if p is not None)
    if points:
        yield points


def collect(strokes, op, args, dx=0, dy=0):
    """Use the same projected points and group translation as the native plate."""
    if op not in ('line', 'path', 'pen', 'box'):
        return
    fact = ''
    if isinstance(args[-1], dict):
        annotation = args.pop()
        fact = annotation.get('science')
        if set(annotation) != {'science'} or not isinstance(fact, str) or not fact.strip():
            raise ValueError('Identify the local scientific fact with science')
    if op == 'line':
        if args[2]:  # arrowed transfer
            return
        paths = [args[3]]
    elif op == 'box':
        _, x, y, w, h, *paint = args
        if not any(v and v != '-' for v in paint[:2]):
            return
        paths = [[(x, y), (x+w, y+h)]]
    elif op == 'pen':
        x, y, d, *_ = args
        dx, dy = dx+x, dy+y
        paths = _paths(d)
    else:
        paths = _paths(args[0])
    # A shaft and a separately drawn arrowhead can share a path. Their
    # common tip belongs to one mark, including a rotated V-shaped head.
    paths = list(paths)
    tips = {tuple(ps[1]) for ps in paths if len(ps) == 3 and
            all(x != ps[1][0] and y != ps[1][1] for x,y in (ps[0],ps[2]))}
    for pts in paths:
        if len(pts) < 2 or tuple(pts[0]) in tips or tuple(pts[-1]) in tips:
            continue
        xs, ys = zip(*pts)
        width, height = max(xs)-min(xs), max(ys)-min(ys)
        long, short = max(width, height), min(width, height)
        # Thin filled strips are visually indistinguishable from drawn rules.
        if short > .1 and (op == 'line' or short > 2 or long < 10*short):
            continue
        if height > width:
            strokes.append(Stroke(1, dx+(max(xs)+min(xs))/2, dy+min(ys), dy+max(ys), fact))
        else:
            strokes.append(Stroke(0, dy+(max(ys)+min(ys))/2, dx+min(xs), dx+max(xs), fact))


def _join(strokes):
    """Treat a dotted or manually dashed partition as a single span."""
    merged = []
    for s in sorted(strokes):
        if merged:
            q = merged[-1]
            if s.axis == q.axis and abs(s.fixed-q.fixed) < .05 and s.start <= q.end+2:
                merged[-1] = q._replace(start=min(s.start,q.start), end=max(s.end,q.end))
                continue
        merged.append(s)
    return merged


def _attached(s, strokes):
    # End caps and ticks give a bracket, axis, error bar or closed border.
    for q in strokes:
        if s.axis != q.axis:
            touches = min(abs(q.fixed-s.start),abs(q.fixed-s.end)) <= .1
            tick = q.end-q.start < 9 and s.start <= q.fixed <= s.end
            if (touches or tick) and q.start-.1 <= s.fixed <= q.end+.1:
                return True
        elif .5 <= abs(s.fixed-q.fixed) <= 4:
            # A run of parallel, left-aligned short strokes depicts printed text.
            if abs(s.start-q.start) < .6 and max(s.end,q.end)-s.start <= 36:
                return True
    return False


def audit(strokes, facts, refs):
    """Require an anchored, source-checked fact for an otherwise isolated rule."""
    cited, free, issues = [], [], []
    for s in strokes:
        if not s.fact:
            free.append(s)
            continue
        entry = facts.get(s.fact, {})
        box = refs.get(entry.get('at'))
        if not box or not entry.get('source') or not entry.get('meaning'):
            raise ValueError('Scientific stroke needs a local fact with at, source and meaning: '+s.fact)
        for coord in (s.start, s.end):
            x, y = (s.fixed,coord) if s.axis else (coord,s.fixed)
            if not (box.x-.1 <= x <= box.x+box.w+.1 and box.y-.1 <= y <= box.y+box.h+.1):
                raise ValueError('Stroke outside its cited object: '+s.fact)
        cited.append(s.fact)
    spans = _join(free)
    for s in spans:
        if s.end-s.start >= 9 and not _attached(s, spans):
            axis = 'x' if s.axis else 'y'
            issues.append(f'{axis}={s.fixed:g} ({s.start:g} to {s.end:g})')
    if issues:
        raise ValueError('Remove isolated dividers. Use closed groups or spacing. '
                         'Bind a scientific stroke to its local fact with science. '
                         + ' | '.join(issues))
    return dict(version=1, inspected=len(strokes), cited=sorted(set(cited)), issues=issues)
