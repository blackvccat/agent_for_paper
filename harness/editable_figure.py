"""Editable companion to a print figure. Use the same scene, never a preview bitmap."""
from __future__ import annotations

from collections import defaultdict
from hashlib import sha256
from io import BytesIO
import math
import os
from pathlib import Path
import re
from tempfile import TemporaryDirectory
from xml.etree import ElementTree as ET
from zipfile import ZipFile

from .review_contracts import need

P = '{http://schemas.openxmlformats.org/presentationml/2006/main}'
A = '{http://schemas.openxmlformats.org/drawingml/2006/main}'
SLIDE = 'ppt/slides/slide1.xml'


def _box(node):
    """Return a rotation-aware bounding box in slide EMU, also for 90° elbows."""
    tr = node.find(f'./{P}spPr/{A}xfrm')
    if tr is None:
        tr = node.find(f'./{P}grpSpPr/{A}xfrm')
    o, e = tr.find(A+'off'), tr.find(A+'ext')
    x, y, w, h = int(o.get('x')), int(o.get('y')), int(e.get('cx')), int(e.get('cy'))
    r = math.radians(int(tr.get('rot', '0'))/60000)
    c, s = abs(math.cos(r)), abs(math.sin(r))
    dx, dy = (w*c+h*s)/2, (w*s+h*c)/2
    return (round(x+w/2-dx), round(y+h/2-dy), round(x+w/2+dx), round(y+h/2+dy))


def _name(node):
    return node.find('./*/'+P+'cNvPr')


def _group(tree, members, name, number):
    """Keep slide coordinates for the child transform, including nested formula runs."""
    from lxml import etree as xml
    boxes = list(zip(*map(_box, members)))
    x, y = min(boxes[0]), min(boxes[1])
    w, h = max(1, max(boxes[2])-x), max(1, max(boxes[3])-y)
    group = xml.Element(P+'grpSp')
    info = xml.SubElement(group, P+'nvGrpSpPr')
    xml.SubElement(info, P+'cNvPr', id=str(number), name=name)
    xml.SubElement(info, P+'cNvGrpSpPr')
    xml.SubElement(info, P+'nvPr')
    tr = xml.SubElement(xml.SubElement(group, P+'grpSpPr'), A+'xfrm')
    for off, ext in [('off','ext'), ('chOff','chExt')]:
        xml.SubElement(tr, A+off, x=str(x), y=str(y))
        xml.SubElement(tr, A+ext, cx=str(w), cy=str(h))
    tree.insert(tree.index(members[0]), group)
    group.extend(members)
    return group


def _objects(tree):
    return [n for n in tree if n.tag in (P+'sp', P+'pic', P+'cxnSp', P+'grpSp')]


def _assemble(tree, equations, levels, magnification):
    """Group local labels and glyphs with their card. Inter-card routes stay independent."""
    number = max(int(n.get('id')) for n in tree.iter(P+'cNvPr'))
    labels = defaultdict(list)
    for node in _objects(tree):
        match = re.search(r'(?:^|/)(formula-\d+)(?:/|:|$)', _name(node).get('name'))
        if match and match[1] in equations:
            labels[match[1]].append(node)
    routes = defaultdict(list)
    for node in _objects(tree):
        name = _name(node).get('name')
        if node.tag==P+'cxnSp' and re.search(r'--route-[12]$',name):
            routes[name.rsplit('--route-',1)[0]].append(node)
    for parts in routes.values():
        if len(parts)==2:
            number += 1
            _group(tree, parts, 'Bypass route '+str(number), number)
    for key, parts in labels.items():
        name = ('Formula '+equations[key])[:140]
        if len(parts) > 1:
            number += 1
            _group(tree, parts, name, number)
        else:
            _name(parts[0]).set('name', name)

    faces, own, groups = {}, {}, defaultdict(list)
    nodes = _objects(tree)
    boxes = {n:_box(n) for n in nodes}
    for node in nodes:
        name = _name(node).get('name').split('/')[-1]
        key, _, role = name.rpartition('--')
        if key in levels and role:
            own[node] = key
            if role == 'face' and levels[key] != 'L1':
                faces[key] = boxes[node]
            _name(node).set('name', f'{levels[key]} {key[7:]} / {role}')
    tol = round(12700*magnification*.8)
    for node in nodes:
        x,y,u,v = boxes[node]
        if node in own:
            groups[own[node]].append(node)
        elif faces:
            # Only local ink may move with the panel. Containment (not just centre)
            # prevents a bypass or a shared branch from being swallowed by the card.
            candidates = [((r-l)*(b-t),key) for key,(l,t,r,b) in faces.items()
                          if l-tol<=x and t-tol<=y and u<=r+tol and v<=b+tol]
            if candidates:
                groups[min(candidates)[1]].append(node)
    created = []
    for key in faces:
        parts = groups[key]
        if len(parts)>1:
            number += 1
            title = key[7:].replace('_',' ')
            _group(tree, parts, f'{levels[key]}  {title}', number)
            created.append(key[7:])
    for node in tree.iter(P+'sp'):
        titles = ''.join(n.text or '' for n in node.iter(A+'t')).strip()
        if titles and not _name(node).get('name').startswith('Formula '):
            _name(node).set('name', 'Text  '+titles[:90])
    for i,node in enumerate(tree.iter(P+'cxnSp'),1):
        prop = _name(node)
        if prop.get('name').startswith('L2 '):
            continue
        arrow = any(n.get('type','none')!='none' for n in node.iter(A+'tailEnd', A+'headEnd'))
        prop.set('name', ('Arrow ' if arrow else 'Line ')+str(i))
    return created


def _package(src, levels, equations, magnification):
    from lxml import etree as xml
    buf = BytesIO()
    with ZipFile(src) as reader, ZipFile(buf, 'w') as writer:
        for entry in reader.infolist():
            data = reader.read(entry)
            if entry.filename == SLIDE:
                slide = xml.fromstring(data)
                tree = slide.find('.//'+P+'spTree')
                cards = _assemble(tree, equations, levels, magnification)
                data = xml.tostring(slide, encoding='UTF-8', xml_declaration=True, standalone=True)
            writer.writestr(entry, data)
    return buf.getvalue(), cards


def _audit(payload, metrics):
    """Reopen the final archive and count real OOXML objects inside all groups."""
    with ZipFile(BytesIO(payload)) as archive:
        need(not archive.testzip(), 'Invalid PowerPoint package')
        slide = ET.fromstring(archive.read(SLIDE))
        if not metrics['image_shapes']:
            need(not any(p.startswith('ppt/media/') for p in archive.namelist()), 'Unexpected embedded media')
    ids = [i.get('id') for i in slide.iter(P+'cNvPr')]
    need(len(ids) == len(set(ids)), 'Duplicate object id in PowerPoint')
    tags = [P+t for t in ('sp','pic','cxnSp')]
    need(sum(1 for element in slide.iter() if element.tag in tags) == metrics['shape_count'],
         'Grouping lost editable objects')
    need(sum(1 for _ in slide.iter(P+'pic')) == metrics['image_shapes'], 'Picture count changed')
    need(sum(1 for _ in slide.iter(P+'cxnSp')) == metrics.get('connector_shapes',0), 'Connector count changed')
    arrows = sum(any(mark.get('type','none')!='none' for mark in line
                     if mark.tag in (A+'tailEnd',A+'headEnd')) for line in slide.iter(A+'ln'))
    need(arrows==metrics['arrow_shapes'], 'Editable arrowheads changed during grouping')
    need(sum(1 for n in slide.iter(P+'sp') if n.find('.//'+A+'t') is not None)
         == metrics['text_shapes'], 'Live text count changed')
    need(not any(n.get('noSelect')=='1' or n.get('noEditPoints')=='1' for n in slide.iter()),
         'Locked edit handles in PowerPoint')


def export_figure(svg, output=None, *, allow_raster=False, body_pt=8.5):
    """Local figure export, suitable for deterministic replay in another desk."""
    from .pptx_exporter import export_pptx, _viewport
    from .pptx_math import prepare_math
    from .svg_validator import validate_svg_bytes
    svg = Path(svg)
    dest = Path(output) if output else svg.with_suffix('.pptx')
    need(dest.suffix.lower()=='.pptx' and dest.resolve()!=svg.resolve(), 'Use a new PowerPoint file')
    source = svg.read_bytes()
    checked = validate_svg_bytes(source, allow_raster=allow_raster)
    need(checked['status']=='pass', 'Invalid source SVG for editable PowerPoint')
    root = ET.fromstring(source)
    equations, levels = {}, {}
    for node in root.iter():
        if 'data-latex' in node.attrib:
            key = 'formula-'+str(len(equations)+1)
            node.set('id',key)
            equations[key] = node.get('data-latex')
        if node.get('data-level') and node.get('id','').startswith('relief-'):
            levels[node.get('id')] = node.get('data-level')
    info = prepare_math(root, default_size=body_pt)
    # A paper-width drawing is small in PowerPoint. Scale uniformly, including fonts,
    # but keep the unaltered SVG and print PDF as the size authority.
    size, _ = _viewport(root)
    mag = min(4032/max(size), max(2., 72/min(size)))
    for attr, dimension in zip(('width','height'),size):
        root.set(attr, f'{dimension*mag:.8f}pt')
    dest.parent.mkdir(exist_ok=True,parents=True)
    with TemporaryDirectory(dir=dest.parent, prefix='.figure-pptx-') as folder:
        temp = Path(folder)/'native.svg'
        temp.write_bytes(ET.tostring(root, encoding='utf-8'))
        staged = temp.with_suffix('.pptx')
        result = export_pptx(temp, staged, allow_raster=allow_raster)
        payload, cards = _package(staged, levels, equations, mag)
        _audit(payload, result)
        staged.write_bytes(payload)
        os.replace(staged, dest)
    stats = {k:result[k] for k in ('status','backend','slide_size_pt','shape_count','vector_shapes',
            'text_shapes','image_shapes','connector_shapes','arrow_shapes','preset_shapes','elbow_shapes',
            'freeform_shapes','freeform_arrows','split_routes','custom_connectors','warnings','gradient_downgrades','reopened') if k in result}
    return dict(stats, **info, file=dest.name, card_groups=cards, magnification=mag,
                source_sha256=sha256(source).hexdigest(), sha256=sha256(payload).hexdigest())
