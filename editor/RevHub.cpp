/**************************************************************************/
/*  RevHub.cpp                                                            */
/**************************************************************************/
/*                         This file is part of:                          */
/*                             GODOT ENGINE                               */
/*                        https://godotengine.org                         */
/**************************************************************************/
/* Copyright (c) 2014-present Godot Engine contributors (see AUTHORS.md). */
/* Copyright (c) 2007-2014 Juan Linietsky, Ariel Manzur.                  */
/*                                                                        */
/* Permission is hereby granted, free of charge, to any person obtaining  */
/* a copy of this software and associated documentation files (the        */
/* "Software"), to deal in the Software without restriction, including    */
/* without limitation the rights to use, copy, modify, merge, publish,    */
/* distribute, sublicense, and/or sell copies of the Software, and to     */
/* permit persons to whom the Software is furnished to do so, subject to  */
/* the following conditions:                                              */
/*                                                                        */
/* The above copyright notice and this permission notice shall be         */
/* included in all copies or substantial portions of the Software.        */
/*                                                                        */
/* THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND,        */
/* EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF     */
/* MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. */
/* IN NO EVENT SHALL THE AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY   */
/* CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION OF CONTRACT,   */
/* TORT OR OTHERWISE, ARISING FROM, OUT OF OR IN CONNECTION WITH THE      */
/* SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE.                 */
/**************************************************************************/

#include "RevHub.h"

#include "core/io/json.h"
#include "core/math/math_funcs.h"

// The editor owns both the contract and its execution. No scene or player singleton.
namespace {
enum class RevOperation { Status, Mark, Receipt, Compile, Compilation, Console, Identity };

struct RevAction {
	const char *name;
	RevOperation operation;
	const char *description;
};

constexpr RevAction RevActions[] = {
	{ "editor.compilation", RevOperation::Compilation, "Latest build state and bounded C# diagnostics." },
	{ "editor.console", RevOperation::Console, "Recent editor and build log tails." },
	{ "rev.runtime.identity", RevOperation::Identity, "Verified CoreCLR and hostfxr identity for this process." },
	{ "editor.recompile", RevOperation::Compile, "Build the trusted project asynchronously. Poll editor.compilation." },
	{ "editor.status", RevOperation::Status, "Read the native editor frame and current session revision." },
	{ "rev.session.mark", RevOperation::Mark, "Advance the session-only revision once. No game files are written." },
	{ "rev.request.status", RevOperation::Receipt, "Look up a previously submitted session mark." },
};

Dictionary RevDescribe(const RevAction &action) {
	Dictionary spec;
	spec["id"] = action.name;
	spec["description"] = action.description;
	spec["target"] = "editor";
	const bool write = action.operation == RevOperation::Mark || action.operation == RevOperation::Compile;
	spec["readOnly"] = !write;
	Dictionary properties;
	Array required;
	if (write || action.operation == RevOperation::Receipt) {
		Dictionary identifier;
		identifier["type"] = "string";
		identifier["pattern"] = "^[0-9a-f]{32}$";
		properties["session"] = identifier;
		properties["requestId"] = identifier;
		required.push_back("session");
		required.push_back("requestId");
	}
	if (write) {
		Dictionary baseline;
		baseline["type"] = "integer";
		baseline["minimum"] = 0;
		baseline["maximum"] = 4096;
		properties["baseline"] = baseline;
		required.push_back("baseline");
	}
	Dictionary schema;
	schema["type"] = "object";
	schema["properties"] = properties;
	schema["required"] = required;
	schema["additionalProperties"] = false;
	spec["inputSchema"] = schema;
	return spec;
}

bool RevValidId(const String &value) {
	if (value.length() != 32) {
		return false;
	}
	for (int i = 0; i < value.length(); i++) {
		const char32_t c = value[i];
		if (!(c >= 'a' && c <= 'f') && !(c >= '0' && c <= '9')) {
			return false;
		}
	}
	return true;
}
} // namespace

RevHub::RevHub() {
	for (const RevAction &action : RevActions) {
		catalog.push_back(RevDescribe(action));
	}
	version = JSON::stringify(catalog).sha256_text();
}

void RevHub::Execute(const Dictionary &request, Dictionary &reply) {
	reply["capabilityVersion"] = version;
	reply["revision"] = receipts.size();
	String name = request.get("action", "");
	if (name == "rev_discover") {
		reply["planProtocol"] = 1;
		reply["actions"] = catalog;
		reply["commands"] = Array();
		return;
	}

	// Keep legacy CLI packets compatible. Both entry points reach the same guarded mutation.
	const bool routed = name == "rev_call";
	Dictionary args;
	if (routed) {
		if (request.get("target", "") != Variant("editor")) {
			reply["error"] = "UNSUPPORTED_TARGET";
			return;
		}
		if (request.get("arguments", Variant()).get_type() != Variant::DICTIONARY ||
				request.get("method", Variant()).get_type() != Variant::STRING) {
			reply["error"] = "INVALID_ARGUMENTS";
			return;
		}
		name = request["method"];
		args = request["arguments"];
	}
	const RevAction *selected = nullptr;
	for (const RevAction &action : RevActions) {
		if (name == action.name) {
			selected = &action;
			break;
		}
	}
	if (!selected) {
		reply["error"] = "UNSUPPORTED_ACTION";
		return;
	}
	const bool compile = selected->operation == RevOperation::Compile;
	const bool write = selected->operation == RevOperation::Mark || compile;
	// Recheck the discovery snapshot and polling policy before any mutation.
	if (routed && request.has("planVersion")) {
		if (request["planVersion"] != Variant(version)) {
			reply["error"] = "CAPABILITIES_CHANGED";
			return;
		}
		if (write && request.get("polling", true) != Variant(false)) {
			reply["error"] = "WRITE_POLL_FORBIDDEN";
			return;
		}
	}
	if (compile && !routed) {
		reply["error"] = "ROUTED_CALL_REQUIRED";
		return;
	}
	if (!write && selected->operation != RevOperation::Receipt) {
		if (!args.is_empty()) {
			reply["error"] = "INVALID_ARGUMENTS";
		} else if (selected->operation == RevOperation::Compilation) {
			diagnostics.Describe(reply);
		} else if (selected->operation == RevOperation::Console) {
			diagnostics.Console(reply);
		} else if (selected->operation == RevOperation::Identity) {
			diagnostics.Identity(reply);
		}
		return;
	}

	String id = request["requestId"];
	String baseline;
	if (routed) {
		if (args.get("session", "") != request["session"]) {
			reply["error"] = "STALE_SESSION";
			return;
		}
		if (args.size() != (write ? 3 : 2) || args.get("requestId", Variant()).get_type() != Variant::STRING) {
			reply["error"] = "INVALID_ARGUMENTS";
			return;
		}
		id = args["requestId"];
		if (!RevValidId(id)) {
			reply["error"] = "INVALID_REQUEST_ID";
			return;
		}
		reply["operationId"] = id;
		if (write) {
			Variant value = args.get("baseline", Variant());
			if ((value.get_type() != Variant::FLOAT && value.get_type() != Variant::INT) ||
					!Math::is_finite(double(value)) || double(value) < 0 || double(value) > 4096 || double(value) != Math::floor(double(value))) {
				reply["error"] = "INVALID_ARGUMENTS";
				return;
			}
			baseline = itos(int(value));
		}
	} else if (write) {
		if (request.size() != 6 || request.get("baseline", "").get_type() != Variant::STRING) {
			reply["error"] = "INVALID_ARGUMENTS";
			return;
		}
		baseline = request["baseline"];
	}
	const int *prior = receipts.getptr(id);
	if (!write) {
		if (builds.has(id)) {
			reply["jobId"] = id;
		}
		reply["found"] = prior != nullptr;
		if (prior) {
			reply["appliedRevision"] = *prior;
		}
		return;
	}
	if (prior) {
		if (baseline != itos(*prior - 1) || builds.has(id) != compile) {
			reply["error"] = "REQUEST_CONFLICT";
		} else {
			reply["appliedRevision"] = *prior;
			reply["replayed"] = true;
		}
	} else if (baseline != itos(receipts.size())) {
		reply["error"] = "STALE_BASELINE";
	} else if (receipts.size() >= 4096) {
		reply["error"] = "SESSION_FULL";
	} else {
		if (compile) {
			if (!diagnostics.Start(id, reply)) {
				return;
			}
			builds.insert(id);
		}
		const int revision = receipts.size() + 1;
		receipts.insert(id, revision);
		reply["revision"] = revision;
		reply["appliedRevision"] = revision;
		reply["replayed"] = false;
	}
	if (compile && !reply.has("error")) {
		reply["jobId"] = id;
	}
}
