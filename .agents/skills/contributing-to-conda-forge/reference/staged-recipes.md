# Staged-recipes: submitting a new package

Applies when the package has no feedstock yet. The PR goes to `conda-forge/staged-recipes` from a personal fork, with the recipe in `recipes/<pkg>/`. Common rules are in [SKILL.md](../SKILL.md). The checklist below comes from the PR history and review feedback of past submissions. Check the PR template and the [adding packages docs](https://conda-forge.org/docs/maintainer/adding_pkgs/) for changes before relying on it.

## Write the recipe

Follow [recipe-quality.md](recipe-quality.md) (source, unvendoring, requirements, tests, license).

1. Use the v1 format (`recipe.yaml`, rattler-build). Start from `recipes/example-v1` or `grayskull pypi --use-v1-format --strict-conda-forge`, and remove the generic comments. If v0 (`meta.yaml`) is needed, say why in the PR body.
2. Source: a release tarball with `sha256`, not a git URL. `build.number: 0`.
3. Fill `about` completely: `homepage`, SPDX `license`, `license_file` (include the licenses of vendored code), `summary`, `repository`.
4. Python: prefer `noarch: python` with a quoted `python_min`, a build backend in `host`, and tests on the minimum Python. Do not add selectors or `skip` to a noarch recipe.
5. Compiled code: the compiler plus `stdlib` in every output, no static libraries, unvendor dependencies that exist on conda-forge, and a `-devel` output when `find_package` consumers need headers or CMake files.
6. Every output has tests (the most frequent lint failure). Explain unusual pins and `python_min` in a comment. Keep CPU and CUDA variants robust. Reviewers also ask to unvendor, ship vendored licenses and split extras into outputs.
7. Optional extras become separate outputs, with a meta output that pulls them in when upstream advertises an `all` extra.
8. Build and test locally with `rattler-build` before pushing.
9. `extra.recipe-maintainers` lists GitHub logins. Each listed person must confirm in a PR comment, and a reaction is not enough. Some vendors only allow their own employees as maintainers.

## Put the feedstock settings in the PR

A `conda-forge.yml` next to the recipe (`recipes/<pkg>/conda-forge.yml`) is merged into the defaults of the new feedstock (documented in the staged-recipes README for `shellcheck`). Putting the settings you would otherwise add in a first feedstock PR there saves that PR.

- Candidates: extra build platforms and anything else from the [conda-forge.yml reference](https://conda-forge.org/docs/maintainer/conda_forge_yml/). conda-smithy accepts any schema-valid key. Check the lint output and the generated feedstock.
- Tools: `conda-smithy init` selects `rattler-build` by itself when the recipe is a `recipe.yaml` (`cli.py`, `has_recipe_v1`), but `conda_install_tool` defaults to `micromamba`. For the usual rattler-build and pixi setup write `conda_build_tool: rattler-build` (explicit, redundant) and `conda_install_tool: pixi`. Whether the staged-recipes conversion keeps both keys is `unverified`: check the generated feedstock's `conda-forge.yml` after the merge.
- Bot settings (`bot:`) need a decision per feedstock type. See [maintainer.md](maintainer.md).
- Staged-recipes CI runners have no GPU and limited disk: a recipe with a heavy test environment (a heavy GPU test environment) can fail with `No space left on device`. Lighten the test environment. The feedstock's `workflow_settings.free_disk_space` in `conda-forge.yml` does not help here: staged-recipes CI already has a disk step, and a `recipes/<name>/conda-forge.yml` is only read by the rerender step and `build_all.py`. Set it on the feedstock after the merge if needed. Run GPU tests on a local machine and say so in the PR.

## Open the PR and get it reviewed

- Title `Add <pkg>` (backticks around the name). The body links upstream, lists dependencies that are also staged PRs, states decisions for reviewers, and keeps the template checklist.
- The staged-recipes template is only a checklist plus comments, so write the free text above it. For a package with several outputs use: intro, table of what it ships, limits, what was tested (CI versus a local GPU run, with one commented command block), related PRs one `owner/repo#N` per line. Never edit or drop the checklist. Leave an item unchecked when it does not hold.
- Put recipes that depend on each other in one PR, or merge the dependency first.
- Ask for review with `@conda-forge-admin, please ping conda-forge/help-<lang>` (for example `python`, `c-cpp`, `rust`), then say it is ready. Re-ping once after about a week. Before tagging, read the team table in the current `.github/pull_request_template.md` of staged-recipes (do not trust a remembered list, it changes) and pick the team that matches the recipe type: `python`, `python/c hybrid` (`help-python-c`), `c/c++`, `other` (`conda-forge/staged-recipes`) and so on. A mixed recipe (for example a Python package that bundles compiled code) may need the hybrid team. Check that the team exists before pinging.
- Answer each review point with a small commit and a reply naming the SHA. Fix the lint before asking for another look. Unlike feedstocks, staged-recipes allows a rebase when the README asks for it (for example to resolve conflicts). Otherwise keep the history append-only.
- A failing job on one platform at build 0 can be merged by a core member if the cause is upstream and explained.

## After the merge

1. Check that `<pkg>-feedstock` is populated within about a day. An empty feedstock is usually a rate-limit retry that resolves itself. If not, ask `@conda-forge/core` or on Zulip, then fix the recipe with a new PR.
2. Accept the maintainer invitation. Follow the first bot PR and audit its dependencies (`maintainer.md`).
