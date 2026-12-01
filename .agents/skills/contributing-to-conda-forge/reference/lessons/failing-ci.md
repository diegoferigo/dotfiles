# Lessons: failing CI

Read this when a feedstock job fails and you need to tell an infrastructure problem from a recipe problem, or to find the real error. One lesson per `###` heading, titled by the symptom. Add new lessons here and keep the commands inside the lesson that uses them. Local reproduction is in [../debugging-failures.md](../debugging-failures.md); concrete cases go in [../past-fixes.md](../past-fixes.md).

### Finding the real error in a job log

List the failing checks, then read the job. The log starts with a long shell trace, so filter it and look at the first real error, not the last line:

```bash
gh pr checks <n> --repo conda-forge/<name>-feedstock | grep -P "\tfail\t"
gh run view <run-id> --repo conda-forge/<name>-feedstock --job <job-id> --log \
  | sed 's/^.*Z //' | grep -v "^+" | grep -in "error\|failed\|conflict\|nothing provides" | head
```

macOS jobs run on Azure and `gh run view` does not serve them. Take `buildId` and `jobId` from the check URL, find the failed step in the timeline and read its log:

```bash
curl -s "https://dev.azure.com/conda-forge/<project-id>/_apis/build/builds/<build-id>/timeline?api-version=7.0" \
  | python3 -c "
import sys, json
for r in json.load(sys.stdin)['records']:
    if r.get('result') == 'failed':
        print(r['name'], (r.get('log') or {}).get('url'), [i['message'][:200] for i in (r.get('issues') or [])])"
curl -s "<log-url>?api-version=7.0" | sed 's/^[^ ]* //' | grep -v "^+" | grep -in "error\|failed" | head
```

A `capacity constraints` message on a macOS arm64 job is a generic notice, not the cause. The cause is in the `Run OSX build` step log.

### The job fails before the build starts (`Could not resolve host`, `Failed to connect`)

A runner network error in the provisioning step, not a recipe problem. Restart it with the PR comment `@conda-forge-admin, please restart ci`. A rocket reaction from the bot confirms it was accepted, also for the PR author who is not a maintainer.

### An aarch64 compile fails with `unrecognized command-line option '-m64'`

A build system forces an x86 platform or flag. It can be set in more than one file (a direct include and a `FetchContent` fallback), so search the whole sdist before writing the patch, then check that it applies on a copy of the sdist of the pinned version:

```bash
curl -sL <sdist-url> | tar xz && grep -rn "<the-flag-or-platform-name>" --include=CMakeLists.txt --include=*.cmake .
patch -p1 --dry-run < recipe/<name>.patch
```
