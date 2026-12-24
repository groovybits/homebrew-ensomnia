"""Offline checks of the release gates. No download, Homebrew install or tap modification."""
import copy
import io
import json
import plistlib
import unittest
import sys
from pathlib import Path
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
try:
    import generate as g
finally:
    sys.path.pop(0)

ROOT = g.HERE.parent
SUITE = json.loads((ROOT / "suite.json").read_bytes())
PINS = {key: value["revision"] for key, value in SUITE["components"].items()}


class ReleaseTests(unittest.TestCase):
    def test_current_suite(self):
        g.check_suite(SUITE, SUITE["tag"], PINS)
        for name in ("framealign", "ffmpeg-phalign"):
            text = (ROOT / "Formula" / (name + ".rb")).read_text()
            self.assertIn('  version "' + SUITE["components"]["filter"]["version"] + '"', text.splitlines())
            self.assertIn(PINS["core"], text)
            self.assertNotRegex(text, r"@[A-Z_]+@")
        self.assertIn(PINS["filter"], text)
        self.assertIn(g.FFMPEG, text)
        self.assertIn('bin.install "ffmpeg" => "ffmpeg-phalign"', text)
        self.assertNotIn("sha256 :no_check", text)
        for option in g.configure_options(SUITE["tag"], SUITE["components"]["core"]["version"],
                                          SUITE["components"]["filter"]["version"]):
            self.assertIn(option.replace("@CORE_VERSION@", SUITE["components"]["core"]["version"]), text)

    def test_player_only_release_keeps_both_native_versions(self):
        fields = {"SUITE": "0.2.0-beta.13", "FILTER_VERSION": "0.2.0-beta.10",
                  "CORE_VERSION": "0.3.0-beta.10", "CORE": "a"*40, "FILTER": "b"*40,
                  "CORE_SHA": "c"*64, "FILTER_SHA": "d"*64, "FFMPEG_SHA": g.FFMPEG,
                  "DESKTOP_SHA": "e"*64}
        files = ["Formula/framealign", "Formula/ffmpeg-phalign", "Casks/videobench"]
        recipes = g.render("suite-v" + fields["SUITE"], fields, files)
        for name in files:
            expected = fields["SUITE" if name.startswith("Casks/") else "FILTER_VERSION"]
            self.assertIn('  version "' + expected + '"', recipes[name + ".rb"].splitlines())

    def test_historical_and_current_members(self):
        for version in ("0.2.0-beta.1", "0.2.0-beta.7", "0.2.0-beta.8",
                        "0.2.0-beta.14", "0.2.0-rc.1", "0.2.0", "0.2.2", "0.2.3", "0.3.0", "0.4.0"):
            with self.subTest(version=version):
                old = version in {"0.2.0-beta.1", "0.2.0-beta.7"}
                spec = copy.deepcopy(SUITE)
                tag = "suite-v" + version
                spec.update(tag=tag, version=version, release=g.BASE + "videobench/releases/tag/" + tag)
                components = spec["components"]
                archive = "hls-video-gallery" if version.startswith(("0.2.0", "0.2.2")) else "tapedeck"
                components["gallery"]["source"] = "groovybits/" + archive
                components["videobench"]["revision"] = tag
                rogue = {"source": "groovybits/ffmpeg-roguedetect", "revision": "b" * 40}
                if old:
                    components["rog"] = rogue
                else:
                    components.pop("rog", None)
                pins = {i: c["revision"] for i, c in components.items()}
                self.assertEqual(g.projects(tag), {i: c["source"].split("/")[1] for i, c in components.items()})
                g.check_suite(spec, tag, pins)
                if old:
                    del components["rog"]
                else:
                    components["rog"] = rogue
                with self.assertRaisesRegex(ValueError, "membership"):
                    g.check_suite(spec, tag, {i: c["revision"] for i, c in components.items()})

    def test_reporting_flags_and_contract_formats(self):
        for version in ("0.2.0-beta.7", "0.2.0-beta.8", "0.2.0-rc.1", "0.2.0"):
            flags = g.configure_options("suite-v" + version)
            extra, = [arg.split("=",1)[1].split() for arg in flags if arg.startswith("--extra-cflags=")]
            filters, = [arg.split("=",1)[1].split(",") for arg in flags if arg.startswith("--enable-filter=")]
            self.assertIn("-DFRAMEALIGN_TRACE", extra)
            self.assertIn("-DFRAMEALIGN_REGIONAL", extra)
            enabled = version != "0.2.0-beta.7"
            self.assertEqual("-DFRAMEALIGN_EVENTS" in extra, enabled)
            self.assertEqual("-DFRAMEALIGN_CLOCK_RUNS" in extra, enabled)
            self.assertEqual("setfield" in filters, enabled)
            self.assertEqual("--enable-muxer=framecrc" in flags, enabled)

    def test_cli_defaults_needs_both_native_packages(self):
        for core, adapter, enabled in (("0.4.0", "0.4.0", False), ("0.4.0", "0.6.0", False),
                                       ("0.6.0", "0.4.0", False), ("0.6.0", "0.6.0", True),
                                       ("0.6.0", "0.7.0", True)):
            with self.subTest(core=core, adapter=adapter):
                flags = g.configure_options("suite-v0.7.0", core, adapter)
                extra, = [arg.split("=", 1)[1].split() for arg in flags if arg.startswith("--extra-cflags=")]
                self.assertEqual(extra.count("-DFRAMEALIGN_CLI_DEFAULTS"), int(enabled))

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
