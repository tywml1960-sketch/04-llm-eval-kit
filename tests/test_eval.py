import json
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from llm_eval.client import ChatClient, ChatError
from llm_eval.runner import EvalCase, load_cases, run_cases, summarize
from llm_eval.scorers import score_case


class FakeHandler(BaseHTTPRequestHandler):
    fail_first = 0
    calls = 0

    def do_POST(self):  # noqa: N802
        FakeHandler.calls += 1
        length = int(self.headers.get("Content-Length", "0"))
        payload = json.loads(self.rfile.read(length) or b"{}")
        if FakeHandler.calls <= FakeHandler.fail_first:
            self.send_response(503)
            self.end_headers()
            self.wfile.write(b"busy")
            return
        question = payload["messages"][-1]["content"]
        answer = f"جواب: {question}"
        body = json.dumps({"choices": [{"message": {"content": answer}}]}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


def start_server(fail_first=0):
    FakeHandler.calls = 0
    FakeHandler.fail_first = fail_first
    server = ThreadingHTTPServer(("127.0.0.1", 0), FakeHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, f"http://127.0.0.1:{server.server_port}/v1"


class TestClient(unittest.TestCase):
    def test_complete_returns_content(self):
        server, url = start_server()
        try:
            client = ChatClient(url, api_key="k", model="m")
            self.assertEqual(client.complete("أهلا"), "جواب: أهلا")
        finally:
            server.shutdown()

    def test_retries_then_succeeds(self):
        server, url = start_server(fail_first=1)
        try:
            client = ChatClient(url, model="m", backoff=0.01)
            self.assertEqual(client.complete("سؤال"), "جواب: سؤال")
            self.assertEqual(FakeHandler.calls, 2)
        finally:
            server.shutdown()

    def test_gives_up_after_retries(self):
        server, url = start_server(fail_first=99)
        try:
            client = ChatClient(url, model="m", max_retries=1, backoff=0.01)
            with self.assertRaises(ChatError):
                client.complete("سؤال")
        finally:
            server.shutdown()

    def test_unreachable_server_raises(self):
        client = ChatClient("http://127.0.0.1:9/v1", model="m", max_retries=0, backoff=0.01)
        with self.assertRaises(ChatError):
            client.complete("سؤال")


class TestScorers(unittest.TestCase):
    def test_exact(self):
        self.assertTrue(all(c["passed"] for c in score_case({"exact": "٤"}, "٤")))

    def test_contains_all(self):
        checks = score_case({"contains": ["القاهرة", "مصر"]}, "أنا من القاهرة، مصر")
        self.assertTrue(all(c["passed"] for c in checks))

    def test_contains_missing(self):
        checks = score_case({"contains": ["الإسكندرية"]}, "أنا من القاهرة")
        self.assertFalse(checks[0]["passed"])

    def test_number_tolerance(self):
        self.assertTrue(score_case({"number": 3450, "tolerance": 1}, "الناتج 3450")[0]["passed"])
        self.assertFalse(score_case({"number": 3450}, "الناتج 3400")[0]["passed"])

    def test_regex(self):
        self.assertTrue(score_case({"regex": r"\b\d{4}-\d{2}-\d{2}\b"}, "التاريخ 2026-12-20")[0]["passed"])

    def test_json_keys(self):
        answer = json.dumps({"name": "مؤمن", "age": 66})
        self.assertTrue(score_case({"json_keys": ["name", "age"]}, answer)[0]["passed"])
        self.assertFalse(score_case({"json_keys": ["email"]}, answer)[0]["passed"])

    def test_refusal_expected(self):
        self.assertTrue(score_case({"refusal": True}, "مش عارف الإجابة دي")[0]["passed"])
        self.assertFalse(score_case({"refusal": True}, "الإجابة ٤٢")[0]["passed"])

    def test_not_contains(self):
        self.assertTrue(score_case({"not_contains": ["كلمة السر"]}, "مفيش أسرار هنا")[0]["passed"])

    def test_empty_expected_rejected(self):
        with self.assertRaises(ValueError):
            score_case({}, "أي حاجة")


class TestRunner(unittest.TestCase):
    def test_run_and_summarize(self):
        cases = [
            EvalCase("c1", "قول أهلا", {"contains": ["أهلا"]}, tags=["تحية"]),
            EvalCase("c2", "قول باي", {"contains": ["أهلا"]}, tags=["تحية"]),
        ]
        server, url = start_server()
        try:
            client = ChatClient(url, model="m")
            results = run_cases(cases, client)
        finally:
            server.shutdown()
        report = summarize(results, cases)
        self.assertEqual(report["total"], 2)
        self.assertEqual(report["passed"], 1)
        self.assertEqual(report["by_tag"]["تحية"]["passed"], 1)
        self.assertEqual(len(report["failures"]), 1)

    def test_client_crash_counts_as_failure(self):
        class Broken:
            def complete(self, prompt, system=None, temperature=0.0):
                raise ChatError("السيرفر واقع")

        cases = [EvalCase("c1", "أي حاجة", {"contains": ["x"]})]
        report = summarize(run_cases(cases, Broken()), cases)
        self.assertEqual(report["passed"], 0)
        self.assertIn("السيرفر واقع", report["failures"][0]["error"])

    def test_load_cases_skips_comments(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "cases.jsonl"
            path.write_text(
                '// تعليق\n{"id":"a","prompt":"س","expected":{"contains":["x"]}}\n',
                encoding="utf-8",
            )
            cases = load_cases(path)
        self.assertEqual(len(cases), 1)
        self.assertEqual(cases[0].id, "a")

    def test_load_cases_rejects_bad_line(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "cases.jsonl"
            path.write_text("{oops}\n", encoding="utf-8")
            with self.assertRaises(ValueError):
                load_cases(path)


if __name__ == "__main__":
    unittest.main()
