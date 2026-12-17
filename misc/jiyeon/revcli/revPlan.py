"""Bounded RevMCP plan orchestration shared by both transports."""
import math
import re
import threading
import time

from session import failure


def revRequire(condition, message):
    if not condition:
        raise ValueError(message)


def revPointer(path):
    revRequire(isinstance(path, str) and (not path or path.startswith("/")) and not re.search(r"~(?![01])", path),
               "Expected a JSON Pointer")
    return [part.replace("~1", "/").replace("~0", "~") for part in path.split("/")[1:]]


def revGet(value, path):
    for name in revPointer(path):
        if isinstance(value, dict) and name in value:
            value = value[name]
        elif (isinstance(value, list) and re.fullmatch("0|[1-9][0-9]{0,8}", name)
              and int(name) < len(value)):
            value = value[int(name)]
        else:
            raise KeyError(path)
    return value


def revMatches(response, test):
    try:
        actual = revGet(response, test["path"])
    except KeyError:
        return test.get("exists") is False
    if "exists" in test:
        return test["exists"]
    expected = test["equals"]
    return (type(actual) is bool) == (type(expected) is bool) and actual == expected


def revDuration(value, minimum, maximum):
    revRequire(type(value) in (int, float) and minimum <= value <= maximum and math.isfinite(value),
               f"Expected seconds in [{minimum}, {maximum}]")


def revArguments(step, spec, earlier, results=None):
    """Validate the flat RevHub input schemas before and after resolving typed references."""
    args = step.get("arguments", {})
    schema = spec["inputSchema"]
    props = schema["properties"]
    revRequire(isinstance(args, dict) and set(schema["required"]) <= args.keys() <= props.keys(),
               "Missing or unexpected arguments")
    resolved = {}
    for key, value in args.items():
        if isinstance(value, dict):
            revRequire(set(value) == {"$ref"} and isinstance(value["$ref"], str), "Invalid reference")
            source, sep, path = value["$ref"].partition("#")
            revRequire(sep and source in earlier, "Reference must name an earlier step")
            revPointer(path)
            if results is None:
                continue
            value = revGet(results[source], path)
        rule = props[key]
        if rule["type"] == "string":
            revRequire(isinstance(value, str) and re.fullmatch(rule.get("pattern", ".*"), value), key)
        elif rule["type"] == "integer":
            revRequire(type(value) is int and rule["minimum"] <= value <= rule["maximum"], key)
        else:
            raise ValueError("Unknown argument type")
        resolved[key] = value
    return resolved


def revValidate(plan, actions):
    revRequire(isinstance(plan, dict) and not plan.keys() - {"name", "intent", "steps", "finally"}
               and isinstance(plan.get("steps"), list) and 1 <= len(plan["steps"]) <= 64
               and isinstance(plan.get("finally", []), list) and len(plan.get("finally", [])) <= 16,
               "Expected 1-64 steps and at most 16 cleanup steps")
    for key in ("name", "intent"):
        revRequire(isinstance(plan.get(key, ""), str), key)
    known = set()
    for step in plan["steps"] + plan.get("finally", []):
        revRequire(isinstance(step, dict) and not step.keys() - {
            "target", "action", "arguments", "id", "expect", "until", "confirm", "intent"
        }, "Invalid step")
        action = step.get("action")
        revRequire(step.get("target") == "editor" and isinstance(action, str) and action in actions,
                   "Unknown editor action")
        revRequire(type(step.get("confirm", False)) is bool and isinstance(step.get("intent", ""), str),
                   "Invalid metadata")
        revArguments(step, actions[action], known)
        if "id" in step:
            label = step["id"]
            revRequire(isinstance(label, str) and 0 < len(label) <= 64 and "#" not in label and label not in known,
                       "Invalid or duplicate step id")
            known.add(label)
        tests = step.get("expect", [])
        revRequire(isinstance(tests, list), "expect must be a list")
        if "until" in step:
            wait = step["until"]
            revRequire(isinstance(wait, dict) and actions[action].get("readOnly") is True,
                       "until requires an explicitly read-only action")
            revDuration(wait.get("timeoutSeconds", 30), .05, 180)
            revDuration(wait.get("intervalSeconds", .2), .05, 10)
            tests = tests + [{k: v for k, v in wait.items() if k not in ("timeoutSeconds", "intervalSeconds")}]
        for test in tests:
            revRequire(isinstance(test, dict) and set(test) in ({"path", "equals"}, {"path", "exists"})
                       and type(test.get("exists", True)) is bool, "Use path plus equals or exists")
            revPointer(test["path"])


def revRun(plan, catalog, invoke, cancel=None):
    """Validate every step before writes. Cleanup gets a fresh deadline and no cancellation token."""
    if not catalog.get("success"):
        return catalog
    if catalog.get("planProtocol") != 1:
        return failure("BRIDGE_UPGRADE_REQUIRED", "Build the A07 editor and reconnect.")
    actions = {spec["id"]: spec for spec in catalog["actions"] if spec["target"] == "editor"}
    try:
        revValidate(plan, actions)
    except (ValueError, TypeError, KeyError) as exc:
        return failure("INVALID_PLAN", str(exc))

    session = catalog["session"]
    version = catalog["capabilityVersion"]
    report = dict(name=plan.get("name", ""), session=session, capabilityVersion=version, steps=[], cleanup=[],
                  success=True, issues=[])
    results = {}
    stop = cancel or threading.Event()

    def execute(step, cleanup):
        action = step["action"]
        start = time.monotonic()
        until = step.get("until")
        deadline = start + (until.get("timeoutSeconds", 30) if until else 5)
        row = dict(id=step.get("id"), action=action, target="editor", polls=0)
        token = threading.Event() if cleanup else stop
        reply = {}
        try:
            args = revArguments(step, actions[action], results, results)
            if "session" in args and args["session"] != session:
                reply = failure("STALE_SESSION", "Plan arguments refer to another session.")
            else:
                while True:
                    if token.is_set():
                        reply = failure("CANCELLED", "Plan cancelled.")
                        break
                    if time.monotonic() >= deadline:
                        reply = dict(reply, success=False, issues=["ConditionTimeout"])
                        break
                    row["polls"] += 1
                    reply = invoke(dict(target="editor", action=action, arguments=args,
                                        confirm=step.get("confirm", False), intent=step.get("intent", "")),
                                   dict(session=session, version=version, deadline=deadline, polling=bool(until)))
                    if reply.get("session", session) != session or reply.get("capabilityVersion", version) != version:
                        reply = failure("SESSION_CHANGED", "Editor or catalog changed during the plan.")
                        break
                    if not reply.get("success"):
                        if until and reply.get("error") == "DEADLINE_EXCEEDED":
                            reply = dict(reply, issues=["ConditionTimeout"])
                        break
                    if token.is_set():
                        reply = dict(reply, success=False, issues=["CANCELLED"])
                        break
                    if until and time.monotonic() >= deadline:
                        reply = dict(reply, success=False, issues=["ConditionTimeout"])
                        break
                    if not until or revMatches(reply, until):
                        break
                    token.wait(min(until.get("intervalSeconds", .2), max(0, deadline - time.monotonic())))
            if reply.get("success"):
                for test in step.get("expect", []):
                    if not revMatches(reply, test):
                        reply = dict(reply, success=False, issues=["AssertionFailed"], assertion=test)
                        break
        except KeyboardInterrupt:
            reply = failure("CANCELLED", "Interrupted")
        except (KeyError, ValueError) as exc:
            reply = failure("INVALID_REFERENCE", str(exc))
        except Exception as exc:
            reply = failure("STEP_ERROR", str(exc))
        if "id" in step:
            results[step["id"]] = reply
        row.update(response=reply, seconds=round(time.monotonic() - start, 4))
        report["cleanup" if cleanup else "steps"].append(row)
        if not reply.get("success"):
            code = (reply.get("issues") or [reply.get("error", "STEP_ERROR")])[0]
            row["error"] = code
            if report["success"]:
                report.update(success=False, error=code, issues=[code], failedStep=step.get("id", action),
                              failedPhase="finally" if cleanup else "steps")
        return reply.get("success")

    try:
        for step in plan["steps"]:
            if not execute(step, False):
                break
    finally:
        for step in plan.get("finally", []):
            execute(step, True)
    report["cancelled"] = report.get("error") == "CANCELLED"
    return report
