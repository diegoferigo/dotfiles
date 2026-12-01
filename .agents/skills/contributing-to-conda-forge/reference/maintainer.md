# Maintainer: bot version PRs and feedstock upkeep

Applies when the user is listed in `recipe-maintainers` of the feedstock. Common rules (fork, append-only, `build.number`, rerender) are in `SKILL.md`.

## Contents

- [Audit the dependencies of a bot version PR](#audit-the-dependencies-of-a-bot-version-pr)
- [Several open version PRs](#several-open-version-prs)
- [Unsolvable test environment](#unsolvable-test-environment)
- [Bot settings in conda-forge.yml](#bot-settings-in-conda-forgeyml)
- [Commit and push](#commit-and-push)
- [Output](#output)

## Audit the dependencies of a bot version PR

The bot bumps `version` and `sha256` and guesses a few requirement edits by fuzzy text matching. It does not read upstream dependency changes reliably, so audit the `run`/`host` requirements by hand against the release tag.

1. **Get the PR and its CI failure.** `gh pr view <n> -R conda-forge/<name>-feedstock --json headRefName,maintainerCanModify,headRepositoryOwner`, then the failing job log. Read the first conflicting package of a solver error, not the whole tree.
2. **Check out the bot branch** in a clone (or a `wt` worktree, see `using-worktrunk`): `git fetch origin pull/<n>/head:pr<n> && git checkout -b <branch> pr<n>`.
3. **Diff upstream metadata between the old and new tags**, not the default branch. Pass the tag exactly as upstream writes it (`v<X>.<Y>.<Z>` or `<X>.<Y>.<Z>`). The `-f` flag makes a wrong tag fail loudly:
   ```bash
   for t in <old-tag> <new-tag>; do curl -sfL https://raw.githubusercontent.com/<org>/<repo>/$t/pyproject.toml -o py-$t.toml; done
   diff py-<old-tag>.toml py-<new-tag>.toml
   ```
   Check `build-system.requires`, `requires-python`, `dependencies` and every `optional-dependencies` extra. Without a pyproject, read `setup.py`, `requirements*.txt` or `Cargo.toml`.
4. **Map each upstream change to the recipe** and compare with the bot's edits (`git fetch origin main && git diff origin/main...pr<n> -- recipe`). Rules:
   - Upstream extras map to recipe outputs. A dependency that moved between extras moves between outputs.
   - Verify every bot edit. Typical bot errors: a version copied from a neighboring line, a dependency deleted instead of moved, a missed new dependency.
   - Use the conda-forge name, not the PyPI one (the PyPI `<pyname>` can be `<condaname>`). Confirm it exists: `curl -s https://api.anaconda.org/package/conda-forge/<pkg> | python3 -c "import json,sys;print(json.load(sys.stdin)['versions'][-5:])"`.
   - If the required version is not published, say so and stop on that dependency instead of loosening the pin.
   - Keep specs as upstream states them: `python >=${{ python_min }}` (no upper bound, even if upstream's `requires-python` has one: verify it, see "Python and noarch" in [recipe-quality.md](recipe-quality.md)), `pkg >=<X>.<Y>,<<X>.<Y+1>` for `~=<X>.<Y>.0` (no `.dev0` suffix), a pinned build backend range as upstream pins it.
   - Drop environment markers (`python_version`, `platform_machine`) unless the recipe is platform specific. Use `if:` selectors only for a real platform split. A noarch python recipe cannot express most markers, so mention the dropped marker in the PR comment.
   - Upstream often works around PyPI gaps with markers, such as disabling a dependency on arm or on some Python versions because no wheel exists. conda-forge usually builds the package for every platform and Python version, so keep the dependency unconditional. The recipe is a 1:1 copy of the `pyproject.toml` only as a starting point. Check what conda-forge ships (`pixi search`, or the repodata) and treat a marker as a small exception only when the package is really missing.
   - Check cross-package pins that must move together in the same pass.
5. **Edit the recipe** only for the requirements. A version change keeps `build.number` at 0 and the bot already rerendered. Rerender again if the edit changes `python_min`, `skip` or a variant-pinned spec.
6. **Verify locally** as in `SKILL.md` (Standard flow, step 3), with the log in a file:
   ```bash
   rattler-build build --recipe recipe/recipe.yaml -m .ci_support/linux_64_.yaml --output-dir /tmp/rb-<name> > /tmp/rb.log 2>&1
   grep -n "Test failed\|all tests passed\|Error:" /tmp/rb.log
   ```

### Approve, fix or hold

Compare every run dependency with the upstream tag of that PR, then act on the result. Approve only when the user asks for it, because a review needs a human GitHub login in `recipe-maintainers`. Otherwise report that the PR is ready to approve. Bot PRs keep the previous recipe deps, so a renamed or re-pinned upstream dependency is the usual miss.

- Deps match and CI is green: approve, then the user merges. If the user wants it to merge by itself once CI passes, add the `automerge` label (only on request).
- Deps differ and conda-forge has the right package: push an append-only commit that fixes them, wait for CI, then approve. The user merges.
- Deps differ and the package is not on conda-forge yet: still update the deps in the bot branch now, with an append-only commit. The recipe must be ready to merge as soon as the package exists, so do not write "blocked" or the missing feedstock PR in recipe comments. Say it in a PR comment instead. Do not approve while CI cannot solve. When the other feedstock publishes the package, rerun CI, approve once it is green, and the user merges. Take the name and pin from the upstream `pyproject.toml`, and check the new feedstock PR for the real conda output name before writing it.
- When a PR is blocked by another PR, post one comment on the blocked PR with only a list of full URLs, so the GitHub web UI expands each to its title and the blocking PR gets a backlink:
  ```text
  Blocked by:
  - https://github.com/conda-forge/<other>-feedstock/pull/<n>
  ```
  Add no explanation and no comment on the blocking PR unless asked. Post only on request.
- A PyPI name is not always the conda name. When upstream splits or renames a PyPI package (for example a meta package plus a `-core` package), check the feedstock outputs and keep the existing conda name when the conda package still provides the module.

## Several open version PRs

List them first: `gh pr list --repo conda-forge/<name>-feedstock --state open`.

- The bot stops opening new version PRs while more than 3 are open. Each new PR body has `Closes: #<n>` for the other open version PRs (auto-close on merge is `unverified`).
- Order: fix the previous minor first (its latest patch if there are several), so that line stays published. Fix a newer minor or major only if it is wanted now. Each PR is audited against its own tag.
- To make the bot reissue a PR, comment `@conda-forge-admin, please rerun bot` on the open PR (or add the `bot-rerun` label): the bot closes and reissues it. Closing a bot PR by hand tells the bot that version is not wanted. To make it look for new versions, open an issue titled `@conda-forge-admin, please update version`. To skip a version for good use `bot: version_updates: exclude: [<version>]` in `conda-forge.yml`.
- A bot PR does not rebase onto a `main` that moved after it opened (for example when a human PR with the same version merged first). Merge the human PR, then comment `please rerun bot` on the bot PR so it is reissued from the new `main`. Before asking for a version, check `gh pr list` for an open bot PR of that version.
- After `rerun bot` the bot closes the PR at once. The new one comes only when its scheduled run reaches the feedstock, which takes hours or more, as the closing comment says.
- For the latest released version, an issue titled `@conda-forge-admin, please update version` is the faster path. The admin webservice opens the PR (the docs say it "might start with partial changes", and the rest follows after a few minutes). It also works after a PR was closed by `rerun bot`, and the new PR starts from the current `main`.
- That issue looks for new versions only, so it does not help for an older line. For an older line, wait for the bot.
- Before reviewing or dropping a dependency someone added, find where it came from with `git log -S'<dep>' -- recipe` and read the discussion of that PR. The reason is often there and not in the code.
- To keep maintaining an old line, use a branch (for example `v<X>.<Y>.x`) listed under `bot: abi_migration_branches` in `conda-forge.yml`. It drives migrations only, and new patch versions on that branch are manual. Docs: [several versions](https://conda-forge.org/docs/how-to/advanced/several-versions/) and [updating packages](https://conda-forge.org/docs/maintainer/updating_pkgs/).

## Unsolvable test environment

- Bisect pairs of specs in isolation with pixi in a scratch project (solve only, no install):
  ```bash
  d=$(mktemp -d) && cd "$d" && pixi init -c conda-forge . && pixi add --no-install python=<ver> <spec> <spec>
  ```
  A conflict prints the first error and leaves the manifest unchanged. Delete the directory after. Use the same `python` as the failing variant. A conflict between two conda-forge packages (for example different pins of one shared library) cannot be fixed by the recipe. Report it and wait for a rebuild. Find the chain with `pixi tree -i <pkg>` or by solving each side alone. The culprit is usually a shared library that one side pins to an older minor through `run_exports`. A rebuild of that library with the same pin range (same `run_exports`) needs no rebuild of its dependents.
- A package uploaded minutes ago can show in `api.anaconda.org` before it reaches the CDN the solver reads. The solver then says `<pkg> ==<version> does not exist`. Check `upload_time` and `attrs.depends` (`curl -s https://api.anaconda.org/package/conda-forge/<pkg>/files`). Test the exact version in isolation and retry later. If the new build fixes the conflict, rerun the CI instead of changing pins.

## Bot settings in conda-forge.yml

The bot often writes wrong requirements (a version copied from a neighboring line, hand-added dependencies removed), so the settings are a trade-off between convenience and review effort. The defaults below are a judgment, not documented policy. Ask before changing `bot:` in a feedstock, because the user's own feedstocks differ. Keys and defaults are in the [conda-forge.yml reference](https://conda-forge.org/docs/maintainer/conda_forge_yml/#bot), which is rendered client side from the cf-scripts schema. `automerge` is also in the [infrastructure docs](https://conda-forge.org/docs/maintainer/infrastructure/).

- `bot: inspection: update-all` (`unverified`, from observed behavior) lets the bot rewrite requirements from upstream metadata. `hint-all` only comments suggestions. Prefer `hint-all` when the recipe has hand-added or non-PyPI dependencies, since `update-all` can delete them.
- `bot: automerge` only for simple noarch Python recipes whose tests run `pip check` and import every output. Not for compiled or multi-output recipes.
- `bot: version_updates: exclude` skips versions for good. Deleting the whole `bot:` block restores the schema defaults, it is not a way to disable the bot.
- Build platforms: `provider` and `build_platform` in `conda-forge.yml` choose native or cross compilation per platform. Use native runners when tests must run, cross-compile when native runners are scarce or slow.

## Commit and push

Never close or merge a PR unless told.

- One logical commit. Keep the subject short and generic: `Update dependencies` or `Update <pkg> to <version>`. A descriptive subject is not needed, the body carries the detail (previous behavior, problem, fix). Identity per `SKILL.md`. Commits are append-only, so a pushed subject is not renamed.
- Preferred target: the bot branch, when `maintainerCanModify` is true, as a fast-forward:
  ```bash
  git remote add bot https://github.com/regro-cf-autotick-bot/<name>-feedstock.git
  git push --dry-run bot <local-branch>:<headRefName>
  git push bot <local-branch>:<headRefName>
  ```
  If the branch cannot be modified, open a draft PR from the personal fork and say it supersedes the bot PR.
- Leave a short PR comment with the commit SHA and what changed, then check `gh pr checks <n>`.

## Output

Report the upstream tag diff in a few lines, a table of recipe changes (before, after, why), the local build command and result line, the commit SHA and the PR link. Mark anything unchecked as `unverified`.
