/**************************************************************************/
/*  jiyeon_editor_bridge.cpp                                              */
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

#include "jiyeon_editor_bridge.h"

#include "core/config/engine.h"
#include "core/config/project_settings.h"
#include "core/io/json.h"
#include "core/os/os.h"
#include "core/os/thread.h"
#include "servers/display/display_server.h"

JiYeonEditorBridge *JiYeonEditorBridge::create() {
	OS *os = OS::get_singleton();
	if (DisplayServer::get_singleton()->get_name() != "headless") {
		return nullptr;
	}
	String session = os->get_environment("JIYEON_EDITOR_SESSION");
	if (session.length() != 32 || !session.is_valid_hex_number(false) ||
			!os->get_cmdline_user_args().find("jiyeon-session=" + session)) {
		return nullptr;
	}
	String key = os->get_environment("REV_EDITOR_KEY");
	os->unset_environment("REV_EDITOR_KEY");
	if (key.length() != 64 || !key.is_valid_hex_number(false)) {
		return nullptr;
	}
	Ref<Crypto> crypto = Crypto::create();
	if (crypto.is_null()) {
		return nullptr;
	}
	Ref<TCPServer> server;
	server.instantiate();
	if (server->listen(0, IPAddress("127.0.0.1")) != OK) {
		return nullptr;
	}
	JiYeonEditorBridge *bridge = memnew(JiYeonEditorBridge);
	bridge->listener = server;
	bridge->session = session;
	bridge->crypto = crypto;
	bridge->sessionKey = key.hex_decode();
	print_line("JIYEON_EDITOR_PORT=" + itos(server->get_local_port()));
	return bridge;
}

String JiYeonEditorBridge::Sign(const String &tag, const String &body) const {
	PackedByteArray digest = crypto->hmac_digest(HashingContext::HASH_SHA256, sessionKey, ("reply:" + tag + body).to_utf8_buffer());
	if (digest.size() != 32) {
		return "";
	}
	return String::hex_encode_buffer(digest.ptr(), digest.size()) + " " + body + "\n";
}

String JiYeonEditorBridge::Dispatch(const String &line) {
	// Authenticate the exact payload before parsing. Request and reply tags are not interchangeable.
	String tag = line.left(64);
	if (line.length() < 68 || line[64] != ' ' || !tag.is_valid_hex_number(false)) {
		return "";
	}
	String body = line.substr(65, line.length() - 66);
	PackedByteArray expected = crypto->hmac_digest(HashingContext::HASH_SHA256, sessionKey, ("request:" + body).to_utf8_buffer());
	if (expected.size() != 32 || !crypto->constant_time_compare(expected, tag.hex_decode())) {
		return "";
	}
	Ref<JSON> json;
	json.instantiate();
	if (json->parse(body) != OK || json->get_data().get_type() != Variant::DICTIONARY) {
		return "";
	}
	Dictionary request = json->get_data();
	if (request.get("session", "") != Variant(session)) {
		return "";
	}
	String id = request.get("requestId", "");
	String expires = request.get("expires", "");
	if (id.length() != 32 || !id.is_valid_hex_number(false) || expires.length() != 13 || !expires.is_valid_int()) {
		return "";
	}
	Dictionary reply;
	reply["requestId"] = id;
	reply["session"] = session;
	reply["engine"] = "godot";
	reply["pid"] = OS::get_singleton()->get_process_id();
	reply["project"] = ProjectSettings::get_singleton()->globalize_path("res://");
	reply["frame"] = Engine::get_singleton()->get_process_frames();
	reply["mainThread"] = Thread::is_main_thread();
	reply["protocol"] = 2;
	reply["bridgeReady"] = true;

	const int64_t remaining = expires.to_int() - int64_t(OS::get_singleton()->get_unix_time() * 1000);
	String action = request.get("action", "");
	if (remaining <= 0 || remaining > 5000) {
		reply["error"] = "DEADLINE_EXCEEDED";
	} else if (action == "rev.session.mark") {
		// One session-local mutation. Never evict a receipt while its session is live.
		String baseline = request.get("baseline", "");
		const int *prior = receipts.getptr(id);
		if (request.size() != 6 || request.get("baseline", "").get_type() != Variant::STRING) {
			reply["error"] = "INVALID_ARGUMENTS";
		} else if (prior) {
			if (baseline != itos(*prior - 1)) {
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
			int revision = receipts.size() + 1;
			receipts.insert(id, revision);
			reply["appliedRevision"] = revision;
			reply["replayed"] = false;
		}
	} else if (action == "rev.request.status") {
		const int *prior = receipts.getptr(id);
		reply["found"] = prior != nullptr;
		if (prior) {
			reply["appliedRevision"] = *prior;
		}
	} else if (action != "editor.status") {
		reply["error"] = "UNSUPPORTED_ACTION";
	}
	reply["revision"] = receipts.size();
	reply["success"] = !reply.has("error");
	return Sign(tag, JSON::stringify(reply));
}

void JiYeonEditorBridge::poll() {
	// Keep partial reads isolated. A slow client cannot stall the editor thread.
	const uint64_t now = OS::get_singleton()->get_ticks_msec();
	if (clients.is_empty() && now < next_poll) {
		return;
	}
	next_poll = now + 50;
	while (clients.size() < 8 && listener->is_connection_available()) {
		Ref<StreamPeerTCP> peer = listener->take_connection();
		if (peer.is_null()) {
			break;
		}
		Client client;
		client.peer = peer;
		client.deadline = now + 3000;
		clients.push_back(client);
	}
	int budget = 4;
	for (List<Client>::Element *item = clients.front(); item && budget > 0;) {
		Client &client = item->get();
		List<Client>::Element *next = item->next();
		if (now >= client.deadline || !step(client, budget)) {
			clients.erase(item);
		}
		item = next;
	}
}

bool JiYeonEditorBridge::step(Client &p_client, int &r_budget) {
	if (p_client.peer->poll() != OK || p_client.peer->get_status() != StreamPeerSocket::STATUS_CONNECTED) {
		return false;
	}
	if (p_client.output.length() == 0) {
		int available = p_client.peer->get_available_bytes();
		if (available <= 0) {
			return true;
		}
		if (available > 1024 - p_client.input.length()) {
			return false;
		}
		uint8_t buffer[1024];
		int count = 0;
		if (p_client.peer->get_partial_data(buffer, available, count) != OK) {
			return false;
		}
		p_client.input += String::utf8(reinterpret_cast<const char *>(buffer), count);
		if (!p_client.input.ends_with("\n")) {
			return true;
		}
		r_budget--;
		p_client.output = Dispatch(p_client.input).utf8();
		if (!p_client.output.length()) {
			return false;
		}
	}
	int sent = 0;
	const uint8_t *bytes = reinterpret_cast<const uint8_t *>(p_client.output.get_data());
	if (p_client.peer->put_partial_data(bytes + p_client.offset, p_client.output.length() - p_client.offset, sent) != OK) {
		return false;
	}
	p_client.offset += sent;
	return p_client.offset < p_client.output.length();
}
