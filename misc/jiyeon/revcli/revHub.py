"""Shared RevCLI/RevMCP adapter. The live editor is the only source of action specs."""
import argparse
import json
from pathlib import Path

import session


def revInvoke(project, editor, name, params, *, guard=None, cancel=None):
    if name == "rev_run":
        from revPlan import revRun

        if not isinstance(params, dict) or set(params) != {"plan"}:
            return session.failure("INVALID_PLAN", "Expected a plan object.")
        catalog = revInvoke(project, editor, "rev_discover", {"full": True})
        return revRun(params["plan"], catalog,
                      lambda call, context: revInvoke(project, editor, "rev_call", call, guard=context), cancel)
    if name not in ("rev_discover", "rev_call") or not isinstance(params, dict):
        return session.failure("INVALID_ARGUMENTS", "Invalid tool or parameters.")
    if name == "rev_discover":
        query, offset = params.get("query", ""), params.get("offset", 0)
        limit = params.get("limit", 500 if params.get("full") else 20)
        if (params.keys() - {"target", "query", "offset", "limit", "full"}
                or not isinstance(query, str) or len(query) > 128
                or type(offset) is not int or offset < 0 or type(limit) is not int or not 1 <= limit <= 500):
            return session.failure("INVALID_ARGUMENTS", "Check the discovery filter and pagination.")
    else:
        if (params.keys() - {"action", "arguments", "target", "full", "intent", "confirm"}
                or not isinstance(params.get("action"), str) or not params["action"]
                or not isinstance(params.get("arguments", {}), dict)
                or not isinstance(params.get("intent", ""), str)
                or type(params.get("confirm", False)) is not bool):
            return session.failure("INVALID_ARGUMENTS", "Expected target, action and an argument object.")
    if params.get("target", "editor" if name == "rev_discover" else None) != "editor":
        return session.failure("UNSUPPORTED_TARGET", "Only the editor target is registered.")
    if type(params.get("full", False)) is not bool:
        return session.failure("INVALID_ARGUMENTS", "full must be boolean.")
    args = argparse.Namespace(project=Path(project), editor=Path(editor), command=name, params=params, plan=guard)
    try:
        result = session.connect(args, {"project": str(project)})
    except (ImportError, OSError, ValueError, TypeError, KeyError) as exc:
        return session.failure("SESSION_UNAVAILABLE", str(exc))
    if not result.get("capabilityVersion") and result.get("bridgeReady"):
        return session.failure("BRIDGE_UPGRADE_REQUIRED", "Build the A05 editor and reconnect.")
    if not result.get("success"):
        return result

    # Do not send an unrelated build log to the MCP client on every discovery.
    if name == "rev_discover":
        result.pop("lastLaunchBuild", None)
        matches = [s for s in result["actions"]
                   if query.casefold() in (s["id"] + " " + s["description"]).casefold()]
        result.update(actions=matches[offset:offset + limit], actionTotal=len(matches), commandTotal=0,
                      offset=offset, limit=limit)
    return result
