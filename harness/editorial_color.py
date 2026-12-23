"""Perceptual, evidence-scoped palette selection for schema 3 and publication desks."""
from __future__ import annotations

import math
import re

# CSS Color 4 OKLab, D65. Compress chroma at fixed lightness and hue to fit sRGB.
def _polar(code):
    rgb = [int(code[i:i+2], 16)/255 for i in (1, 3, 5)]
    r,g,b = [v/12.92 if v <= .04045 else ((v+.055)/1.055)**2.4 for v in rgb]
    l = (.4122214708*r + .5363325363*g + .0514459929*b)**(1/3)
    m = (.2119034982*r + .6806995451*g + .1073969566*b)**(1/3)
    s = (.0883024619*r + .2817188376*g + .6299787005*b)**(1/3)
    a = 1.9779984951*l - 2.4285922050*m + .4505937099*s
    b = .0259040371*l + .7827717662*m - .8086757660*s
    return math.hypot(a,b), math.degrees(math.atan2(b,a)) % 360


def swatch(hue, chroma, lightness):
    angle = math.radians(hue)
    for _ in range(48):
        a,b = chroma*math.cos(angle), chroma*math.sin(angle)
        l = (lightness + .3963377774*a + .2158037573*b)**3
        m = (lightness - .1055613458*a - .0638541728*b)**3
        s = (lightness - .0894841775*a - 1.2914855480*b)**3
        linear = (4.0767416621*l-3.3077115913*m+.2309699292*s,
                  -1.2684380046*l+2.6097574011*m-.3413193965*s,
                  -.0041960863*l-.7034186147*m+1.7076147010*s)
        if min(linear)>=-1e-7 and max(linear)<=1.0000001:
            gamma = [12.92*x if x<=.0031308 else 1.055*x**(1/2.4)-.055 for x in linear]
            return '#' + ''.join(f'{round(v*255):02X}' for v in gamma)
        chroma *= .85
    raise ValueError("Color cannot be represented in sRGB")


def series_swatch(hue, index, count, mono):
    level = .285+.32*index/max(count-1,1) if mono else (.385,.565,.30,.61,.465,.34,.52,.42)[index]
    return swatch(hue, 0 if mono else .106, level)


def choose(evidence, intent, kind, theme, mode):
    from .scientific_color import contrast
    from .themes import load_theme
    if mode not in ("auto","mono","color"):
        raise ValueError("Invalid color mode")
    arch = kind == 'architecture'
    hints = evidence.get('regions', [])
    if intent.get('regions', []) != hints:
        raise ValueError("Scene and PDF reference regions differ")
    source = evidence.get('samples', [])
    # One source of authority per color. An unlabelled chart line cannot style an architecture.
    pool = {}
    chosen = intent.get('accent_ref')
    if chosen is not None:
        if (not isinstance(chosen, dict) or type(chosen.get('page')) is not int or
                not isinstance(chosen.get('rgb'), str) or not re.fullmatch('#[a-fA-F0-9]{6}',chosen['rgb'])
                or not isinstance(chosen.get('basis'),str) or not chosen['basis'].strip()):
            raise ValueError("accent_ref needs page, rgb and a scientific basis")
        ref = chosen['rgb'].upper()
        if not any(x['page']==chosen['page'] and x['rgb']==ref for x in source):
            raise ValueError("Accent not observed in the selected manuscript evidence")
        pool[ref] = 1e6
    for row in source:
        if arch and not hints and (row['frames'] < 2 or row['cycle']):
            continue
        if row['direct']<2 and not (hints and row['raster']>=12):
            continue
        score = 1 + (.5 if row['frames'] else 0) + min(4,row['direct'])*.1
        if row['cycle']:
            score *= .15
        pool[row['rgb']] = pool.get(row['rgb'],0)+score
    if not arch and not source:
        for c in evidence['candidates']:
            pool[c['rgb']]=c['weight']
    ranked = sorted(pool,key=lambda key:-pool[key])
    mono = mode=='mono' or (mode=='auto' and (theme=='ieee_systems' or not ranked))
    fallback = load_theme(theme)['palette']['accent']
    first = ranked[0] if ranked else fallback
    C, hue = _polar(first)
    # A second data category can require another hue. Never add one just to decorate a panel.
    other = None
    if not arch and kind!='sequential':
        for code in ranked[1:]:
            if abs((_polar(code)[1]-hue+180)%360-180)>=55:
                other=code
                break
    second = _polar(other)[1] if other else hue
    if not other and kind in ('diverging','line','bar','categorical'):
        second = (hue+137.508)%360
    reason = ('requested_monochrome' if mode=='mono' else 'weak_evidence_or_print_theme' if mono
              else 'documented_role' if chosen else 'theme_fallback' if not ranked
              else 'reference_region' if hints else 'repeated_frames' if arch
              else 'source_pair' if other else 'source_anchor')
    def paint(h, sat, level):
        # The center of diverging scales is a common neutral.
        c = 0 if mono else sat*.22*min(1,max(0,(.975-level)*4))
        return swatch(h, c, level)
    def neutral(level):
        return swatch(0,0,level)
    def color(h,c,l):
        return swatch(h,0 if mono else c,l)
    a = min(.097,max(.045,C*.6))
    ink = neutral(.255)
    focus_h = hue if arch else second
    p = dict(paper=neutral(1),card=neutral(1 if arch else .97),
             surface=neutral(.955) if arch else color(hue,.021,.955),
             tint=color(focus_h,a*.18,.958),ink=ink,muted=neutral(.495),
             line=neutral(.566),boundary=neutral(.723),
             structure=neutral(.31) if arch else color(hue,.086,.41),
             focus=color(focus_h,a,.409 if not mono else .36),
             rule=neutral(.62) if arch else color(focus_h,a,.52),
             shade=neutral(.84),soft=neutral(.8),guide=neutral(.665))
    if contrast(p['focus'],p['tint'])<4.5:
        raise ValueError("Insufficient emphasis contrast")
    proposal = dict(mode='mono' if mono else 'color', reason=reason,
                    structure_hue=round(hue,3),focus_hue=round(second,3),
                    source_colors=[] if mono else [x for x in (first if ranked else None,other) if x],
                    eligible=len(pool), model='oklch', policy='neutral' if mono else
                    'single_accent' if arch else 'sequential' if kind=='sequential' else
                    'diverging' if kind=='diverging' else 'categorical')
    return p,paint,proposal


def paper_ink(source):
    """Keep the trusted hue and its provenance, never copy PDF swatches by count alone."""
    from .scientific_color import inspect_pdf
    evidence = inspect_pdf(source,sample_images=False) if source is not None else dict(samples=[])
    _, _, basis = choose(evidence, {}, 'architecture', 'nature_editorial', 'color')
    refs = basis['source_colors']
    pages = sorted({r['page'] for r in evidence['samples'] if r['rgb'] in refs
                    and r['frames'] >= 2 and not r['cycle'] and r['direct'] >= 2})
    return dict(reason=basis['reason'], reference=refs[0] if refs else None, pages=pages[:8],
                hue=basis['structure_hue'])


def print_inks(anchor, intent):
    """Separate the page, reading path and editorial emphasis from scientific identities."""
    from .scientific_color import _lightness, contrast, rgb
    if 'imprint' in intent:return imprint_inks(anchor,intent['imprint'])
    mode = intent.get('mode','pair')
    if mode not in ('pair','single','mono'):
        raise ValueError('Use pair, single or mono for structural inks')
    def hue(key, default):
        if key not in intent:
            return default
        rgb(intent[key])
        c, angle = _polar(intent[key])
        if c < .015:
            raise ValueError('Use a chromatic hue reference or choose mono')
        return angle
    main = hue('main', anchor['hue'])
    # Prefer a warm/cool split over rotating green into violet or blue into pink.
    opposite = (main + 180) % 360
    pole = 230 if 125 <= opposite < 305 else 34
    partner = (opposite + .6*((pole-opposite+180) % 360 - 180)) % 360
    accent = hue('focus',partner) if mode == 'pair' else main
    # Separate even near-isoluminant or single-ink marks in print. Only the
    # structural layer is re-inked. Preserve observed colors and ordered scales.
    def ink(h,c,l):
        return swatch(h,0 if mode=='mono' else c,l)
    p = dict(paper=swatch(0,0,1), ground=ink(85,.007,.959),
             text=ink(72,.004,.238), line=ink(72,.006,.392),
             rule=ink(76,.009,.590), quiet=ink(72,.01,.469),
             main=ink(main,.085,.348), focus=ink(accent,.133,.481),
             wash=ink(main,.015,.958), tint=ink(accent,.021,.953))
    aliases = intent.get('bind',{})
    if any(k.startswith('print.') or v not in p for k,v in aliases.items()):
        raise ValueError('Bind local ink names to print roles, keeping print.* reserved')
    return dict(anchor=anchor, mode=mode, inks=p,
                main_source='author' if 'main' in intent else anchor['reason'],
                focus_source=('author' if 'focus' in intent else 'derived') if mode=='pair' else mode,
                gray_gap=round(abs(_lightness(p['main'])-_lightness(p['focus'])),1),
                text_min=round(min(contrast(p[k],p[b]) for k in ('text','main','focus','quiet')
                                   for b in ('paper','ground','wash','tint')),2))


def plate_palette(data):
    """Resolve last, so re-inking an edition does not destroy its original pigments."""
    palette = data.get('palette',{})
    if data.get('method_style')==JADE and 'figures' not in data:
        palette={**JADE_INKS,**palette}
    if 'print_profile' not in data:
        return palette
    inks = data['print_profile']['inks']
    named={'print.'+k:v for k,v in inks.items()}
    palette={k:named.get(v,v) for k,v in palette.items()}
    return {'ink':inks['text'], **palette, **named,
            **{k:inks[v] for k,v in data.get('press',{}).get('bind',{}).items()}}


def audit_palette(scene):
    """Flag combinations for visual review, never predict authorship or recolor data."""
    from copy import deepcopy
    from .scientific_color import _classification_scene, _scene_objects, classify
    if not isinstance(scene, dict) or not any(k in scene for k in ("objects", "groups")):
        raise ValueError("Expected a scene with objects or groups")
    if any(not isinstance(scene.get(k, []), list) for k in ("objects", "groups", "connectors")):
        raise ValueError("Expected scene arrays")
    profile = scene.get("color_profile", {})
    # Registration assigns group types and parent IDs. Keep the input immutable.
    objects = _scene_objects(deepcopy(scene))
    intent = dict(scene.get("color_intent", {}))
    intent.setdefault("type", profile.get("figure_type", "auto"))
    kind = classify(_classification_scene(scene, objects), intent)
    result = dict(status="available", independent_review_required=True, figure_type=kind, scope="architecture_surfaces_and_connectors",
                  flags=[], observations=[], unresolved=[])
    if kind != "architecture":
        return dict(result, scope="data_encoding", observations=["inspect_data_semantics"])
    from .themes import load_theme
    from matplotlib.colors import TABLEAU_COLORS
    cycle = {c.upper() for c in TABLEAU_COLORS.values()}
    palette = {**load_theme(scene.get("theme", "acl_compact"))["palette"], **scene.get("palette", {})}
    marks, surfaces, routes = {}, [], []
    flags = result["flags"]

    def collect(obj, key, channel):
        raw = obj.get(key)
        if raw in (None, "none", "transparent"):
            return
        rgb = palette.get(raw, raw) if isinstance(raw, str) else None
        name = f"{obj.get('id', '?')}.{key}"
        if not isinstance(rgb, str) or not re.fullmatch("#[a-fA-F0-9]{6}", rgb):
            result["unresolved"].append(name)
            return
        rgb = rgb.upper()
        c,h = _polar(rgb)
        marks.setdefault(rgb, []).append(name)
        if channel == "fill" and c >= .012 and min(bytes.fromhex(rgb[1:])) >= 155:
            surfaces.append(h)
        if channel == "route":
            routes.append(c >= .045)

    for obj in objects:
        if obj["type"] in ("box", "group_panel", "operator"):
            if "series_id" not in obj and "color_value" not in obj:
                collect(obj, "fill", "fill")
            collect(obj, "stroke", "border")
    for link in scene.get("connectors", []):
        collect(link, "color", "route")

    def families(angles, count):
        # Test circular separation independent of source ordering, including the red seam.
        hues = sorted(set(angles))
        for i,start in enumerate(hues):
            n,prev = 1,start
            for a in hues[i+1:]:
                if a > start+310:
                    break
                if a >= prev+50:
                    prev,n = a,n+1
                    if n >= count:
                        return True
        return False

    active = [h for c,h in map(_polar, marks) if c >= .045]
    vivid = [h for c,h in map(_polar, marks) if c >= .14]
    def has(hues, lo, hi):
        return any(lo <= h < hi for h in hues)
    defaults = sorted(cycle.intersection(marks))
    if len(defaults) >= 2:
        flags.append("default_cycle_on_structure")
    if has(active, 195, 270) and has(active, 25, 90):
        flags.append("cool_warm_structure")
    if has(vivid, 225, 270) and has(vivid, 270, 355):
        flags.append("electric_blue_violet")
    if families(surfaces, 3):
        flags.append("pastel_stage_blocks")
    if families(active, 3):
        flags.append("multiple_structural_hues")
    if routes and sum(routes)*2 > len(routes):
        flags.append("majority_colored_routes")
    if result["unresolved"]:
        flags.append("unresolved_paint")
    if set(profile.get("selection", {}).get("source_colors", [])) & cycle:
        result["observations"].append("verify_default_source_role")
    if not marks:
        result["observations"].append("no_explicit_structural_paints")
    return dict(result, marks=marks, cycle_matches=defaults, routes=len(routes),
                colored_routes=sum(routes), pastel_surfaces=len(surfaces))


# Physical swatches. Select a paper and at most two inks before illustrating.
# Each pair is (solid ink, opaque register tint). Never generate a new UI tint.
_STOCKS = {
    'monograph': ('#1A1A1A','#4A4A4A','#F2F1EE','#C8C6C0',
                   {'prussian':('#1D3557','#EEF2F5'),'rust':('#9E2A2B','#F7ECEC')}),
    'mineral': ('#1F1F1F','#5A5650','#F6F4EF','#D6D1C4',
                {'slate':('#2C4962','#EDF1F5'),'olive':('#556B5D','#EFF2F0'),
                 'burgundy':('#8C2D38','#F6ECED'),'ochre':('#A67638','#F8F3EB')}),
    'swiss': ('#111111','#111111','#F4F4F2','#767676',
              {'ultramarine':('#1B3B6F','#FFFFFF'),'vermilion':('#B23A2E','#FFFFFF'),
               'pine':('#2D5A4C','#FFFFFF')})
}


def imprint_inks(anchor,design):
    """Article evidence selects among the approved stocks. No field/keyword dispatch."""
    from .scientific_color import _lightness,contrast
    family=design.get('stock','auto')
    ref=anchor.get('reference')
    if family=='auto':
        family='monograph'
        if ref:
            distance=lambda ink:abs((_polar(ink)[1]-anchor['hue']+180)%360-180)
            family=min(_STOCKS,key=lambda k:min(distance(c[0]) for c in _STOCKS[k][-1].values()))
    text,line,ground,rule,choices=_STOCKS[family]
    keys=list(design.get('inks',[]))
    if not keys:
        keys=list(choices)
        if ref:keys.sort(key=lambda k:abs((_polar(choices[k][0])[1]-anchor['hue']+180)%360-180))
        keys=keys[:1] if family=='swiss' else [keys[0],next((k for k in ('rust','burgundy') if k in keys[1:]),keys[1])]
    if len(keys)>(1 if family=='swiss' else 2):
        raise ValueError('Choose a single Swiss ink or up to two editorial inks')
    main,wash=choices[keys[0]]
    focus,tint=choices[keys[-1]]
    inks=dict(text=text,paper='#FFFFFF',line=line,ground=ground,rule=rule,quiet=line,
              main=main,focus=focus,wash=wash,tint=tint)
    return dict(anchor=anchor,stock=family,selected=keys,inks=inks,mode='single' if main==focus else 'pair',
                main_source=anchor.get('reason') if ref and not design.get('inks') else 'imprint',
                gray_gap=round(abs(_lightness(main)-_lightness(focus)),1),
                text_min=round(min(contrast(text,k) for k in [ground,wash,tint,'#FFFFFF']),2),
                chart_series=list(dict.fromkeys((main,focus))),table_header=ground)


def imprint_plan(desk,brief):
    """Share the author's paper-wide art decision, including local illustration commissions."""
    import json
    bp=desk/'issue/blueprint.json'
    design=brief.get('press',{}).get('imprint')
    if bp.exists():
        b=json.loads(bp.read_text(encoding='utf8'))
        art=b['art_direction']
        design=art.get('imprint',design or {})
        # Every mechanism receives a treatment before any local object is rendered.
        roles={r['id']:r.get('frame','plain') for r in art['visual_treatments']}
        design={**design,'modules':{r['scene_ids'][0]:roles[r['id']] for r in b['node_bindings']}}
    if design is not None:
        brief['press']={**brief.get('press',{}),'imprint':design}
        if 'objects' in brief:
            craft=design.get('craft',{})
            medium=('Flat two-dimensional technical drawing, pure white paper. '
                    'One consistent contour and optical weight across every part. '
                    'No texture, gradients, lighting, shadows, perspective distortion or photographic material. '
                    'Keep large counters and angular silhouettes at small printed size. ')
            # Only public form instructions, never a local description or paper quote.
            brief['medium']=medium+' '.join(str(craft.get(k,'')) for k in ('view','contour','detail'))
            brief['inks']=['print.text','print.main','print.focus']
    return design


def spot_colour(code,inks):
    """Map legacy decorative colours to the nearest available paper ink, never recolour data."""
    from .scientific_color import _lightness
    c,h=_polar(code)
    l=_lightness(code)
    if c<.02 or l>86:
        return min((inks[k] for k in ('text','line','rule','ground','paper')),
                   key=lambda v:abs(l-_lightness(v)))
    return min((inks[k] for k in ('main','focus')),
               key=lambda v:abs((h-_polar(v)[1]+180)%360-180))

# Clean Academic Diagram. Pairs are explicit print swatches, never computed tints.
ACADEMIC_PAIRS = {
    'green': ('#E2F1D9','#C7E4B3'), 'yellow': ('#FFF1C9','#FDE694'),
    'sand': ('#FFE8BE','#F8DF91'), 'blue': ('#E4F6FC','#99CCFF'),
    'sky': ('#E4F6FC','#A8CFE8'), 'pink': ('#FDF0F3','#FBDCE0'),
    'rose': ('#FDF0F3','#ECC6D6'), 'slate': ('#C4D4DD','#899FA5')
}
ACADEMIC_INK = '#303030'
ACADEMIC = {f'{family}.{tone}':value for family,pair in ACADEMIC_PAIRS.items()
            for tone,value in zip(('outer','core'),pair)}
# Separate printing inks for outlines, never generated tints of the ground.
ACADEMIC.update({family+'.line':ink for family,ink in dict(
    green='#38603B',yellow='#775923',sand='#81552A',blue='#305A85',
    sky='#355C72',pink='#894659',rose='#793F5F',slate='#455B63').items()})
ACADEMIC.update(accent='#F8CDAC',ink=ACADEMIC_INK,paper='#FFFFFF')


# Versioned method inks. Never mutate the palette used to replay saved editions.
JADE = 'jade-iris-v1'
JADE_MAP = {
    '#303030':'#233346', '#E2F1D9':'#E1F2EC', '#C7E4B3':'#B9DFD1',
    '#FDF0F3':'#F9EDF2', '#FBDCE0':'#F1D6E2', '#ECC6D6':'#E0BFD1',
    '#E4F6FC':'#EBF0FC', '#A8CFE8':'#B8C9EB', '#99CCFF':'#A1BAE5',
    '#F8DF91':'#F4DE99', '#FFF1C9':'#FFF4D8', '#F8CDAC':'#F7C9A6',
    '#F4C09D':'#E2AD84', '#38603B':'#146051', '#894659':'#863853',
    '#566B55':'#426C61', '#915730':'#88492C', '#856A2D':'#78562D',
    '#355C72':'#314F80', '#FFE8BE':'#FFF4D8', '#FDE694':'#F4DE99',
    '#793F5F':'#863853', '#305A85':'#314F80', '#775923':'#78562D',
    '#81552A':'#88492C'
}
JADE_INKS = {k:JADE_MAP.get(v,v) for k,v in ACADEMIC.items()}
JADE_INKS.update(**{'positive.fill':JADE_INKS['green.outer'], 'positive.line':JADE_INKS['green.line'],
                    'negative.fill':JADE_INKS['pink.outer'], 'negative.line':JADE_INKS['pink.line']})
JADE_ROLES = dict(group='sky',main='green',focus='rose',aside='sand',outline='blue',plain='sky')


def method_style(data, figures):
    """Bind on creation, never during replay. Explicit family assignments win."""
    if not figures:return
    press=data.get('press',{})
    # An explicit manuscript ink or monochrome request outranks defaults.
    fallback='imprint' if ('main' in press or 'focus' in press or press.get('mode')=='mono') else JADE
    if data.setdefault('method_style',fallback)!=JADE:
        return
    for name in figures:
        plans=data.setdefault('academic',{})
        plan=plans.setdefault(name,{})
        if plan is None or plan.get('profile',JADE)!=JADE:
            continue
        plan.update(profile=JADE,layered_cards=1,depth=False,cutout=True,round_caps=True,opaque_print=True)
        if 'frames' not in plan and 'default' not in plan:
            graph=data.get('logic',{}).get(name,{})
            roles=data.get('press',{}).get('imprint',{}).get('modules',{})
            plan['frames']={k:JADE_ROLES.get(v,'sky') for k,v in roles.items()}
            for side,family in [('inputs','green'),('outputs','sky')]:
                for key in graph.get(side,[]):
                    if roles.get(key) in (None,'plain'):plan['frames'][key]=family
        if 'strokes' in plan:continue
        rules=plan.setdefault('strokes',{})
        rules.setdefault('group',dict(pt=.9,dash='3.2 2.1',radius=3))
        rules.setdefault('card',dict(pt=1.125,radius=2))


def method_icon_inks(brief, requested):
    if brief.get('method_style')!=JADE and not any(
            (p or {}).get('profile')==JADE for p in brief.get('academic',{}).values()):
        return requested
    colors=[JADE_MAP.get(c.upper(),c.upper()) for c in requested]
    fills=[c for c in colors if c in JADE_INKS.values() and c not in
           {v for k,v in JADE_INKS.items() if k.endswith('.line') or k in ('ink','paper')}]
    return [JADE_INKS['ink'],*(fills or [JADE_INKS['green.core'],JADE_INKS['sky.core'],JADE_INKS['sand.core']])]


def academic_frame(plan, name, role):
    """Resolve figure-local semantic ownership. Shared signals never infer identity by hue."""
    spec=plan.get('frames',{})
    parent=name
    while parent not in spec and '_in_' in parent:
        parent=parent.rsplit('_in_',1)[0]
    jade=plan.get('profile')==JADE
    fallback=JADE_ROLES.get(role,'sky') if jade else 'sky'
    family=spec.get(parent,plan.get('default',fallback))
    group=name in plan.get('groups',[]) or (role=='group' and name not in spec)
    if jade:
        if family=='accent':
            return JADE_INKS['sand.outer' if group else 'accent'],group
        return JADE_INKS[family+('.outer' if group else '.core')],group
    if family=='accent' and not group:
        return ACADEMIC['accent'],False
    return ACADEMIC_PAIRS[family][0 if group else 1],group

def layered_washes(cards, anchor):
    """Stable cross-card pigments, indexed by role rather than drawing order."""
    import random
    rng = random.Random('layer-v1/' + anchor)
    choices = sorted(k for k in cards if k != anchor and len(cards[k]) == 12)
    if len(choices) < 4:
        raise ValueError('Four complementary cards required')
    pool = [cards[k] for k in rng.sample(choices, 4)]
    def wash(hexcode, amount):
        return '#' + ''.join('%02X' % round(255 + (int(hexcode[i:i+2],16)-255)*amount)
                             for i in (1,3,5))
    return ([wash(c[2], .155) for c in pool] +
            [wash(c[j], a) for c,j,a in zip(pool,(3,7,10,2),(.54,.51,.45,.32))])
