"""Offline, advisory object candidates. Every phrase retains local source evidence."""
from __future__ import annotations

from collections import defaultdict
from itertools import groupby
import re
from unicodedata import normalize

import fitz

from .survey_pdf import CAPTION, NUMBER, _label, _page_lines


# Weights express precedence, not confidence. Ignore front matter, tables and bibliographies.
_ABSTRACT = re.compile(r"^(?:abstract\b|摘\s*要)\s*[:.\-—]?\s*", re.I)
_METHOD = re.compile(r"\b(?:methods?|methodology|approach|model|architecture|framework|training)\b|"
                     r"研究方法|材料与方法|方法|模型|训练", re.I)
_HEADING = re.compile(r"^(?:\d+\.?\s+[A-Z\u3400-\u9fff][A-Z0-9\u3400-\u9fff ,&:/_-]{1,74}|(?:our |proposed )?(?:methods?|materials and methods|"
                      r"methodology|approach|model|architecture|framework|introduction|background|"
                      r"related work|experiments?|results?|discussion|conclusions?|references|bibliography|"
                      r"研究方法|材料与方法|方法|模型|引言|讨论|实验|结果|结论|参考文献))[:.]?$", re.I)
_NOISE = re.compile(r"\btable\s*[A-Z]?\d|表\s*\d|^(?:arxiv\b|proceedings\b|copyright\b|"
                    r"published as\b)|@|https?://|\bet al\.|\b(?:university|institute)\b", re.I)
_HAN = re.compile(r"[\u3400-\u9fff]")


def _sentences(text):
    # Keep quotations contiguous after PDF line-wrap, Unicode and whitespace normalization.
    for sentence in re.split(r"(?<=[。！？])|(?<=[.!?])\s+(?=[A-Z(\[])", text):
        sentence = sentence.strip()
        if not sentence or _NOISE.search(sentence):
            continue
        while len(sentence) > 320:
            cut = max(sentence.rfind(" ", 0, 320), sentence.rfind("，", 0, 320))
            cut = cut if cut > 120 else 320
            yield sentence[:cut]
            sentence = sentence[cut:].strip()
        if sentence:
            yield sentence


def _blocks(page):
    # Some PDF writers put headings and multiple captions in a single text block.
    for _, lines in groupby(_page_lines(page), key=lambda line: line["block"]):
        current = []
        for line in lines:
            text = normalize("NFKC", line["text"])
            at_boundary = not current or re.fullmatch(r"\d+\.?", current[-1]) or current[-1].endswith((".", "。"))
            heading = at_boundary and not text.islower() and _HEADING.fullmatch(text)
            if current and (heading or _label(text) or _ABSTRACT.match(text)):
                yield " ".join(current)
                current.clear()
            if heading:
                yield text
            elif current and re.search(r"[a-z]-$", current[-1]) and re.match(r"[a-z]", text):
                current[-1] = current[-1][:-1] + text
            else:
                current.append(text)
        if current:
            yield " ".join(current)


def _passages(source, figure):
    target = None
    if figure is not None:
        matched = re.fullmatch(rf"(?:Fig(?:ure)?\.?|图|圖)\s*({NUMBER})", normalize("NFKC", figure.strip()), re.I)
        if not matched:
            raise ValueError("Expected a figure ID such as Figure 1")
        target = _label(matched[0])
    hits, section, rows = 0, 0, []
    caption, page_number = "", None
    with fitz.open(source) as document:
        if not document.is_pdf or document.needs_pass:
            raise ValueError("Expected a readable local PDF")
        for page in document:
            for block in _blocks(page):
                text = " ".join(block.split())
                if not text:
                    continue
                label = _label(text)
                if label:
                    if target and label != target:
                        continue
                    hits += 1
                    if hits == 1:
                        caption, page_number = text, page.number + 1
                    weight, body = 9, CAPTION.match(text)["title"]
                elif _ABSTRACT.match(text):
                    section, body = 4, _ABSTRACT.sub("", text)
                    weight = section
                elif not text.islower() and _HEADING.fullmatch(text):
                    section = int(bool(_METHOD.search(text)))
                    continue
                elif section and (len(text) > 12 or _HAN.search(text)):
                    if re.match(r"^(?:Table\s*\d|表\s*\d|Fig(?:ure)?\.?\s*\d|图\s*\d)", text, re.I):
                        continue
                    if len(re.findall(r"\d", text)) > len(text) / 8:
                        continue
                    weight, body = section, text
                else:
                    continue
                for quote in _sentences(body):
                    rows.append((weight, dict(page=page.number + 1, quote=quote)))
    if target and hits == 1 and not any(weight == 9 for weight, _ in rows):
        raise ValueError(f"No caption text extracted for {figure}")
    if target and hits != 1:
        raise ValueError(f"Expected one caption for {figure}, found {hits}")
    if hits != 1:
        caption, page_number = "", None
    return sorted(rows, key=lambda row: -row[0]), caption, page_number


# A small stop list splits noun groups without downloading an NLP model. Unknown nouns survive.
_STOP = set("""
a an the and or to into of in on by from is it are for has have had that this these those was were as
at with without over under after before during then through where what which while when how each all
using use uses used such thus so but will would do does can could may be been being more most than if
we our their its they them us also both between one two three first second only some among along out up
per same every just given different other small large full final simple various new random randomly
jointly directly here show shows shown present propose proposed learns learn learned make makes introduce
introduced apply applied perform performs process processed based allows called operates via yields high
train training pre-training self-supervised fine-tuning pre-trained fine-tuned model models model's
task tasks example examples approach framework method methods architecture procedure procedures overview
illustration summary overall paper results set sets subset subsets number left right top bottom panel figure
fig table see vs across respectively following well another special including range additional many about
apart down-stream front architectures fixed scheme rounds zero operator instance processes forward
independent share shared shares standard correct test defined inventory powerful alone followed
amounts scalable implementation studies
""".split())
_ACTION = re.compile(
    r"(?:mask|reconstruct|predict|encode?|decode?|update?|extract|construct|filter|select|segment|"
    r"match|sample?|rank|normalize?|classify|cluster|aggregate?|merge?|combine?|transform|"
    r"align|project|quantize?|embedd?|splitt?|separate?|generate?|divide?|remove?|replace?|discard|"
    r"pair|pass|compare?|sort|compute?|mapp?|initialize?|simulate?|estimate?|track|reduce?|optimize?|"
    r"represent|synthesize?|detect|rotate?|convert|scale?|measure?|calculate?|add|partition|"
    r"connect|group|weigh|assign|learn|train|forecast|reorder|stack|build|recover|rearrange?)"
    r"(?:s|d|ed|ing)?|(?:normaliz|quantiz|simul|comput|classific|segment)ation|reconstruction|"
    r"(?:pre-train|fine-tun)(?:ing|ed)", re.I)
_TOKEN = re.compile(r"\[[A-Z]+\]|[a-zA-Z][a-zA-Z0-9]*(?:[-‐][a-zA-Z0-9]+)*|[^\s]")
_ZH_ACTION = re.compile(r"重建|预测|掩码|遮挡|遮蔽|编码|解码|分割|划分|提取|跟踪|排序|匹配|对齐|"
                        r"聚合|更新|计算|转换|映射|分组|融合|切分|切割|分类|采样|归一化|分解|合并|"
                        r"生成|筛选|连接|比较|恢复|估计|检测|输入|输出|训练|识别|测量|移动")
_ZH_BREAK = re.compile(r"(?:然后|分别|基于|经过|通过|使用|采用|得到|进行|我们|本文|其中|方法|模型|"
                       r"多个|若干|每个|部分|剩余|各个|再将|先将|"
                       r"流程|示意图?|首先|最后|以及|[的是和与将被把及为成从对到并或再在后前中为由了])|[^\u3400-\u9fff]+")


def _terms(text):
    words = []
    for token in _TOKEN.finditer(text + "."):
        word = token[0]
        action = _ACTION.fullmatch(word)
        # Noun/verb ambiguity in "mask tokens", "we mask", "samples are grouped".
        if action and word.lower().rstrip("s") in {"sample", "group", "cluster", "rank", "mask", "filter", "pair"}:
            before, after = text[:token.start()].lower(), text[token.end():].lower()
            if (before.endswith(("the ", "a ", "into ", "of ", "each "))
                    or re.match(r" (?:is|are|was|were)\b", after)
                    or (word.lower().endswith("s") and not before)
                    or (not word.lower().endswith("s") and not before.endswith(("we ", "to ", "they "))
                        and re.match(r" [a-z]", after))):
                action = None
        if not action and len(word) >= 2 and word.lower() not in _STOP:
            words.append(token)
        else:
            if words:
                phrase = text[words[-4:][0].start():words[-1].end()]
                yield "objects", phrase
                if len(words) > 1 and words[-1][0].lower().endswith("s"):
                    yield "objects", words[-1][0]
                words.clear()
        if action:
            yield "operations", word
    for action in _ZH_ACTION.finditer(text):
        yield "operations", action[0]
    for phrase in _ZH_BREAK.split(_ZH_ACTION.sub(" ", text)):
        if 2 <= len(phrase) <= 12:
            yield "objects", phrase


def _rank(rows, category):
    evidence = defaultdict(list)
    for weight, item in rows:
        seen = set()
        for kind, phrase in _terms(item["quote"]):
            key = phrase.casefold()
            if kind == category and key not in seen:
                evidence[key].append((weight, phrase, item))
                seen.add(key)
    candidates = []
    compounds = defaultdict(set)
    for phrase in evidence:
        if " " in phrase:
            compounds[phrase.split()[-1]].add(phrase)
    for mentions in evidence.values():
        weight, label, _ = mentions[0]
        if weight == 1 and len(mentions) == 1 and rows[0][0] > 1:
            continue
        # Prefer recurring identities and corroboration across sections over raw document counts.
        score = weight + min(3, len(mentions) - 1) + len({w for w, _, _ in mentions}) - 1
        if category == "objects":
            # Recurrent sets and qualified noun phrases often survive across stages.
            plural = label.endswith("s") and not label.endswith(("ss", "ics", "us"))
            score += int(" " in label)
            if plural:
                score += 1 + min(2, len(compounds[label.casefold()]))
            # Material being transformed or a unit of representation is a useful visual anchor.
            role = re.compile(rf"\b(?:as|into|from) (?:the |different )?{re.escape(label)}\b", re.I)
            if any(role.search(item["quote"]) for _, _, item in mentions[:3]):
                score += 2
            if label.isupper() or re.search(r"[a-z][A-Z]", label):
                score -= 2  # acronym or product name
            if re.fullmatch(r"[A-Za-z]\d+", label):
                continue
        # Show the strongest passage from each section before filling any spare slots.
        by_section = {w: item for w, _, item in reversed(mentions)}
        refs = [by_section[w] for w in sorted(by_section, reverse=True)]
        refs.extend(item for _, _, item in mentions if item not in refs and len(refs) < 3)
        candidates.append(dict(label=label, score=score, evidence=refs))
    return sorted(candidates, key=lambda row: -row["score"])[:16]


def extract(source, *, figure=None, mechanism=None):
    """Return reproducible candidates, never inferred paths or scientific sign-off."""
    rows, caption, page_number = _passages(source, figure) if source is not None else ([], "", None)
    result = dict(objects=[], operations=[])
    ids = set()
    if mechanism is not None:
        if not isinstance(mechanism, dict) or not isinstance(mechanism.get("nodes"), list):
            raise ValueError("Expected mechanism nodes")
        for node in mechanism["nodes"]:
            if not isinstance(node, dict) or not all(isinstance(node.get(k), str) and node[k].strip()
                                                     for k in ("id", "label")) or node["id"] in ids:
                raise ValueError("Expected unique mechanism node IDs and nonempty labels")
            label, key, kind = node["label"], node["id"], node.get("kind")
            ids.add(key)
            category = "operations" if kind == "operation" else "objects"
            pattern = re.escape(label) if _HAN.search(label) else rf"(?<!\w){re.escape(label)}(?!\w)"
            exact = re.compile(pattern, re.I)
            matches = [item for _, item in rows if exact.search(item["quote"])]
            score = 20 + 3 * (kind in {"entity", "data", "state", "output"}) + bool(node.get("critical")) + bool(matches)
            result[category].append(dict(label=label, id=key, score=score, evidence=[dict(node_id=key)] + matches[:2]))
    for kind, items in result.items():
        items.sort(key=lambda item: -item["score"])
        labels = {item["label"].casefold() for item in items}
        prefix = "obj" if kind == "objects" else "op"
        index = 0
        for candidate in _rank(rows, kind):
            if candidate["label"].casefold() in labels:
                continue
            index += 1
            while f"{prefix}{index}" in ids:
                index += 1
            items.append(dict(id=f"{prefix}{index}", **candidate))
    if not result["objects"]:
        raise ValueError("No traceable object candidates in the supplied evidence")
    excerpts = [item for _, item in rows[:12]]
    text = " ".join(item["quote"] for item in excerpts) or " ".join(item["label"] for item in result["objects"])
    han, latin = len(_HAN.findall(text)), len(re.findall("[a-zA-Z]", text))
    language = "zh" if han and han * 3 >= latin else "en" if latin else "other"
    return dict(language=language, **result, excerpts=excerpts, caption=caption, caption_page=page_number)
