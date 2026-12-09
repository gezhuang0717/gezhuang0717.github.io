"""Regression coverage for JYU's raw-gzip HTML failure, without SSH or network."""
import gzip
import importlib.util
import pathlib
import tempfile
import io
import zipfile
import unittest

SPEC = importlib.util.spec_from_file_location("jyu_sync", pathlib.Path(__file__).resolve().parents[1] / "tools/jyu_sync.py")
SYNC = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(SYNC)


class JYUPlainPayloadTests(unittest.TestCase):
    def test_exact_disk_bytes_even_if_decoded_content_matches(self):
        with tempfile.TemporaryDirectory() as d:
            root = pathlib.Path(d).resolve()
            data = b"<!doctype html><html lang='fr'>Laboratoire</html>"
            rel = "fr/lab/index.html"
            path = root / rel
            path.parent.mkdir(parents=True)
            path.write_bytes(gzip.compress(data))
            manifest = {"files": {rel: SYNC.sha(data)}}
            buf = io.BytesIO()
            with zipfile.ZipFile(buf, "w") as archive:
                archive.writestr("site/" + rel, data)
            with zipfile.ZipFile(buf) as archive:
                rows = SYNC.plan(root, archive, manifest)
                self.assertEqual(len(rows), 1)
                self.assertFalse(rows[0]["gzip"])
                self.assertEqual(SYNC.material(archive, rows[0]), data)
                with self.assertRaisesRegex(ValueError, "Disk readback mismatch"):
                    SYNC.verify_all(root, manifest, check_http=False)
                path.write_bytes(data)
                self.assertEqual(SYNC.plan(root, archive, manifest), [])
                SYNC.verify_all(root, manifest, check_http=False)

    def test_http_encoding(self):
        body = b"<html>Physical constants</html>"
        compressed = gzip.compress(body)
        self.assertEqual(SYNC.http_payload(body, None), body)
        self.assertEqual(SYNC.http_payload(compressed, "gzip"), body)
        for payload, encoding in ((compressed, None), (compressed, "identity"), (body, "gzip"), (body, "br")):
            with self.subTest(encoding=encoding):
                with self.assertRaises(ValueError):
                    SYNC.http_payload(payload, encoding)

    def test_transactional_self_test(self):
        SYNC.self_test()

    def test_quota_estimate_and_shrinking_first(self):
        def row(old, new, exists=True):
            return {"old_bytes": old, "new_bytes": new, "old": "hash" if exists else None}
        scenarios = [
            ([row(10, 4), row(2, 8), row(0, 3, False)], 3, 4),
            ([row(10, 10)], 0, 10),
            ([row(0, 9, False), row(0, 7, False)], 16, 16),
        ]
        for rows, net, peak in scenarios:
            with self.subTest(rows=rows):
                report = SYNC.storage_requirements(rows)
                self.assertEqual(report["net_allocated_estimate"], net)
                self.assertEqual(report["peak_extra_estimate"], peak)
        self.assertEqual(SYNC.storage_requirements([row(1, 2)], 4096)["peak_extra_estimate"], 4096)

        with tempfile.TemporaryDirectory() as d:
            root = pathlib.Path(d).resolve()
            (root/"a.txt").write_bytes(b"a")
            (root/"z.txt").write_bytes(b"z"*100)
            payload = {"a.txt": b"a"*20, "z.txt": b"z", "b.txt": b"b"*10}
            manifest = {"files": {p: SYNC.sha(data) for p, data in payload.items()}}
            buf = io.BytesIO()
            with zipfile.ZipFile(buf, "w") as archive:
                for p, data in payload.items():
                    archive.writestr("site/"+p, data)
            with zipfile.ZipFile(buf) as archive:
                rows = SYNC.plan(root, archive, manifest)
            self.assertEqual([r["path"] for r in rows], ["z.txt", "a.txt", "b.txt"])
            self.assertEqual((root/"z.txt").read_bytes(), b"z"*100)
            self.assertFalse((root/"b.txt").exists())
