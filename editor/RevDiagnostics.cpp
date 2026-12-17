/**************************************************************************/
/*  RevDiagnostics.cpp                                                    */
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

#include "RevDiagnostics.h"

#include "core/io/file_access.h"
#include "core/io/json.h"
#include "core/os/os.h"

#if defined(WINDOWS_ENABLED) && (defined(_M_X64) || defined(__x86_64__))
#include "modules/mono/editor/hostfxr_resolver.h"
#endif
#ifdef WINDOWS_ENABLED
#include <windows.h>
#endif

namespace {
// Cap both disk reads on the main thread and the signed reply size.
String RevLogTail(const String &path, int limit) {
	if (path.is_empty()) {
		return "";
	}
#ifdef WINDOWS_ENABLED
	// FileAccess's editor backup mode denies concurrent writers. The CLI keeps stdout open.
	HANDLE file = CreateFileW(reinterpret_cast<LPCWSTR>(path.utf16().get_data()), GENERIC_READ,
			FILE_SHARE_READ | FILE_SHARE_WRITE | FILE_SHARE_DELETE, nullptr, OPEN_EXISTING, FILE_ATTRIBUTE_NORMAL, nullptr);
	if (file == INVALID_HANDLE_VALUE) {
		return "";
	}
	LARGE_INTEGER size = {};
	LARGE_INTEGER position = {};
	Vector<uint8_t> bytes;
	DWORD count = 0;
	if (GetFileSizeEx(file, &size) && size.QuadPart > 0) {
		const int length = int(MIN(size.QuadPart, LONGLONG(limit)));
		position.QuadPart = size.QuadPart - length;
		bytes.resize(length);
		if (!SetFilePointerEx(file, position, nullptr, FILE_BEGIN) || !ReadFile(file, bytes.ptrw(), length, &count, nullptr)) {
			count = 0;
		}
	}
	CloseHandle(file);
	bytes.resize(count);
#else
	Ref<FileAccess> file = FileAccess::open(path, FileAccess::READ);
	if (file.is_null()) {
		return "";
	}
	const uint64_t size = file->get_length();
	const uint64_t length = MIN(size, uint64_t(limit));
	if (!length) {
		return "";
	}
	file->seek(size - length);
	Vector<uint8_t> bytes = file->get_buffer(length);
#endif
	int start = 0;
	while (start < bytes.size() && (bytes[start] & 0xc0) == 0x80) {
		start++;
	}
	// ANSI escape sequences and raw control bytes are not JSON text.
	int write = 0;
	for (int i = start; i < bytes.size(); i++) {
		uint8_t c = bytes[i];
		if (c == 27 && i + 1 < bytes.size() && bytes[i + 1] == '[') {
			i += 2;
			while (i < bytes.size() && (bytes[i] < 0x40 || bytes[i] > 0x7e)) {
				i++;
			}
		} else if (c >= 32 || c == '\n' || c == '\r' || c == '\t') {
			bytes.write[write++] = c;
		}
	}
	return write == 0 ? String() : String::utf8(reinterpret_cast<const char *>(bytes.ptr()), write);
}

// MSBuild emits file(line,column): error CSxxxx: message [project] in the pinned English locale.
Array RevDiagnosticsFromLog(const String &text) {
	Array result;
	for (const String &line : text.split("\n", false)) {
		int end = line.find("): ");
		int begin = end > 0 ? line.rfind("(", end) : -1;
		if (begin <= 0) {
			continue;
		}
		Vector<String> location = line.substr(begin + 1, end - begin - 1).split(",");
		if (location.size() < 2 || !location[0].is_valid_int() || !location[1].is_valid_int()) {
			continue;
		}
		String detail = line.substr(end + 3).strip_edges();
		if (!detail.begins_with("error ") && !detail.begins_with("warning ")) {
			continue;
		}
		Dictionary entry;
		entry["file"] = line.left(begin).strip_edges().left(300);
		entry["line"] = location[0].to_int();
		entry["column"] = location[1].to_int();
		entry["severity"] = detail.get_slice(" ", 0);
		entry["code"] = detail.get_slice(" ", 1).trim_suffix(":").left(24);
		entry["message"] = detail.substr(detail.find(":") + 1).strip_edges().left(220);
		if (!result.has(entry)) {
			result.push_back(entry);
		}
		if (result.size() == 3) {
			break;
		}
	}
	return result;
}
} // namespace

RevDiagnostics::RevDiagnostics() {
	OS *os = OS::get_singleton();
	buildLog = os->get_environment("REV_BUILD_LOG");
	editorLog = os->get_environment("REV_EDITOR_LOG");
	projectFile = os->get_environment("REV_PROJECT_FILE");
	dotnet = os->get_environment("REV_DOTNET_PATH");
	if (!buildLog.is_empty()) {
		state = os->get_environment("REV_BUILD_OK") == "1" ? "succeeded" : "failed";
	}
}

RevDiagnostics::~RevDiagnostics() {
#ifdef WINDOWS_ENABLED
	if (process) {
		TerminateProcess(process, 1);
		CloseHandle(process);
	}
#endif
}

void RevDiagnostics::Poll() {
#ifdef WINDOWS_ENABLED
	if (!process) {
		return;
	}
	if (WaitForSingleObject(process, 0) == WAIT_TIMEOUT) {
		if (OS::get_singleton()->get_ticks_msec() < deadline) {
			return;
		}
		TerminateProcess(process, 1);
		state = "timeout";
	} else {
		DWORD code = 1;
		state = GetExitCodeProcess(process, &code) && code == 0 ? "succeeded" : "failed";
	}
	CloseHandle(process);
	process = nullptr;
#endif
}

bool RevDiagnostics::Start(const String &id, Dictionary &reply) {
#ifdef WINDOWS_ENABLED
	if (process) {
		reply["error"] = "BUILD_BUSY";
		return false;
	}
	if (!dotnet.is_absolute_path() || !buildLog.is_absolute_path() || projectFile != projectFile.get_file() ||
			!projectFile.ends_with(".csproj") || projectFile.contains("\"") || buildLog.contains(";")) {
		reply["error"] = "BUILD_NOT_CONFIGURED";
		return false;
	}
	// No shell and no client-supplied paths or switches. Keep the editor responsive.
	String command = "\"" + dotnet + "\" build \".\\" + projectFile + "\" --no-restore --nologo -noconsolelogger \"-flp:logfile=" + buildLog + ";encoding=UTF-8;verbosity=minimal\"";
	Char16String buffer = command.utf16();
	// Do not attribute the previous job's diagnostics to a failed launch.
	Ref<FileAccess> fresh = FileAccess::open(buildLog, FileAccess::WRITE);
	if (fresh.is_null()) {
		reply["error"] = "BUILD_LOG_UNAVAILABLE";
		return false;
	}
	fresh->close();
	STARTUPINFOW startup = {};
	startup.cb = sizeof(startup);
	PROCESS_INFORMATION child = {};
	if (!CreateProcessW(reinterpret_cast<LPCWSTR>(dotnet.utf16().get_data()), reinterpret_cast<LPWSTR>(buffer.ptrw()),
				nullptr, nullptr, FALSE, CREATE_NO_WINDOW | BELOW_NORMAL_PRIORITY_CLASS, nullptr, nullptr, &startup, &child)) {
		reply["error"] = "BUILD_START_FAILED";
		return false;
	}
	CloseHandle(child.hThread);
	process = child.hProcess;
	job = id;
	state = "running";
	deadline = OS::get_singleton()->get_ticks_msec() + 120000;
	return true;
#else
	reply["error"] = "UNSUPPORTED_PLATFORM";
	return false;
#endif
}

void RevDiagnostics::Describe(Dictionary &reply) const {
	reply["jobId"] = job;
	reply["state"] = state;
	if (!process) {
		String output = RevLogTail(buildLog, 65536);
		reply["diagnostics"] = RevDiagnosticsFromLog(output);
		if (state == "failed") {
			reply["summary"] = output.right(400);
		}
	}
}

void RevDiagnostics::Console(Dictionary &reply) const {
	reply["editorTail"] = RevLogTail(editorLog, 1600);
	reply["buildTail"] = RevLogTail(buildLog, 1600);
	reply["state"] = state;
	reply["jobId"] = job;
}

void RevDiagnostics::Identity(Dictionary &reply) const {
#if defined(WINDOWS_ENABLED) && (defined(_M_X64) || defined(__x86_64__))
	String identity = godotsharp::hostfxr_resolver::RevIdentity();
	if (!identity.is_empty()) {
		reply["identity"] = JSON::parse_string(identity);
		return;
	}
#endif
	reply["error"] = "IDENTITY_UNAVAILABLE";
}
