#!/usr/bin/env python3
"""Exercise the actual pair in a Homebrew prefix using only synthetic footage."""
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import os
import subprocess
import sys
import re


def require(condition, message):
    if not condition:
        raise SystemExit(message)


def main():
    if len(sys.argv) != 2:
        raise SystemExit("Usage: python3 scripts/check-installed.py /path/to/homebrew")
    suite = json.loads((Path(__file__).resolve().parents[1] / "native.json").read_text())
    native = suite["components"]["filter"]["version"]
    prefix = Path(sys.argv[1]).resolve(strict=True)
    tools = prefix / "bin"
    for name in ["framealign", "ffmpeg-phalign"]:
        path = (tools / name).resolve(strict=True)
        require(path.parent.name == "bin" and path.parent.parent.parent.name == name
                and path.parent.parent.name.split("_")[0] == native,
                f"{path} does not match native package {native}")
    env = dict(os.environ, PATH=f"{tools}:/usr/bin:/bin:/usr/sbin:/sbin")
    with TemporaryDirectory(prefix="ensomnia-") as work:
        def run(program, *args):
            return subprocess.check_output([tools / program, *args], env=env, cwd=work,
                                           text=True, timeout=60)

        version = suite["components"]["core"]["version"]
        require(run("framealign", "--version").strip() == f"framealign {version}", "Wrong CLI")
        custom = "ffmpeg-phalign"
        require(f"-framealign-{version} " in run(custom, "-version").splitlines()[0], "Wrong bridge")
        names = {r.split()[1] for r in run(custom, "-hide_banner", "-filters").splitlines()
                 if len(r.split()) >= 3}
        for f in ["framealign", "phalign", "audioalign", "avalign", "phash", "libvmaf"]:
            require(f in names, f"Filter missing: {f}")
        if min(tuple(map(int, v.split("-")[0].split("."))) for v in (native, version)) >= (0, 6, 0):
            require("cli_defaults" in run(custom, "-hide_banner", "-h", "filter=framealign"),
                    "Missing standalone tracking profile in the Rust-backed filter")
        for name in ("framealign", "avalign"):
            options = run(custom, "-hide_banner", "-h", "filter=" + name)
            require(re.search(r"buffer_mib.*default 2048\)", options), "Missing 2 GiB default on " + name)
        src = "testsrc2=s=192x108:r=16:d=1"
        run("ffmpeg", "-nostdin", "-v", "error", "-f", "lavfi", "-i", src, "-threads", "1",
            "-c:v", "ffv1", "sample.mkv")
        report = json.loads(run("framealign", "sample.mkv", "sample.mkv"))
        require(report["status"] == "complete" and report["matched_count"] == 16, "CLI failed")
        for metric in ["psnr=stats_file=p.log", "ssim=stats_file=s.log",
                       "libvmaf=log_fmt=json:log_path=v.json"]:
            graph = f"{src},split[a][b];[a][b]framealign[c][d];[c][d]{metric}[out]"
            run(custom, "-nostdin", "-v", "error", "-filter_complex", graph, "-map", "[out]",
                "-f", "null", "-")
        for name in ["p.log", "s.log"]:
            require(len((Path(work) / name).read_text().splitlines()) == 16, f"Check {name}")
        rows = json.loads((Path(work) / "v.json").read_text())["frames"]
        require([r["frameNum"] for r in rows] == list(range(16)), "VMAF frame mismatch")
        if not re.fullmatch(r"0\.2\.0-beta\.[1-7]", suite["version"]):
            for side in (0, 1):
                pads = ["[c]", "[d]"]
                graph = (f"{src},setfield=tff,split[a][b];[a][b]framealign=timeline_events=1:"
                         f"cadence_report=1:max_pairs=12[c][d];{pads[side]}trim=end_frame=7[cut]")
                pads[side] = "[cut]"
                crc = run(custom, "-nostdin", "-v", "error", "-filter_complex", graph,
                          "-map", pads[0], "-map", pads[1], "-threads", "1", "-f", "framecrc", "-")
                streams = [int(row.split(",")[0]) for row in crc.splitlines() if row and not row.startswith("#")]
                require(len(streams) == 19 and streams.count(side) == 7 and streams.count(1-side) == 12,
                        "A downstream trim truncated the other output")
            print("PASS timeline and cadence options, 7/12 then 12/7 independent branch lengths")
        print(f"PASS {suite['tag']} · 16 pairs each for CLI, PSNR, SSIM and VMAF")


if __name__ == "__main__":
    main()
