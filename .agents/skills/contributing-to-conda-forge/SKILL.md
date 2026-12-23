---
name: contributing-to-conda-forge
description: >-
  Guides safe conda-forge work, as maintainer or as outside contributor: feedstock PRs from a
  fork, recipe.yaml or meta.yaml edits, conda-forge.yml, build.number, rerenders (conda-smithy),
  local rattler-build validation, staged-recipes, new outputs (admin-requests), migrations
  (pinning, manual or missing bot PRs), recipe quality (unvendoring, run_exports, C++ -devel split),
  fixing dependencies on bot version PRs, and debugging failing builds or tests with rattler-build
  (CI variants, rattler-build debug, patches, render/solve errors). Use whenever the user mentions
  conda-forge, a feedstock, a conda recipe, rerender, staged-recipes, the conda-forge bot,
  "update deps", "fix the bot PR", a build or test failure, a rattler-build error, an unsolvable
  test environment, or contributing a package to conda-forge, even if they do not name this skill.
---

# Contributing to conda-forge

The fragile parts are git history, bot rerenders, build numbers, dependency pins and local validation. Prefer exact commands and keep the PR branch append-only. This skill covers feedstock and staged-recipes work for maintainers and outside contributors, not general conda packaging.

## Contents

- [Role first](#role-first)
- [Non-negotiable feedstock PR rules](#non-negotiable-feedstock-pr-rules)
- [Standard flow](#standard-flow)
- [Rerender check](#rerender-check)
- [Git identity](#git-identity)
- [PR body checklist](#pr-body-checklist)
- [Command shorthands](#command-shorthands)
- [Keeping this skill current](#keeping-this-skill-current)

## Role first

Decide the role before acting. Compare `extra.recipe-maintainers` in the feedstock recipe with the GitHub login the user means to act as (`gh auth status` lists the logged-in accounts). When the accounts or the list (team handles, variables) make it unclear, ask the user.

- **Maintainer** (listed): bot version PRs, dependency audit, several version PRs, pushing to the bot branch: [reference/maintainer.md](reference/maintainer.md).
- **Contributor** (not listed): [reference/contributor.md](reference/contributor.md).
- **New package** (no feedstock yet): [reference/staged-recipes.md](reference/staged-recipes.md).
- **New output** (new package name on an existing feedstock): [reference/new-outputs.md](reference/new-outputs.md).
- **Migration** the bot has not opened (not propagated, paused, feedstock newer than the migration): [reference/migrations.md](reference/migrations.md).
- **Recipe quality** (unvendoring, source, requirements, C++ `-devel` split and `run_exports`, Python bindings with few CI jobs, tests, license, patches): [reference/recipe-quality.md](reference/recipe-quality.md).
- A build or test failure to reproduce and debug locally (variants, `rattler-build debug`, patches, `--render-only --with-solve`): [reference/debugging-failures.md](reference/debugging-failures.md).
- Situational lessons, one file per phase in [reference/lessons/](reference/lessons/) (changing what is built, failing CI) and one `###` heading per symptom. Read the heading that matches the symptom.

## Non-negotiable feedstock PR rules

- NEVER force push on a feedstock PR. Do not amend, rebase, or use `git push --force` / `git push --force-with-lease`. Every iteration is a new commit so review comments keep reachable SHAs and bot rerender commits are not dropped. If a change is wrong, add a follow-up commit that fixes it.
- Open your own PRs from a personal fork, never from a branch of the feedstock itself, even with maintainer push access. A PR from a feedstock branch triggers a separate build for every push, so `conda-forge-webservices` rejects it and asks for a new PR from a fork. The one exception is a fix pushed onto an existing bot PR branch ([reference/maintainer.md](reference/maintainer.md)), which is not a new PR.
- Increase `build.number` by 1 when the package version is unchanged. Reset `build.number` to `0` when the package version changes (a bot version PR already did).
- When the build matrix inputs changed (`python_min`, `skip`, variant-pinned specs) or the rerender check below shows a diff, ask the bot for a rerender with this exact PR comment: `@conda-forge-admin, please rerender`. The PR needs "Allow edits from maintainers".
- After the bot rerenders, always fetch and fast-forward locally before the next push. The bot pushes onto the PR branch, so stale local pushes can drop that work.

## Standard flow

Pushing, opening a PR and commenting are visible to others: do them only when the user asked or approved, open PRs as drafts, and use the right account per command with `GH_TOKEN=$(gh auth token -u <user>)` instead of `gh auth switch`.

1. Work on a branch in a clone that has the upstream feedstock and a fork remote:
   ```bash
   fork_url=https://github.com/<your-fork-username>/<name>-feedstock.git
   git remote get-url fork >/dev/null 2>&1 && git remote set-url fork "$fork_url" || git remote add fork "$fork_url"
   git fetch origin && git checkout -b <branch> origin/main
   ```
2. Edit the feedstock's actual recipe file, commonly `recipe/recipe.yaml` or older `recipe/meta.yaml`. Apply the build number rule before committing.
3. Validate locally before relying on feedstock CI. Use the feedstock's actual recipe file and a matching `.ci_support/*.yaml` variant for the platform or matrix entry being checked. These paths are examples:
   ```bash
   rattler-build build --recipe recipe/recipe.yaml -m .ci_support/linux_64_.yaml --output-dir ./rb-out
   rattler-build test --package-file ./rb-out/linux-64/<pkg>-<version>-<build>.conda
   ```
   The produced artifact path depends on platform, version, and build string. Test the file or files actually produced under `./rb-out`, not an assumed path. Do not pass `-c` (the variant file sets `channel_sources`). Redirect the build log to a file and never truncate it before checking. Success is `all tests passed!` for every output and no `Test failed`. A local build covers one platform against the current index only. Other platforms are left to CI and must be stated as such.
4. If the change fixes a packaging bug, add a test that reproduces it and verify it fails without the fix. Report both the failing run without the fix and the passing run with the fix in the PR body.
5. Commit normally. Do not rewrite earlier commits:
   ```bash
   git add recipe/recipe.yaml
   git commit -m "Update <package> recipe"
   ```
6. Push to the personal fork and open the PR from that fork:
   ```bash
   git push fork HEAD:<branch>
   gh pr create --repo conda-forge/<name>-feedstock --head <your-fork-username>:<branch> --draft --title "<concise PR title>" --body-file <pr-body-file>
   ```
   Fill `<pr-body-file>` from the PR body checklist below so PR creation is non-interactive and reviewers see the validation evidence.
7. If a rerender is needed, request it in a PR comment:
   ```bash
   gh pr comment <pr-number-or-url> --body "@conda-forge-admin, please rerender"
   ```
8. After the bot pushes the rerender commit, fast-forward locally before more edits:
   ```bash
   git fetch fork <branch>
   git merge --ff-only FETCH_HEAD
   ```

## Rerender check

A rerender is often needed even when the build matrix was not edited, because it also applies pending admin migrations such as CI providers, Docker images, and pinnings. Check whether anything is missing before asking for or committing local rerender changes:

```bash
conda-smithy rerender
test -z "$(git status --porcelain)" && echo up-to-date
```

A clean tree (also no untracked files) means the feedstock is already up to date. If `conda-smithy` leaves changes, inspect them and commit them in their own commit (or request the bot rerender from a clean tree). Do not leave them uncommitted before a `git merge --ff-only`. Keep any iteration append-only.

## Git identity

Set `user.name` and `user.email` to the account that acts on the PR: the `recipe-maintainers` login as maintainer, the fork owner as contributor. When unsure, check a sibling clone (`git log --author=<name> --format='%ae' -1`, a heuristic) and ask.

## PR body checklist

- [ ] PR branch is from `https://github.com/<your-fork-username>/<name>-feedstock`, not the upstream feedstock.
- [ ] `build.number` was increased by 1 or reset to `0`, with the reason stated.
- [ ] Local `rattler-build build` and `rattler-build test` results are included.
- [ ] Packaging bug fixes include the failing result without the fix and the passing result with the fix.
- [ ] Rerender status is stated, including whether the bot commit was fetched with `--ff-only`.

## Command shorthands

Invoked as `/contributing-to-conda-forge <verb> [text]`. The text the user typed after the skill name is: `$ARGUMENTS`. If it is empty, the harness did not pass it: run `?` and say so. The verb is the input's first token, and with no verb it runs `?`. This skill exposes the shared core (see the `creating-skills` skill):

- `?`: list these shorthands and the primary actions: start a feedstock PR, bump the build number, request a rerender, run local validation, audit a bot version PR, submit a new package, apply a missing migration.
- `audit`: audit the dependencies of a bot version PR ([reference/maintainer.md](reference/maintainer.md)).
- `status`: report the current PR state: the fork branch (append-only, never force-pushed), the `build.number` and the reason for it, rerender status and whether the bot commit was fetched `--ff-only`, and local `rattler-build` results.

## Keeping this skill current

When a task teaches something reusable (a bot behavior, a failure mode, a command that works, a doc that corrected a wrong assumption), update this skill or its reference files before finishing. Write the lesson in general terms: the symptom, the cause, the check. Put situational lessons in `reference/lessons/<phase>.md` as a `###` heading titled by the symptom, with the cause and the check. Create a file only for a phase that has none or when a file passes about 150 lines. Do not copy project names, versions, PR numbers or logs into the rules or the references. Replace a stale claim instead of adding a contradicting one, mark unverified claims `unverified`, and keep `SKILL.md` short by moving detail into the role files.

Rattler-build, conda-smithy and conda-forge infrastructure change often. For a rare case, a version-dependent behavior or anything marked `unverified`, check the current official docs or release notes online first and do not trust this skill over them.
