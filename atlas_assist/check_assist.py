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

    def test_batch_equivalence_independence_and_freshness(self):
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            guide = root / "guide"
            guide.write_text("Test Straße\n\nbeta\n\nalpha é", encoding="utf-8")
            args = {"root": root, "sources": ["guide", "absent"]}
            questions = ["alpha", "STRASSE beta", "alpha", "é", "other"]
            expected = [a.search(q, **args) for q in questions]
            with patch.object(a, "_read_source", wraps=a._read_source) as read:
                actual = a.search_many(questions, **args)
                self.assertEqual(read.call_count, 2)
            self.assertEqual(actual, expected)
            actual[0]["matches"].clear()
            actual[0]["unavailable"].clear()
            self.assertEqual(actual[2], expected[2])
            guide.write_text("Test Straße\n\nbeta\n\ngamma é", encoding="utf-8")
            self.assertFalse(a.search_many(questions, **args)[0]["matches"])
            self.assertEqual(a.search_many(["gamma"], **args), [a.search("gamma", **args)])

    def test_batch_limits_and_dense_fallback(self):
        for bad in ("alpha", [], ["x"] * 129, [None], ["x" * 401], ["the"]):
            with self.assertRaises(ValueError):
                a.search_many(bad, sources=[])
        for bad in (True, 0, 9, 1.0):
            with self.assertRaises(ValueError):
                a.search_many(["alpha"], bad, sources=[])
        self.assertEqual(len(a.search_many(["alpha"] * 128, sources=[])), 128)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            guide = root / "guide"
            args = {"root": root, "sources": ["guide"]}
            guide.write_bytes(b"topic\n\n" * (a._MAX_ROWS + 1))
            queries = ["topic", "missing"]
            self.assertEqual(a.search_many(queries, **args), [a.search(q, **args) for q in queries])
            guide.write_text(("topic " + "界" * 840 + "\n\n") * 8, encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "4 MiB"):
                a.search_many(["topic"] * 128, 8, **args)

    def test_index_is_lazy_bounded_and_rechecks_content(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            path = root / "guide"
            args = {"root": root, "sources": ["guide"]}
            path.write_text("indexsource beta\n\nindexsource alpha", encoding="utf-8")
            for _ in range(2):
                a.search("indexsource", **args)
                self.assertIs(a._current_index[1], a._PENDING)
            with a._BUILD_LOCK:
                self.assertEqual(a.search("beta", **args)["matches"][0]["first_line"], 1)
                self.assertIs(a._current_index[1], a._PENDING)
            expected = a.search("alpha privatequery", **args)
            snapshot = a._current_index[1]
            self.assertIsInstance(snapshot, tuple)
            self.assertNotIn("indexsource", repr(snapshot))
            self.assertNotIn("privatequery", repr(snapshot))
            self.assertEqual(a.search("beta", **args)["matches"][0]["first_line"], 1)
            self.assertEqual(a.search("alpha privatequery", **args), expected)
            self.assertIs(a._current_index[1], snapshot)
            path.write_text("indexsource zeta\n\nindexsource gamma", encoding="utf-8")
            self.assertFalse(a.search("alpha privatequery", **args)["matches"])
            self.assertEqual(a.search("zeta", **args)["matches"][0]["first_line"], 1)
            self.assertIsNot(a._current_index[1], snapshot)
            path.write_bytes(b"dense\n\n" * (a._MAX_ROWS + 1))
            a.search("missing", **args)
            for term in ("dense", "dense absent"):
                result = a.search(term, 2, **args)
                self.assertEqual([m["first_line"] for m in result["matches"]], [1, 3])
                self.assertIsNone(a._current_index[1])

    def test_index_preserves_source_order_and_normalised_scores(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name, text in (("left", "ZETA\r\nStraße\r\n"), ("right", "ALPHA\r\nStraße\r\n")):
                (root / name).write_bytes(text.encode("utf-8"))
            args = {"root": root, "sources": ["left", "right"]}
            expected = a.search("alpha zeta STRASSE", **args)
            self.assertEqual([m["path"] for m in expected["matches"]], ["left", "right"])
            a.search("missing", **args)
            self.assertEqual(a.search("alpha zeta STRASSE", **args), expected)
            args["sources"].reverse()
            for term in ("absent", "alpha zeta STRASSE"):
                result = a.search(term, **args)
            self.assertEqual([m["path"] for m in result["matches"]], ["right", "left"])

    def test_search_reuses_only_numeric_positions_after_revalidation(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            path = root / "guide"
            path.write_bytes(b"alpha test\n\nalpha again")
            args = {"root": root, "sources": ["guide"]}
            expected = a.search("alpha secretquery", **args)
            hit = a.search("alpha secretquery", **args)
            self.assertEqual(hit, expected)
            hit["matches"][0]["matched"].clear()
            hit["unmatched_terms"].clear()
            self.assertEqual(a.search("alpha secretquery", **args), expected)
            key, positions = a._last_search
            self.assertEqual(len(key), 32)
            self.assertNotIn("secretquery", repr(positions))
            self.assertNotIn("alpha", repr(positions))
            self.assertEqual(len(a.search("alpha", 1, **args)["matches"]), 1)
            self.assertEqual(len(a.search("alpha", 2, **args)["matches"]), 2)
            path.write_bytes(b"omega test\n\nomega again")
            self.assertFalse(a.search("alpha", 2, **args)["matches"])
            self.assertEqual(len(a.search("omega", 2, **args)["matches"]), 2)
            for bad in (b"\xff", b"omega\x00", b"x" * 262145):
                path.write_bytes(bad)
                self.assertEqual(a.search("omega", 2, **args)["unavailable"], ["guide"])

    def test_cache_respects_changed_order_and_chunk_boundaries(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            chunk = "topic " + "é" * 843 + "\r"
            for name in ("left", "right"):
                (root / name).write_bytes((chunk + "topic\r\n").encode("utf-8"))
            for names in (["left", "right"], ["right", "left"]):
                for _ in range(2):
                    hits = a.search("topic", 4, root=root, sources=names)["matches"]
                    self.assertEqual([h["path"] for h in hits if h["excerpt"] == chunk], names)

    def test_cached_path_replaced_by_link_is_unavailable(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            path = root / "guide"
            path.write_text("topic", encoding="utf-8")
            args = {"root": root, "sources": ["guide"]}
            self.assertTrue(a.search("topic", **args)["matches"])
            path.rename(root / "other")
            try:
                path.symlink_to(root / "other")
            except OSError:
                self.skipTest("Symlink creation is unavailable")
            result = a.search("topic", **args)
            self.assertEqual(result["unavailable"], ["guide"])
            self.assertFalse(result["matches"])

    def test_cached_segments_and_stable_ties_in_dense_results(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            path = root / "guide"
            args = {"root": root, "sources": ["guide"]}
            path.write_bytes(b"x" * 850 + b"topic\r\n\nfirst\r\nsecond\r\n")
            for _ in range(2):
                hits = a.search("topic first", **args)["matches"]
                self.assertEqual([h["excerpt"] for h in hits], ["topic", "first\nsecond"])
            path.write_bytes(b"topic\n\n" * 1030)
            for _ in range(2):
                hits = a.search("topic", 3, **args)["matches"]
                self.assertEqual([h["first_line"] for h in hits], [1, 3, 5])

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
