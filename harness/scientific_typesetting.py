"""Offline, scene-bound manuscript matching and OpenType typesetting."""
from __future__ import annotations

from collections import Counter
from functools import lru_cache
import hashlib
import json
import math
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import xml.etree.ElementTree as ET

import fitz

ROOT = Path(__file__).resolve().parents[1]
FONTS = ROOT / 'fonts'
INDEX = FONTS / 'manifest.json'
ENGINE = Path(os.environ.get('PAPER_FIGURE_TEXLIVE', ROOT / '.workflow/texlive')).absolute()
PROFILES = {
    'times': ('texgyretermes', 'texgyreheros', 'STIXTwoMath-Regular'),
    'modern': ('lmroman10', 'lmsans10', 'latinmodern-math'),
    'stix': ('STIXTwoText', 'SourceSans3', 'STIXTwoMath-Regular'),
    'libertinus': ('LibertinusSerif', 'LibertinusSans', 'LibertinusMath-Regular'),
    'sans': ('SourceSans3', 'SourceSans3', 'STIXTwoMath-Regular'),
}
MATH = re.compile(r'cm(mi|sy|ex)|ms[ab]m|math|symbol|^cmsl|^lm(mi|sy)', re.I)


def sha(p):
    digest = hashlib.sha256()
    with Path(p).open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024*1024), b''):
            digest.update(chunk)
    return digest.hexdigest()


def _family(name):
    for pattern, family in [('libertin','libertinus'), ('stix','stix'),
                            ('computer.?modern|latin.?modern|^cm|^lm|^ms[ab]m','modern'),
                            ('times|nimbusrom|termes|newtx','times'),
                            ('arial|helvet|nimbussan|sourcesans|heros|calibri','sans')]:
        if re.search(pattern, name, re.I):
            return family


# Never distribute a workstation font. Pin both faces in the paper record.
@lru_cache(maxsize=1)
def _times_pair():
    for folder,regular,bold in (
        ('/System/Library/Fonts/Supplemental','Times New Roman.ttf','Times New Roman Bold.ttf'),
        ('/Library/Fonts','Times New Roman.ttf','Times New Roman Bold.ttf'),
        ('C:/Windows/Fonts','times.ttf','timesbd.ttf'),
        ('/usr/share/fonts/truetype/msttcorefonts','Times_New_Roman.ttf','Times_New_Roman_Bold.ttf')):
        files=[Path(folder)/name for name in (regular,bold)]
        if Path(folder).is_absolute() and all(f.is_file() for f in files):
            from fontTools.ttLib import TTFont
            for f,ps in zip(files,('TimesNewRomanPSMT','TimesNewRomanPS-BoldMT')):
                with TTFont(f,lazy=True) as font:
                    if font['name'].getDebugName(6)!=ps:break
            else:return files
    return []


def _venue(doc,requested):
    if requested not in ('auto','acl','generic'):raise ValueError('Unknown venue')
    if requested!='auto':return requested,'explicit'
    head=' '.join(doc[0].get_text().split()[:110])
    if re.search(r'\bAnonymous ACL submission\b',head,re.I):
        return 'acl','anonymous submission header'
    if re.match(r'Proceedings of the \d+(?:st|nd|rd|th) Annual Meeting of the Association for Computational Linguistics\b',head,re.I):
        return 'acl','ACL proceedings header'
    return 'generic','unidentified'


def _acl_type(profile,automatic):
    if not automatic:return PROFILES[profile][0]
    if profile=='modern':return 'lmroman10'
    return 'TimesNewRoman' if _times_pair() else 'texgyretermes'


def _check_style(style):
    if (not isinstance(style,dict) or type(style.get('schema')) is not int or
            style.get('schema')!=1 or style.get('manifest_sha256')!=sha(INDEX)):
        raise ValueError('Font catalog changed. Re-run match-style and review the figure.')
    if style.get('engine') not in ('lualatex','mathtext'):
        raise ValueError('Unknown math engine')
    if not isinstance(style.get('source_sha256'),str) or not re.fullmatch('[0-9a-f]{64}',style['source_sha256']):
        raise ValueError('Invalid match-style source fingerprint')
    try:
        requested=style['requested']
        automatic=requested=='auto'
        body=_family(style['body_evidence'][0][0]) if style['body_evidence'] else None
        maths=_family(style['math_evidence'][0][0]) if style['math_evidence'] else None
        profile=(body or 'times') if automatic else requested
        title,label,math_face=PROFILES[profile]
        if style.get('venue')=='acl':
            # A portable fallback remains replayable on hosts with more fonts.
            title=label=_acl_type(profile,automatic)
            if automatic and style['title']=='texgyretermes' and profile!='modern':
                title=label='texgyretermes'
            if style.get('font_sha256')!=[sha(font_path(face(title,b))) for b in (False,True)]:
                raise ValueError('ACL text faces changed. Match again and reflow at publication width.')
        if automatic and maths:
            math_face=PROFILES[maths][2]
        if ((style['profile'],style['title'],style['label'],style['math'])==(profile,title,label,math_face)
                and style['fallback'] is (automatic and not body)
                and style['math_inferred_from_body'] is (automatic and not maths)):
            return
    except (KeyError,IndexError,TypeError):
        pass
    raise ValueError('Font profile and manuscript evidence disagree. Re-run match-style.')


def figure_sizes(body):
    """Physical print sizes. Keep the manuscript family, reserve a smaller tier for labels."""
    body=float(body or 10)
    label=min(9.,round(body*.78*2)/2,body*.85)
    return dict(body=round(label,2),title=round(min(label+1,body*.94),2))


def match(source, profile='auto', engine='lualatex', venue='auto'):
    """Count printed characters, not PDF font object entries or span fragments."""
    normal, equations, sizes = Counter(), Counter(), Counter()
    with fitz.open(source) as doc:
        if not doc.is_pdf or doc.needs_pass or not len(doc):
            raise ValueError('match-style requires a readable, nonempty PDF')
        venue,reason=_venue(doc,venue)
        for page in doc:
            for block in page.get_text('dict', flags=fitz.TEXTFLAGS_DICT & ~fitz.TEXT_PRESERVE_IMAGES)['blocks']:
                for line in block.get('lines', []):
                    for s in line['spans']:
                        if not s.get("alpha", 255) or not (s.get("char_flags", 16) & 24):
                            continue  # Invisible OCR must not determine the printed style.
                        name = re.sub(r'^[A-Z]{6}\+', '', s['font'])
                        n = sum(c.isalpha() for c in s['text'])
                        if MATH.search(name):
                            equations[name] += max(n, len(s['text'].strip()))
                        elif n and not s['flags'] & 16:
                            normal[name] += n
                            sizes[round(s['size'],1)] += n
    dominant = next(iter(dict(normal.most_common(1))), '')
    maths = next(iter(dict(equations.most_common(1))), '')
    detected = _family(dominant)
    choice = (detected or 'times') if profile=='auto' else profile
    title, label, math_face = PROFILES[choice]
    if profile=='auto' and _family(maths):
        math_face = PROFILES[_family(maths)][2]
    body_pt=sizes.most_common(1)[0][0] if sizes else None
    sizes_pt=figure_sizes(body_pt)
    extra={}
    if venue=='acl':
        title=label=_acl_type(choice,profile=='auto')
        extra=dict(venue=venue,venue_evidence=reason,figure_body_pt=sizes_pt['body'],
                   figure_title_pt=sizes_pt['title'],caption_pt=10,
                   font_sha256=[sha(font_path(face(label,b))) for b in (False,True)],
                   text_basis=('explicit profile' if profile!='auto' else
                               'Times New Roman' if label=='TimesNewRoman' else
                               'Latin Modern Roman (CM substitute)' if label=='lmroman10' else
                               'TeX Gyre Termes (Times substitute)'))
    return dict(**extra,schema=1, source_sha256=sha(source), manifest_sha256=sha(INDEX),
                requested=profile, profile=choice, engine=engine, title=title, label=label,
                math=math_face, body_pt=body_pt,
                body_evidence=normal.most_common(4), math_evidence=equations.most_common(4),
                fallback=not detected and profile=='auto',
                math_inferred_from_body=not _family(maths) and profile=='auto')


def apply_style(scene, style):
    _check_style(style)
    if 'color_profile' in scene:
        if scene['color_profile']['evidence']['source_sha256']!=style['source_sha256']:
            raise ValueError('Color and typography refer to different source PDFs')
        if scene.get('typography')!=json.loads(json.dumps(style)):
            raise ValueError('Apply match-style before match-color, then bind colors again')
    if scene.get('scientific_contract'):
        sizes_pt=figure_sizes(style.get('body_pt'))
        style=dict(style,figure_body_pt=sizes_pt['body'],figure_title_pt=sizes_pt['title'])
    scene['typography'] = style
    def descendants(parent):
        for field in ("groups", "objects"):
            for row in parent.get(field, []):
                if field == "groups" or row["type"] in ("group_panel", "box"):
                    yield from descendants(row)
                else:
                    yield row
    for o in descendants(scene):
        if o['type']=='text':
            serif = o.get('font_family') in ('Times','serif')
            heading = is_heading(o, serif)
            o.setdefault('font_role', 'title' if heading else 'label')
            if 'figure_title_pt' in style:
                o['font_size']=style['figure_title_pt' if o['font_role']=='title' else 'figure_body_pt']
            else:
                o.setdefault('font_size', style.get('figure_body_pt',10 if o['font_role']=='title' else 8.5))
        elif o['type']=='math':
            if 'text' in o:
                if 'latex' in o and o['latex'] != o['text']:
                    raise ValueError('Conflicting math fields: '+o['id'])
                o['latex'] = o.pop('text')
            if 'figure_title_pt' in style:o['font_size']=style['figure_body_pt']
            else:o.setdefault('font_size',style.get('figure_body_pt',9.2))
    if 'color_profile' in scene:
        from .scientific_color import validate
        validate(scene)
    return scene


def is_heading(o, serif):
    return serif or (o.get('weight') in ('bold',700) and float(o.get('font_size',10))>=10)


def font_path(key):
    if key in ('TimesNewRoman-Regular','TimesNewRoman-Bold'):
        pair=_times_pair()
        if not pair:raise ValueError('Times New Roman unavailable. Re-run match-style before reflow.')
        return pair[int(key.endswith('-Bold'))]
    meta = json.loads(INDEX.read_text())[key]
    path = (FONTS/meta['path']).resolve()
    if not path.is_relative_to(FONTS.resolve()) or sha(path)!=meta['sha256']:
        raise ValueError('Unverified scientific font: '+key)
    return path


def face(prefix, bold=False):
    suffix = 'Bold' if bold else 'Regular'
    return prefix+'-'+(suffix.lower() if prefix.islower() else suffix)


def runtime():
    private = next(ENGINE.glob('bin/*/lualatex'), None)
    exe = os.environ.get('PAPER_FIGURE_LUALATEX') or private or shutil.which('lualatex')
    if not exe or not Path(exe).is_file() or not os.access(exe,os.X_OK):
        return None, {}
    # Keep the executable name (often a luahbtex symlink) when changing cwd.
    exe = Path(exe).absolute()
    env = {**os.environ, 'openin_any':'p', 'openout_any':'p', 'shell_escape':'f',
           'SOURCE_DATE_EPOCH':'1577836800', 'LC_ALL':'en_US.UTF-8' if os.sys.platform=='darwin' else 'C.UTF-8'}
    if Path(exe)==private:
        dist,var=str(ENGINE/'texmf-dist'),str(ENGINE/'texmf-var')
        env.update(TEXMFROOT=str(ENGINE), TEXMFDIST=dist, TEXMFVAR=var, TEXMFSYSVAR=var,
                   TEXMFCACHE=var, TEXMFHOME=str(ENGINE/'texmf-local'), TEXMFCNF=dist+'/web2c',
                   TEXMF=var+os.pathsep+dist,PATH=str(private.parent)+os.pathsep+env.get('PATH',os.defpath))
    return str(exe),env


# Math expressions only. User macros, file commands and document structure are excluded.
ALLOWED = set("""
alpha beta gamma delta epsilon varepsilon zeta eta theta vartheta iota kappa lambda mu nu xi
pi varpi rho varrho sigma varsigma tau upsilon phi varphi chi psi omega Gamma Delta Theta
Lambda Xi Pi Sigma Upsilon Phi Psi Omega infty partial nabla top bot ell hbar imath jmath
to gets mapsto rightarrow leftarrow Rightarrow Leftarrow Leftrightarrow leftrightarrow
uparrow downarrow longrightarrow longleftarrow implies iff forall exists emptyset varnothing in notin
subset supset subseteq supseteq cup cap bigcup bigcap land lor neg pm mp times div otimes
oplus cdot cdots dots ldots vdots ddots ast star circ bullet sim simeq approx equiv propto
ne neq le leq ge geq ll gg perp mid vert Vert lvert rvert lVert rVert langle rangle
frac dfrac tfrac binom sqrt sum prod int iint oint lim max min arg sup inf sin cos tan exp
log ln det dim mod bmod Pr hat widehat tilde widetilde bar overline underline dot ddot vec
mathcal mathbb mathrm mathit mathbf mathsf mathtt boldsymbol symbf symbb symcal operatorname
text textrm textnormal textbf mathop mathbin mathrel left right big Big bigg Bigg bigl bigr
Bigl Bigr displaystyle textstyle limits nolimits quad qquad colon prime begin end
""".split())
ENV = r'(?:matrix|pmatrix|bmatrix|vmatrix|Vmatrix|cases|aligned|gathered)'


def formula(o):
    raw = o.get('latex',o.get('text',''))
    if not isinstance(raw,str):
        raise ValueError('Expected a math expression: '+o['id'])
    raw = raw.strip()
    if 'text' in o and 'latex' in o and o['text']!=o['latex']:
        raise ValueError('Conflicting formula fields')
    if raw.startswith('$') and raw.endswith('$'):
        raw = raw[1:-1].strip()
    if not raw or len(raw)>2048 or re.search(r'[\x00-\x1f%#~$]|(\^\^)',raw):
        raise ValueError('Expected a bounded, single math expression: '+o['id'])
    stack=[]
    for token in re.findall(r'\\[a-zA-Z]+|\\.|.', raw):
        if token in ('{','}'):
            if token=='{':
                stack.append('{')
            elif not stack or stack.pop()!='{':
                raise ValueError('Unbalanced math braces')
        if token.startswith('\\') and token[1:] not in ALLOWED and token[1:] not in list(' ,:;!|{}\\_'):
            raise ValueError('Unsupported math command '+token[:40])
    if stack or raw.endswith('\\'):
        raise ValueError('Unbalanced formula')
    for command in re.finditer(r'\\(begin|end)\b(?:\{('+ENV+r')\})?',raw):
        name=command[2]
        if not name:
            raise ValueError('Unsupported math environment')
        if command[1]=='begin':
            stack.append(name)
        elif not stack or stack.pop()!=name:
            raise ValueError('Unbalanced math environment')
    if stack:
        raise ValueError('Unbalanced math environment')
    size = o.get('font_size',9.2)
    if type(size) not in (int,float) or not 1 <= size <= 120:
        raise ValueError('Invalid formula size')
    return raw,float(size)


def _path(draw, transform):
    from fontTools.pens.boundsPen import BoundsPen
    from fontTools.pens.svgPathPen import SVGPathPen
    from fontTools.pens.transformPen import TransformPen
    from fontTools.pens.recordingPen import RecordingPen
    rec=RecordingPen()
    draw(TransformPen(rec, transform))
    bounds=BoundsPen(None)
    path=SVGPathPen(None,ntos=lambda v: format(v,'.6f').rstrip('0').rstrip('.') or '0')
    rec.replay(bounds)
    rec.replay(path)
    return path.getCommands(),bounds.bounds


@lru_cache(maxsize=24)
def _font(path, identity):
    from fontTools.ttLib import TTFont
    return TTFont(path)


class Lettering:
    def __init__(self, key):
        path = font_path(key)
        font = _font(path,sha(path))
        self.name = font['name'].getDebugName(16) or font['name'].getDebugName(1)
        self.cmap = font.getBestCmap()
        self.em = font['head'].unitsPerEm
        self.glyphs = font.getGlyphSet()

    def run(self, line, size):
        for ch in line:
            name = self.cmap.get(ord(ch))
            if not name or name=='.notdef':
                raise ValueError(f'{self.name} has no glyph U+{ord(ch):04X}')
            g = self.glyphs[name]
            yield ch,g,g.width*size/self.em

    def width(self,line,size):
        return sum(w for _,_,w in self.run(line,size))

    def paint(self, scene, node, owner, line, size, x, y, anchor, ink):
        x -= {'middle':.5,'end':1,'start':0}[anchor]*self.width(line,size)
        scale = size/self.em
        for ch,g,w in self.run(line,size):
            if not ch.isspace():
                d,box=_path(g.draw,(scale,0,0,-scale,x,y))
                if not box:
                    raise ValueError('Empty text glyph '+repr(ch))
                scene.shape(node,owner,'path',d=d,fill=ink,role='text',
                            reference_bbox=box,reference_size=size,character=ch)
            x+=w


def _extract(page):
    """Collect actual LuaLaTeX glyph positions and fraction/radical rules."""
    svg=ET.fromstring(page.get_svg_image(text_as_path=True))
    defs={g.attrib['id']:g.attrib['d'] for g in svg.iter() if g.tag.endswith('}path') and 'id' in g.attrib}
    uses=[]
    for g in svg.iter('{http://www.w3.org/2000/svg}use'):
        key=g.attrib['{http://www.w3.org/1999/xlink}href'][1:]
        mat=[float(x) for x in g.attrib['transform'][7:-1].replace(',',' ').split()]
        if len(mat)!=6 or mat[1] or mat[2] or mat[0]<=0:
            raise ValueError('Unsupported TeX glyph transform')
        uses.append([defs[key],mat,g.get('data-text','')])
    if not uses or any(not path and not ch.isspace() for path,_,ch in uses):
        raise ValueError('Formula has no printable glyphs')
    rules=[]
    for r in page.get_drawings():
        a,b,c,d=tuple(r['rect'])
        if r['type']=='s':
            pad=r['width']/2
            if abs(a-c)<.001:
                a,c=a-pad,c+pad
            elif abs(b-d)<.001:
                b,d=b-pad,d+pad
            else:
                raise ValueError('Unexpected diagonal TeX rule')
        rules.append([a,b,c,d])
    return dict(glyphs=uses,rules=rules,fonts=sorted({s['font'] for s in page.get_texttrace()}))


def _compile(exe,env,files,expressions):
    with tempfile.TemporaryDirectory(prefix='figure-tex-') as td:
        cwd=Path(td)
        for file in files:
            # macOS system font flags cannot be applied in a temporary directory.
            shutil.copyfile(file,cwd/file.name)
            # luaotfload keys its per-font cache on modification time. Fresh
            # timestamps invalidate unrelated, previously verified equations.
            stamp=file.stat().st_mtime_ns
            os.utime(cwd/file.name,ns=(stamp,stamp))
        body = [r'\documentclass{article}',r'\usepackage{amsmath,unicode-math}',
                r'\setmainfont[BoldFont='+files[2].name+']{'+files[0].name+'}',
                r'\setmathfont{'+files[1].name+'}',
                r'\pagestyle{empty}\setlength{\textwidth}{2000bp}\begin{document}']
        for raw,size in expressions:
            body.append(r'\noindent\fontsize{'+format(size,'.5f')+r'bp}{14bp}\selectfont\hbox{$'+raw+r'$}\par\newpage')
        body.append(r'\end{document}')
        (cwd/'body.tex').write_text('\n'.join(body),encoding='utf-8')
        try:
            proc=subprocess.run([exe,'--no-shell-escape','--halt-on-error','--interaction=nonstopmode',
                                 '--recorder','body.tex'],
                                cwd=cwd,env=env,timeout=80,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT)
        except subprocess.TimeoutExpired as error:
            raise ValueError('LuaLaTeX time limit exceeded') from error
        log=proc.stdout.decode('utf-8','replace')
        if (cwd/'body.log').exists():
            log+='\n'+(cwd/'body.log').read_text(encoding='utf-8',errors='replace')
        warning=re.search(r'Missing character:|LaTeX Font Warning: Font shape|defaults substituted',log)
        if proc.returncode or warning:
            raise ValueError('LuaLaTeX failed for '+str(len(expressions))+' formula(s): '+
                             (log[warning.start():warning.start()+220] if warning else log[-650:]))
        with fitz.open(cwd/'body.pdf') as doc:
            if len(doc)!=len(expressions):
                raise ValueError('Formula count mismatch')
            return [_extract(p) for p in doc],_recorded_inputs(cwd,files)


def _digest(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,allow_nan=False).encode()).hexdigest()


def _recorded_inputs(cwd,files):
    """Recorder paths are evidence only after checking kpathsea resolves the same inputs."""
    local={'body.tex','body.aux',*(f.name for f in files)}
    inputs=set()
    try:
        for row in (cwd/'body.fls').read_text(encoding='utf-8').splitlines():
            if not row.startswith('INPUT '):
                continue
            path=Path(row[6:])
            if path.parent in (Path('.'),cwd) and path.name in local:
                continue
            if not path.is_absolute():
                return []
            inputs.add(str(path))
    except (OSError,ValueError):
        return []
    return sorted(inputs)


def _verified_inputs(locator,env,inputs):
    """One isolated lookup for a batch, including newly shadowed packages."""
    if not locator or not inputs or len(inputs)>512:
        return None
    try:
        paths={Path(s) for s in inputs}
        if not all(p.is_absolute() and p.name and not p.name.startswith('-') for p in paths):
            return None
        # luaotfload also opens its own generated font cache directly.
        searched={p for p in paths if 'luatex-cache' not in p.parts}
        names={p.name for p in searched}
        required={'lualatex.fmt','article.cls','amsmath.sty','unicode-math.sty',
                  'unicode-math-luatex.sty','fontspec.sty','luaotfload.lua'}
        if not required<=names:
            return None
        with tempfile.TemporaryDirectory(prefix='figure-kpse-') as td:
            probe=subprocess.run([str(locator),'--progname=lualatex','--engine=luahbtex',*sorted(names)],
                                 env=env,cwd=td,timeout=10,stdin=subprocess.DEVNULL,
                                 stdout=subprocess.PIPE,stderr=subprocess.DEVNULL)
        found={Path(s) for s in probe.stdout.decode().splitlines()}
        if probe.returncode or found!=searched or not all(p.is_file() for p in paths):
            return None
        return _digest({str(p):sha(p) for p in paths})
    except (OSError,TypeError,ValueError,subprocess.TimeoutExpired):
        return None


def _valid_result(value):
    def numbers(values,n):
        return isinstance(values,list) and len(values)==n and all(type(x) in (int,float) and math.isfinite(x) for x in values)
    return (all(isinstance(value[k],list) for k in ('glyphs','fonts','rules')) and
            bool(value['glyphs']) and bool(value['fonts']) and
            all(isinstance(f,str) and f for f in value['fonts']) and
            all(isinstance(path,str) and isinstance(ch,str) and numbers(mat,6) and
                mat[0]>0 and not mat[1] and not mat[2] and
                ((path.startswith('M') and _glyph(path).value) or (not path and ch.isspace()))
                for path,mat,ch in value['glyphs']) and all(numbers(rule,4) for rule in value['rules']))


def _save_cache(path,payload):
    data=dict(payload,hash=_digest(payload))
    tmp=tempfile.NamedTemporaryFile(dir=path.parent,delete=False,mode='w')
    try:
        with tmp:
            json.dump(data,tmp,allow_nan=False)
        os.replace(tmp.name,path)
    finally:
        Path(tmp.name).unlink(missing_ok=True)


def compile_formulas(objects,style):
    keys={o['id']:formula(o) for o in objects if o['type']=='math'}
    if not keys:
        return {},{}
    exe,env=runtime()
    if not exe:
        raise ValueError('Install LuaLaTeX + unicode-math or explicitly select mathtext for drafts')
    files=[font_path(face(style['title'])),font_path(style['math']),font_path(face(style['title'],True))]
    cache=Path(os.environ.get('PAPER_FIGURE_MATH_CACHE',ROOT/'.workflow/formula-cache'))
    locator=Path(exe).with_name('kpsewhich')
    if not locator.is_file() or not os.access(locator,os.X_OK):
        locator=None
    engine_hash=sha(exe)
    config={k:v for k,v in env.items() if k.startswith(('TEX','LUA','KPSE','OSFONT','FONTCONFIG'))
            or k in ('HOME','PATH','XDG_CONFIG_HOME','XDG_CACHE_HOME')}
    identity=[sha(__file__),exe,engine_hash,sha(locator) if locator else None,config,
              fitz.VersionBind,fitz.VersionFitz,style['manifest_sha256'],*[sha(f) for f in files]]
    unique=dict.fromkeys(keys.values())
    targets={key:cache/(_digest([identity,key])+'.json') for key in unique}
    verified={}
    pending=[]
    for key,path in targets.items():
        try:
            if locator and path.is_file():
                record=json.loads(path.read_bytes())
                if (record.pop('hash')==_digest(record) and record['id']==path.stem and
                        _valid_result(record['result'])):
                    inputs=tuple(record['inputs'])
                    if inputs not in verified:
                        verified[inputs]=_verified_inputs(locator,env,inputs)
                    if verified[inputs] and verified[inputs]==record['inputs_sha256']:
                        unique[key]=record['result']
        except (OSError,ValueError,KeyError,TypeError,IndexError,OverflowError,RecursionError,AttributeError,AssertionError):
            pass
        if not unique[key]:
            pending.append(key)
    cache_status='verified'
    if pending:
        results,inputs=_compile(exe,env,files,pending)
        signature=_verified_inputs(locator,env,inputs)
        if not signature:
            cache_status='unverified_dependencies'
        for key,result in zip(pending,results):
            unique[key]=result
            if signature:
                try:
                    cache.mkdir(parents=True,exist_ok=True,mode=0o700)
                    _save_cache(targets[key],dict(id=targets[key].stem,result=result,
                                                  inputs=inputs,inputs_sha256=signature))
                except OSError:
                    cache_status='write_failed'
    return {i:unique[k] for i,k in keys.items()},dict(unique=len(unique),misses=len(pending),
        hits=len(unique)-len(pending),batches=int(bool(pending)),engine_sha256=engine_hash,
        cache_status=cache_status,fonts=sorted({f for r in unique.values() for f in r['fonts']}))


@lru_cache(maxsize=2048)
def _glyph(path):
    from fontTools.svgLib.path import parse_path
    from fontTools.pens.recordingPen import RecordingPen
    pen=RecordingPen()
    parse_path(path,pen)
    return pen


def layout(record, rect, align='center'):
    items=[]
    for path,mat,ch in record['glyphs']:
        glyph=_glyph(path)
        _,box=_path(glyph.replay,mat)
        if box:
            items.append((glyph,mat,ch,box))
    boxes=[i[3] for i in items]+record['rules']
    x,y=min(r[0] for r in boxes),min(r[1] for r in boxes)
    w,h=max(r[2] for r in boxes)-x,max(r[3] for r in boxes)-y
    tx=rect[0]+(rect[2]-rect[0]-w)*{'left':0,'center':.5,'right':1}[align]-x
    ty=(rect[1]+rect[3]-h)*.5-y
    return items,tx,ty,w,h,min(m[0] for _,m,_,_ in items)


def inline_math(style, expressions):
    """Batch inline runs at their final point sizes, preserving the TeX baseline."""
    specs=[]
    for index,(raw,size) in enumerate(expressions):
        token=dict(id=str(index),type='math',latex=raw,font_size=size)
        # A disposable leading glyph gives a baseline even when the first
        # visible character is an accent, superscript, or numerator.
        token['latex']=r'\mathrm{x}{}'+'{'+formula(token)[0]+'}'
        specs.append(token)
    if not specs:return {}
    records,_=compile_formulas(specs,style)
    result={}
    for key,spec in zip(expressions,specs):
        record=records[spec['id']]
        marker,*visible=record['glyphs']
        if not visible:raise ValueError('Empty inline formula')
        items,dx,_,width,_,_=layout(dict(record,glyphs=visible),(0,0,0,0),'left')
        dy=-marker[1][5]
        paths=[]
        for glyph,(a,b,c,d,x,y),_,_ in items:
            paths.append(_path(glyph.replay,(a,b,c,d,x+dx,y+dy)))
        for l,t,r,b in record['rules']:
            paths.append((f'M{l+dx} {t+dy}H{r+dx}V{b+dy}H{l+dx}Z',(l+dx,t+dy,r+dx,b+dy)))
        result[key]=(width,paths)
    return result


class Typesetter:
    def __init__(self,style,objects):
        self.style=style
        _check_style(style)
        self.faces={}
        self.native=[]
        self.records,self.cache=compile_formulas(objects,style) if style['engine']=='lualatex' else ({},{})
        self.info={'profile':style,'formula_cache':self.cache,'text_faces':[],
                   'math_backend':style['engine'],
                   'text_export':'outlines in SVG and PDF, live labels in render-scene PPTX'}

    def lettering(self,obj):
        role=obj.get('font_role','label')
        if role not in ('label','title'):
            raise ValueError('font_role must be label or title')
        if obj.get('weight','normal') not in (400,700,'normal','bold'):
            raise ValueError('Unsupported font weight for '+obj['id'])
        key=face(self.style[role],obj.get('weight') in (700,'bold'))
        if key not in self.faces:
            self.faces[key]=Lettering(key)
            self.info['text_faces'].append(key)
        return self.faces[key]

    def equation(self,scene,node,obj,rect):
        record=self.records[obj['id']]
        items,tx,ty,_,_,_=layout(record,rect,obj.get('align','center'))
        ink=obj.get('color','#203542')
        for glyph,mat,ch,_ in items:
            a,b,c,d,e,f=mat
            path,box=_path(glyph.replay,(a,b,c,d,e+tx,f+ty))
            scene.shape(node,obj['id'],'path',d=path,fill=ink,role='math',
                        reference_bbox=box,reference_size=a,character=ch)
        for a,b,c,d in record['rules']:
            scene.rect(node,obj['id'],(a+tx,b+ty,c+tx,d+ty),fill=ink,role='math_rule')

