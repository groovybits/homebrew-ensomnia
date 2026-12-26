# Contributing to the Ensomnia tap

Start with `git status --short --branch` and `git rev-parse HEAD`. Preserve existing work and create a focused branch from current `main`. For recipe changes, edit the [FrameAlign](scripts/framealign.rb.in) or [FFmpeg](scripts/ffmpeg-phalign.rb.in) template and review [configure flags](scripts/configure.json). Rebuild the snapshot with the [release procedure](RELEASING.md) so the next generation preserves your changes.

Run these offline checks from the tap root with Python 3.11 or newer.

```sh
python3 -B scripts/test_generate.py
git diff --check
```

Open a pull request to `main` with the source suite, recipe changes and results. Separate offline checks from clean installs and upgrades. Use generated test data. Keep private paths, credentials, signing material and signed URLs out of Git and reports.
