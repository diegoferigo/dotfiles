# Lessons: changing what a feedstock builds

Read this when a PR changes the build matrix (a new platform, a rerender, a new pinning) or the version a package reports. One lesson per `###` heading, titled by the symptom. Add new lessons here and keep the commands inside the lesson that uses them. Concrete cases go in [../past-fixes.md](../past-fixes.md), not here.

### A rerender changed the variants of platforms that are already published

Bump `build.number` by 1. The rebuilt package has the same version and build number but a different hash, and the solver cannot order the two. A new platform alone, with unchanged variants for the existing ones, needs no bump. Bump before the PR is merged: a bump pushed after the merge needs its own PR.

Compare one variant per platform with `origin/main`. The rerender renames the files, so a `git diff` on the folder is noisy:

```bash
git show origin/main:.ci_support/<old-name>.yaml | diff - .ci_support/<new-name>.yaml
```

Keys that changed in practice: compiler versions, the macOS deployment target and `python_min`. Whether other keys (for example the docker platform or `zip_keys`) enter the hash is `unverified`.

### A stale feedstock breaks after the rerender

The rerender applies the current global pinning, so an old dependency can now pin an older version of a core library and the build or the test environment fails to solve. Update the package to the latest upstream version first, then compare the run requirements with upstream's `pyproject.toml` (the bounds, not only the names).

### Enabling a platform fails to solve a dependency

A version-pinned dependency can have builds only for some platforms. Check the platforms of the pinned range before enabling a new one:

```bash
curl -s https://api.anaconda.org/package/conda-forge/<name>/files | python3 -c "
import sys, json
for f in json.load(sys.stdin):
    if f['version'].startswith('<version-prefix>'): print(f['version'], f['attrs'].get('subdir'))" | sort -u
```

For upstream support, read the wheel file names on PyPI (`https://pypi.org/pypi/<name>/<version>/json`, key `urls`: `win_amd64`, `manylinux_*_aarch64`, `macosx_*_arm64`) and the upstream CI workflows.

### Enabling win-64 on an existing recipe

Drop the `skip` condition for `win`, then look for Unix only settings (`rpaths`, shell syntax in the script). Expect Windows only failures in the first CI run.

### The installed version has a git sha (`1.2.3+gabc1234`)

Upstream derives its version from git (setuptools_scm, `version.txt` plus a sha) and the build runs inside the feedstock repository, so it picks up the feedstock's sha. Set `SETUPTOOLS_SCM_PRETEND_VERSION` to the recipe version in the build script, with a unix and a win variant, and add a test that asserts the installed version with `importlib.metadata`. Read upstream's `setup.py` or `pyproject.toml` first to confirm which variable it honours.
