"""Opt-in subscription smoke test. Sends only synthetic tasks and files."""
from pathlib import Path
import tempfile
import subprocess
import sys
import json


def smoke(agent_only=False):
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        repo = root / "example"
        repo.mkdir()

        def git(*args):
            subprocess.run(["git", *args], cwd=repo, check=True)

        def invoke(role, request, previous=None):
            cmd = [sys.executable, "-B", str(Path(__file__).with_name("run.py").resolve()), role]
            if previous:
                cmd.extend(["--run", str(previous)])
            else:
                runs = set(root.glob("claude-run-*"))
            import os
            proc = subprocess.run(cmd, cwd=repo, input=json.dumps(request), text=True,
                                  env=dict(os.environ, TMP=str(root), TEMP=str(root), TMPDIR=str(root)),
                                  stdout=subprocess.PIPE)
            if proc.returncode:
                raise RuntimeError(proc.stdout)
            print(role, "passed", flush=True)
            return previous or (set(root.glob("claude-run-*")) - runs).pop(), json.loads(proc.stdout)

        def job(task, *files):
            return dict(task=task, files=list(files), complexity="simple")

        git("init", "-q")
        (repo / "add.py").write_text("def add(a,b): return a+b\n")
        git("add", "add.py")
        git("-c", "user.name=Test", "-c", "user.email=test@example.invalid", "commit", "-qm", "base")
        if agent_only:
            (repo / "nested").mkdir()
            (repo / "nested" / "color.txt").write_text("cobalt47")
            chat, output = invoke("chat", {"task": "Find the color code in the repository. Return it verbatim."})
            assert "cobalt47" in output[0]["result"]["answer"].lower()
            invoke("chat", {"task": "What function is defined in the Python source?"}, chat)
            invoke("chat", {"task": "What would that function return for 3 and 4?"}, chat)
            _, output = invoke("chat", {"task": "Repeat the original color code verbatim."}, chat)
            assert "cobalt47" in output[0]["result"]["answer"].lower()
            return
        (repo / "add.py").write_text("def add(a,b): return a-b\n")
        _, output = invoke("review", job("add must sum its arguments. Review changes.diff and source/add.py.", "add.py"))
        assert output[0]["result"]["findings"]
        (repo / "add.py").write_text("def add(a,b): return a+b\n")
        chat, _ = invoke("chat", job("Remember cobalt47 and acknowledge."))
        _, output = invoke("chat", job("Repeat the word and number I asked you to remember."), chat)
        assert "cobalt47" in output[0]["result"]["answer"].lower()
        plan, _ = invoke("draft", job("Plan a test for addition. Be brief.", "add.py"))
        invoke("critique", job("My plan is to test 1+1. Compare briefly."), plan)
        invoke("final", job("Synthesis: test 1+1 and -1+1. Review briefly."), plan)
        result, _ = invoke("implement", {"workers": [
            job("Create note.txt containing only hello", "note.txt"),
            job("Add a docstring to add.py", "add.py")]})
        for i in ("1", "2"):
            git("apply", "--check", str(result / i / "changes.patch"))
        assert not (repo / "note.txt").exists()
        assert "docstring" not in (repo / "add.py").read_text()


if __name__ == "__main__" and sys.argv[1:] in (["--live"], ["--live", "--agent-only"]):
    smoke("--agent-only" in sys.argv)
