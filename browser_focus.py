"""Loopback bridge broadcasting page-switch requests to installed browsers."""
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Condition, Thread
from time import monotonic
from urllib.parse import parse_qs, urlparse
from uuid import uuid4


HOST = "127.0.0.1"
PORT = 47651
COMMAND_LIFETIME_SECONDS = 20


class BrowserFocusBridge:
    def __init__(self, pairing_code):
        self.pairing_code = pairing_code
        self.epoch = uuid4().hex
        self.condition = Condition()
        self.sequence = 0
        self.commands = []
        self.search_results = {}
        self.search_expected = {}
        self.clients = {}
        self.activation_results = {}
        self.activation_details = {}
        self.tab_requests = {}
        self.latest_tab_reports = {}
        self.server = None
        self.thread = None

    def start(self):
        bridge = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, _format, *_args):
                return

            def send_json(self, status, data):
                body = json.dumps(data).encode("utf-8")
                self.send_response(status)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.send_header("Access-Control-Allow-Origin", "*")
                self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
                self.send_header("Access-Control-Allow-Headers", "Content-Type")
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(body)

            def do_OPTIONS(self):
                self.send_json(200, {})

            def do_GET(self):
                request = urlparse(self.path)
                query = parse_qs(request.query)
                if query.get("code", [""])[0] != bridge.pairing_code:
                    self.send_json(403, {"error": "Pair Dorganizer with this extension first."})
                    return
                if request.path == "/tabs":
                    tabs = bridge.list_browser_tabs()
                    self.send_json(200, {"tabs": tabs, "connected": bridge.has_active_client()})
                    return
                if request.path == "/tab-focus":
                    try:
                        sequence = int(query.get("sequence", [""])[0])
                    except ValueError:
                        self.send_json(400, {"error": "Invalid activation sequence."})
                        return
                    wait = 1.2 if query.get("wait") == ["1"] else 0
                    self.send_json(200, bridge.activation_status(sequence, wait))
                    return
                if request.path != "/poll":
                    self.send_json(404, {"error": "Unknown browser bridge endpoint."})
                    return
                client_id = query.get("client_id", [""])[0]
                if client_id:
                    bridge.register_client(client_id)
                try:
                    after = int(query.get("after", ["0"])[0])
                except ValueError:
                    after = 0
                client_epoch = query.get("epoch", [""])[0]
                commands = bridge.wait_for_commands(client_epoch, after)
                self.send_json(200, {"epoch": bridge.epoch, "commands": commands})

            def do_POST(self):
                request = urlparse(self.path)
                query = parse_qs(request.query)
                result = {}
                try:
                    length = min(int(self.headers.get("Content-Length", "0")), 1024 * 1024)
                    payload = json.loads(self.rfile.read(length).decode("utf-8"))
                    if request.path == "/result":
                        if query.get("code", [""])[0] != bridge.pairing_code:
                            self.send_json(403, {"error": "Pair Dorganizer with this extension first."})
                            return
                        accepted = bridge.record_result(payload)
                    elif request.path in ("/tab-focus", "/tab-select"):
                        if payload.get("code") != bridge.pairing_code:
                            self.send_json(403, {"error": "Pair Dorganizer with this extension first."})
                            return
                        sequence = bridge.focus_browser_tab(payload, select_only=request.path == "/tab-select")
                        accepted = sequence is not None
                        result["sequence"] = sequence
                    elif request.path == "/focus-url":
                        if payload.get("code") != bridge.pairing_code:
                            self.send_json(403, {"error": "Pair Dorganizer with this extension first."})
                            return
                        accepted = bridge.focus_saved_url(payload)
                    else:
                        self.send_json(404, {"error": "Unknown browser bridge endpoint."})
                        return
                except (ValueError, TypeError, json.JSONDecodeError):
                    accepted = False
                self.send_json(200 if accepted else 400, {"accepted": accepted, **result})

        self.server = ThreadingHTTPServer((HOST, PORT), Handler)
        self.server.daemon_threads = True
        self.thread = Thread(target=self.server.serve_forever, name="DorganizerBrowserBridge", daemon=True)
        self.thread.start()

    def _new_command(self, kind, **values):
        self.sequence += 1
        command = {"kind": kind, "sequence": self.sequence, "created": monotonic(), **values}
        self.commands.append(command)
        self._prune_commands()
        self.condition.notify_all()
        return self.sequence

    def focus_page(self, url):
        if self.server is None:
            return None
        with self.condition:
            request_id = self._new_command("search", url=url)
            self.search_results[request_id] = {}
            cutoff = monotonic() - 60
            self.search_expected[request_id] = {
                client_id for client_id, seen_at in self.clients.items() if seen_at >= cutoff
            }
            return request_id

    def list_browser_tabs(self, timeout=1.2):
        if self.server is None:
            return []
        with self.condition:
            request_id = self._new_command("list_tabs")
            cutoff = monotonic() - 60
            expected = {
                client_id for client_id, seen_at in self.clients.items() if seen_at >= cutoff
            }
            self.tab_requests[request_id] = {"expected": expected, "reports": {}}
            deadline = monotonic() + timeout
            while expected and not expected.issubset(self.tab_requests[request_id]["reports"]):
                remaining = deadline - monotonic()
                if remaining <= 0:
                    break
                self.condition.wait(remaining)
            reports = list(self.tab_requests.get(request_id, {}).get("reports", {}).values())
            if not reports:
                cache_cutoff = monotonic() - 15
                reports = [row for row in self.latest_tab_reports.values()
                           if row.get("seen_at", 0) >= cache_cutoff]
            self.tab_requests.pop(request_id, None)
            if not reports:
                return []
            active_browser = max(
                reports,
                key=lambda row: (row.get("focus_at", 0), row.get("seen_at", 0)),
            )
            return [
                {**tab, "client_id": active_browser["client_id"],
                 "browser": active_browser.get("browser", "Browser")}
                for tab in active_browser.get("tabs", [])
            ]

    def has_active_client(self):
        cutoff = monotonic() - 60
        with self.condition:
            return any(seen_at >= cutoff for seen_at in self.clients.values())

    def focus_browser_tab(self, payload, select_only=False):
        try:
            client_id = str(payload["client_id"])
            tab_id = int(payload["tab_id"])
            window_id = int(payload["window_id"])
        except (KeyError, ValueError, TypeError):
            return None
        with self.condition:
            if self.server is None or self.clients.get(client_id, 0) < monotonic() - 60:
                return None
            kind = "select_tab" if select_only else "activate"
            sequence = self._new_command(
                kind, target_client=client_id, tab_id=tab_id,
                window_id=window_id, window_state=str(payload.get("window_state", "normal")),
            )
            self.activation_results[sequence] = None
            return sequence

    def focus_saved_url(self, payload):
        try:
            client_id = str(payload["client_id"])
            url = str(payload["url"]).strip()
            parsed = urlparse(url)
        except (KeyError, TypeError, ValueError):
            return False
        if parsed.scheme not in {"http", "https"} or not parsed.netloc:
            return False
        with self.condition:
            if self.server is None or self.clients.get(client_id, 0) < monotonic() - 60:
                return False
            sequence = self._new_command(
                "focus_url", target_client=client_id, url=url,
                tab_id=int(payload.get("tab_id", -1)),
            )
            self.activation_results[sequence] = None
            return True

    def register_client(self, client_id):
        with self.condition:
            self.clients[client_id] = monotonic()
            for request_id, expected in self.search_expected.items():
                if request_id in self.search_results:
                    expected.add(client_id)
            for request in self.tab_requests.values():
                request["expected"].add(client_id)

    def activate_match(self, request_id, match):
        with self.condition:
            if request_id not in self.search_results:
                return None
            activation_id = self._new_command(
                "activate", request_id=request_id, target_client=match["client_id"],
                tab_id=match["tab_id"], window_id=match["window_id"],
                window_state=match.get("window_state", "normal"),
            )
            self.activation_results[activation_id] = None
            return activation_id

    def wait_for_commands(self, client_epoch, after):
        if client_epoch != self.epoch:
            after = self.sequence
        deadline = monotonic() + 20
        with self.condition:
            while True:
                self._prune_commands()
                pending = [
                    {key: value for key, value in row.items() if key != "created"}
                    for row in self.commands if row["sequence"] > after
                ]
                if pending:
                    return pending
                remaining = deadline - monotonic()
                if remaining <= 0:
                    return []
                self.condition.wait(remaining)

    def _prune_commands(self):
        cutoff = monotonic() - COMMAND_LIFETIME_SECONDS
        self.commands = [row for row in self.commands if row["created"] >= cutoff]
        live_sequences = {row["sequence"] for row in self.commands}
        self.search_results = {key: value for key, value in self.search_results.items()
                               if key in live_sequences}
        self.search_expected = {key: value for key, value in self.search_expected.items()
                                if key in live_sequences}
        self.activation_results = {key: value for key, value in self.activation_results.items()
                                   if key in live_sequences}
        self.activation_details = {
            key: value for key, value in self.activation_details.items() if key in live_sequences
        }
        self.tab_requests = {key: value for key, value in self.tab_requests.items()
                             if key in live_sequences}

    def record_result(self, payload):
        try:
            sequence = int(payload.get("sequence"))
        except (ValueError, TypeError):
            return False
        with self.condition:
            kind = payload.get("kind")
            if kind == "search" and sequence in self.search_results:
                client_id = str(payload.get("client_id", ""))
                if not client_id:
                    return False
                result = {"client_id": client_id, "found": payload.get("found") is True}
                if result["found"]:
                    try:
                        result.update({
                            "tab_id": int(payload["tab_id"]),
                            "window_id": int(payload["window_id"]),
                            "last_accessed": float(payload.get("last_accessed", 0)),
                            "window_state": str(payload.get("window_state", "normal")),
                        })
                    except (KeyError, ValueError, TypeError):
                        return False
                self.search_results[sequence][client_id] = result
                return True
            if kind == "activate" and sequence in self.activation_results:
                self.activation_results[sequence] = payload.get("activated") is True
                failed_at = payload.get("failed_at")
                title = payload.get("title")
                if isinstance(failed_at, str):
                    self.activation_details[sequence] = {"failed_at": failed_at[:40]}
                elif isinstance(title, str):
                    self.activation_details[sequence] = {"title": title[:500]}
                self.condition.notify_all()
                return True
            if kind == "focus_url" and sequence in self.activation_results:
                self.activation_results[sequence] = payload.get("focused") is True
                return True
            if kind == "tabs" and sequence in self.tab_requests:
                client_id = str(payload.get("client_id", ""))
                tabs = payload.get("tabs")
                if not client_id or not isinstance(tabs, list):
                    return False
                clean_tabs = []
                for tab in tabs[:300]:
                    try:
                        clean_tabs.append({
                            "id": int(tab["id"]),
                            "window_id": int(tab["window_id"]),
                            "index": int(tab.get("index", 0)),
                            "title": str(tab.get("title", ""))[:500],
                            "url": str(tab.get("url", ""))[:2000],
                            "active": bool(tab.get("active", False)),
                            "window_focused": bool(tab.get("window_focused", False)),
                            "window_state": str(tab.get("window_state", "normal")),
                        })
                    except (KeyError, TypeError, ValueError):
                        continue
                report = {
                    "client_id": client_id,
                    "browser": str(payload.get("browser", "Browser"))[:40],
                    "focus_at": float(payload.get("focus_at", 0) or 0),
                    "seen_at": monotonic(),
                    "tabs": clean_tabs,
                }
                self.tab_requests[sequence]["reports"][client_id] = report
                self.latest_tab_reports[client_id] = report
                self.condition.notify_all()
                return True
            return False

    def best_match(self, request_id):
        with self.condition:
            matches = [row for row in self.search_results.get(request_id, {}).values()
                       if row.get("found")]
            return max(matches, key=lambda row: row["last_accessed"], default=None)

    def search_status(self, request_id):
        with self.condition:
            expected = self.search_expected.get(request_id, set())
            responses = self.search_results.get(request_id, {})
            matches = [row for row in responses.values() if row.get("found")]
            match = max(matches, key=lambda row: row["last_accessed"], default=None)
            return {
                "expected": len(expected),
                "responded": len(responses),
                "complete": bool(expected) and expected.issubset(responses),
                "match": match,
            }

    def activation_result(self, activation_id):
        with self.condition:
            return self.activation_results.get(activation_id)

    def activation_status(self, activation_id, wait=0):
        with self.condition:
            if wait:
                self.condition.wait_for(
                    lambda: activation_id not in self.activation_results
                    or self.activation_results[activation_id] is not None,
                    timeout=wait,
                )
            return {"activated": self.activation_results.get(activation_id),
                    **self.activation_details.get(activation_id, {})}

    def stop(self):
        if self.server is not None:
            self.server.shutdown()
            self.server.server_close()
            self.server = None
