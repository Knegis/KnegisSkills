import json
import os
from pathlib import Path
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch

import run
import worker


class RunnerTests(unittest.TestCase):
    def test_routing(self):
        for role, expected in (("ask", "sonnet"), ("chat", "sonnet"), ("implement", "opus"),
                               ("draft", "opus"), ("critique", "opus"), ("final", "fable"),
                               ("review", "fable")):
            self.assertEqual(run.select_model(role, {}), expected)
            for level, model in (("simple", "sonnet"), ("standard", "opus"), ("complex", "fable")):
                self.assertEqual(run.select_model(role, {"complexity": level}), model)
        self.assertEqual(run.select_model("ask", {"complexity": "simple", "model": "fable"}), "fable")
        for invalid in ({"complexity": "unknown"}, {"model": "unknown"}):
            with self.assertRaises(ValueError):
                run.select_model("ask", invalid)

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.repo = self.root / "example"
        self.repo.mkdir()
        self.out = self.root / "claude-run-test"
        self.out.mkdir()
        self.file = self.repo / "one.txt"
        self.file.write_text("before\n")
        run.git(self.repo, "init", "-q")
        run.git(self.repo, "add", "one.txt")
        run.git(self.repo, "-c", "user.name=Test", "-c", "user.email=t@example.invalid",
                "commit", "-qm", "base")

    def execute(self, role, request):
        return run.execute(self.repo, self.out, role, request, 10, login=lambda cwd: ["fake"])

    def test_snapshot(self):
        self.file.write_text("after\n")
        (self.repo / "extra").write_text("new")
        (self.repo / "unselected").write_text("private")
        dest = self.out / "snapshot"
        manifest = run.snapshot(self.repo, dest, ["one.txt", "extra"], True, "HEAD")
        self.file.write_text("later")
        self.assertIn("untracked", manifest["extra"])
        self.assertIn("+after", (dest / "changes.diff").read_text())
        self.assertEqual((dest / "source/one.txt").read_text(), "after\n")
        self.assertFalse((dest / "source/unselected").exists())

    def test_deleted(self):
        self.file.unlink()
        dest = self.out / "snapshot"
        result = run.snapshot(self.repo, dest, ["one.txt"], True, "HEAD")
        self.assertEqual(result["one.txt"], "deleted")
        self.assertIn("-before", (dest / "changes.diff").read_text())

    def test_snapshot_drift(self):
        original = run.git
        def mutate(root, *args):
            data = original(root, *args)
            if args[0] == "diff":
                self.file.write_text("changed during capture\n")
            return data
        with patch.object(run, "git", mutate), self.assertRaisesRegex(ValueError, "drifted"):
            run.snapshot(self.repo, self.out / "snapshot", ["one.txt"], True, "HEAD")

    def test_scope(self):
        for name in ("../a", ".git/config", "/root", "C:/file", "./a", "*:data"):
            with self.assertRaises(ValueError):
                run.paths(self.repo, [name])
        with self.assertRaises(ValueError):
            self.execute("implement", {"workers": [{"task": "a", "files": ["a"]},
                                                   {"task": "b", "files": ["A"]}]})
        with self.assertRaises(ValueError):
            self.execute("implement", {"workers": [{}] * 4})

    def test_dirty_checkout(self):
        self.file.write_text("other edits")
        with self.assertRaisesRegex(ValueError, "clean"):
            self.execute("implement", {"workers": [{"task": "a", "files": ["a"]}]})

    def test_isolation(self):
        barrier = threading.Barrier(2, timeout=10)

        def fake(exe, cwd, out, role, prompt, model, timeout):
            barrier.wait()
            name = json.loads(prompt.split("\n")[-1])["files"][0]
            (cwd / name).write_text("new content\n")
            return {"result": {"status": "complete"}, "model": model}

        with patch.object(worker, "call", fake):
            results = self.execute("implement", {"workers": [
                {"task": "a", "files": ["one.txt"], "complexity": "complex"},
                {"task": "b", "files": ["two.txt"], "complexity": "simple"}]})
        self.assertEqual([r["model"] for r in results], ["fable", "sonnet"])
        for i, result in enumerate(results, 1):
            self.assertEqual(result["state"], "complete", result)
            run.git(self.repo, "apply", "--check", str(self.out / str(i) / "changes.patch"))
        self.assertEqual(run.git(self.repo, "status", "--porcelain"), b"")

    def test_scope_failure(self):
        def fake(exe, cwd, *args):
            (cwd / "other").write_text("unexpected")
            return {"result": {"status": "complete"}}

        with patch.object(worker, "call", fake):
            result = self.execute("implement", {"workers": [{"task": "edit", "files": ["one.txt"]}]})
        self.assertIn("out-of-scope", result[0]["error"])
        self.assertFalse((self.out / "1/changes.patch").exists())

    def test_provider(self):
        with patch.dict(os.environ, {"ANTHROPIC_API_KEY": "example"}):
            with self.assertRaises(ValueError):
                worker.login(self.out)

    def test_followup(self):
        with patch.object(worker, "call", return_value={"result": {"status": "complete"},
                                                       "model": "sonnet"}) as fake:
            for task in ("initial", "second", "third", "fourth", "fifth"):
                self.execute("chat", {"task": task})
            context = json.loads(fake.call_args.args[4].splitlines()[-1])["context"]
            self.assertEqual([x["task"] for x in context["history"]], ["initial", "second", "third", "fourth"])
            self.assertTrue((self.out / "chat5/status.json").exists())

    def test_agent_snapshot(self):
        self.file.write_text("local edits")
        (self.repo / ".gitignore").write_text("private.txt\n")
        (self.repo / "private.txt").write_text("ignored")
        (self.repo / "src").mkdir()
        (self.repo / "src/new.txt").write_text("untracked")
        with patch.object(worker, "call", return_value={"result": {"status": "complete"}}):
            self.execute("chat", {"task": "investigate"})
            self.file.write_text("changed")
            self.execute("chat", {"task": "follow up"})
        src = self.out / "snapshot/source"
        self.assertEqual((src / "one.txt").read_text(), "local edits")
        self.assertEqual((src / "src/new.txt").read_text(), "untracked")
        self.assertFalse((src / "private.txt").exists())
        self.assertFalse((src / ".git").exists())

    def test_agent_explicit_scope(self):
        with patch.object(worker, "call", return_value={"result": {"status": "complete"}}):
            self.execute("ask", {"task": "no files", "files": []})
        self.assertFalse((self.out / "snapshot/source/one.txt").exists())

    def test_long_history(self):
        with patch.object(worker, "call", return_value={"result": {"status": "complete", "answer": "x"*34000}}) as fake:
            for task in ("original", "second", "third"):
                self.execute("chat", {"task": task})
            context = json.loads(fake.call_args.args[4].splitlines()[-1])["context"]
            self.assertEqual(context["original"], "original")
            self.assertEqual(context["omitted_turns"], 1)
            self.assertEqual(context["history"][0]["task"], "second")

    def test_plan_order(self):
        with patch.object(worker, "call", return_value={"result": {"status": "complete"}}):
            self.execute("draft", {"task": "draft"})
            with self.assertRaises(FileNotFoundError):
                self.execute("final", {"task": "skip critique"})

    def invoke(self, script, seconds=4):
        return worker.call([sys.executable, "-c", script], self.repo, self.out, "ask",
                           "hello", "haiku", seconds)

    def test_malformed(self):
        with self.assertRaises(ValueError):
            self.invoke("print('{\"subtype\":\"success\", \"is_error\":false, \"structured_output\":{}}')")

    def test_missing_status(self):
        with self.assertRaisesRegex(RuntimeError, "incomplete"):
            self.invoke("print('{\"subtype\":\"success\"}')")

    def test_response(self):
        obj = {"subtype": "success", "is_error": False, "structured_output": {"status": "complete", "answer": "ok",
               "summary": "done", "questions": [], "limitations": [], "evidence": []}}
        script = ("import sys; assert sys.stdin.read() == 'hello'; "
                  "assert sys.argv[sys.argv.index('--tools')+1]=='Read,Grep,Glob'; "
                  f"print({json.dumps(obj)!r})")
        self.assertEqual(self.invoke(script)["result"]["answer"], "ok")

    def test_abort(self):
        timer = threading.Timer(0.1, (self.out / "abort").touch)
        timer.start()
        self.addCleanup(timer.join)
        with self.assertRaisesRegex(RuntimeError, "Aborted"):
            self.invoke("import time; time.sleep(20)")

    def test_timeout(self):
        with self.assertRaises(TimeoutError):
            self.invoke("import time; time.sleep(20)", 0.1)
