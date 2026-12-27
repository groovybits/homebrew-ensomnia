#!/usr/bin/env python3
"""Render a new, reviewable Homebrew tap snapshot from a published suite."""
import argparse
import hashlib
import io
import json
import os
import plistlib
import re
import stat
import subprocess
import tarfile
import tempfile
import tomllib
import zipfile
from pathlib import Path, PurePosixPath

HERE = Path(__file__).resolve().parent
PROJECTS = {"core": "framealign", "filter": "ffmpeg-phalign",
            "gallery": "tapedeck", "videobench": "videobench"}
FFMPEG = "cf38e0e28c7e5605942c4a77755349b0145804a397af37eb1fb4c77cb237f635"
BASE = "https://github.com/groovybits/"
APP = "VideoBench-macOS.zip"
STABLE = r"(?:0|[1-9][0-9]*)(?:\.(?:0|[1-9][0-9]*)){2}"


def require(condition, detail):
    if not condition:
        raise ValueError(detail)


def command(*args):
    return subprocess.check_output(args, timeout=120, env={**os.environ, "GIT_TERMINAL_PROMPT": "0"})


def fetch(url, limit=24 << 20):
    body = command("curl", "-q", "-fsSL", "--proto", "=https", "--proto-redir", "=https",
                   "--max-time", "110", "--max-filesize", str(limit), url)
    require(0 < len(body) <= limit, "Invalid response size")
    return body


def sha(data):
    return hashlib.sha256(data).hexdigest()


def historical(tag):
    require(re.fullmatch(rf"suite-v{STABLE}(?:-(?:beta|rc)\.[1-9][0-9]*)?", tag), "Bad tag")
    return bool(re.fullmatch(r"suite-v0\.2\.0-beta\.[1-7]", tag))


def projects(tag):
    """Use the requested release line independently of the manifest's claimed members."""
    members = PROJECTS.copy()
    if historical(tag):
        members["rog"] = "ffmpeg-roguedetect"
    if tag.split("-")[1] in {"v0.2.0", "v0.2.1", "v0.2.2"}:
        members["gallery"] = "hls-video-gallery"
    return members


def configure_options(tag, core=None, adapter=None):
    options = json.loads((HERE / "configure.json").read_text())
    if historical(tag):
        # Keep historical FFmpeg binaries reproducible with the older Rust ABI.
        options = [arg.replace(" -DFRAMEALIGN_CLOCK_RUNS -DFRAMEALIGN_EVENTS", "")
                   .replace(",setfield", "") for arg in options if arg != "--enable-muxer=framecrc"]
    # The capability follows the two native packages, even for player-only releases.
    elif all(tuple(map(int, v.split("-")[0].split("."))) >= (0, 6, 0)
             for v in (core or tag.removeprefix("suite-v"), adapter or tag.removeprefix("suite-v"))):
        options = [arg + " -DFRAMEALIGN_CLI_DEFAULTS" if arg.startswith("--extra-cflags=") else arg
                   for arg in options]
    return options


def component_tags(spec, tag):
    """Follow VideoBench's component tag policy without importing downloaded code."""
    members = projects(tag)
    version = tag.removeprefix("suite-v")
    require(spec["tag"] == tag and spec["version"] == version, "Suite version mismatch")
    require(set(spec["components"]) == set(members), "Unexpected suite membership")
    refs = dict.fromkeys(members, tag)
    if "-" in version:
        return refs
    suite_version = tuple(map(int, version.split(".")))
    if suite_version < (1, 4, 0):
        return refs
    for key in members:
        if key == "videobench":
            continue
        component = spec["components"][key].get("version")
        require(isinstance(component, str) and re.fullmatch(STABLE, component),
                "Invalid stable version for " + key)
        require(tuple(map(int, component.split("."))) <= suite_version,
                "Component newer than suite: " + key)
        refs[key] = "suite-v" + component
    return refs


def tag_commit(repos, name, tag):
    ref = "refs/tags/" + tag
    local = command("git", "-C", repos/name, "rev-parse", ref + "^{commit}").decode().strip()
    lines = command("git", "-c", "credential.helper=", "ls-remote", "--tags",
                    BASE + name + ".git", ref, ref + "^{}").decode().splitlines()
    public = {line.split()[1]: line.split()[0] for line in lines}
    require(public.get(ref + "^{}", public.get(ref)) == local, "Tag mismatch in " + name + " at " + tag)
    return local


def tags(repos, tag):
    members = projects(tag)
    player = members["videobench"]
    pins = {"videobench": tag_commit(repos, player, tag)}
    # Read the verified player tag before selecting any companion tag.
    raw = command("git", "-C", repos/player, "show", pins["videobench"] + ":suite.json")
    spec = json.loads(raw)
    for key, ref in component_tags(spec, tag).items():
        if key != "videobench":
            pins[key] = tag_commit(repos, members[key], ref)
    check_suite(spec, tag, pins)
    return pins, raw


def release_hash(checksums, file):
    entries = [line.split()[0] for line in checksums.decode().splitlines()
               if re.fullmatch(r"[0-9a-f]{64} [ *]" + re.escape(file), line)]
    require(len(entries) == 1, "Missing or duplicate SHA256SUMS entry for " + file)
    return entries[0]


def check_suite(spec, tag, pins):
    version = tag.removeprefix("suite-v")
    require(spec["tag"] == tag and spec["version"] == version, "Suite version mismatch")
    require(spec["release"] == BASE + "videobench/releases/tag/" + tag, "Unexpected release URL")
    members = projects(tag)
    require(set(spec["components"]) == set(members) == set(pins), "Unexpected suite membership")
    for key, name in members.items():
        item = spec["components"][key]
        require(item["source"] == "groovybits/" + name and
                item["revision"] == (tag if key == "videobench" else pins[key]), "Incorrect pin for " + name)
        if key in {"core", "filter"}:
            require(item["crate"] == name and re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+(?:-[.a-z0-9-]+)?",
                                                            item["version"]), "Invalid crate identity")
    core = spec["components"]["core"]
    require(spec["browser_matcher"] == {k: core[k] for k in ("source", "version", "revision")},
            "Browser and native revisions differ")
    require(set(spec["components"]["filter"]["filters"]) ==
            {"framealign", "phalign", "audioalign", "avalign"}, "Unexpected filter set")


def check_source(archive, repo, item):
    # A checksum is recorded only after every source file agrees with the local tagged tree.
    objects = {}
    tree = command("git", "-C", repo, "ls-tree", "-r", "-z", item["revision"])
    for row in tree.split(b"\0")[:-1]:
        props, name = row.split(b"\t", 1)
        mode, kind, digest = props.decode().split()
        require(kind == "blob" and mode in ("100644", "100755"), "Unsupported Git entry")
        objects[name.decode()] = (digest, mode == "100755")
    prefix = repo.name + "-" + item["revision"] + "/"
    package = None
    with tarfile.open(fileobj=io.BytesIO(archive), mode="r:gz") as tar:
        for m in tar:
            if m.isdir():
                continue
            require(m.isfile() and m.name.startswith(prefix) and m.size <= 16 << 20, "Bad source entry")
            path = m.name[len(prefix):]
            data = tar.extractfile(m).read()
            blob = hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()
            require(objects.pop(path, None) == (blob, bool(m.mode & 0o111)), "Archive mismatch at " + path)
            if path == "Cargo.toml":
                package = tomllib.loads(data.decode())["package"]
    require(not objects and package and package["version"] == item["version"] and
            package["name"] == item["crate"], "Incomplete source or crate mismatch")


def desktop(payload, team, spec, repo, pin):
    require(re.fullmatch(r"[A-Z0-9]{10}", team), "Use a verified Apple Developer team identifier")
    root = "VideoBench.app/Contents/"
    resources = root + "Resources/"
    with zipfile.ZipFile(io.BytesIO(payload)) as z:
        require(len(z.namelist()) == len(set(z.namelist())) and
                sum(t.file_size for t in z.infolist()) < 256 << 20, "Invalid ZIP size or duplicate entries")
        for item in z.infolist():
            path = PurePosixPath(item.filename)
            require(path.parts and path.parts[0] == "VideoBench.app" and ".." not in path.parts and
                    "\\" not in item.filename and not stat.S_ISLNK(item.external_attr >> 16), "Unsafe ZIP")
        info = plistlib.loads(z.read(root + "Info.plist"))
        require(info["CFBundleIdentifier"] == "net.ensomnia.videobench.desktop" and
                info["CFBundleShortVersionString"] == spec["version"].split("-")[0],
                "Wrong product, version or preview build")
        manifest = json.loads(z.read(resources + "release-manifest.json"))
        require(manifest["upstreamUIVersion"] == spec["version"] and
                manifest["browserMatcher"] == spec["browser_matcher"], "Desktop player pin mismatch")
        records = manifest["files"]
        revision = "sha256:" + sha(json.dumps(records, sort_keys=True, separators=(",", ":")).encode())
        require(records and manifest["upstreamRevision"] == revision, "Desktop revision mismatch")
        prefix = resources + "Web/"
        paths = {name[len(prefix):] for name in z.namelist() if name.startswith(prefix) and not name.endswith("/")}
        require(len(records) == len(paths) and paths == {row["path"] for row in records}
                and "lab/videobench/index.html" in paths, "Desktop file list mismatch")
        for row in records:
            path = row["path"]
            data = z.read(prefix + path)
            require(path.startswith("lab/") and len(data) == row["size"] and sha(data) == row["sha256"]
                    and data == command("git", "-C", repo, "show", pin + ":" + path),
                    "Desktop asset mismatch at " + path)
    with tempfile.TemporaryDirectory() as directory:
        archive = Path(directory)/APP
        archive.write_bytes(payload)
        app = Path(directory)/"VideoBench.app"
        command("/usr/bin/ditto", "-xk", archive, directory)
        command("/usr/bin/codesign", "--verify", "--deep", "--strict", "-R",
                'anchor apple generic and certificate leaf[subject.OU] = "' + team + '"', app)
        command("/usr/sbin/spctl", "--assess", "--type", "execute", app)
        command("/usr/bin/xcrun", "stapler", "validate", app)
        command("/usr/bin/lipo", app/"Contents/MacOS/VideoBench", "-verify_arch", "arm64", "x86_64")


def render(tag, fields, files):
    """Return recipe text. Publication checks live in generate()."""
    fields = fields.copy()
    fields["OPTIONS"] = ",\n           ".join(map(json.dumps, configure_options(
        tag, fields["CORE_VERSION"], fields["FILTER_VERSION"])))
    rendered = {}
    for name in files:
        text = (HERE/(Path(name).name + ".rb.in")).read_text()
        for key in ["OPTIONS", *fields]:
            text = text.replace("@" + key + "@", fields[key])
        require(not re.search(r"@[A-Z_]+@", text), "Unexpanded field")
        rendered[name + ".rb"] = text
    return rendered


def generate(repos, tag, out, team=None):
    require(not out.exists(), "Use a fresh output directory")
    pins, tagged = tags(repos, tag)
    repo = repos/"videobench"
    release = BASE + "videobench/releases/download/" + tag + "/"
    checksums = fetch(release + "SHA256SUMS", 65536)
    data = fetch(release + "suite.json", 65536)
    require(sha(data) == release_hash(checksums, "suite.json") and data == tagged,
            "Release manifest differs from tag")
    spec = json.loads(data)
    fields = {"SUITE": spec["version"], "FFMPEG_SHA": FFMPEG,
              "CORE_VERSION": spec["components"]["core"]["version"],
              "FILTER_VERSION": spec["components"]["filter"]["version"]}
    require(sha(fetch("https://ffmpeg.org/releases/ffmpeg-9.0.1.tar.xz")) == FFMPEG, "FFmpeg hash mismatch")
    for name in ["core", "filter"]:
        path = repos/PROJECTS[name]
        archive = fetch(BASE + path.name + "/archive/" + pins[name] + ".tar.gz")
        check_source(archive, path, spec["components"][name])
        fields[name.upper()] = pins[name]
        fields[name.upper() + "_SHA"] = sha(archive)
    files = ["Formula/framealign", "Formula/ffmpeg-phalign"]
    if team:
        fields["DESKTOP_SHA"] = release_hash(checksums, APP)
        payload = fetch(release + APP, 128 << 20)
        require(sha(payload) == fields["DESKTOP_SHA"], "Wrong desktop archive")
        desktop(payload, team, spec, repo, pins["videobench"])
        files.append("Casks/videobench")
    else:
        require(not any(s.endswith(" " + APP) for s in checksums.decode().splitlines()),
                "Desktop release available. Verify with --team-id before updating the tap.")
    rendered = render(tag, fields, files)
    out.mkdir()
    for path, text in rendered.items():
        (out/path).parent.mkdir(exist_ok=True)
        (out/path).write_text(text)
    (out/"suite.json").write_bytes(data)
    print("Verified", tag, "and generated", *files)
    if not team:
        print("Desktop cask withheld. No public signed desktop asset in this release.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repos", type=Path, required=True)
    parser.add_argument("--tag", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--team-id", help="Expected Apple Developer Team ID for the public desktop release")
    args = parser.parse_args()
    generate(args.repos, args.tag, args.output, args.team_id)
