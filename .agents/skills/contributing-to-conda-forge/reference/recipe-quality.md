# Recipe quality rules

Rules that reviewers ask for most often when a recipe is fixed or created, in v1 (`recipe.yaml`) syntax. Each rule has a reason and a check. Items marked `unverified` come from memory or one source and need a check before being stated as fact in a PR.

## Contents

- [Review checklist](#review-checklist)
- [Build scripts in the recipe](#build-scripts-in-the-recipe)
- [Source](#source)
- [Unvendoring](#unvendoring)
- [Requirements](#requirements)
- [C++ libraries: runtime and devel split](#c-libraries-runtime-and-devel-split)
- [Python and noarch](#python-and-noarch)
- [Python bindings of a native library](#python-bindings-of-a-native-library)
- [Tests](#tests)
- [License](#license)
- [Patches](#patches)
- [Comments in the recipe](#comments-in-the-recipe)
- [Aligning existing recipes](#aligning-existing-recipes)
- [CUDA packages](#cuda-packages)
- [Platform notes](#platform-notes)
- [Lint hints](#lint-hints)

## Review checklist

01. Third-party code is unvendored, or the vendoring is justified in a comment.
02. Source is a `url:` with `sha256`, no `git_url`.
03. Every output has tests (see Tests).
04. Requirements are split correctly: compilers in `build`, linked libraries in `host`.
05. Run pins come from `run_exports`, not from hand-written `run` pins.
06. `license` is an SPDX id and `license_file` exists in the archive.
07. Patches are small, numbered and say why they exist (in the patch header).
08. Installed files are not deleted or moved to hide a build problem.
09. `noarch` is used when the package is pure Python.
10. Cross-compilation and Windows/macOS conventions hold.

## Build scripts in the recipe

Style preference: put the build steps in `build.script` in the YAML instead of separate `build.sh` and `build.bat`, while they stay simple. One YAML list serves every platform. Keep a separate script file when it needs loops, many conditionals or long logic.

- Prefer Jinja variables to shell variables: `${{ PREFIX }}`, `${{ SRC_DIR }}`, `${{ PYTHON }}`, `${{ BUILD_PREFIX }}`, `${{ RECIPE_DIR }}`. rattler-build renders them for the platform of the build (verified on Linux with a recent rattler-build: `${{ PREFIX }}` becomes `$PREFIX`, `${{ PYTHON }}` becomes `$PREFIX/bin/python`). The Windows rendering is `unverified`.
- `CMAKE_ARGS` is not a Jinja variable (it renders empty). Reference the shell variable and pick the syntax inline: `${{ "%CMAKE_ARGS%" if win else "${CMAKE_ARGS}" }}`. Whether `CMAKE_ARGS` is set on Windows is `unverified`.
- Use inline `${{ "ON" if cuda_compiler_version != "None" else "OFF" }}` for option values and `- if: unix / then:` list items only when a whole step differs per platform. This keeps one command for all platforms.
- Write long commands as a multi-line YAML scalar. A folded block (`>-`) or a plain multi-line scalar is joined into one line, so there are no `\` (bash) or `^` (cmd) continuations:
  ```yaml
  build:
    script:
      - >-
        cmake -S . -B build -GNinja
        ${{ "%CMAKE_ARGS%" if win else "${CMAKE_ARGS}" }}
        -DCMAKE_INSTALL_PREFIX=${{ PREFIX }}
        -DBUILD_TESTING=OFF
      - cmake --build build --config Release
      - cmake --install build --config Release
  ```
  Verified on Linux (the lines become one command). A single `|` block keeps the newlines, so use it only for a real shell script.
- Do not write `$VAR` or `%VAR%` directly when a `${{ }}` variable exists. It is the one that needs no `if win`.
- Rattler-build changes quickly: check the current build script docs (https://rattler-build.prefix.dev/latest/build_script/) for new variables or interpreters before inventing a workaround.

## Source

- Prefer the GitHub release (the tagged archive or a release asset) over the PyPI sdist, with `url:` and `sha256`. Reasons: it has the tests, the license, data files and the build scripts that sdists often drop, and it matches what upstream tagged.
- Use the PyPI sdist when the GitHub archive lacks generated files the build needs, when upstream publishes only to PyPI, or to avoid a large repository with submodules.
- Never use `git_url` and never checksum a redirect page. Compute the `sha256` from the downloaded file (`curl -L <url> | sha256sum`).
- A GitHub tag archive (`archive/refs/tags/...`) is generated on demand. Its stability across GitHub changes is `unverified`. A release asset is stable.
- A package whose version comes from git tags (setuptools_scm and similar) needs the version set through the tool's pretend-version environment variable when built from an archive.

## Unvendoring

Build against conda-forge packages instead of bundled third-party sources. Reasons: ABI consistency, security fixes arrive through rebuilds and migrations, smaller packages.

- Detect: look for `third_party/`, `vendor/`, `extern/`, `deps/`, `bundled`, `FetchContent`, `ExternalProject`, git submodules, a Go `vendor/` directory and Cargo `[patch]` or git dependencies.
- CMake: `-DUSE_SYSTEM_<LIB>=ON` style options, `-DCMAKE_DISABLE_FIND_PACKAGE_<Pkg>=ON` for fetches, `-DFETCHCONTENT_FULLY_DISCONNECTED=ON` with `-DFETCHCONTENT_TRY_FIND_PACKAGE_MODE=ALWAYS`.
- Python: use the conda-forge package as a dependency and delete the bundled copy by patch or in the build script only when upstream has no option.
- Keep the vendored copy only when no conda-forge package exists or upstream patches it. Say why in a comment, and for Rust or Go collect the third-party licenses (see License).
- Check: `ldd` (Linux) or `otool -L` (macOS) on the result, the configure log, and that no `third_party/` target was built.

## Requirements

- `build`: compilers (`${{ compiler('cxx') }}`), `${{ stdlib("c") }}`, `cmake`, `make` or `ninja`, `pkg-config`. Tools that must run on the build machine.
- `host`: libraries linked against, `python`, `pip`, `numpy`.
- `run`: runtime dependencies that `run_exports` do not provide.
- Do not repeat in `run` a pin that a host package already adds through `run_exports`.
- Use `pin_subpackage('<sibling>', exact=True)` for outputs of the same recipe that must match.
- Use `run_constraints` for optional dependencies and known conflicts.
- Check: `info/index.json` of the built package lists the real `depends`.
- When the recipe mirrors upstream's dependency list (for example a Python package with a long list), keep upstream's order, even when it is not alphabetical. A reviewer can then compare the two lists line by line. Put a conda-specific addition or rename at the position of the upstream entry, and comment a dependency that upstream does not have. Verify by parsing the upstream metadata and comparing the names in order.

## C++ libraries: runtime and devel split

Default: do not split. conda-forge's guidance is to split only when it saves a lot of size or removes dependencies that would otherwise be pulled in (https://conda-forge.org/docs/maintainer/pinning_deps/#specifying-run_exports). Most feedstocks ship one package that carries the `run_exports`.

**Do not split** a header-only library, a small library, a library with no SONAME, or one where consumers need different pins.

**Split** (`libfoo` and `libfoo-devel`) when the runtime is needed on its own by many users and the development files are heavy or pull extra dependencies:

| Package        | Contents                                                                                                                                           |
| -------------- | -------------------------------------------------------------------------------------------------------------------------------------------------- |
| `libfoo`       | `lib/libfoo.so.N` (macOS `libfoo.N.dylib`), `Library/bin/foo.dll` on Windows, executables                                                          |
| `libfoo-devel` | `include/`, the unversioned `lib/libfoo.so` or `.dylib` symlink, `lib/cmake/`, `lib/pkgconfig/`, `Library/lib/foo.lib` (import library) on Windows |

- Static libraries are left out of both, or go in a separate `libfoo-static`.
- When upstream bumps the SONAME often, some v0 feedstocks name the runtime `libfoo-<N>` with `libfoo` as an unversioned wrapper (`unverified` as a general rule).

**run_exports for a library**

```yaml
build:
  script: build.sh
requirements:
  run_exports:
    - ${{ pin_subpackage('libfoo', upper_bound='x') }}
```

- Pick the bound from the upstream ABI policy: `x` when the SONAME follows the major version, `x.x` when minor releases can break the ABI, `x.x.x` for patch-level breaks. When unsure, use `x.x`. The v1 key is `upper_bound=` (v0 used `max_pin=`).
- The default `run_exports` form is `weak`: it applies to the host environment only. `strong` also applies to the build environment (compilers and runtimes). Libraries use the default.
- In a split, `libfoo` carries the `run_exports` and `libfoo-devel` runs on it with `pin_subpackage('libfoo', exact=True)`. Consumers that build against `libfoo-devel` then get the runtime pin. Check which package a consumer lists in `host` and put the `run_exports` there.
- Opt out of an upstream export, for example for static linking or `dlopen`: `ignore_run_exports: { by_name: [libbar] }` (the runtime dependency) or `{ from_package: [libbar] }` (the host package that exports it).
- The v1 spellings of weak and strong constraints are `unverified`.

**One build, several outputs (v1).** Build once in a `staging` output, then split the installed files into `libfoo` and `libfoo-devel` with `inherit` and `build.files` globs. The old v0 split needed a second compile and install to put headers in `-devel`. With staging the files are copied from the cache, so the split costs nothing. See the [multiple output cache docs](https://rattler-build.prefix.dev/latest/multiple_output_cache/) (source file `docs/multiple_output_cache.md` in prefix-dev/rattler-build).

```yaml
recipe:
  name: foo-split
  version: ${{ version }}

outputs:
  - staging:
      name: foo-build
    build:
      # One cmake configure, build and install into $PREFIX.
      script: build_foo.sh
    requirements:
      build: [ "${{ compiler('cxx') }}", "${{ stdlib('c') }}", cmake, ninja ]
      host: [ <libraries> ]
  - package: { name: libfoo, version: "${{ version }}" }
    inherit: foo-build
    build:
      files: [ "lib/*.so.*", "lib/*.*.dylib", "Library/bin/*.dll" ]
    requirements:
      run_exports:
        - ${{ pin_subpackage('libfoo', upper_bound='x') }}
  - package: { name: libfoo-devel, version: "${{ version }}" }
    inherit: foo-build
    build:
      files:
        - "include/**"
        - "lib/cmake/**"
        - "lib/pkgconfig/**"
        - "lib/*.so"
        - "lib/*.dylib"
        - "Library/lib/*.lib"
    requirements:
      run: [ "${{ pin_subpackage('libfoo', exact=True) }}" ]
```

- The staging output runs once. The prefix and the whole work directory are restored into each inheriting output. The cache key includes the variants the staging build uses, so it is reused across variants it does not use (for example `python`).
- Run exports of the staging `host` dependencies are appended to every inheriting output. Filter them with `ignore_run_exports` in the staging requirements (`from_package` or `by_name`), or turn them off per output with `inherit: { from: foo-build, run_exports: false }`.
- Package outputs also inherit the top-level `about` and `build` settings. The top-level build plan and tests are inherited only with `inherit: null`.
- Select files with `build.files` globs. The `include` and `exclude` lists exist for harder cases (rattler-build build options docs). The globs must not overlap, and `.dylib` names differ from Linux `.so` names, so list the files of each built output.
- Run `rattler-build build` with `--error-overlapping-files` and `--error-unused-staging-files` (they turn the default warnings into errors) so a file dropped from every output or packaged twice is caught.
- Python bindings on top of the C++ build: a second package output can reuse the cached work directory (for example `cd build && ninja <bindings-target> && install`) without recompiling the library. The library staging is reused across Python versions.
- Whether conda-forge CI enforces any extra rule on staging recipes is `unverified`.

**Tests per output**

- Runtime: `package_contents` with the library file.
- Devel or a single C++ package that installs CMake config files: always test with `cmake-package-check <Pkg> --targets <Pkg>::<target>`, with `cmake-package-check` and the compilers in the test `requirements.run`. Use the target names that upstream exports. Without CMake config files, compile and run a tiny program with `${CXX}` against the headers.

**Header-only**: put the library in `host`. It needs no `run_exports`. If other packages must agree on the header version, a small ABI-marker output with `run_exports` is a known pattern (`unverified`, seen in one feedstock). Consider `noarch: generic` when the headers are platform-independent (`unverified`).

**Linking checks** (Linux and macOS):

```yaml
build:
  dynamic_linking:
    overlinking_behavior: error
    overdepending_behavior: error
    missing_dso_allowlist: [ "**/libcuda.so*" ]
```

Windows has no SONAME: encode the version in the DLL name or in the `upper_bound`.

## Python and noarch

- Aim for 1:1 usage with the PyPI package: whatever works after `pip install pkg` or `pip install "pkg[extra]"` must work from the conda-forge package. The installed metadata is part of the interface, so keep it as upstream declares it: `Provides-Extra` and the optional dependencies (extras), environment markers (`platform_system`, `python_version`), `Requires-Python`, entry points and console scripts, `Requires-Dist` names. Version pins may be relaxed with a reason, but extras, markers and names are not dropped.

- When the recipe rewrites the installed `METADATA` or `dist-info` (to relax pins, drop closed-source dependencies, or so `pip check` passes), compare the result with the original. Run `importlib.metadata.metadata('<pkg>').get_all('Provides-Extra')` and `importlib.metadata.requires('<pkg>')` before and after, and test it in the recipe (the `Provides-Extra` set, a marker that must survive).

- `pip check` ignores requirements with an `extra ==` marker, so it does not cover extras. To test an extra, run `pip install --dry-run --no-index "<pkg>[<extra>]"` in an environment that has the extra's packages, and grep its output for `(from <pkg>[<extra>])`. pip only warns, with exit code 0, when the package does not provide the extra, so the exit code alone proves nothing.

- Never put a made-up name in `Requires-Dist` (for example a synthetic metapackage name): when it is not installed, pip looks it up on PyPI, and anyone who registers the name gets installed (dependency confusion). Use the real packages with the `extra ==` marker.

- Pure Python: `noarch: python`, `python >=${{ python_min }}` in `host` and `run`, and the test on `${{ python_min }}.*`. No selectors in a noarch recipe. Set `python_min` only when upstream's minimum is above the conda-forge default.

- Upstream's `requires-python` upper bound (for example `<<X>.<Y>`) is often stale, because conda-forge supports new Python versions earlier than PyPI wheels and classifiers do. Do not copy it by default. Check which versions the pinning feedstock builds (`python` and `python_min` in its `conda_build_config.yaml`) and support all of them when the package works. For a `noarch` recipe, run the test on `python_min` and on the newest version. If the newest fails because of the code and not the recipe, add the bound with a comment and a link to the upstream issue.

- Install: `${{ PYTHON }} -m pip install . -vv` with `pip` and the build backend in `host`. rattler-build already sets `PIP_NO_DEPS` and `PIP_NO_BUILD_ISOLATION` (`unverified`). Do not add `wheel`.

- Compiled extensions: not noarch. Use `${{ compiler(...) }}`, `python` and the extension's build-time libraries in `host`.

- Console scripts of a `noarch: python` package: declare them in `build.python.entry_points` (`- <cmd> = <module>:<function>`) of the output that ships the command, copied from upstream's `[project.scripts]`. A script that `pip install` wrote at build time carries the build prefix's interpreter path, so it does not work once installed. Conda creates the right launcher at install time from the entry point (and a `.exe` launcher on Windows). In a multi-output recipe, put it on the output that owns the files, not on the shared build output, and add a test that runs the command (`<cmd> --help`). Why a split output does not keep the pip script is `unverified`. Check the built package's `info/link.json`.

## Python bindings of a native library

Goal: fewer CI jobs. A recipe whose Python package is built per Python version multiplies the matrix (each Python times each platform). Pick the cheapest structure that works:

1. **Bindings load the native library at runtime** (ctypes, cffi, or a plain C API loaded by path): split into two outputs.
   - `lib<name>`: the C++ library and C API, built once per platform, with `run_exports` (see the C++ section).
   - `<name>`: `noarch: python`, with `pin_subpackage('lib<name>', exact=True)` in `run`. Result: one job per platform instead of one per Python version and platform. If upstream's Python code looks for the library inside the package, patch it to load the shared library from the environment (`$PREFIX/lib`, `%LIBRARY_BIN%`) instead.
2. **Bindings are a CPython extension** (pybind11, nanobind, Cython, C API): the package is not noarch. When upstream supports the stable ABI (abi3), build one wheel per platform instead of one per Python version (conda-smithy has `abi3_*` hints for this, and the recipe details are `unverified`). Otherwise accept the per-Python matrix.
3. Check the result: `ls .ci_support/` in the feedstock lists one config per job. Keep the number of configs as low as the structure allows.

Notes for the split:

- Tests of a `noarch: python` output run on one Python version, so the test environment can be pinned to a version that all native dependencies support (for example when a library is not built for the oldest `python_min`). Say why in a comment.
- Guard tests that execute native code when cross-compiling: `if: not linux or build_platform == target_platform`.
- Move or rename upstream scripts so the entry point is installed through `python.entry_points`, not copied into `bin`. This is also what works on Windows.
- Keep upstream's exported CMake target names in a custom `CMakeLists.txt`. Reuse the recipe version with `$ENV{PKG_VERSION}` instead of duplicating it.
- Do not copy `>=` pins from upstream's requirements for libraries with `run_exports`: they can pin the oldest major or minor into the resulting environment. Build against the latest version.
- Add OpenMP only if the code needs it. Otherwise it adds a runtime to `run_exports` for nothing.
- When a recipe needs extra variant keys that rattler-build does not otherwise see, one pattern is to reference the variable in `context` (for example `_fmt: ${{ fmt }}`) so the variant is created (`unverified`).
- Vendored sources still need their licenses listed in `license_file`.

## Tests

- Python: `python: { imports: [...] }`. v1 adds `pip check` automatically.
- Libraries: `package_contents` and a consumer test (see the C++ section).
- CLIs: run `--help` or `--version`.
- Every output of a multi-output recipe needs its own test. This is the most common lint failure.
- Guard steps that cannot run when cross-compiling (`target_platform == build_platform`).

## License

- `license` is an SPDX identifier (`Apache-2.0`, not "Apache 2").
- `license_file` points to a file inside the archive. Ship a copy in `recipe/` only when upstream has none.
- Vendored Rust or Go dependencies: collect their licenses (`cargo-bundle-licenses`, `go-licenses save`) and list those files too.
- Check the license of every component the package bundles, not only the root `LICENSE`. A monorepo or a single wheel that ships several upstream members (for example a `source/<member>/pyproject.toml`) can contain a member under another license. List every license in `license` (`A AND B`) and ship each license file. Verify with `grep license */pyproject.toml` (or each member's metadata) and compare it with the `license` field and the `license_file` list.

## Patches

- Small, numbered (`0001-...patch`), one concern each.
- The `.patch` file carries its own rationale in a git-style header: a `Subject:` line, then a body with why it exists, the upstream issue or PR, and when it can be dropped. `patch` and `git apply` ignore the text before the diff. This was verified once with rattler-build for a header that ends with a `---` line, and other header shapes are `unverified`. The recipe then needs no comment, or one line when the file name is not enough.
- `rattler-build debug create-patch` writes no header: add it by hand.
- Prefer a build flag or an upstream fix to a patch. Do not delete installed files to hide a problem. Fix the install step.
- The patch must apply with no fuzz.

## Comments in the recipe

Comment the reason, never the obvious. Keep them short so the recipe stays readable.

- Comment: pins and upper bounds, skipped or disabled tests, `ignore_run_exports`, vendoring, CUDA and `-devel` choices, solver workarounds, and any step whose purpose is not clear from the code. Patches are explained in their own header (see Patches).

- A comment is normally 1-3 lines, at most 5. Move longer explanations to the patch header, the commit or the PR, and link them.

- Write full sentences: capital first letter, final period, impersonal and plain English (no "we", "let's", handles or names of people).

- Start a new comment line only after a sentence ends, never mid-sentence, and let a long sentence stay on one line. No orphan fragment (a lone clause or trailing punctuation) and no reflow to a fixed width: it keeps diffs small. Avoid colons and semicolons, split into two sentences instead. Put the comment on its own lines above the key it describes, never at the end of a line (a `#` inside a `script:` can also be read as a selector).

- In scripts (`run_*.sh`, `build.script`), separate logical groups with one blank line and keep a comment directly above the lines it describes, never wedged inside a group of related lines.

- A workaround says what removes the need for it, or links the issue or PR.

- Commented-out code is allowed when it makes sense (a test to re-enable, an alternative kept on purpose). Add a comment saying why it is disabled. An issue link is optional.

- Link to a tag or commit permalink, not to `main`.

- Build number and rerender rules belong in the commit or PR, not in the recipe.

- Separate outputs with a banner, one format only: `# ====` above and below the output name, the same length as the text. A staging output is named `libfoo (staging)`. No `Package:` prefix and no `-----` variant. Example:

  ```yaml
  # ============
  # libfoo-devel
  # ============
  ```

- A copyright header is only for the repositories that require it, not for feedstocks.

## Aligning existing recipes

These rules cover the whole style of a recipe (comments, banners, script layout, output structure, `-devel` split, tests), not only comments. Existing recipes are aligned gradually.

- In a version bump, bring only the blocks you already touch to these rules. Do not rewrite the rest.
- A large change to a recipe the user maintains (for example adding a `-devel` output, moving scripts into YAML, or restyling many comments or banners) needs the user's confirmation first: describe the change and ask, do not apply it silently in the bump.
- Do not restyle recipes of other maintainers.

## CUDA packages

Lessons from CUDA C++ packages (a library and a consumer of it). Read the conda-forge CUDA docs for the version in use before relying on details.

- Variant key: `cuda_compiler_version` (`None` for the CPU build). Add it to `build.variant.use_keys`. Typical matrix: one CPU job plus one job per supported CUDA version, per platform. Count the `.ci_support/` files before adding platforms.
- Name builds so they are distinguishable and selectable:
  ```yaml
  build:
    string: ${{ "cpu" if cuda_compiler_version == "None" else "cuda" + (cuda_compiler_version | replace('.', '')) }}_h${{ hash }}_${{ build_number }}
    variant:
      use_keys: [ cuda_compiler_version ]
      down_prioritize_variant: ${{ 1 if cuda_compiler_version == "None" else 0 }}
  ```
  `down_prioritize_variant` makes the solver prefer the CUDA build over the CPU build.
- Add `__cuda` to `run` of CUDA builds so the CUDA build is not chosen on a machine without a driver and the solver falls back to the CPU build.
- Requirements for a CUDA build: `${{ compiler('cuda') }}` in `build`, and `cuda-version ${{ cuda_compiler_version }}.*` and only the needed `-dev` libraries (`cuda-cudart-dev`, `libcublas-dev`, ...) in `host`.
- The CUDA architectures come from `CUDAARCHS` in the conda-forge build environment. Fail early when it is empty (`test -n "$CUDAARCHS"`) and pass it as `-DCMAKE_CUDA_ARCHITECTURES`.
- Downstream recipes select the matching build through the build string, for example `libfoo-devel >=1.2 ${{ "cuda*" if cuda_compiler_version != "None" else "cpu*" }}`.
- Do not put an exact `cuda-version X.Y.*` constraint on a `-devel` output: it leaks into every environment and conflicts with packages built against a newer minor of the same major. Let the range come from the `cuda-cudart` run export through the exact pin on the runtime package.
- A CUDA library that is only used for headers or is never linked (overdepending warnings) should have its run exports dropped with `ignore_run_exports: { by_name: [libcublas, ...] }`. A red `libcudart` overdepending line on a package that really links cudart can be a false positive when the binary refers to it through a versioned `targets/<arch>/lib` path (`unverified`, seen once).
- CI has no GPU: run tests that need a device only on a machine that has one, and run the CPU tests only on the CPU build and when `build_platform == target_platform`. Test CUDA builds with `package_contents`, linking checks and `cmake-package-check`.
- Skip platforms CUDA does not support (`skip: not linux` when the package is Linux only).
- A CUDA migration that bot or admins have closed leaves its file in `.ci_support/migrations/`. Remove it by hand when its CUDA version is no longer built (see [migrations.md](migrations.md)).

## Platform notes

- Cross-compilation: compilers through `${{ compiler(...) }}`, `cmake` and `pkg-config` in `build`, Python extensions need `cross-python` and `crossenv` in `build`. Check the feedstock's `.ci_support` has `linux_aarch64` and `osx_arm64`.
- Windows: install to `%LIBRARY_PREFIX%` (`%LIBRARY_BIN%`, `%LIBRARY_LIB%`, `%LIBRARY_INC%`). An import library and a static library must have different names.
- macOS: a newer C++ standard or SDK needs `c_stdlib_version` and `MACOSX_DEPLOYMENT_TARGET` set in `conda_build_config.yaml` or `variants:`.
- OpenMP: `libgomp` on Linux and `llvm-openmp` elsewhere, in `host`.
- No network during the build: pass offline flags (`--no-deps`, `--no-build-isolation`, `cargo --locked`, vendored Go modules). Details are `unverified` per ecosystem.
- Use only the conda-forge channel. Avoid CDTs unless the library is tied to the system.
- CUDA and GPU variants: see [CUDA packages](#cuda-packages).

## Lint hints

conda-smithy ids that appear in review: `pip_usage`, `suggest_noarch`, `check_spdx`, `legacy_pypi_url`, `space_separated_specs`, `os_version`, `shellcheck_usage`, `noarch_python_use_python_min`, `redundant_python_min`. Run the linter before pushing:

```bash
conda-smithy recipe-lint recipe
```

For a v1 recipe the exact lint set is `unverified`. Also run `rattler-build build --render-only`.
