"""Workflow Usage Session Usage regression cases."""
import json
import sys
import tempfile
import unittest
from harness.session_usage import summarize_sessions
from harness.workflow_usage import summarize_usage
from pathlib import Path

def record(response="r1", thread="main", root="root", timestamp="1970-01-01T00:00:01.25Z"):
    return dict(type="token_usage_record", timestamp=timestamp,
                payload=dict(thread_id=thread, response_id=response, root_turn_id=root,
                             prompt="PRIVATE prompt", usage=dict(input_tokens=100,
                             cached_input_tokens=70, output_tokens=17, total_tokens=117,
                             reasoning_output_tokens=8)))


class WorkflowUsageTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def log(self, name, *rows):
        path = self.root / f"PRIVATE-{name}.jsonl"
        path.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")
        return path

    def test_phase_followup_and_boundary(self):
        from harness.workflow_usage import stage_profile, _counts
        counts = _counts(dict(input_tokens=100,cached_input_tokens=80,output_tokens=2,total_tokens=102))
        stages = stage_profile([(t,counts) for t in [2,1,0,3]],[
            dict(event=event,step_id="canvas",recorded_at=f"1970-01-01T00:00:0{t}Z")
            for event,t in [("finish",2),("begin",1)]])
        self.assertEqual(stages["canvas_followup"]["responses"],2)
        self.assertEqual(stages["canvas_followup"]["peak_uncached"],20)
        self.assertEqual(stages["canvas"]["total_tokens"],102)
        self.assertEqual(stages["preparation"]["noncached_plus_output"],22)
        self.assertRaises(ValueError,stage_profile,[],[])

    def test_parallel_threads_overlapping_logs_and_root_filter(self):
        first = self.log("first", record(), record("r2"), record("r1", root="other"),
                         dict(type="event_msg", payload={"text": "PRIVATE text", "total_tokens": 555}))
        second = self.log("second", record(), record("r3", "review"))
        report = summarize_usage([first, second], "root")
        self.assertEqual(report, summarize_usage([second, first], "root"))
        self.assertEqual(report["status"], "available")
        self.assertEqual(report["files"], 2)
        self.assertEqual(report["responses"], 3)
        self.assertEqual(report["duplicates"], 1)
        self.assertEqual(report["totals"], dict(input_tokens=300, cached_input_tokens=210,
                         uncached_input_tokens=90, output_tokens=51, total_tokens=351,
                         noncached_plus_output=141))
        self.assertEqual(report["threads"]["main"]["responses"], 2)
        self.assertEqual(report["threads"]["review"]["total_tokens"], 117)
        for field, value in report["totals"].items():
            self.assertEqual(sum(row[field] for row in report["threads"].values()), value)
        self.assertNotIn("PRIVATE", json.dumps(report))
        self.assertNotIn(str(self.root), json.dumps(report))

    def test_adjacent_windows_and_offsets(self):
        path = self.log("times", record("end", timestamp="1970-01-01T08:00:02+08:00"),
                        record("start"), record("before", timestamp="1970-01-01T00:00:01.249999999Z"))
        self.assertEqual(summarize_usage(path, "root", 1.25, 2)["responses"], 1)
        self.assertEqual(summarize_usage(path, "root", until=1.25)["responses"], 1)
        self.assertEqual(summarize_usage(path, "root", since=2)["responses"], 1)

    def test_unavailable_is_distinct_from_observed_zero(self):
        zero = record()
        zero["payload"]["usage"] = dict.fromkeys(zero["payload"]["usage"], 0)
        path = self.log("zero", zero, record(root=None), dict(type="token_count", total_tokens=333))
        self.assertEqual(summarize_usage(path, "root")["totals"]["total_tokens"], 0)
        report = summarize_usage(path, "unknown")
        self.assertEqual(report["status"], "unavailable")
        self.assertEqual(report["unattributed_records_in_files"], 1)
        self.assertEqual(report["threads"], {})
        self.assertIsNone(report["totals"])
        self.assertTrue(report["scope"])

    def test_conflicting_cost_or_thread_across_files(self):
        first = self.log("first", record())
        changed = record()
        changed["payload"]["usage"]["cached_input_tokens"] -= 1
        for other in (changed, record(thread="review")):
            with self.assertRaisesRegex(ValueError, "conflicting"):
                summarize_usage([first, self.log("second", other)], "root")

    def test_incomplete_or_inconsistent_counts_fail(self):
        for field, invalid in (("cached_input_tokens", None), ("cached_input_tokens", 101),
                               ("cached_input_tokens", -1), ("input_tokens", 100.0),
                               ("total_tokens", 116), ("output_tokens", True), ("output_tokens", "17")):
            row = record("r2")
            row["payload"]["usage"][field] = invalid
            with self.subTest(field=field, invalid=invalid), self.assertRaises(ValueError):
                summarize_usage(self.log("invalid", record(), row), "root")
        for field in ("thread_id", "response_id", "usage", "cached_input_tokens"):
            row = record()
            payload = row["payload"]
            del (payload if field in payload else payload["usage"])[field]
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, "input 1, line 1"):
                summarize_usage(self.log("missing", row), "root")

    def test_reject_invalid_scope_and_timestamps(self):
        with self.assertRaises(ValueError):
            summarize_usage([], "root")
        path = self.log("scope", record())
        for start, end in ((2, 1), (True, 1), (0, float("nan")), (float("inf"), None)):
            with self.assertRaises(ValueError):
                summarize_usage([path], "root", start, end)
        with self.assertRaises(ValueError):
            summarize_usage([path], "")
        for stamp in (None, "1970-01-01T00:00:00", "1970-01-01T00:00:00+00:88", "PRIVATE"):
            with self.assertRaisesRegex(ValueError, "ISO 8601"):
                summarize_usage(self.log("time", record(timestamp=stamp)), "root")

    def test_diagnostics_and_identifiers_do_not_expose_content_or_paths(self):
        path = self.root / "PRIVATE.jsonl"
        with self.assertRaisesRegex(ValueError, "input 1") as err:
            summarize_usage([path], "root")
        self.assertNotIn("PRIVATE", str(err.exception))
        for raw in (b'{"PRIVATE":', b'{"type": "PRIVATE", "type": 1}', b'\xffPRIVATE',
                    json.dumps(record(thread="/PRIVATE/path")).encode()):
            path.write_bytes(raw)
            with self.assertRaisesRegex(ValueError, "input 1, line 1") as err:
                summarize_usage([path], "root")
            self.assertNotIn("PRIVATE", str(err.exception))


# Session usage
def event(kind, t, **payload):
    return dict(type=kind, timestamp=f"1970-01-01T00:00:{t:02d}Z", payload=payload)


def boundary(tag, t, turn="t", root="run"):
    return event("event_msg", t, type=tag, turn_id=turn, root_turn_id=root,
                 last_agent_message="PRIVATE")


def counts(n):
    return dict(input_tokens=n, cached_input_tokens=n//2,
                output_tokens=n//2, total_tokens=n+n//2)


def response(thread, t=2, n=10, total=10, turn="t", root="run"):
    return event("token_usage_record", t, thread_id=thread, turn_id=turn, root_turn_id=root,
                 response_id=f"PRIVATE-{thread}-{t}", usage=counts(n),
                 turn_token_usage=counts(total), prompt="PRIVATE")


def closed(thread, turn="t", root="run"):
    return [boundary("task_started", 1, turn, root), response(thread, turn=turn, root=root),
            boundary("task_complete", 5, turn, root)]


class SessionUsageTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)

    def log(self, sid, items, parent=None, role=None, nested=False):
        meta = dict(id=sid, base_instructions="PRIVATE")
        lineage = dict(parent_thread_id=parent, agent_path=role)
        if nested:
            meta["source"] = {"subagent": {"thread_spawn": lineage}}
        else:
            meta.update(lineage)
        path = self.base / "PRIVATE" / f"{sid}.jsonl"
        path.parent.mkdir(exist_ok=True)
        path.write_text("".join(json.dumps(obj) + "\n" for obj in
                                [event("session_meta", 0, **meta), *items]), encoding="utf8")
        return path

    def report(self, sid="main", until=9):
        result = summarize_sessions(self.base, sid, "run", until)
        self.assertNotIn("PRIVATE", json.dumps(result))
        return result

    def test_cli_end_boundary_without_root(self):
        events=closed("main")
        del events[-1]["payload"]["root_turn_id"]
        self.log("main",events)
        self.assertEqual(self.report()["status"],"complete")
        events[-1]["payload"]["turn_id"]="other"
        self.log("main",events)
        self.assertNotEqual(self.report()["status"],"complete")
        events=closed("main")
        del events[1]["payload"]["root_turn_id"]
        self.log("main",events)
        self.assertEqual(self.report()["responses"],0)

    def test_nested_and_isolated_branch(self):
        self.log("main", closed("main"))
        self.log("author", closed("author"), "main", "/root/author")
        self.log("review", closed("review"), "author", "/root/author/read", True)
        self.log("read", closed("read"), "main", "/root/read")
        self.log("other", closed("other", root="other"), "main", "/root/irrelevant")
        self.log("detached", closed("detached"))
        full = self.report()
        self.assertEqual((full["status"], full["direct_agents"], full["responses"]),
                         ("complete", 2, 4))
        self.assertEqual(set(full["roles"]), {"/root", "/root/read", "/root/author",
                                             "/root/author/read"})
        self.assertEqual(full["execution"]["input_tokens"], 30)
        sub = self.report("author")
        self.assertEqual(sub["all_logged"]["noncached_plus_output"], 20)
        self.assertEqual(sub["observer"]["responses"], 1)
        self.assertEqual(sub["execution"]["responses"], 1)
        self.assertEqual(sub["responses"], 2)

    def test_reused_role_and_private_invalid_event(self):
        self.log("main", closed("main"))
        self.log("first", closed("first"), "main", "/root/read")
        bad = response("second", t=3)
        bad["payload"]["usage"]["cached_input_tokens"] = "PRIVATE"
        self.log("second", [*closed("second"), bad], "main", "/root/read")
        result = self.report()
        self.assertEqual(result["status"], "partial")
        self.assertEqual(result["roles"]["/root/read"]["responses"], 2)
        self.assertEqual(result["threads"]["first"]["responses"], 1)
        self.assertEqual(result["threads"]["second"]["parent_thread_id"], "main")
        self.assertEqual(result["threads"]["first"]["peak_uncached_input_tokens"], 5)

    def test_duplicate_rollout_and_followup(self):
        path = self.log("main", [
            boundary("task_started", 1), response("main"), response("main", 3, 30, 40),
            boundary("task_complete", 4), boundary("task_started", 5, "followup"),
            response("main", 6, turn="followup"), boundary("task_complete", 7, "followup")])
        (self.base / "copy.jsonl").write_bytes(path.read_bytes())
        report = self.report()
        self.assertEqual((report["duplicates"], report["responses"]), (3, 3))
        self.assertEqual(report["status"], "complete")
        self.assertEqual([t["ordinal"] for t in report["turns"]], [1, 2])
        self.assertEqual(report["all_logged"]["peak_input_tokens"], 30)
        self.assertEqual(report["observer"]["first_input_tokens"], 10)
        self.assertEqual(report["observer"]["total_tokens"], 75)
        self.assertEqual(report["all_logged"]["cached_input_tokens"], 25)
        self.assertEqual(report["observer"]["output_tokens"], 25)

    def test_cutoff_open_abort_missing(self):
        self.log("main", closed("main"))
        self.log("author", closed("author")[:2] + [boundary("turn_aborted", 4)],
                 "main", "/root/a")
        result = self.report(until="1970-01-01T00:00:04Z")
        self.assertEqual((result["active"], result["aborted"]), (["/root", "/root/a"], []))
        self.assertEqual((result["status"], result["gaps"]), ("partial", []))
        self.assertEqual(self.report()["aborted"], ["/root/a"])
        self.assertEqual(self.report()["status"], "partial")
        self.assertEqual(self.report(until=2)["status"], "unavailable")
        self.assertEqual(self.report("missing")["status"], "unavailable")
        self.assertRaises(ValueError, self.report, until="2025-01-01")

    def test_missing_or_conflicting_response(self):
        # A final sum alone would miss the inconsistent intermediate cumulative.
        self.log("main", [
            boundary("task_started", 1), response("main", total=20), response("main", 3, 10, 20),
            response("main", 3, 16, 26), response("wrong", 4), boundary("task_complete", 5)])
        self.log("child", [boundary("task_started", 1), boundary("task_complete", 5)],
                 "main", "/root/child")
        result = self.report()
        self.assertEqual((result["responses"], result["status"]), (2, "partial"))
        self.assertIn("/root: conflicting response", result["gaps"])
        self.assertIn("/root: wrong thread", result["gaps"])
        self.assertIn("/root: turn cumulative mismatch", result["gaps"])
        self.assertIn("/root/child: no recorded responses", result["gaps"])
        self.assertFalse(result["turns"][0]["cumulative_verified"])

    def test_capacity_refusal_is_a_measured_non_spawn(self):
        base = closed("main")
        def insert(detail):
            self.log("main", base[:2]+[
                event("response_item", 3, type="function_call", name="spawn_agent",
                      namespace="collaboration", arguments="PRIVATE", call_id="id"),
                event("response_item", 4, type="function_call_output", call_id="id",
                      output=detail),base[-1]])
            return self.report()
        report=insert("collab spawn failed: agent thread limit reached")
        self.assertEqual((report["rejected_spawns"],report["responses"],report["status"]), (1,1,"complete"))
        self.assertEqual(report["direct_agents"],0)
        self.assertEqual(report["observer"]["total_tokens"],15)
        self.assertIn("/root: unresolved spawn",self.report(until=4)["gaps"])
        self.assertEqual(insert("unknown response")["status"], "partial")

    def test_missing_spawn_and_no_cumulative(self):
        usage = response("main")
        del usage["payload"]["turn_token_usage"]
        self.log("main", [
            boundary("task_started", 1), usage,
            event("response_item", 3, type="function_call", name="spawn_agent",
                  namespace="collaboration", arguments="PRIVATE", call_id="id"),
            event("response_item", 4, type="function_call_output", call_id="id",
                  output=json.dumps(dict(task_name="/root/missing", message="PRIVATE"))),
            boundary("task_complete", 5)])
        self.assertIn("/root: unresolved spawn", self.report(until=4)["gaps"])
        result = self.report()
        self.assertEqual((result["responses"], result["status"]), (1, "partial"))
        self.assertIn("/root: missing turn cumulative", result["gaps"])
        self.assertIn("missing spawned session: /root/missing", result["gaps"])
