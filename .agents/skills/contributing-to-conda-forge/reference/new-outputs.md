# New outputs on an existing feedstock

Applies when a recipe gains a new package name (a new output such as an extra, a `-devel` or a meta output). conda-forge only accepts an upload if the output name is registered for that feedstock. A new name needs a request to `conda-forge/admin-requests`. Evidence from past requests is in the PR history of that repository. Re-check its README and PR template before relying on the details below. For how to split a C++ library into `-devel` outputs and which `run_exports` to set, see [recipe-quality.md](recipe-quality.md#c-libraries-runtime-and-devel-split).

## When a request is needed

- The feedstock uploads a name it has not registered. Outputs matching an existing glob of the feedstock are registered automatically, and others are not (`auto_register_all` is off in `conda-forge/feedstock-outputs`).
- Green PR CI does not prove registration: PR builds do not upload. The failure shows on the `main` build, as `output <name> not allowed for conda-forge/<feedstock>-feedstock`, or as an issue titled "[warning] failed package validation and/or copy". A token reset does not fix it.
- Check first whether an existing glob already covers the name. If so, no request is needed (a past request was closed for this reason).
- Whether staged-recipes registers the outputs of a brand new feedstock automatically is `unverified`. Check the feedstock `main` build after the first merge.

## Request

1. Open the feedstock PR that adds the output first, so the request can link it.
2. Add `requests/<feedstock-or-topic>.yml` to `conda-forge/admin-requests` from a fork:
   ```yaml
   action: add_feedstock_output
   feedstock_to_output_mapping:
     <feedstock-name>:
       - exact-output-name
       - "prefix-*"
   ```
   Prefer exact names over globs, and a prefix glob only for a family of outputs. A glob is stored in `feedstock_outputs_autoreg_allowlist.yml` (Python `fnmatch`) and registers every matching name for the feedstock, including names already registered to another feedstock: `conda_forge_metadata.package_to_feedstock` returns the union of the glob matches and the registered feedstocks, and the upload check passes if the feedstock is in that list. A glob such as `<prefix>-*` therefore lets the feedstock also publish same-prefix packages of sibling feedstocks. The README warns that it "squats" on all future matches. Core reviewers may ping the sibling feedstocks for a paper trail. Reviewers may suggest naming extras `<pkg>-with-<extra>`. It is a convention seen on conda-forge (hundreds of noarch names, mostly from projects with many extras), not a requirement, and it does not apply to outputs already published under other names. Extras as a first-class feature are proposed in CEP 44 (optional dependency groups), the long-term replacement for such outputs (its approval status is `unverified`).
3. Title: short imperative, for example "Create `<name>` output". Body: the repository template with the boxes ticked, a ping to `@conda-forge/<feedstock>`, a one-line reason and the link to the feedstock PR.
4. Wait for the `check` workflow. Core members are slow, so re-ping `@conda-forge/core` after about a week.
5. Do not merge the feedstock PR before the request is merged. After it merges, rerun the failed upload job (restart the CI on `main`).
6. Mention the new outputs in the feedstock PR so reviewers know the request is pending.
