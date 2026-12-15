"""Isolated metadata-only session accounting tests."""
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from harness.session_usage import summarize_sessions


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


if __name__ == "__main__":
    unittest.main()
