"""Read local Codex session metadata for one explicit root turn and thread subtree.

Lineage comes from session_meta, membership from root_turn_id. A clock bound
only truncates the snapshot. Never export session paths, transcripts, tool
arguments, responses, or free-form errors from the logs.
"""
from collections import defaultdict
from datetime import datetime, timezone
import json
import math
from pathlib import Path
import re

from harness.workflow_usage import _COUNTERS, _counts, _identifier, _timestamp, _unique_keys


def _utc(seconds):
    return datetime.fromtimestamp(seconds, timezone.utc).isoformat()


def _role(value):
    if isinstance(value, str) and re.fullmatch(r"/[\w.@:-]+(?:/[\w.@:-]+)*", value):
        return value
    return None


def _header(path):
    with path.open("rb") as stream:
        event = json.loads(stream.readline(), object_pairs_hook=_unique_keys)
    if event.get("type") != "session_meta":
        raise ValueError
    p = event["payload"]
    source = p.get("source")
    spawn = source.get("subagent", {}) if isinstance(source, dict) else {}
    spawn = spawn.get("thread_spawn", {}) if isinstance(spawn, dict) else {}
    spawn = spawn if isinstance(spawn, dict) else {}
    parents = {_identifier(v, "parent") for v in (p.get("parent_thread_id"),
               spawn.get("parent_thread_id")) if v is not None}
    if len(parents) > 1:
        raise ValueError
    name = _role(p.get("agent_path")) or _role(spawn.get("agent_path"))
    return _identifier(p.get("id"), "thread"), next(iter(parents), None), name


def _sessions(directory, root, gaps):
    # Look only at headers outside the chosen subtree. A session may have
    # overlapping rollout files after a resume or archival copy.
    headers, children = defaultdict(list), defaultdict(set)
    for path in sorted(directory.rglob("*.jsonl")):
        if path.is_symlink() or not path.is_file():
            continue
        try:
            sid, parent, name = _header(path)
        except (ValueError, AttributeError, KeyError, OSError, TypeError, RecursionError):
            continue
        headers[sid].append((parent, name, path))
        children[parent].add(sid)
    queue, visited = [root], set()
    for sid in queue:
        if sid in visited:
            gaps.add("cyclic parent relation")
            continue
        visited.add(sid)
        if not headers[sid]:
            gaps.add("no root session")
            continue
        parent, name, _ = headers[sid][0]
        if any((p, n) != (parent, name) for p, n, _ in headers[sid]):
            gaps.add("conflicting session metadata")
            continue
        role = name or ("/root" if sid == root else "/thread/" + sid)
        yield sid, parent, role, [path for _, _, path in headers[sid]]
        queue.extend(sorted(children[sid]))


def _read(path, sid, root_turn, cutoff, rows, expected, errors, refused):
    """Keep only boundaries, numeric response data and child identities."""
    active = False
    active_id = None
    pending = set()
    needle = root_turn.encode("ascii")
    with path.open("rb") as stream:
        for raw in stream:
            # Skip large transcript items and other turns before deserialization.
            if needle not in raw and not active and not pending:
                continue
            try:
                event = json.loads(raw, object_pairs_hook=_unique_keys)
                kind, p = event.get("type"), event.get("payload")
                if not isinstance(p, dict):
                    continue
                tag = p.get("type")
                if kind == "response_item":
                    if not active and not pending:
                        continue
                    if tag == "function_call" and active and p.get("namespace") == "collaboration" and p.get("name") == "spawn_agent":
                        if _timestamp(event.get("timestamp")) < cutoff:
                            pending.add(_identifier(p.get("call_id"), "call"))
                    elif tag == "function_call_output" and p.get("call_id") in pending:
                        if _timestamp(event.get("timestamp")) < cutoff:
                            # A rejected dispatch never created a child. Preserve the
                            # parent response and report the failed attempt separately.
                            if p.get("output") == "collab spawn failed: agent thread limit reached":
                                refused.add((sid, p["call_id"]))
                                pending.remove(p["call_id"])
                                continue
                            result = json.loads(p["output"])
                            name = _role(result.get("task_name"))
                            if name:
                                expected.add(name)
                                pending.remove(p["call_id"])
                    continue
                if kind == "event_msg" and tag == "task_started":
                    active = p.get("root_turn_id") == root_turn
                    active_id = p.get("turn_id") if active else None
                if kind == "event_msg" and tag in ("task_complete", "turn_aborted"):
                    # Some CLI versions omit the root only at completion. Bind this
                    # boundary to the exact open turn in this file, never to a token row.
                    if active and active_id and p.get("turn_id")==active_id and p.get("root_turn_id") is None:
                        p = dict(p, root_turn_id=root_turn)
                    if p.get("turn_id")==active_id:
                        active = False
                        active_id = None
                if kind != "token_usage_record" and not (
                    kind == "event_msg" and tag in ("task_started", "task_complete", "turn_aborted")
                ):
                    continue
                if p.get("root_turn_id") != root_turn:
                    if active and not p.get("root_turn_id"):
                        errors.add("missing root turn")
                    continue
                stamp = _timestamp(event.get("timestamp"))
                if stamp >= cutoff:
                    continue
                turn = _identifier(p.get("turn_id"), "turn")
                bucket = rows[turn]
                if kind == "event_msg":
                    if tag in bucket and stamp != bucket[tag]:
                        errors.add("conflicting boundary")
                    bucket[tag] = stamp
                    continue
                if p.get("thread_id") != sid:
                    errors.add("wrong thread")
                    continue
                response = _identifier(p.get("response_id"), "response")
                counts = _counts(p.get("usage"))
                try:
                    cumulative = _counts(p.get("turn_token_usage"))
                except ValueError:
                    cumulative = None
                bucket.setdefault("records", []).append((stamp, response, counts, cumulative))
            except (ValueError, AttributeError, KeyError, TypeError, RecursionError):
                errors.add("invalid event")
    if pending:
        errors.add("unresolved spawn")


_PEAKS = ("input_tokens", "uncached_input_tokens", "output_tokens")


def _total(rows):
    ordered = sorted((r for r in rows if r["responses"]), key=lambda r: r["first"])
    counts = _counts({key: sum(row[key] for row in ordered) for key in _COUNTERS})
    return dict(**counts, responses=sum(r["responses"] for r in ordered),
                first_input_tokens=ordered[0]["first_input_tokens"] if ordered else None,
                **{"peak_" + k: max((r["peak_" + k] for r in ordered), default=None)
                   for k in _PEAKS})


def _turn(sid, role, turn, bucket, seen, errors):
    result = dict(thread_id=sid, role=role, turn_id=turn, responses=0, duplicates=0,
                  first_input_tokens=None, cumulative_verified=True,
                  **{"peak_" + k: None for k in _PEAKS})
    totals = dict.fromkeys(_COUNTERS, 0)
    records = bucket.pop("records", [])
    for stamp, response, counts, cumulative in sorted(records, key=lambda rec: rec[0]):
        identity = sid, turn, counts, cumulative
        if response in seen:
            if identity != seen[response]:
                errors.add("conflicting response")
                result["cumulative_verified"] = False
            else:
                result["duplicates"] += 1
            continue
        seen[response] = identity
        for key in totals:
            totals[key] += counts[key]
        if cumulative != _counts(totals):
            result["cumulative_verified"] = False
            errors.add("turn cumulative mismatch" if cumulative else "missing turn cumulative")
        if not result["responses"]:
            result.update(first=_utc(stamp), first_input_tokens=counts["input_tokens"])
        result["responses"] += 1
        result["last"] = _utc(stamp)
        for key in _PEAKS:
            result["peak_" + key] = max(result["peak_" + key] or 0, counts[key])
    if not result["responses"]:
        result["cumulative_verified"] = False
        errors.add("no recorded responses")
    if "task_started" not in bucket:
        errors.add("missing start")
    if "task_complete" in bucket and "turn_aborted" in bucket:
        errors.add("conflicting end")
    if records and (bucket.get("task_started", -math.inf) > min(r[0] for r in records) or
                    bucket.get("task_complete", bucket.get("turn_aborted", math.inf)) < max(r[0] for r in records)):
        errors.add("response outside turn")
    result.update({key: _utc(stamp) for key, stamp in bucket.items()})
    result.update(_counts(totals))
    return result


def summarize_sessions(sessions_dir, root_thread_id, root_turn_id, until=None):
    """Meter a root thread (or isolated branch) and its descendants.

    until is an exclusive ISO 8601 timestamp with zone or Unix seconds.
    Complete means observed records reconcile and observed turns are closed.
    Missing files without any observable spawn trace cannot be inferred.
    """
    _identifier(root_thread_id, "root_thread_id")
    _identifier(root_turn_id, "root_turn_id")
    directory = Path(sessions_dir).expanduser()
    if not directory.is_dir():
        raise ValueError("expected local sessions directory")
    if until is None:
        until = datetime.now(timezone.utc).timestamp()
    if isinstance(until, str):
        until = _timestamp(until)
    try:
        if type(until) not in (float, int) or not math.isfinite(until):
            raise ValueError
        snapshot = _utc(until)
    except (ValueError, OSError, OverflowError):
        raise ValueError("invalid snapshot cutoff") from None

    refused = set()
    turns, gaps, seen, parents, spawns = [], set(), {}, {}, set()
    for sid, parent, role, paths in _sessions(directory, root_thread_id, gaps):
        rows, expected, errors = defaultdict(dict), set(), set()
        for path in paths:
            try:
                _read(path, sid, root_turn_id, until, rows, expected, errors, refused)
            except OSError:
                gaps.add("unreadable session")
        if not rows and not errors and not expected and sid != root_thread_id:
            continue
        if not rows:
            errors.add("no matching turn")
        parents[sid] = parent
        spawns.update((sid, name) for name in expected)
        local = [_turn(sid, role, turn, bucket, seen, errors) for turn, bucket in rows.items()]
        local.sort(key=lambda row: row.get("task_started", row.get("first", "")))
        for ordinal, row in enumerate(local, 1):
            turns.append(dict(row, ordinal=ordinal))
        gaps.update(f"{role}: {error}" for error in errors)

    for sid, parent in parents.items():
        if sid != root_thread_id and parent not in parents:
            gaps.add("missing parent turn")
    observed = {(parents[row["thread_id"]], row["role"]) for row in turns}
    gaps.update(f"missing spawned session: {role}" for _, role in spawns - observed)
    turns.sort(key=lambda row: row.get("task_started", row.get("first", "")))
    by_role, by_thread = defaultdict(list), defaultdict(list)
    active, aborted = set(), set()
    for row in turns:
        by_role[row["role"]].append(row)
        by_thread[row["thread_id"]].append(row)
        if "turn_aborted" in row:
            aborted.add(row["role"])
        elif "task_complete" not in row:
            active.add(row["role"])
    total = _total(turns)
    status = "partial" if gaps or active or aborted else "complete"
    if not total["responses"]:
        status = "unavailable"
    return dict(status=status, snapshot=snapshot, root_thread_id=root_thread_id,
                root_turn_id=root_turn_id, turns=turns, responses=total["responses"],
                duplicates=sum(r["duplicates"] for r in turns), gaps=sorted(gaps),
                rejected_spawns=len(refused),
                direct_agents=sum(parent == root_thread_id for parent in parents.values()),
                active=sorted(active), aborted=sorted(aborted),
                threads={sid: dict(role=items[0]["role"],
                                   parent_thread_id=parents[sid] if sid != root_thread_id else None,
                                   **_total(items)) for sid, items in by_thread.items()},
                roles={name: _total(items) for name, items in by_role.items()},
                observer=_total(r for r in turns if r["thread_id"] == root_thread_id),
                execution=_total(r for r in turns if r["thread_id"] != root_thread_id),
                all_logged=total,
                scope="Recorded responses only, before the cutoff. Observer is the selected "
                      "thread, execution is all descendants. No pricing or estimate of unlogged work.")
