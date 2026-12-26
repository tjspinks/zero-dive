# OpenFly comparison • Mac handoff

The branch experiment/openfly-abc adds bench files only. No product defaults change.
ZeroDive base fd49900bae29a22d4605daefb2f3320e42738804.
OpenFly source dc157e734c45db40f01ade90a799ff16ba557b5f, read by git show from a local clone.
Keep [OpenSky Hybrid](https://github.com/tjspinks/opensky/tree/63d70e5c4dee77674944895c71b455a29471897b)
as the second consumer. Preserve its hybrid-live-mac branch and compare separately.

## What runs

* A uses the original ZeroDive Picture.changed method, including its 120 × 80 close check.
* B replaces that method with a nomination by the pinned Swift Eyes.scan on the same window.
* C adds an independent action-centered 120 × 80 patch to B. Three pixels with any RGB channel delta above 20 suffice. This prototype changes sensitivity as well as adding the patch. Use an additional original-threshold control before attributing effects to direction alone.

Live runs retain the accessibility path, full-detail fallback and weak-evidence handling. A nomination never proves success. B and C reset Eyes per Picture and latch changes within that action. They use ZeroDive's capture cadence and coordinates. This isolates one decision point. Continuous ScreenCaptureKit, Apple Vision OCR, model calls and persistent tracking are outside this first comparison. Rebuilding the grids per Picture adds overhead. A has no detector counters.

## Reproduce the first check

From the fork root with NumPy installed, run the commands below. Use a fresh checkout of this branch and a full OpenFly clone next to it.

```sh
python3 bench/openfly_abc.py > reference.jsonl
diff -u bench/openfly_reference.jsonl reference.jsonl
```

On Linux the replay takes the original Python routines directly from the fork via AST and uses a two-frame NumPy translation of the first Swift nomination for B and C. The ten fixtures are independent grayscale frames at 960 × 600, with the interaction at (480,300). They exercise only Picture.changed. Of seven intended changes A flagged 2, B flagged 4 and C flagged 6. Each flagged one of three distractors. These deliberately threshold-sensitive examples cannot predict task success. Both native parity and live results are pending.

## Mac sequence

Use Apple silicon with Xcode command line tools and the fork's [Mac setup](../docs/mac.md). Use a clean personal test account, one display, identical scaling, apps, permissions and starting windows. The upstream control suite drives real input, opens and closes apps, uses a test confirmation callback and temporarily takes control of the mouse. Keep real documents and accounts closed. The harness suppresses fixture screenshots. Keep local logs private since they can contain window text.

```sh
set -e
.venv/bin/python bench/openfly_abc.py --openfly ../openfly > native.jsonl
diff -u bench/openfly_reference.jsonl native.jsonl
.venv/bin/python bench/openfly_matrix.py --openfly ../openfly --out "$HOME/abc-01" --isolated-desktop
```

Investigate parity failures before live testing. The runner prompts for a desktop reset before each mode. It runs bench/mac_test.py control in separate processes using the same tasks, with no paid model. Inspect runs.json, summary.json and per-mode logs. The suite can include multiple checks per task. A failed check returns nonzero. A mismatched sequence, absent report or unused B/C visual path invalidates the comparison. If accessibility short-circuits every visual call, add controlled canvas tasks in all modes and report those separately. Repeat with --order BCA and CAB in fresh directories. Record macOS, hardware, display, dependencies and SHAs. Compare matched outcomes and elapsed time, retaining failures.

## Follow-up work

1. Independently reproduce the native replay, then the matched control suite. Report added and lost checks, false reactions, and any skipped coverage. Keep the baseline pinned.
2. Add a continuous stream variant with timestamped observations, a directed region and a check for stale data. Compare it on controlled transient notifications, scrolling and simultaneous distractors. Measure p50/p95 latency, dropped observations and CPU.
3. Use the same fixtures on OpenSky Hybrid in an isolated worktree. Preserve its existing capture consent and stop controls. Separate app-specific outcomes from detector results.
4. Only after the controlled runs, compare identical agent prompts with a fixed model and record calls, screenshots, tokens and cost. The upstream Windows 56-task result is not a Mac baseline.
