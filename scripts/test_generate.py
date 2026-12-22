"""Offline checks of the release gates. No download, Homebrew install or tap modification."""
import copy
import io
import json
import plistlib
import unittest
import zipfile

import generate as g

ROOT = g.HERE.parent
SUITE = json.loads((ROOT / "suite.json").read_bytes())
PINS = {key: value["revision"] for key, value in SUITE["components"].items()}


class ReleaseTests(unittest.TestCase):
    def test_current_suite(self):
        g.check_suite(SUITE, SUITE["tag"], PINS)
        for name in ("framealign", "ffmpeg-phalign"):
            text = (ROOT / "Formula" / (name + ".rb")).read_text()
            self.assertIn('version "' + SUITE["version"] + '"', text)
            self.assertIn(PINS["core"], text)
            self.assertNotRegex(text, r"@[A-Z_]+@")
        self.assertIn(PINS["filter"], text)
        self.assertIn(g.FFMPEG, text)
        self.assertIn('bin.install "ffmpeg" => "ffmpeg-phalign"', text)
        self.assertNotIn("sha256 :no_check", text)

    def test_missing_project_and_wrong_pins(self):
        for change in [
            lambda s: s["components"].pop("gallery"),
            lambda s: s["components"]["core"].update(revision="0"*40),
            lambda s: s["components"]["filter"].update(source="other/ffmpeg-phalign"),
            lambda s: s["browser_matcher"].update(revision="0"*40),
            lambda s: s["components"]["filter"].update(version="not a version"),
            lambda s: s["components"]["filter"]["filters"].remove("avalign"),
            lambda s: s.update(tag="suite-v0.0.1")
        ]:
            suite = copy.deepcopy(SUITE)
            change(suite)
            with self.assertRaises(ValueError):
                g.check_suite(suite, SUITE["tag"], PINS)

    def test_desktop_requires_one_exact_checksum(self):
        row = ("a"*64 + "  " + g.APP + "\n").encode()
        self.assertEqual(g.release_hash(row, g.APP), "a"*64)
        for bad in [row + row, b"", row.replace(b".zip", b".zip.other"), row[1:]]:
            with self.assertRaises(ValueError):
                g.release_hash(bad, g.APP)

    def test_preview_cannot_become_a_public_cask(self):
        blob = io.BytesIO()
        with zipfile.ZipFile(blob, "w") as z:
            z.writestr("VideoBench.app/Contents/Info.plist",
                       plistlib.dumps({"CFBundleIdentifier": "net.ensomnia.videobench.desktop.preview"}))
        with self.assertRaisesRegex(ValueError, "preview"):
            g.desktop(blob.getvalue(), "123456789A", SUITE, None, None)

    def test_refuse_a_stale_output_directory(self):
        with self.assertRaisesRegex(ValueError, "fresh"):
            g.generate(None, SUITE["tag"], ROOT)

    def test_reject_nonrelease_refs(self):
        for ref in ["main", "suite-v0.2.0-beta.7/other", "suite-v0.2.0-alpha.9"]:
            with self.assertRaises(ValueError):
                g.tags(None, ref)


if __name__ == "__main__":
    unittest.main()
