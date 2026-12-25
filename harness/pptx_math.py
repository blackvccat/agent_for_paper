"""Recover editable math runs for the PPTX copy of a typeset plate.

Use the source expression for every character and the existing TeX outlines
for placement. Never execute TeX or guess characters from a path. Expressions
outside this subset keep their vector outlines as a unit.
"""
from __future__ import annotations

from dataclasses import dataclass, replace
import math
import re
import unicodedata
from xml.etree import ElementTree as ET

from fontTools.pens.boundsPen import BoundsPen
from fontTools.svgLib.path import parse_path

from .scientific_typesetting import formula

_SYMBOL = {
    'to': '→', 'rightarrow': '→', 'leftarrow': '←', 'gets': '←', 'mapsto': '↦',
    'Rightarrow': '⇒', 'Leftarrow': '⇐', 'Leftrightarrow': '⇔', 'leftrightarrow': '↔',
    'uparrow': '↑', 'downarrow': '↓', 'times': '×', 'div': '÷', 'cdot': '⋅',
    'top': '⊤', 'bot': '⊥', 'ast': '∗', 'star': '⋆', 'circ': '∘', 'ell': 'ℓ',
    'mid': '∣', 'vert': '|', 'Vert': '‖', 'ldots': '…', 'cdots': '⋯',
    'le': '≤', 'leq': '≤', 'ge': '≥', 'geq': '≥', 'ne': '≠', 'neq': '≠',
    'sim': '∼', 'approx': '≈', 'equiv': '≡', 'pm': '±', 'mp': '∓',
    'lor': '∨', 'land': '∧', 'emptyset': '∅', 'in': '∈', 'notin': '∉',
    'exists': '∃', 'forall': '∀', 'infty': '∞', 'otimes': '⊗', 'oplus': '⊕',
    'partial': '∂', 'nabla': '∇', 'cup': '∪', 'cap': '∩', 'prime': '′',
    '{': '{', '}': '}', '_': '_',
}
_GREEK = dict(zip(
    ('alpha beta gamma delta epsilon varepsilon zeta eta theta vartheta iota kappa lambda '
     'mu nu xi pi varpi rho varrho sigma varsigma tau upsilon phi varphi chi psi omega '
     'Gamma Delta Theta Lambda Xi Pi Sigma Upsilon Phi Psi Omega').split(),
    'αβγδϵεζηθϑικλμνξπϖρϱσςτυϕφχψωΓΔΘΛΞΠΣΥΦΨΩ'))
_ACCENT = {'bar': '\u0304', 'hat': '\u0302', 'widehat': '\u0302', 'tilde': '\u0303', 'widetilde': '\u0303'}
_STYLE = {'mathrm', 'mathbf', 'boldsymbol', 'symbf', 'mathit', 'mathsf', 'mathcal', 'operatorname',
          'textrm', 'textnormal', 'textbf', 'text'}
_OPERATORS = set('lim max min arg sup inf sin cos tan exp log ln det dim Pr'.split())
_SPACING = {' ', ',', ':', ';', '!', 'quad', 'qquad'}
_SCRIPT = dict(zip('ABCDEFGHIJKLMNOPQRSTUVWXYZ', '𝒜ℬ𝒞𝒟ℰℱ𝒢ℋℐ𝒥𝒦ℒℳ𝒩𝒪𝒫𝒬ℛ𝒮𝒯𝒰𝒱𝒲𝒳𝒴𝒵'))


@dataclass(frozen=True)
class _Glyph:
    text: str
    scripts: str
    face: str
    italic: bool = False
    bold: bool = False
    # LuaTeX emits an accent before the base character as a separate outline.
    paths: int = 1
    gap: bool = False


def _glyphs(raw):
    """Parse only linear math with scripts. One glyph must match one outline."""
    tokens = re.findall(r'\\[a-zA-Z]+|\\.|.', raw)
    pos = 0
    glyphs = []
    gap = False

    def emit(char, style, scripts):
        nonlocal gap
        italic = char.isalpha() and style in ('mathit', 'math') and char != 'ℓ'
        if char in _GREEK.values() and char.isupper() and style == 'math':
            italic = False
        if style == 'mathcal':
            if char not in _SCRIPT:
                raise ValueError
            char = _SCRIPT[char]
        # Cambria Math has a complete script alphabet and relation symbols.
        face = 'Arial' if style == 'mathsf' else 'Times New Roman'
        if ord(char) > 0xffff or char in '⊤⊥∣⇒⇐⇔↔↦∅∨∧⊘⊕⊗∗⋆⋅⋯∘∈∉∃∀∪∩∓':
            face = 'Cambria Math'
        glyphs.append(_Glyph(char, scripts, face, italic,
                             style in ('mathbf', 'textbf', 'boldsymbol', 'symbf'), gap=gap))
        gap = False

    def atom(style, scripts, depth):
        nonlocal pos, gap
        if depth > 32 or pos == len(tokens):
            raise ValueError
        token = tokens[pos]
        pos += 1
        if token == '{':
            while pos < len(tokens) and tokens[pos] != '}':
                atom(style, scripts, depth + 1)
            if pos == len(tokens):
                raise ValueError
            pos += 1
        elif token in ('_', '^'):
            if not glyphs or len(scripts) >= 2:
                raise ValueError
            while pos < len(tokens) and tokens[pos].isspace():
                pos += 1
            atom('math', scripts + token, depth + 1)
        elif token.startswith('\\'):
            command = token[1:]
            if command in _SPACING:
                gap = True
            elif command in _SYMBOL:
                emit(_SYMBOL[command], 'mathrm', scripts)
            elif command in _GREEK:
                emit(_GREEK[command], style, scripts)
            elif command in _OPERATORS:
                gap = True
                for char in command:
                    emit(char, 'mathrm', scripts)
                gap = True
            elif command in _STYLE or command in _ACCENT:
                while pos < len(tokens) and tokens[pos].isspace():
                    pos += 1
                start = len(glyphs)
                atom(command if command in _STYLE else style, scripts, depth + 1)
                if command in _ACCENT:
                    if len(glyphs) != start + 1 or glyphs[-1].paths != 1:
                        raise ValueError
                    accented = unicodedata.normalize('NFC', glyphs[-1].text + _ACCENT[command])
                    glyphs[-1] = replace(glyphs[-1], text=accented, paths=2)
            else:
                raise ValueError
        elif token.isspace():
            if style.startswith('text'):
                gap = True
        elif token.isalnum() or token in '()[]:/.,=+<>|-*⊘':
            if not style.startswith('text'):
                token = {'-': '−', '*': '∗'}.get(token, token)
            emit(token, style, scripts)
        else:
            raise ValueError

    while pos < len(tokens):
        atom('math', '', 0)
    return glyphs


def _position(scripts, em):
    """Use the print baseline and standard TeX script ratios in plate units."""
    baseline = 0.
    for direction in scripts:
        baseline += em * (.25 if direction == '_' else -.365)
        em *= .7
    return em, baseline


def _runs(group, size):
    raw, _ = formula(dict(id='pptx', latex=group.get('data-latex'), font_size=size))
    glyphs = _glyphs(raw)
    if not glyphs or sum(g.paths for g in glyphs) != len(group):
        raise ValueError
    bounds = []
    for path in group:
        if path.tag.rsplit('}', 1)[-1] != 'path' or 'd' not in path.attrib or 'transform' in path.attrib:
            raise ValueError
        pen = BoundsPen(None)
        parse_path(path.get('d'), pen)
        if not pen.bounds or not all(map(math.isfinite, pen.bounds)):
            raise ValueError
        bounds.append(pen.bounds)

    # Group words, subscripts and decimal literals, without collapsing a
    # deliberately typeset gap or changing the position of the next token.
    runs = []
    cursor = 0
    for glyph in glyphs:
        boxes = bounds[cursor:cursor + glyph.paths]
        cursor += glyph.paths
        left = min(box[0] for box in boxes)
        right = max(box[2] for box in boxes)
        em, y = _position(glyph.scripts, size)
        style = (glyph.face, glyph.italic, glyph.bold, em, y)
        if runs and not glyph.gap and runs[-1][0] == style and left - runs[-1][2] < em * .18:
            prev = runs[-1][3]
            if ((prev.isalpha() and glyph.text.isalpha()) or
                    (re.fullmatch(r'[0-9.]+', prev) and glyph.text in '0123456789.')):
                runs[-1] = (style, runs[-1][1], right, prev + glyph.text)
                continue
        runs.append((style, left, right, glyph.text))

    tag = group.tag[:-1] + 'text'
    result = []
    # PowerPoint keeps roman and italic on a common baseline. The PDF
    # Base-14 faces used by the SVG compiler have distinct ascenders, so
    # compensate only on this presentation copy, never on the print master.
    from .pptx_exporter import _font
    asc = _font('Times New Roman', False, False).ascender
    for (face, italic, bold, em, baseline), left, right, text in runs:
        center = (left + right) / 2
        if italic and result and result[-1].text == '(':
            # Negative italic side bearings can meet the opening delimiter.
            center += em * {'j': .13, 'y': .05, 'ŷ': .05}.get(text, 0.)
        if text == '∅':
            # The Cambria Math empty set is much wider than the TeX glyph.
            baseline -= .035 * em
            em *= .88
        dy = (_font(face, bold, italic).ascender - asc) * em
        attrs = {'x': f'{center:.6f}', 'y': f'{baseline:.6f}', 'dy': f'{dy:.6f}',
                 'text-anchor': 'middle', 'font-family': face, 'font-size': f'{em:.6f}',
                 'font-style': 'italic' if italic else 'normal',
                 'font-weight': 'bold' if bold else 'normal'}
        node = ET.Element(tag, attrs)
        node.text = text
        result.append(node)
    return result


def prepare_math(root, default_size=8.5):
    """In-place conversion of a *copy* of the SVG. Leave the print SVG intact."""
    result = {'live_math': 0, 'outlined_math': []}
    for group in root.iter():
        if group.tag.rsplit('}', 1)[-1] != 'g' or 'data-latex' not in group.attrib:
            continue
        if len(group) and all(c.tag.rsplit('}', 1)[-1] == 'text' for c in group):
            result['live_math'] += 1
            continue
        try:
            runs = _runs(group, float(group.get('data-math-size', default_size)))
        except (ValueError, TypeError, IndexError, AssertionError, OverflowError):
            result['outlined_math'].append(group.get('data-latex'))
            continue
        group[:] = runs
        result['live_math'] += 1
    return result
