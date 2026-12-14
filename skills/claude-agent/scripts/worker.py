"""Claude Code transport. All prompts travel over stdin."""
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import tempfile
import time


def schema_for(role):
    # This small schema subset also drives local validation, without dependencies.
    string = {"type": "string", "pattern": r"\S"}

    def obj(**fields):
        return dict(type="object", properties=fields, required=list(fields), additionalProperties=False)

    def array(item=string):
        return dict(type="array", items=item)

    def choices(*values):
        return dict(type="string", enum=list(values))

    fields = dict(status=choices("complete", "needs_input", "failed"), summary=string,
                  limitations=array(), questions=array())
    if role == "review":
        fields.update(verdict=choices("findings", "no_findings", "cannot_assess"),
                      coverage=array(), checks=array(),
                      findings=array(obj(severity=choices("P1", "P2", "P3"), path=string,
                                         line={"type": "integer", "minimum": 1},
                                         trigger=string, impact=string, evidence=string, suggestion=string)))
    elif role == "implement":
        fields.update(changes=array(), suggested_tests=array())
    elif role in ("draft", "critique", "final"):
        fields.update(proposal=string, tradeoffs=array(), disagreements=array(), verification=array())
    else:
        fields.update(answer=string, evidence=array())
    return obj(**fields)


def validate(value, schema):
    kind = schema["type"]
    if kind == "object" and isinstance(value, dict) and value.keys() == schema["properties"].keys():
        for key, child in schema["properties"].items():
            validate(value[key], child)
    elif kind == "array" and isinstance(value, list):
        for item in value:
            validate(item, schema["items"])
    elif kind == "string" and isinstance(value, str) and value.strip() and value in schema.get("enum", [value]):
        return
    elif kind == "integer" and type(value) is int and value >= schema["minimum"]:
        return
    else:
        raise ValueError("Malformed structured response")


def login(cwd):
    if any(v and k.upper().startswith(("ANTHROPIC_", "CLAUDE_CODE_USE_", "CLAUDE_CODE_OAUTH_TOKEN"))
           for k, v in os.environ.items()):
        raise ValueError("Remove Anthropic or Claude provider overrides before using subscription mode")
    exe = shutil.which("claude")
    if not exe or Path(exe).suffix.lower() in (".cmd", ".bat"):
        raise ValueError("Install the native Claude Code executable")
    exe = str(Path(exe).resolve())
    status = json.loads(subprocess.check_output([exe, "auth", "status"], cwd=cwd, timeout=20))
    if not (status.get("loggedIn") and status.get("authMethod") == "claude.ai"
            and status.get("apiProvider") == "firstParty"
            and status.get("subscriptionType") in ("max", "pro", "team", "enterprise")):
        raise ValueError("Expected an authenticated Claude subscription")
    return [exe]


def terminate(proc):
    if os.name == "nt":
        subprocess.run(["taskkill", "/T", "/F", "/PID", str(proc.pid)], capture_output=True)
    else:
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
    if proc.poll() is None:
        proc.kill()
    proc.wait()


def call(exe, cwd, run, role, prompt, model, timeout):
    if (run / "abort").exists():
        raise RuntimeError("Aborted")
    tools = "Read,Grep,Glob" + (",Edit,Write" if role == "implement" else "")
    schema = schema_for(role)
    args = [*exe, "-p", "--restricted", "--safe-mode", "--strict-mcp-config",
            "--disable-slash-commands", "--permission-mode", "dontAsk",
            "--tools", tools, "--allowedTools", tools, "--model", model,
            "--output-format", "json", "--json-schema", json.dumps(schema)]
    args += ["--no-session-persistence"]
    deadline = time.monotonic() + timeout
    # A full stdin pipe can block communicate() on Windows before timeout handling.
    with tempfile.TemporaryFile() as prompt_file:
        prompt_file.write(prompt.encode())
        prompt_file.seek(0)
        output, err, code = communicate(args, cwd, run, prompt_file, deadline)
    if code:
        raise RuntimeError(f"Claude exited {code}: " + (err or output).decode(errors="replace")[:400])
    try:
        return parse_response(output, role, model, schema)
    except (ValueError, RuntimeError):
        with tempfile.NamedTemporaryFile(dir=run, prefix="rejected-", suffix=".json", delete=False) as raw:
            raw.write(output)
        raise


def communicate(args, cwd, run, prompt_file, deadline):
    with subprocess.Popen(args, cwd=cwd, stdin=prompt_file, stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE, start_new_session=os.name != "nt") as proc:
        try:
            while True:
                if (run / "abort").exists():
                    raise RuntimeError("Aborted")
                if time.monotonic() >= deadline:
                    raise TimeoutError("Claude timed out")
                try:
                    output, err = proc.communicate(timeout=min(0.5, max(0, deadline - time.monotonic())))
                    return output, err, proc.returncode
                except subprocess.TimeoutExpired:
                    continue
        except BaseException:
            terminate(proc)
            raise


def parse_response(output, role, model, schema):
    envelope = json.loads(output)
    if (not isinstance(envelope, dict) or envelope.get("subtype") != "success"
            or envelope.get("is_error") is not False or envelope.get("permission_denials")):
        raise RuntimeError("Claude failed, returned an incomplete report or requested unavailable tools")
    result = envelope.get("structured_output")
    validate(result, schema)
    if role == "review" and (bool(result["findings"]) != (result["verdict"] == "findings")
                             or result["verdict"] == "cannot_assess" and result["status"] == "complete"):
        raise ValueError("Inconsistent review verdict")
    report = {"result": result, "model": model, "usage": envelope.get("usage"),
              "reported_models": list(envelope.get("modelUsage") or {}),
              "estimated_usd": envelope.get("total_cost_usd")}
    return report
