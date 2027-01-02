"""Generate the paired CLI and filter from their own immutable release tags."""
import argparse
import json
from pathlib import Path
import re

import generate as g


def generate(repos, version, out):
    g.require(re.fullmatch(g.STABLE, version) and not out.exists(),
              "Use a stable component version and a fresh output directory")
    tag = "suite-v" + version
    fields = {"CORE_VERSION": version, "FILTER_VERSION": version, "FFMPEG_SHA": g.FFMPEG}
    components = {}
    for key in ("core", "filter"):
        name = g.PROJECTS[key]
        pin = g.tag_commit(repos, name, tag)
        item = dict(source="groovybits/" + name, revision=pin, crate=name, version=version)
        archive = g.fetch(g.BASE + name + "/archive/" + pin + ".tar.gz")
        g.check_source(archive, repos/name, item)
        item["sha256"] = g.sha(archive)
        fields[key.upper()] = pin
        fields[key.upper() + "_SHA"] = item["sha256"]
        components[key] = item
    recipes = g.render(tag, fields, ["Formula/framealign", "Formula/ffmpeg-phalign"])
    (out / "Formula").mkdir(parents=True)
    for path, contents in recipes.items():
        (out/path).write_text(contents)
    (out/"native.json").write_text(json.dumps(dict(tag=tag, components=components), indent=2) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repos", required=True, type=Path)
    parser.add_argument("--version", required=True)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    generate(args.repos, args.version, args.output)
