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
	Ref<TCPServer> server;
	server.instantiate();
	if (server->listen(0, IPAddress("127.0.0.1")) != OK) {
		return nullptr;
	}
	JiYeonEditorBridge *bridge = memnew(JiYeonEditorBridge);
	bridge->listener = server;
	bridge->session = session;
	print_line("JIYEON_EDITOR_PORT=" + itos(server->get_local_port()));
	return bridge;
}

String JiYeonEditorBridge::dispatch(const String &p_line) const {
	Ref<JSON> json;
	json.instantiate();
	if (json->parse(p_line) != OK || json->get_data().get_type() != Variant::DICTIONARY) {
		return "";
	}
	Dictionary request = json->get_data();
	if (request.get("session", "") != Variant(session)) {
		return "";
	}
	String id = request.get("requestId", "");
	if (id.length() != 32 || !id.is_valid_hex_number(false)) {
		return "";
	}
	Dictionary reply;
	reply["requestId"] = id;
	reply["session"] = session;
	if (request.get("action", "") != Variant("editor.status")) {
		reply["success"] = false;
		reply["error"] = "UNSUPPORTED_ACTION";
	} else {
		reply["success"] = true;
		reply["engine"] = "godot";
		reply["pid"] = OS::get_singleton()->get_process_id();
		reply["project"] = ProjectSettings::get_singleton()->globalize_path("res://");
		reply["frame"] = Engine::get_singleton()->get_process_frames();
		reply["mainThread"] = Thread::is_main_thread();
		reply["protocol"] = 1;
		reply["bridgeReady"] = true;
	}
	return JSON::stringify(reply) + "\n";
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
		p_client.output = dispatch(p_client.input).utf8();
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
