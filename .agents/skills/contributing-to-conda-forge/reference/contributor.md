# Contributor: changes to feedstocks you do not maintain

Applies when the user is not in `recipe-maintainers` of the feedstock. Common rules are in [SKILL.md](../SKILL.md). A new package is in [staged-recipes.md](staged-recipes.md). For recipe changes follow [recipe-quality.md](recipe-quality.md).

- You cannot push to the feedstock or to the bot branch. If the PR allows edits from maintainers, the rerender comment works. Otherwise run `conda-smithy rerender` locally and commit the result in its own commit.
- Keep the PR small and explain the why with evidence (the failing command and first error, then the passing run).
- A maintainer decides. Answer review comments with a commit or a one-sentence reply. If nobody answers for a week or two, ping once.
- To become a maintainer, open an issue titled `@conda-forge-admin, please add user @<login>` on the feedstock, or a PR editing `recipe-maintainers`. Existing maintainers confirm. See the [updating packages docs](https://conda-forge.org/docs/maintainer/updating_pkgs/).
- A failing bot version PR on a feedstock you do not maintain: do not push to its branch. Audit it as in [maintainer.md](maintainer.md), then open a PR from your fork or comment the findings on the bot PR.
- Enabling a platform that the feedstock does not build (for example `osx_arm64`, `linux_aarch64`): the provider is disabled by default in conda-smithy, so a rerender alone adds nothing.
- Set `provider: <platform>: default` in `conda-forge.yml`, which builds natively.
- Do not add `build_platform` cross-compilation unless no native provider exists. The conda-smithy schema (`conda_smithy/schema.py`, `provider` and `build_platform`) is the source of truth.
- Commit the config change and the rerender separately. Read [lessons/changing-the-build.md](lessons/changing-the-build.md) for the build number and pinning checks.
