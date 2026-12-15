"""Summarize observed per-response usage from explicitly supplied local JSONL."""
from datetime import datetime
import json
import math
from pathlib import Path
import re


_COUNTERS = ("input_tokens", "cached_input_tokens", "output_tokens", "total_tokens")
_SCOPE = ("Only token_usage_record events for this root turn in the supplied files "
          "and [since, until) window. Missing threads, calls and unlogged work cannot "
          "be inferred. noncached_plus_output counts tokens without pricing or weighting.")


def _identifier(value, name):
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.:@-]*", value):
        raise ValueError(f"missing or invalid {name}")
    return value


def _timestamp(value):
    # Accept variable fractional precision and Z even on Python 3.9.
    match = isinstance(value, str) and re.fullmatch(
        r"(\d{4}-\d\d-\d\d[T ]\d\d:\d\d:\d\d)(\.\d+)?(Z|[+-]\d\d:[0-5]\d)", value)
    if match:
        try:
            base, fraction, zone = match.groups()
            return datetime.fromisoformat(base + zone.replace("Z", "+00:00")).timestamp() + float(fraction or 0)
        except (ValueError, OverflowError, OSError):
            pass
    raise ValueError("expected ISO 8601 timestamp with UTC offset")


def _counts(usage):
    for name in _COUNTERS:
        if not isinstance(usage, dict) or type(usage.get(name)) is not int or usage[name] < 0:
            raise ValueError(f"expected nonnegative integer {name}")
    inputs, cached, outputs, total = (usage[name] for name in _COUNTERS)
    if cached > inputs or total != inputs + outputs:
        raise ValueError("inconsistent token counts")
    return dict(input_tokens=inputs, cached_input_tokens=cached, uncached_input_tokens=inputs-cached,
                output_tokens=outputs, total_tokens=total, noncached_plus_output=total-cached)


def _unique_keys(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("duplicate JSON key")
    return obj


def _events(path, index):
    # Suppress filenames, JSON fragments and underlying decoder exceptions.
    try:
        source = Path(path)
        if not source.is_file():
            raise OSError
        with source.open("rb") as stream:
            for number, line in enumerate(stream, 1):
                if not line.strip():
                    continue
                location = f"input {index}, line {number}"
                try:
                    event = json.loads(line.decode("utf-8"), object_pairs_hook=_unique_keys)
                    if not isinstance(event, dict):
                        raise ValueError
                except (ValueError, RecursionError):
                    raise ValueError(f"{location}: invalid JSON object") from None
                if event.get("type") == "token_usage_record":
                    yield location, event
    except (OSError, TypeError):
        raise ValueError(f"input {index}: expected readable local JSONL file") from None


def summarize_usage(paths, root_turn_id, since=None, until=None, phase_plan=None, author_thread=None):
    """Count each observed response once. Bounds are Unix seconds, end exclusive."""
    _identifier(root_turn_id, "root_turn_id")
    for bound in (since, until):
        if bound is not None and type(bound) is not int and (type(bound) is not float or not math.isfinite(bound)):
            raise ValueError("window bounds must be finite Unix seconds")
    if since is not None and until is not None and since >= until:
        raise ValueError("since must precede until")
    paths = (paths,) if isinstance(paths, (str, Path)) else tuple(paths or ())
    if not paths:
        raise ValueError("at least one local JSONL file is required")

    if (phase_plan is None) != (author_thread is None):
        raise ValueError("Provide phase_plan and author_thread together")
    author_rows = []
    seen, threads, totals = {}, {}, {}
    duplicates = unattributed = 0
    for index, path in enumerate(paths, 1):
        for where, event in _events(path, index):
            payload = event.get("payload")
            if not isinstance(payload, dict) or not payload.get("root_turn_id"):
                unattributed += 1
                continue
            if payload["root_turn_id"] != root_turn_id:
                continue
            try:
                stamp = _timestamp(event.get("timestamp"))
                if (since is not None and stamp < since) or (until is not None and stamp >= until):
                    continue
                thread = _identifier(payload.get("thread_id"), "thread_id")
                response = _identifier(payload.get("response_id"), "response_id")
                counts = _counts(payload.get("usage"))
            except ValueError as exc:
                raise ValueError(f"{where}: {exc}") from None
            if response in seen:
                if seen[response] != (thread, counts):
                    raise ValueError(f"{where}: conflicting records for one response_id")
                duplicates += 1
                continue
            seen[response] = thread, counts
            if thread == author_thread:
                author_rows.append((stamp,counts))
            row = threads.setdefault(thread, {"responses": 0})
            row["responses"] += 1
            for name, count in counts.items():
                row[name] = row.get(name, 0) + count
                totals[name] = totals.get(name, 0) + count

    phases = {}
    if phase_plan is not None:
        if not author_rows:
            raise ValueError("No author records in this window")
        phases = dict(author_thread=author_thread,author_phases=stage_profile(author_rows,_phase_receipts(phase_plan)),
                      allocation="Response timestamps, latest begin. Canvas finish splits follow-up, including coordination.")
    return dict(**phases,status="available" if seen else "unavailable", root_turn_id=root_turn_id,
                since=since, until=until, files=len(paths), responses=len(seen), duplicates=duplicates,
                unattributed_records_in_files=unattributed, totals=totals or None,
                threads=dict(sorted(threads.items())), scope=_SCOPE)

def stage_profile(rows, receipts):
    """Aggregate one author's deduplicated model responses at receipt time, never elapsed time."""
    boundaries = []
    for event in receipts:
        if event["event"] == "begin" or (event["event"]=="finish" and event["step_id"]=="canvas"):
            stage = event["step_id"] if event["event"]=="begin" else "canvas_followup"
            boundaries.append((_timestamp(event["recorded_at"]), stage))
    boundaries.sort()
    if not boundaries:
        raise ValueError("No phase boundaries")
    stages = {}
    for stamp, counts in sorted(rows, key=lambda pair: pair[0]):
        phase = next((stage for t,stage in reversed(boundaries) if stamp>=t), "preparation")
        row = stages.setdefault(phase, dict(responses=0, first_input=counts["input_tokens"],
                                            peak_input=0, peak_uncached=0))
        row["responses"] += 1
        row["peak_input"] = max(row["peak_input"], counts["input_tokens"])
        row["peak_uncached"] = max(row["peak_uncached"], counts["uncached_input_tokens"])
        for name, count in counts.items():
            row[name] = row.get(name, 0) + count
    return stages


def _phase_receipts(plan):
    import hashlib
    path = Path(plan).resolve(strict=True)
    data = json.loads(path.read_text(encoding="utf8"),object_pairs_hook=_unique_keys)
    for step in data["steps"]:
        for attempt in [*step.get("attempt_history",[]),step]:
            for event in ("begin","finish"):
                if event not in attempt:
                    continue
                record = attempt[event]
                ref = (path.parent/record["path"]).resolve(strict=True)
                if ref.parent != (path.parent/"receipts").resolve():
                    raise ValueError("Receipt outside plan receipt directory")
                raw = ref.read_bytes()
                if hashlib.sha256(raw).hexdigest()!=record["sha256"]:
                    raise ValueError("Changed phase receipt")
                item = json.loads(raw,object_pairs_hook=_unique_keys)
                if (item["step_id"],item["task_id"],item["event"])!=(step["id"],data["task_id"],event):
                    raise ValueError("Unrelated phase receipt")
                yield item
