# Updating the tap

## Publish a native pair

Run `python3 scripts/native.py --repos /path/to/repos --version 1.2.0 --output /new/directory` with local framealign and ffmpeg-phalign checkouts. Each source archive must match its verified release tag. Copy Formula and native.json together. Verify the recipes and run the installed checks below. Publish as soon as the native checks pass. App and gallery releases have independent timelines.

## Record a suite snapshot

Retain the separate native pins when the application release references older components. Never replace a newer native pair with older generated recipes.


Follow the [VideoBench release checklist](https://github.com/groovybits/videobench/blob/main/RELEASE-CHECKLIST.md) and [suite roadmap](https://ensomnia.net/lab/roadmap/). Prepare a [focused tap branch](CONTRIBUTING.md) and verify the published VideoBench release and each component tag before merging. The tap tracks that release in [suite.json](suite.json) and publishes through `main`. There is no fifth suite tag or separate tap GitHub release. Check the tap for every release.

* For a player or app build without a new suite tag, keep the existing suite manifest and formulae. Check the links to Downloads and the installation guide.
* For each stable suite from 1.4.0 onward, verify the VideoBench suite tag first. For each companion use `suite-v` followed by its own version from the tagged manifest. Reuse the existing release when its version and commit stay the same. Never move a published tag. If a commit changes, require a new component version and tag. Earlier suites and supported prereleases use a common tag in all source repositories.
* Compare tag selection with [VideoBench’s release tools](https://github.com/groovybits/videobench/blob/main/tools/suite_members.py). Each resolved GitHub commit must equal the corresponding local tag commit and companion pin. Stop on any discrepancy.

For suite 1.4.0, VideoBench uses `suite-v1.4.0`. FrameAlign, FFmpeg PHAlign and TapeDeck each use `suite-v1.1.0`.

## Verify a published release

Use Python 3.11+, git, curl and a fresh independent checkout with the required release tags in one parent directory. Use the four repositories `framealign`, `ffmpeg-phalign`, `tapedeck` and `videobench` for 0.2.3 and later. Pass that directory as `REPOS`. The generator reads their Git objects without switching branches or checking out files. It downloads public sources and creates a new output directory. It never edits the active tap or publishes anything.

```sh
TAG=suite-v1.4.0
OUT="$(mktemp -d)/snapshot"
python3 -B scripts/generate.py --repos "$REPOS" --tag "$TAG" --output "$OUT"
python3 -B scripts/test_generate.py
diff -ru Formula "$OUT/Formula"
diff -u suite.json "$OUT/suite.json"
HOMEBREW_DEVELOPER=1 HOMEBREW_NO_AUTO_UPDATE=1 HOMEBREW_NO_INSTALL_FROM_API=1 \
  brew ruby scripts/verify.rb "$OUT"
```

Use the new VideoBench tag on later runs. A manifest diff is expected for a new suite. On a release that keeps both native components, expect no formula diff. The generator compares the public and local tag commits for that release, the released suite manifest, its published checksum, the tagged source, the web matcher, both Cargo manifests and the complete archive file lists and contents. FFmpeg 9.0.1 has an independent SHA-256 pin. Both Rust outputs use the same locked, offline build. Review changes to the patch set, dependencies, library versions, supported architectures and [configure flags](scripts/configure.json) before updating future releases. Keep the FFmpeg binary name separate. No package may replace the system's generic FFmpeg command.

If there is a public `VideoBench-macOS.zip`, add `--team-id "$EXPECTED_TEAM_ID"` to the generator. Use a team identifier verified independently of the download. The generator requires the archive checksum from the release's SHA256SUMS, the public bundle identity, player version, browser matcher, bundled files from the exact tagged source, signature, Apple assessment, stapled ticket and both macOS architecture slices. This check requires macOS and Apple's tools. If the signed archive is absent, the two CLI formulae can still be generated. Never ship an ad hoc preview as an official cask. Never update an earlier cask to point to an unverified ZIP. If the tap already includes a cask, keep its release coordinated with the command-line packages.

Starting with 0.6.0, the generator adds `FRAMEALIGN_CLI_DEFAULTS` when both native packages support standalone tracking. The installed check verifies the `cli_defaults` option in the FFmpeg filter.

The Beta 8 build keeps the tracing and regional options and adds `FRAMEALIGN_CLOCK_RUNS` and `FRAMEALIGN_EVENTS` to match the Rust ABI. The FFmpeg checks use `setfield` for a known field order and `framecrc` to count each output independently. Historical recipes retain their earlier configuration. Verify the flag names against the tagged filter's `build-bridge.sh` whenever the core changes.

## Stage and verify

Both formulae use `components.filter.version` from the suite manifest. The CLI and bridge identify the linked `components.core.version`. A verified desktop cask follows the suite version. For a player or gallery update, refresh `suite.json` and compare both generated recipes byte for byte with the previous pair. Reuse installed packages only when both source revisions, checksums and recipes match. If either native source changes, review the native package version before rollout.

Review the generated `Formula/`, `suite.json` and, where available, `Casks/` together. Commit the manifest and any recipe changes together. Keep byte-identical formulae at their existing versions. A suite-only update needs no package rebuild or forced user upgrade. Test in a disposable macOS environment from the committed tap root.

```sh
brew tap groovybits/ensomnia "file://$PWD"
brew install --build-from-source groovybits/ensomnia/framealign groovybits/ensomnia/ffmpeg-phalign
brew test groovybits/ensomnia/framealign
brew test groovybits/ensomnia/ffmpeg-phalign
```

Record the architecture and report only the platforms tested. Confirm the older release can upgrade. Check the CLI and filter versions against suite.json, run the actual coordinated native checks, compare installed paths with any local wrappers, and confirm that ordinary FFmpeg still works. On candidates with a verified cask, install it on the clean runner with `brew install --cask groovybits/ensomnia/videobench` and check the running app and its player assets. Never use the force flag to overwrite an existing app. Confirm signed artifacts, website and local installations separately.

The formula DSL check verifies the recipes load. It does not build, install or test the packages. Record each platform, release tag, tests and actual install results before announcing availability.

## Roll out

Publish the reviewed tap change after its checks pass. Use `brew tap groovybits/ensomnia` on regular installations. To switch an existing file-based test tap to a published origin, use `brew tap --custom-remote groovybits/ensomnia https://github.com/groovybits/homebrew-ensomnia.git` and check `brew tap-info groovybits/ensomnia`. Verify the canary install from the public origin. Keep the previous release snapshot and checksums for rollback.

For an upgrade rehearsal, record both currently linked paths, keep a copy of the matching tap revision and retain the previous kegs. Run the upgrades in order so FFmpeg can verify and link the new Rust library.

```sh
export HOMEBREW_NO_INSTALL_CLEANUP=1
brew upgrade groovybits/ensomnia/framealign
brew upgrade groovybits/ensomnia/ffmpeg-phalign
brew list --versions framealign ffmpeg-phalign
```

Verify both programs together before changing any local launchers. Keep the previous kegs until both new tools and the demos pass. If either upgrade fails, use both recorded executable paths for the previous suite and restore both packages from the previous tap revision before promoting the new pair.

## Check the linked programs together

Run this in the tap checkout matching the installed suite, on both build architectures.

```sh
python3 -IB scripts/check-installed.py "$(brew --prefix)"
```

This uses a temporary directory and synthetic video. It checks the installed release directories, CLI and bridge version, filters, and 16 expected rows for each of the CLI, PSNR, SSIM and VMAF. From Beta 8, the check also enables cadence and timeline reporting, limits output to 12 pairs, then trims just one branch to seven frames. The other branch must still deliver all 12 frames in either direction. It can diagnose an existing installation even when Homebrew pauses its own test to request dependency upgrades. Record that separately. A direct check does not cover dependency resolution or a clean install.

## Resume a rollout

Leave the next maintainer or agent the branch, commit, pull request, suite tag, source and recipe checksums, architectures tested, install and upgrade results, blocker and next action. Recheck the public tap commit and installed paths before retrying. If generation or verification fails, keep the prior snapshot. If a published upgrade breaks, use the [previous pair](#roll-out) and correct the tap through a reviewed change. Preserve each published source tag, including tags reused by later suites.
