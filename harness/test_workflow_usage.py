"""Usage accounting on isolated synthetic logs only."""
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from harness.workflow_usage import summarize_usage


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


if __name__ == "__main__":
    unittest.main()
