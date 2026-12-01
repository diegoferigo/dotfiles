# Migrations the bot has not opened

A migration changes a global pin (a library ABI, Python, CUDA, a compiler). The bot opens one PR per affected feedstock. Use this file when a migration applies to a feedstock but no bot PR exists.

## Contents

- [How a migration works](#how-a-migration-works)
- [Why no PR exists](#why-no-pr-exists)
- [Apply one manually](#apply-one-manually)
- [Stale, conflicted or failing bot PRs](#stale-conflicted-or-failing-bot-prs)
- [Unverified](#unverified)

## How a migration works

- The pinning feedstock (`conda-forge-pinning-feedstock`) holds active migrations as yaml files in `recipe/migrations/`. Finished ones are deleted there and merged into `conda_build_config.yaml`.
- Per feedstock, a migration is `.ci_support/migrations/<name>.yaml` plus a `build.number` bump of `bump_number`, then a rerender regenerates `.ci_support/*.yaml`.
- Useful keys: `migrator_ts` (identity), `paused` (bot stops), `bump_number` (0 means only add builds), `exclude_pinned_pkgs` (the pinned package's own feedstock is skipped), `include_noarch` and `include_build` (default false), `use_local` (conda-smithy keeps the feedstock's copy).
- The bot includes a feedstock only if the pinned package is in its `host` requirements (`build` if there is no `host`). noarch, archived and bot-marked-bad feedstocks are skipped.
- At rerender, conda-smithy deletes a feedstock migration file that the installed pinning no longer lists, unless `use_local: true`.

## Why no PR exists

Check in this order. Do not force anything for a feedstock that is only queued.

1. See the state: https://conda-forge.org/status/ (in PR, awaiting PR, done) and the pinning feedstock's `recipe/migrations/` (current) and git history (finished).
2. Queued: the bot opens PRs in limited batches, so wait unless it is urgent.
3. Paused or excluded: read the migration yaml for `paused`, `exclude_*`, `include_*`.
4. Not matching: the pinned package is not in `host`, or the feedstock is noarch.
5. Upstream first: the bot waits for predecessors in the dependency graph.
6. Marked bad: an earlier failing bot PR can stop new ones. Look at the feedstock's open and closed bot PRs.
7. Done before the feedstock existed, or the feedstock is new and not in the bot graph. Compare the pin in `.ci_support/*.yaml` with the pin in the pinning `conda_build_config.yaml`: if they differ, a rerender alone updates it.
8. Dependency not propagated yet: the migrated package is not available on the CDN. Check with the Anaconda API ([maintainer.md](maintainer.md#unsolvable-test-environment), CDN caveat) before building.

## Apply one manually

1. Get the file from the pinning feedstock: copy `recipe/migrations/<name>.yaml` unedited into `.ci_support/migrations/`. For a finished migration there is nothing to copy.
2. Bump `build.number` by the file's `bump_number` (this overrides the default of 1). For a finished migration, bump only if the rerender changes the build matrix and a rebuild is needed.
3. Rerender: `conda-smithy rerender` locally, or `@conda-forge-admin, please rerender` on the PR.
4. Review the generated `.ci_support/*.yaml` diff and validate with the standard flow in `SKILL.md`.
5. One logical commit for the migration. Generated files go in their own commit.
6. Never hand-edit a migration file. If it does not fit, ask in the pinning feedstock.

Migration files are also removed or added by hand in feedstocks with a small CI matrix, for example a closed CUDA migration, or a pin migration applied as its own "Rebuild for <pin>" PR before the bot reaches the feedstock. Keep these as one PR per migration.

## Stale, conflicted or failing bot PRs

- `@conda-forge-admin, please rerun bot` adds the `bot-rerun` label and the bot reissues the PR.
- Closing a bot PR by hand marks it as not wanted, so the bot will not reopen it.
- If the recipe needs changes (Python, CUDA or library bumps often do), push the fix on the bot branch ([maintainer.md](maintainer.md#commit-and-push)) and keep the bot PR open until yours merges.
- A package that will never be compatible: convert the bot PR to draft and say why.
- Bad migration: open an issue in `conda-forge-pinning-feedstock`. Bot fault: `regro/cf-scripts`.
- Old release branches: only `main` is migrated unless `conda-forge.yml` sets `bot: abi_migration_branches` (`unverified`, from code only).

## Unverified

- The key semantics above (`bump_number`, `include_*`, host rule, stale-file deletion) come from cf-scripts and conda-smithy code, not from docs.
- `bot-rerun` and the closed-PR behavior come from the bot docs and code, not tested here.
- The numbers of the bot's per-run PR limit and the "too many open PRs" rule.
- Whether a new feedstock never receives migrations that finished before it existed.
- `bot: inspection` values and docs for `abi_migration_branches` (only the code was checked).
- Behavior for recipes built with a different tool than conda-build or rattler-build.
