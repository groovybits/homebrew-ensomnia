# Ensomnia Labs on Homebrew

**Perception Studio · Light, sound, context.**

Use these macOS packages to compare two videos and pass corresponding pictures to quality filters. [Try the browser player](https://ensomnia.net/lab/videobench/) or [read the historical 1.1.0 manuals](https://ensomnia.net/lab/manuals/).

[FrameAlign 1.2.0](https://github.com/groovybits/framealign/releases/tag/suite-v1.2.0) and [FFmpeg PHAlign 1.2.0](https://github.com/groovybits/ffmpeg-phalign/releases/tag/suite-v1.2.0) can compare two ten-second 1080p30 clips with the default 2 GiB picture buffer. Run `ffmpeg-phalign -hide_banner -h filter=framealign` and look for `buffer_mib` with `default 2048`. Both clips share that budget. Allow extra memory for decoding and scoring.

**Want the app?** [Download VideoBench 2.1.0 for Mac](https://ensomnia.net/lab/downloads/#mac-download) for Intel or Apple silicon on macOS 14 or later. The signed and notarized disk image includes the desktop app. This tap installs command-line tools.

[Internal TestFlight for iPhone, iPad and Mac Catalyst](https://ensomnia.net/lab/downloads/#apple-store) · [Android and Windows web apps](https://ensomnia.net/lab/downloads/#install) · [Camera and device guide](https://ensomnia.net/lab/features/#use-cases)

## Install the command-line tools

This is an independent [Homebrew tap](https://docs.brew.sh/How-to-Create-and-Maintain-a-Tap). Review the [FrameAlign](Formula/framealign.rb) and [FFmpeg](Formula/ffmpeg-phalign.rb) recipes before installing. The tools build from pinned sources. Allow time for Rust, the FFmpeg build and their dependencies.

```sh
brew tap groovybits/ensomnia
brew install groovybits/ensomnia/framealign groovybits/ensomnia/ffmpeg-phalign
brew test groovybits/ensomnia/framealign
brew test groovybits/ensomnia/ffmpeg-phalign
```

If Homebrew requests [trust](https://docs.brew.sh/Manpage#trust-options-target-), review the exact recipes and approve only the packages you intend to run.

```sh
brew trust --formula groovybits/ensomnia/framealign groovybits/ensomnia/ffmpeg-phalign
```

If Cargo and rustc are already installed outside Homebrew, build FrameAlign first with `brew install --with-existing-rust groovybits/ensomnia/framealign`. Then install the FFmpeg package. The normal recipe uses Homebrew Rust.

* **framealign** analyzes two clips. Its JSON report includes timing, accepted pairs and gaps. Use `framealign --help` for the audio fingerprint, relative audio delay and A/V modes. This command uses the ordinary `ffmpeg` and `ffprobe` programs for input.
* **ffmpeg-phalign** is a separate FFmpeg build with FrameAlign, PHAlign, AudioAlign, AVAlign, pHash and libvmaf. It links the matching Rust library. It leaves stock FFmpeg and ffprobe in place. This build is for analysis and supports a subset of encoders and decoders. See the [FFmpeg project](https://github.com/groovybits/ffmpeg-phalign) for input limits.

Check for an older manual installation earlier in your shell's search path. The following commands identify the specific programs Homebrew installed.

```sh
type -a framealign ffmpeg-phalign
"$(brew --prefix groovybits/ensomnia/framealign)/bin/framealign" --version
"$(brew --prefix groovybits/ensomnia/ffmpeg-phalign)/bin/ffmpeg-phalign" -hide_banner -h filter=framealign
```

To run a quick [generated clip check](RELEASING.md#check-the-linked-programs-together) with Python 3, use the tap matching the installed version.

```sh
python3 -IB "$(brew --repository groovybits/ensomnia)/scripts/check-installed.py" "$(brew --prefix)"
```

## Try a comparison

This example uses two short, local clips of the same material with matching dimensions and limited-range 8-bit 4:2:0 video. The filter buffers both inputs and accepts up to 2,048 pictures per input and 268,435,456 combined pixels. The example generates a JSON report and then measures the accepted pairs with VMAF. Choose new output filenames for each run.

```sh
framealign reference.mp4 encode.mp4 -o pairs.json
ffmpeg-phalign -i reference.mp4 -i encode.mp4 \
  -filter_complex '[0:v][1:v]framealign=cli_defaults=1[ref][enc];[enc][ref]libvmaf=log_fmt=json:log_path=vmaf.json[v]' \
  -map '[v]' -f null -
```

With the 1.2.0 pair, `framealign=cli_defaults=1` selects standalone tracking in the Rust-backed FFmpeg filter. To compare the two paths, supply the same 8-bit working pictures to both. Check for this option with `ffmpeg-phalign -hide_banner -h filter=framealign`.

For two complete recordings, `framealign=file_recovery=1:guard_replays=1` can withhold repeated passages after long edits. Repeats shorter than six pictures can still pass. Review the original positions and gaps before scoring.

FrameAlign accepts the reference first. VMAF accepts the distorted video first. Check the coverage of the actual filter run alongside the scores. A high score for a handful of pairs says little about the rest of the clip.

### Encoding experiments

Use this pair with the [VideoBench experiment runner](https://github.com/groovybits/videobench/blob/suite-v2.1.0/EXPERIMENTS.md) to compare local encodes and repeat saved settings. The runner comes with VideoBench and uses the regular FFmpeg installation to encode the variants. Available encoders depend on that FFmpeg build.

### Matched quality reports

With both tools installed and Python 3 available, score the accepted pairs and save the complete report in a single command.

```sh
framealign --vmaf -o quality.json reference.mp4 encode.mp4
```

Use [the supported input profile](https://github.com/groovybits/videobench/blob/suite-v2.1.0/NATIVE-VMAF.md) for this mode. It covers short, progressive 1080p BT.709 SDR MP4s. See `framealign --vmaf --help` for the exact limits. Open the report in [VideoBench](https://ensomnia.net/lab/videobench/) to inspect the original frame numbers, unmatched intervals and per-pair scores.

## Update together

The [native manifest](native.json) pins both tools. The [suite manifest](suite.json) records the separate application release. [TapeDeck 1.1.0](https://github.com/groovybits/tapedeck/tree/suite-v1.1.0) is distributed separately.

To upgrade older installations, run the following commands.

```sh
brew update
export HOMEBREW_NO_INSTALL_CLEANUP=1
brew upgrade groovybits/ensomnia/framealign
brew upgrade groovybits/ensomnia/ffmpeg-phalign
brew test groovybits/ensomnia/framealign
brew test groovybits/ensomnia/ffmpeg-phalign
```

Keep the previous packages until both upgrades pass. The current build supports `timeline_events=1`, `cadence_report=1` and `max_pairs` in the `framealign` filter. The [linked program check](RELEASING.md#check-the-linked-programs-together) tests those options with independent FFmpeg outputs.

See the [release procedure](RELEASING.md) for source checks and archive verification. [Roadmap](https://ensomnia.net/lab/roadmap/)

[Contribute to the tap](CONTRIBUTING.md) · [Suite release checklist](https://github.com/groovybits/videobench/blob/main/RELEASE-CHECKLIST.md)
