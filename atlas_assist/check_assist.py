"""Offline integration and boundary checks, with no credentials or model."""
import contextlib
from copy import deepcopy
import hashlib
import io
import json
from pathlib import Path
import tempfile
import unittest

import assist as a
import domain


def request(method, args=None, modern=True):
    params = dict(args or {})
    if modern:
        params["_meta"] = {a.PREFIX + "protocolVersion": a.MODERN,
                           a.PREFIX + "clientInfo": {"name": "fixture", "version": "1"},
                           a.PREFIX + "clientCapabilities": {}}
    return {"id": 1, "jsonrpc": "2.0", "method": method, "params": params}


class InterfaceChecks(unittest.TestCase):
    def test_analysis_is_repeatable_and_preserves_input(self):
        data = deepcopy(domain.EXAMPLE)
        result = a.invoke("analyse", data)
        self.assertEqual(data, domain.EXAMPLE)
        self.assertEqual(result, a.invoke("analyse", data))
        self.assertEqual(result, json.loads(a.dumps(result)))
        self.assertIsInstance(result["result"], dict)

    def test_schema_boundary(self):
        for data in (None, [], {**domain.EXAMPLE, "extra": True}):
            with self.assertRaises(ValueError):
                a.invoke("analyse", data)
        for value in (True, -1, 9, 1.5):
            with self.assertRaises(ValueError):
                a.invoke("search", {"query": "sample", "limit": value})

    def test_strict_json(self):
        for raw in (b'{"x": 1, "x": 2}', b'NaN', b'1e999', b'\xff', b' ' * a.LIMIT + b'1'):
            with self.assertRaises(ValueError):
                a.parse(raw)

    def test_checkout_search(self):
        result = a.invoke("search", {"query": a.PROFILE["sample_query"]})["result"]
        self.assertEqual(result["unavailable"], [])
        self.assertTrue(result["matches"])
        for row in result["matches"]:
            raw = (a.ROOT / row["path"]).read_bytes()
            self.assertEqual(hashlib.sha256(raw).hexdigest(), row["sha256"])
            lines = raw.decode().split("\n")[row["first_line"] - 1:row["last_line"]]
            self.assertIn(row["excerpt"], "\n".join(lines).replace("\r", ""))

    def test_missing_and_unlisted_sources(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "local").write_text("absentword", encoding="utf-8")
            result = a.search("absentword", root=root, sources=["missing", "../local"])
            self.assertFalse(result["matches"])
            self.assertEqual(result["unavailable"], ["missing", "../local"])

    def test_symlink_directory(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "private").write_text("absentword", encoding="utf-8")
            try:
                (root / "link").symlink_to(root, target_is_directory=True)
            except OSError:
                self.skipTest("Directory symlink creation is unavailable")
            result = a.search("absentword", root=root, sources=["link/private"])
            self.assertEqual(result["unavailable"], ["link/private"])
            self.assertFalse(result["matches"])

    def test_modern_stdio(self):
        server = a.Server()
        self.assertIn(a.MODERN, server.reply(request("server/discover"))["result"]["supportedVersions"])
        req = request("tools/list")
        self.assertEqual(server.reply(req)["result"]["tools"], a.describe())
        for m in ("server/discover", "tools/list"):
            reply = server.reply(request(m))["result"]
            self.assertEqual((reply["cacheScope"], reply["ttlMs"]), ("private", 0))
        req["params"]["_meta"][a.PREFIX + "protocolVersion"] = "unknown"
        self.assertEqual(server.reply(req)["error"]["code"], -32022)
        req = request("tools/call", {"name": "analyse", "arguments": domain.EXAMPLE})
        result = server.reply(req)["result"]
        self.assertEqual(result["resultType"], "complete")
        self.assertEqual(result["structuredContent"], a.invoke("analyse", domain.EXAMPLE))
        self.assertTrue(server.reply(request("tools/call", {"name": "analyse",
                                                            "arguments": []}))["result"]["isError"])

    def test_legacy_handshake(self):
        server = a.Server()
        list_req = request("tools/list", modern=False)
        self.assertIn("error", server.reply(list_req))
        hello = request("initialize", {"protocolVersion": a.LEGACY, "capabilities": {},
                                      "clientInfo": {"name": "fixture", "version": "1"}}, False)
        self.assertEqual(server.reply(hello)["result"]["protocolVersion"], a.LEGACY)
        self.assertIsNone(server.reply({"jsonrpc": "2.0", "method": "notifications/initialized"}))
        self.assertEqual(server.reply(list_req)["result"]["tools"], a.describe())

    def test_recover_at_next_line(self):
        output = io.StringIO()
        raw = b'{bad}\n' + b'x' * (a.LIMIT + 3) + b'\n' + a.dumps(request("tools/list")).encode() + b'\n'
        with contextlib.redirect_stdout(output):
            a.serve(io.BytesIO(raw))
        first, second, last = map(json.loads, output.getvalue().splitlines())
        self.assertEqual(first["error"]["code"], -32700)
        self.assertEqual(second["error"]["code"], -32600)
        self.assertEqual(last["result"]["tools"], a.describe())

    def test_request_resource_limits(self):
        self.assertEqual(a.parse(b"9" * 128), 10**128 - 1)
        self.assertIsInstance(a.parse(b"[" * 32 + b"]" * 32), list)
        for raw in (b"-" + b"9" * 129, b"[" * 33 + b"]" * 33):
            with self.assertRaises(ValueError):
                a.parse(raw)

    def test_sparse_search_preserves_ties_and_document_frequency(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "guide"
            path.write_bytes(b"beta x\n\nother text\n\nbeta x\n")
            result = a.search("beta absent", 1, root=path.parent, sources=[path.name])
            self.assertEqual(result["unmatched_terms"], ["absent"])
            self.assertEqual(len(result["matches"]), 1)
            hit = result["matches"][0]
            self.assertEqual((hit["first_line"], hit["score"]), (1, 0.47))
            path.write_bytes(b"other text")
            changed = a.search("beta", root=path.parent, sources=[path.name])
            self.assertEqual(changed["matches"], [])
            self.assertEqual(changed["unmatched_terms"], ["beta"])

    def test_bad_notification_cannot_complete_initialisation(self):
        server = a.Server()
        hello = request("initialize", {"protocolVersion": a.LEGACY}, False)
        server.reply(hello)
        malformed = {
            "jsonrpc": "2.0",
            "method": "notifications/initialized",
            "params": [],
        }
        self.assertIsNone(server.reply(malformed))
        self.assertIn("error", server.reply(request("tools/list", modern=False)))
