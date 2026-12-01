# Debugging build and test failures with rattler-build

Checked on Linux with a recent rattler-build. Flags change between releases: check `rattler-build <cmd> --help` and the current docs before relying on anything here.

## Contents

- [1. Reproduce the CI job locally](#1-reproduce-the-ci-job-locally)
- [2. Read the log](#2-read-the-log)
- [3. Debug a failed build interactively](#3-debug-a-failed-build-interactively)
- [4. Fix sources with a patch](#4-fix-sources-with-a-patch)
- [5. Render and solve failures](#5-render-and-solve-failures)
- [6. Test failures](#6-test-failures)
- [7. Stricter checks](#7-stricter-checks)
- [8. Local smoke with GPU](#8-local-smoke-with-gpu)

## 1. Reproduce the CI job locally

Take the exact variant file of the failing job from the feedstock's `.ci_support/` (the job name in the CI log matches the file name):

```bash
rattler-build build --recipe recipe/recipe.yaml -m .ci_support/<job>.yaml \
  --output-dir ./rb-out --log-style plain > build.log 2>&1
```

- Without a variant file, `compiler('c')` / `stdlib('c')` fail to render ("No stdlib found ... add `c_stdlib` to your variant config"). Always pass the CI variant.
- `-c` is rejected together with `-m` (see step 3 of the standard flow in [SKILL.md](../SKILL.md)); put channels in the variant file (`channel_sources`).
- Only the platform you run on can be built natively. For osx/win failures, read the CI log (below) and reason from it; do not try to emulate.
- Redirect to a file and grep: the output is long.

## 2. Read the log

Find the first real error, not the last line (the tail usually repeats rattler-build's own summary and the work directory):

```bash
grep -nE "rror|Could NOT|failed|undefined reference|No such file" build.log | head
```

For a CI log, download it instead of opening the web UI:

```bash
gh run view <run-id> --repo conda-forge/<name>-feedstock --log-failed | grep -nE "rror|Could NOT|failed" | head
```

Typical first errors and where they point:

| Symptom                                          | Usual cause                                                                  |
| ------------------------------------------------ | ---------------------------------------------------------------------------- |
| `Failed to render recipe` / `undefined value`    | Missing variant key, wrong Jinja name.                                       |
| `Could NOT find X` in CMake                      | `X` missing from `host`, or CMake finds the wrong copy.                      |
| Solver conflict in `host`/`run`/test env         | A pin or upper bound; see the pixi bisect in [maintainer.md](maintainer.md). |
| `overlinking` / `overdepending`                  | Missing or extra `run_exports`/runtime dep (section 7).                      |
| Test: `ImportError`, `cannot open shared object` | Missing `run` dependency or wrong `rpath`.                                   |

## 3. Debug a failed build interactively

On a script failure rattler-build prints the work directory and keeps it. The `debug` subcommands reuse that environment (they find it from `--output-dir`; with several builds in one output directory, check which one they pick with `debug workdir`):

```bash
rattler-build debug setup --recipe recipe/recipe.yaml -m .ci_support/<job>.yaml --output-dir ./rb-out  # prepare without running the script
rattler-build debug workdir --output-dir ./rb-out        # print the work directory
rattler-build debug host-add --output-dir ./rb-out zlib  # add a package to the host prefix
rattler-build debug build-add --output-dir ./rb-out ninja
rattler-build debug run --output-dir ./rb-out            # re-run the build script
rattler-build debug shell --output-dir ./rb-out          # interactive shell (needs a TTY, run it yourself; unverified)
```

If `--output-dir` finds no `rattler-build-log.txt`, the debug subcommands stop and ask for `--work-dir <path>` instead.

Loop: failing step -> `host-add` the suspected missing package -> `run` -> if it passes, put the package in the recipe's `requirements.host` and rebuild from scratch. Do not leave a fix that only exists in the debug prefix.

Alternatives without `debug`: `cd <work dir> && source build_env.sh` loads the build environment, `./conda_build.sh` re-runs the script. Add `--keep-build` to keep the directories after a successful build and `--no-build-id` for a stable directory name.

## 4. Fix sources with a patch

After editing files in the work directory of a build with a `url`/`git` source:

```bash
rattler-build debug create-patch --directory "$(rattler-build debug workdir --output-dir ./rb-out)" \
  --name <nnnn-description> --patch-dir recipe --exclude "build/**" [--dry-run]
```

- It writes `recipe/<name>.patch`; the tested version appended a second `.patch` suffix when `--name` already had one, so pass the name without the suffix and check the file name.
- `path` sources are not supported ("not implemented yet"): the command reports no changes.
- `--exclude` your build directory, otherwise build output ends up in the patch.
- Then add the file under `source.patches` and rebuild.

## 5. Render and solve failures

```bash
rattler-build build --recipe recipe/recipe.yaml -m .ci_support/<job>.yaml --render-only --with-solve
```

Prints the rendered recipe (JSON) and the resolved build/host environments without building. Use it to check Jinja, selectors, `run_exports` expansion and which version the solver picked. For the test environment, bisect with pixi as in [maintainer.md](maintainer.md); do not use micromamba (its sharded repodata can lag the CDN, see [maintainer.md](maintainer.md)).

## 6. Test failures

Run the tests of an already built package without rebuilding it:

```bash
rattler-build test --package-file ./rb-out/<subdir>/<pkg>-<version>-<build>.conda
```

`rattler-build test` runs only the tests baked into the package (`info/test/`), so editing `tests:` in the recipe has no effect on it: rebuild to pick up changed tests. Use `--test-index <N>` to run a single test. To iterate fast, reproduce the failing command by hand in a pixi/conda environment created from the package and its test requirements, fix it, then rebuild once.

rattler-build caches packages by name, version and build string (`~/.cache/rattler/cache/pkgs`). A stale entry from an earlier build can run old tests or install old files. After changing a test or a script that a package ships, bump the build number or delete that cache entry, and check in the log that the new test ran.

## 7. Stricter checks

Turn silent warnings into errors while fixing, so CI does not surprise you:

- `--error-overlapping-files`: two outputs ship the same file.
- `--error-unused-staging-files`: a `staging:` output has files no package picked up.
- `--error-prefix-in-binary`: a binary embeds the host prefix.
- Overlinking/overdepending: read the lines `rattler-build` prints after the build; fix with `ignore_run_exports`, `ignore_run_exports.by_name`, or a missing `run_exports` on the library recipe (see [recipe-quality.md](recipe-quality.md)).

## 8. Local smoke with GPU

- Build with `rattler-build`, then use the output directory as a local channel in a scratch pixi project to run the real tests against the built packages. Prefer this to the `pixi-build` backend: in one setup (pixi 0.78, pixi-build-rattler-build 0.4.7, recipe with a `staging:` output) the staging host solve dropped conda-forge (`No candidates were found for pip *`) while `rattler-build` alone worked. Not reproduced on pixi 0.85.0 because an unrelated solve conflict stopped it earlier: `unverified`, retest before reporting it upstream.
- Pick a `cuda-version` that the local driver supports (`nvidia-smi` shows the maximum). A stale `~/.cache/warp` (or similar kernel cache) can break loading after a driver or CUDA change: clear it before debugging further.
- Some test suites lock a process-wide device on first use. Run CPU and CUDA cases in separate processes (once per device) instead of one pytest run.
