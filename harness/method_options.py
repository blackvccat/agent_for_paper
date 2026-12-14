"""Advisory composition alternatives for a validated mechanism. No scene or review writes."""
import json
import re
from collections import defaultdict
from graphlib import CycleError, TopologicalSorter
from pathlib import Path


def _topology(edges):
    """Find one concrete directed cycle and the widest fan within a compatible phase."""
    phases = list(dict.fromkeys(e["phase"] for e in edges if e["phase"] != "both"))
    cycle, fan = [], None
    for phase in phases or ["both"]:
        graph = TopologicalSorter()
        links = {}
        fans = defaultdict(lambda: defaultdict(list))
        for edge in edges:
            if edge["phase"] not in ("both", phase):
                continue
            a, b, key = edge["source"], edge["target"], edge["id"]
            if (a, b) not in links:
                graph.add(b, a)
                links[a, b] = key
            fans["merge", b][a].append(key)
            fans["split", a][b].append(key)
        for (kind, node), arms in fans.items():
            # At equal width a convergence exposes all prerequisites at their point of use.
            if len(arms) > 1 and (not fan or (len(arms), kind == "merge") > (len(fan[2]), fan[0] == "merge")):
                fan = kind, node, list(arms.values())
        if not cycle:
            try:
                graph.prepare()
            except CycleError as error:
                walk = error.args[1]
                cycle = [links[a, b] for a, b in zip(walk, walk[1:])]
    return cycle, fan


def _groups(parts, nodes, edges):
    """Partition edges, retaining common endpoints as anchors and isolated nodes as context."""
    groups, seen = [], set()
    def add(role, keys):
        ends = dict.fromkeys(n for k in keys for n in (edges[k]["source"], edges[k]["target"]))
        groups.append(dict(role=role, node_ids=list(ends), dependency_ids=keys))
        seen.update(keys)
    for role, keys in parts:
        if keys:
            add(role, keys)
    rest = defaultdict(list)
    for key, edge in edges.items():
        if key not in seen:
            rest[edge["phase"]].append(key)
    for phase, keys in rest.items():
        add("context_" + phase, keys)
    covered = {n for group in groups for n in group["node_ids"]}
    isolated = [n for n in nodes if n not in covered]
    if isolated:
        groups.append(dict(role="unconnected", node_ids=isolated, dependency_ids=[]))
    return groups


def _references(candidates, atlas):
    """Use only the category, domain and code. Never follow paths or quote atlas material."""
    index = json.loads(Path(atlas).read_text(encoding="utf-8"))
    if not isinstance(index, list) or any(
        not isinstance(row, dict) or not all(isinstance(row.get(k), str) and row[k].strip()
                                            for k in ("code", "domain", "pattern")) for row in index
    ):
        raise ValueError("Expected an atlas index with code, domain and pattern strings")
    patterns = {
        "phase_lanes": ("机制对照", "仅参考分区方式，阶段边界由本稿决定。"),
        "cycle": ("循环反馈", "仅参考环内外留白，回边落点以本稿为准。"),
        "branches": ("分支融合", "仅参考端口排布，保留本稿的分合方向和条件。"),
        "path": ("过程总览", "仅参考阅读顺序，保留本稿并行依赖。"),
        "detail": ("总览拆解", "仅参考局部放大关系，内部构造须有本稿依据。"),
    }
    used, domains = set(), set()
    for candidate in candidates:
        pattern, caution = patterns[candidate["id"]]
        for row in index:
            code = row["code"]
            if (row["pattern"] == pattern and row["domain"] not in domains
                    and code not in used and re.fullmatch(r"M[0-9]+", code)):
                candidate["references"].append(dict(code=code, caution=caution))
                used.add(code)
                domains.add(row["domain"])
                break


def structure_key(focus, groups):
    """Match the blueprint validator even when candidates have different names."""
    parts = [(tuple(sorted(g["node_ids"])), tuple(sorted(g["dependency_ids"]))) for g in groups]
    return tuple(sorted(focus)), tuple(sorted(parts))


def propose(mechanism, *, atlas=None, limit=3, bind_search=False):
    """Return 2–3 structurally distinct suggestions. Groups are regions, never extra paths."""
    if type(limit) is not int or limit not in (2, 3):
        raise ValueError("Choose 2 or 3 composition options")
    nodes = {n["id"]: n for n in mechanism["nodes"]}
    edges = {e["id"]: e for e in mechanism["dependencies"]}
    paths = mechanism["required_paths"]
    main = max(paths, key=lambda p: (nodes[p["node_ids"][-1]]["kind"] == "output",
                                     sum(edges[k]["critical"] for k in p["dependency_ids"]),
                                     len(p["dependency_ids"])))
    walk = main["node_ids"]
    spine = set(walk)
    purpose = mechanism["purpose"].lower()
    math_first = bool(re.search(
        r"纯数学|数学算法|推导|递推式|方程求解|公式主导|数学证明|\b(derivation|proof|recurrence|"
        r"symbolic|pure math\w*|mathematical algorithm|equation[- ]based|formula[- ]driven)\b", purpose))
    cycle, fan = _topology(edges.values())
    phases, incident = defaultdict(list), defaultdict(list)
    for k, edge in edges.items():
        phases[edge["phase"]].append(k)
        for n in (edge["source"], edge["target"]):
            incident[n].append(k)
    options = []

    def offer(key, cue, focus, parts, question, carrier, reason, risk):
        if math_first:
            carrier = "若推导本身是贡献，再保留决定性的公式关系。" + carrier
        row = dict(id=key, question=question, focus_node_ids=focus, carrier=carrier,
                   reason=reason, risk=risk, groups=_groups(parts, nodes, edges), references=[])
        options.append((bool(re.search(cue, purpose)) or (key == "detail" and math_first), row))

    if len(phases) > 1:
        order = [p for p in ("both", "training", "inference", "schematic") if p in phases]
        boundary = max(incident, key=lambda n: (len({edges[k]["phase"] for k in incident[n]}), n in spine))
        offer("phase_lanes", "阶段|训练|推理|phase|train|inference", [boundary],
              [(p, phases[p]) for p in order],
              "哪些依赖在指定阶段才成立？",
              "按阶段分区，共用关系集中画一次，跨区以同一节点定位。",
              "依赖的适用范围包括 " + "、".join(order) + "。",
              "并排区域容易被读成连续步骤，保留阶段名并逐边检查适用范围。")
    if cycle:
        start = edges[cycle[0]]["source"]
        loop_nodes = list(dict.fromkeys(edges[k]["source"] for k in cycle))
        offer("cycle", "循环|迭代|反馈|回写|更新|loop|iterat|feedback|recur|update", loop_nodes,
              [("arc", cycle[:-1]), ("return", cycle[-1:])],
              f"沿哪条有向关系能回到 {start}？",
              "将环内节点围绕留白布置，在回到起点处标明信号，其余输入输出接在环外。",
              f"{len(cycle)} 条阶段兼容的依赖形成闭环。",
              "闭环本身不能证明迭代次数、更新频率或因果时序。")
    if fan:
        kind, center, arms = fan
        relation = "汇入" if kind == "merge" else "分出"
        direction = "上游" if kind == "merge" else "下游"
        offer("branches", "分支|融合|汇合|共享|branch|fusion|merge|shar", [center],
              [(kind + "_" + str(i), arm) for i, arm in enumerate(arms, 1)],
              f"{center} 处{relation}的各路信号有何区别？",
              "把共用端点置于中心，各路按实际来向或去向分列，在端口旁标明信号。",
              f"{center} 有 {len(arms)} 个阶段兼容的不同{direction}端点。",
              "邻接关系不能证明同时发生、等权相加或相互独立。")
    offer("path", "总览|端到端|路径|overview|end.to.end|pipeline|pathway",
          list(dict.fromkeys([walk[0], walk[-1]])), [("spine", main["dependency_ids"])],
          f"如何沿 {main['id']} 从 {walk[0]} 到达 {walk[-1]}？",
          "连续呈现沿途对象的表示变化，逐步标出操作，侧向条件接入其作用点。",
          f"原稿路径 {main['id']} 给出 {len(main['dependency_ids'])} 步有向依赖。",
          "主路径只是阅读入口，须保留其他贡献路径和回边。")
    focus = max(incident, key=lambda n: (nodes[n]["kind"] in ("operation", "objective", "condition"),
                                         nodes[n]["critical"], n in spine, len(incident[n]), n == walk[-1]))
    detail = defaultdict(list)
    for k in incident[focus]:
        side = "in" if edges[k]["target"] == focus else "out"
        detail[side + "_" + edges[k]["phase"]].append(k)
    offer("detail", "算子|局部|细节|operator|detail|decompos", [focus], list(detail.items()),
          f"如何从相邻依赖读懂 {focus} 的作用？",
          "放大中心对象，用局部剖面对应各个端口、条件和操作，其余关系缩为定位总览。",
          f"{focus} 直接关联 {len(incident[focus])} 条依赖，可在一处对照。",
          "展开处沿用原稿标识，不能补造内部步骤、公式或样本。")
    options.sort(key=lambda pair: pair[0], reverse=True)
    candidates, seen = [], set()
    for _, row in options:
        sig = structure_key(row["focus_node_ids"], row["groups"])
        if sig in seen:
            continue
        seen.add(sig)
        candidates.append(row)
        if len(candidates) == limit:
            break
    if atlas is not None:
        _references(candidates, atlas)
    result = dict(schema_version=1, figure_id=mechanism["figure_id"], main_path_id=main["id"],
                dependencies=[{k: e[k] for k in ("id", "source", "target", "phase")} for e in edges.values()],
                required_paths=[{k: p[k] for k in ("id", "contribution_id", "phase", "node_ids", "dependency_ids")}
                                for p in paths], candidates=candidates)

    if mechanism.get("schema_version") == 1:
        from .object_exploration import attach
        attach(result,mechanism)
        if not bind_search:  # API clients may consume groups alone (explanation v1).
            for row in candidates:
                row.pop("search_sha256",None)
    return result
