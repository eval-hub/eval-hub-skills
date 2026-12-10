# evalhub-bug-review procedure

Detailed commands, per-repository signals and verification probes for the steps
in [SKILL.md](SKILL.md). Follow the steps in order; do not skip Step 0, Step 2, Step 5 or Step 8.

## Step 0 — Identify the repository under review

Never assume the working directory matches the target. For a PR, read the URL it
was supplied with; for a branch or working tree, inspect the tree:

```bash
# pass the PR URL (or an explicit --repo) so a same-numbered PR in the current
# checkout cannot be inspected by accident
gh pr view <pr-url> --json url,baseRefName --jq '.url'
gh pr view <n> --repo <owner>/<repo> --json url,baseRefName --jq '.url'
test -d internal/eval_hub && echo "eval-hub service (Go)"
ls adapters/*/provider.yaml 2>/dev/null | head -3   # contrib adapters
test -f adapters/<name>/main.py && echo "contrib adapter"
```

- Go service signals: `internal/eval_hub/`, `pkg/api/`, `docs/src/openapi.yaml`,
  `cmd/eval_runtime_sidecar/`.
- Contrib signals: `adapters/<name>/main.py`, `provider.yaml`, `Containerfile`,
  `requirements*.txt`, `meta/job.json`, `collections/*.yaml`,
  `.github/workflows/test-<name>.yml`.
- A diff can contain both (for example a contrib adapter, its
  `collections/*.yaml` entry, and the matching eval-hub
  `config/providers/<name>.yaml` change); run both checklists and say so in
  `Coverage`.

State the repository and the checklist range you are using in the report's
summary line. Everything below that names Go commands applies only to eval-hub;
contrib verification commands are in Step 5b.

Save the original checkout before any review-time changes so Step 8 can
restore it without re-deriving (which would capture a temporary review branch).
Save the checkout path before switching directories (current directory may become
a temporary clone during the review):

```bash
orig_branch=$(git rev-parse --abbrev-ref HEAD)
orig_commit=$(git rev-parse HEAD)
if [ "$orig_branch" = "HEAD" ]; then orig_ref="$orig_commit"; else orig_ref="$orig_branch"; fi
orig_dir=$(git rev-parse --show-toplevel)
# Steps 0–8 must run in the same persistent shell so $orig_ref/$orig_dir remain
# available; if Step 8 runs in a separate shell, persist and recover with a
# fallback for unset TMPDIR and unique names when concurrent reviews are possible:
#   tmp_ref=$(mktemp "${TMPDIR:-/tmp}/evalhub-bug-review-orig-ref.XXXXXX")
#   tmp_dir_file=$(mktemp "${TMPDIR:-/tmp}/evalhub-bug-review-orig-dir.XXXXXX")
#   echo "$orig_ref" > "$tmp_ref"
#   echo "$orig_dir" > "$tmp_dir_file"
# For a single review without mktemp you may use the fixed paths below, but
# concurrent reviews will overwrite them — prefer mktemp in that case:
#   echo "$orig_ref" > "${TMPDIR:-/tmp}/evalhub-bug-review-orig-ref"
#   echo "$orig_dir" > "${TMPDIR:-/tmp}/evalhub-bug-review-orig-dir"
# Track whichever file path you created and remove it in Step 8.
```

## Step 1 — Resolve the review target

Accept a PR number/URL, branch, commit range, or "uncommitted". **Validate** that
a PR number matches `^[0-9]+$` before interpolating it into a shell command, and
resolve the base branch first (`gh repo view --json defaultBranchRef --jq
'.defaultBranchRef.name'`) — never assume `main`.

```bash
gh pr view <n> --json number,title,url,state,isDraft,author,baseRefName,headRefName,body,files
gh pr diff <n>
gh pr view <n> --json commits --jq '.commits[] | "\(.oid[0:8]) \(.messageHeadline)"'
mb=$(git merge-base "origin/<base>" HEAD)   # branch target: diff from merge base
git diff --stat "$mb"...HEAD && git diff "$mb"...HEAD
git status --porcelain && git diff && git diff --cached   # uncommitted target
```

The base branch and merge base resolved here (`<base>`, `$mb`) are the review
target that later steps reuse; do not re-resolve them against a different
repository or assume the working directory's default branch.

Stay read-only: never check out, stash, rebase, or reset the working tree
unasked. An empty diff — or one touching only generated or ignored files — ends
the review in one sentence; do not invent findings. What counts as ignorable
differs by repository:

- eval-hub: `docs/openapi*.{yaml,json}`, `docs/index*.html`, `bin/`, coverage
  output.
- contrib: `.venv/`, `__pycache__/`, `.pytest_cache/` (should never be
  committed), and a `requirements.lock` that changed without a matching
  `requirements.txt`/`constraints.txt` change. A lock-only bump is usually
  Dependabot, but it does not end the review: still review the lock diff for
  broken or incompatible pins, identify which packages moved, and run the §18
  dependency checks before moving on. When `requirements.txt` or
  `constraints.txt` did change, check the same §18 points against the regenerated
  lock.

For a very large diff review by group and say which groups you covered:

- eval-hub: handlers → storage → runtimes → routes → tests → docs.
- contrib: `provider.yaml` → `main.py` → shared modules → tests →
  `Containerfile`/requirements → `Makefile`/CI → README/docs/collections.

## Step 2 — Build context beyond the diff hunks

Read the surrounding function/file and its test file for every changed file; a
hunk alone rarely shows the invariant that broke. Collect:

1. **Intent** — PR body, linked issue, commit type. A `refactor` that changes
   behavior, or a `fix` with no regression test, is a finding candidate.
   Deploy-order and external-dependency sentences ("deploy its images with these
   catalog changes", "the adapter changes are in contrib PR #N") are claims to
   verify, not context — see [checklists.md](checklists.md) §12 and
   [checklists-contrib.md](checklists-contrib.md) §20.
2. **Contract surfaces** — by repository:
   - eval-hub: `docs/src/openapi.yaml`, `pkg/api` structs,
     `internal/eval_hub/messages/messages.go`, `internal/eval_hub/constants/*`,
     DB schema/migrations, `sidecar_config.json` keys, MCP tool schemas.
   - contrib: the adapter's `provider.yaml` (benchmark ids, `metrics`,
     `parameters`, `agent:` block), the `FrameworkAdapter.run_benchmark_job`
     signature, `meta/job.json`, `collections/*.yaml`, the credential rules in
     `docs/model-role-auth.md`, the `Containerfile` `ENTRYPOINT`, and the README
     tables that advertise the adapter.
3. **Blast radius** — the invariant each change can break:
   - eval-hub: tenant/owner scoping, job state machine, transaction atomicity,
     context lifetime, HTTP status contract, cluster resource lifecycle,
     generated docs.
   - contrib: whether the job runs at all in a disconnected pod, whether the
     reported metric is the one the collection/dashboard reads, whether a
     credential can be silently substituted, whether a child process or
     temporary file outlives the job, whether the shipped image contains the
     code that was tested.
4. **Callers** — eval-hub: grep call sites of every changed exported function or
   storage method. contrib: grep the other adapters that import the same helper
   (`_hf_offline.py`, `judge_auth.py`, `subprocess_utils.py`,
   `scoring_context.py`), plus the eval-hub `config/providers/<name>.yaml` and
   the docs that describe the adapter. A shared helper changed for one adapter
   silently changes the others.

## Step 3 — Fast path: Bugbot subagent (Cursor only)

If a `bugbot` subagent exists, launch exactly one (`subagent_type: "bugbot"`, not
in the background unless asked) without computing the diff first, and give it the
repository path, `Diff: branch changes` (or `uncommitted changes`, or `natural
language` + per-file `Change Description`), base branch and instructions. Retry
once, then continue with Step 4 — the checklist is the primary path. Reconcile
its output (de-duplicate, re-verify); without the subagent, go to Step 4.

## Step 4 — Run the checklist for the repository

**eval-hub (Go)** — work through [checklists.md](checklists.md) §1–§12, highest
yield first: multi-tenancy, context lifetime, errors/transactions, job state
machine, runtimes/sidecar, API contract/docs, security, observability, tests,
repo conventions, cross-repo adapter coupling. Three are easy to miss:

- **Identity** — `h.getStorage(ctx)` on every handler storage call,
  `s.canContinueRequest(...)` on new routes, tenant/owner on list *and*
  `total_count`, `--local` mode intact.
- **Cross-repo adapter contract** — if the diff touches
  `config/providers/*.yaml`, `tests/benchmarks/testdata`,
  `tests/benchmarks/generate`, or the `tests/features` jsonnet payloads, check
  the referenced `eval-hub/eval-hub-contrib` PR's merge state and the adapter that
  runs today on contrib's default branch, then classify the mismatch as reject
  (loud) or ignore (silent). Procedure and probes: §12.
- **Contract and generated docs** — `docs/src/openapi.yaml` is the only hand-edit
  target; `make documentation` regenerates the rest.

**eval-hub-contrib (Python)** — work through
[checklists-contrib.md](checklists-contrib.md) §13–§22 in order: adapter contract
and JobPhase lifecycle, provider catalog drift, credentials/roles/offline assets,
subprocess lifecycle, results/artifacts/MLflow, dependencies/Containerfile,
tests and CI wiring, cross-repo coupling, then the quick scan. Three are easy to
miss:

- **Declared ≠ implemented** — every `benchmarks[].id`, `benchmarks[].metrics`
  and `parameters[].name` in `provider.yaml` must be dispatched and read by
  `main.py`; CI only checks that the file exists and parses
  (`.github/scripts/validate_provider.py`), so drift here ships silently.
- **JobPhase contract** — phases in order, `PERSISTING_ARTIFACTS` only when
  `config.exports.oci` is set, never emit `COMPLETED` manually, FAILED carries
  `MessageInfo`, only `status`/`phase` are forwarded.
- **Credential substitution** — role keys come from `model.auth.secret_ref` via
  `read_model_auth_key`/`resolve_model_credentials`; a new env-var or inline-URL
  fallback re-introduces the silent judge/target substitution that
  `docs/model-role-auth.md` and PRs #263/#297/#304 removed.

## Step 5 — Verify each finding before reporting

For every candidate: quote the exact lines; name the failure mode (input/sequence
→ wrong outcome) or downgrade it to a question; confirm it is not guarded
elsewhere (validation, middleware, storage wrapper, caller — in contrib: SDK
wrapper, sidecar, `finally` cleanup, CI workflow); confirm the diff introduced it
— pre-existing bugs once, labelled "pre-existing, not introduced here". Verify
read-only where cheap, and never let a tool mutate the working tree unasked.

**5a — eval-hub (Go):**

```bash
before=$(git status --porcelain --ignored)  # baseline, before any probe
before_ignored=$(git ls-files --others --ignored --exclude-standard | sort)  # already-existing ignored dirs report only parent (e.g., !! bin/); record individual files for bin/tools/lint detection
# if Step 8 may run in a separate shell, persist baselines for recovery:
#   printf '%s\n' "$before" > "${TMPDIR:-/tmp}/evalhub-bug-review-before"
#   printf '%s\n' "$before_ignored" > "${TMPDIR:-/tmp}/evalhub-bug-review-before-ignored"
gofmt -l .                # lists unformatted files; make fmt would rewrite them
make lint && go build ./...
go test ./internal/eval_hub/<pkg>/... -run '<TestName>' -count=1
make verify-api-docs      # only when docs/src/openapi.yaml changed
git diff --stat           # tracked files: must show no change from the review
diff <(echo "$before") <(git status --porcelain --ignored)   # new/changed entries
diff <(echo "$before_ignored") <(git ls-files --others --ignored --exclude-standard | sort)  # detects new files inside already-ignored parent
```

`make lint` installs golangci-lint under `bin/tools/`, and `make
verify-api-docs` runs `npm i @redocly/cli` when `node_modules/` is missing.
Both are gitignored and are left on disk, and the checkout already carries
ignored entries (`bin/`, `node_modules/`, `.venv/`), so the comparison has to
be against the baseline captured before the first probe: plain `git status
--porcelain` omits ignored paths entirely, and an empty result proves nothing
about a checkout that was already populated. Also confirm `package-lock.json`
is still unmodified.

**5b — eval-hub-contrib (Python):** there is no `make lint`/`gofmt` here, and
`make test-<adapter>` creates `.venv` and installs packages. Prefer the
side-effect-free checks first, and reuse an existing adapter venv when present:

```bash
root=$(git rev-parse --show-toplevel)          # probes cd into the adapter
before=$(git -C "$root" status --porcelain --ignored)   # baseline, before any probe
before_ignored=$(git -C "$root" ls-files --others --ignored --exclude-standard | sort)  # already-existing ignored dirs report only parent; record individual files
# if Step 8 may run in a separate shell, persist baselines for recovery:
#   printf '%s\n' "$before" > "${TMPDIR:-/tmp}/evalhub-bug-review-before"
#   printf '%s\n' "$before_ignored" > "${TMPDIR:-/tmp}/evalhub-bug-review-before-ignored"
git diff --stat                                   # unchanged tracked files
# syntax only, no __pycache__ written
python3 -c 'import ast; ast.parse(open("adapters/<name>/main.py").read())'
# provider.yaml parses and its catalog is what you claim it is
# (bare python3 usually lacks pyyaml; uv is used across this repo)
uv run --quiet --with pyyaml python - <<'PY'
import pathlib, yaml
for p in sorted(pathlib.Path("adapters").glob("*/provider.yaml")):
    d = yaml.safe_load(p.read_text()) or {}
    print(p.parent.name, "id=", d.get("id"), "type=", d.get("type"),
          "benchmarks=", len(d.get("benchmarks") or []))
PY
# one adapter's suite, offline tests only (CI uses -m "not local");
# no .pytest_cache/ or __pycache__/ left behind
cd adapters/<name> && PYTHONDONTWRITEBYTECODE=1 \
  .venv/bin/python -m pytest tests/ -q -m "not local" -p no:cacheprovider
# optional style check only for adapters that ship a ruff.toml
.venv/bin/python -m ruff check .
# only the entries the review itself created; the rest was in the baseline
diff <(echo "$before") <(git -C "$root" status --porcelain --ignored)
diff <(echo "$before_ignored") <(git -C "$root" ls-files --others --ignored --exclude-standard | sort)  # detects new files inside already-ignored parent
```

`uv run --with pyyaml` creates no `.venv` at the repository root (there is no
project there) — it only fills the uv cache. Adapters usually already carry
`.pytest_cache/` and `__pycache__/` (this repository has dozens of ignored
entries), so if a probe that could not use the flags above writes caches,
remove only the paths the baseline comparison reports as new — never `rm -rf` a
cache directory that was there before. `git diff --stat` shows tracked changes
only and plain `git status --porcelain` omits ignored paths, so the baseline
diff is what proves the tree is as you found it.

If no `.venv` exists, do not run `make test-<adapter>` just to see output: run
`python3 -m pytest` only if the runtime deps are already importable, otherwise
report the test as **not run** in `Coverage` and say why. `make image-<adapter>`
and `podman build` are out of scope for a review — say the image was not built
rather than guessing.

Mark each finding **confirmed** (provable from code or reproduced) or
**suspected** (needs runtime/cluster/network conditions).

## Step 6 — Report

Use [report-template.md](report-template.md): a summary line naming the
repository and the checklist range, a table sorted highest severity first with
exactly `Severity | Location (file:line) | Finding`, a `Details` block per
actionable finding (snippet, failure mode, suggested direction — **no patch**
unless asked), then `Coverage`: what you reviewed, what you could not (for
example `@cluster` paths in eval-hub, `local`-marked adapter tests or an unbuilt
image in contrib), open questions. If nothing is wrong, say
`No bugs found in this diff (M files reviewed).` with no padding.

## Step 7 — Optional follow-ups (only when asked)

- **Post to the PR** — `gh pr review` or `gh api
  repos/{owner}/{repo}/pulls/<n>/comments`; show the text, get confirmation.
  This is the one thing the review cannot undo by itself: to retract it, note
  the comment/review id and `gh api -X DELETE
  repos/{owner}/{repo}/pulls/comments/<id>`. A submitted review is dismissed,
  not deleted: `gh api -X PUT
  repos/{owner}/{repo}/pulls/<n>/reviews/<id>/dismissals -f message='<why>'`
  (`message` is a required body field). Dismissing needs "Pull requests" write
  access, and on a protected branch you must be a repository administrator or
  be in the list of people or teams allowed to dismiss reviews.
- **Fix the findings** — separate pass, regression test first, then the
  repository's own gate:
  - eval-hub: `make fmt lint` and `go test ./internal/... ./cmd/... ./pkg/...`.
  - contrib: the adapter's suite (`.venv/bin/python -m pytest tests/ -q -m "not
    local"`, plus `ruff check` when the adapter ships a `ruff.toml`).
- **Commit** — Conventional Commits with the adapter as scope
  (`fix(lighteval): ...`); contrib enforces it with commitizen
  (`.cz.toml`, `cz check --rev-range origin/main..HEAD` in CI).
  - eval-hub: sign off with `-s` and add exactly one trailer from
    `make -s assisted-by-trailer`; never guess it.
  - contrib: there is no `assisted-by-trailer` target. Match the trailers the
    repository already uses (`Assisted-by: <model> (<harness>)` and
    `Signed-off-by: ...`), and ask rather than inventing a model name.

## Step 8 — Clean up temporary resources

Remove all temporary state created for this review — workspaces, worktrees,
cloned checkouts, temporary branches, temp files/dirs and
downloaded artifacts — so the checkout is as found. Run unconditionally at
the end of the review, even when findings are empty or a step failed, and do
not delete pre-existing worktrees, branches or stashes that were present
before the review. This procedure creates no stashes, so do not delete any
stash entry that existed before the review.

1. Restore the original branch/checkout recorded in Step 0 (do not re-derive
   it at cleanup time). This procedure creates no stashes, so do not pop or
   drop any stash.
2. Remove only the worktrees, workspaces, branches, clones and temp paths you
   created for this review (track them as you go; never `rm -rf` a cache
   directory that was in the Step 5 baseline).
3. Verify no leftover state remains:

```bash
# baseline captured in Step 5: git status --porcelain --ignored
# plus before_ignored=$(git ls-files --others --ignored --exclude-standard | sort)
# for already-existing ignored directories (see Step 5 notes on bin/tools/lint)
# original branch/commit and directory saved in Step 0 before any review-time changes — do not re-derive here:
#   orig_branch=$(git rev-parse --abbrev-ref HEAD)
#   orig_commit=$(git rev-parse HEAD)
#   if [ "$orig_branch" = "HEAD" ]; then orig_ref="$orig_commit"; else orig_ref="$orig_branch"; fi
#   orig_dir=$(git rev-parse --show-toplevel)
# if Step 8 runs in a separate shell, recover (otherwise Steps 0–8 must run in the same persistent shell):
#   [ -n "$orig_ref" ] || orig_ref=$(cat "${TMPDIR:-/tmp}/evalhub-bug-review-orig-ref" 2>/dev/null)
#   [ -n "$orig_dir" ] || orig_dir=$(cat "${TMPDIR:-/tmp}/evalhub-bug-review-orig-dir" 2>/dev/null)
#   [ -n "$before" ] || before=$(cat "${TMPDIR:-/tmp}/evalhub-bug-review-before" 2>/dev/null)
#   [ -n "$before_ignored" ] || before_ignored=$(cat "${TMPDIR:-/tmp}/evalhub-bug-review-before-ignored" 2>/dev/null)
# if you used mktemp for unique per-review files, recover from those paths instead:
#   [ -n "$orig_ref" ] || orig_ref=$(cat "$tmp_ref" 2>/dev/null)
#   [ -n "$orig_dir" ] || orig_dir=$(cat "$tmp_dir_file" 2>/dev/null)
# restore in the original checkout directory — current directory may be a temporary clone
# (checkout failure is visible; do not hide diagnostics with 2>/dev/null || true)
git -C "$orig_dir" checkout "$orig_ref"
# delete only what this review created — replace names with your tracked list
git worktree list
git worktree remove <path> --force  # if you created a worktree/workspace
git branch -D <temp-branch>         # if you created a temporary branch
# remove only explicitly recorded temporary paths you created (track them as you go)
# e.g., rm -rf "$tmp_dir"  # only if $tmp_dir was created by this review; skip if no path was created
# final verification — compare against baseline, including ignored directory contents
# (git status --porcelain --ignored reports only parent like '!! bin/' when bin/ already ignored;
#  enumerate ignored files individually to detect new leftovers such as bin/tools/lint)
diff <(echo "$before") <(git -C "$orig_dir" status --porcelain --ignored)
diff <(echo "$before_ignored") <(git -C "$orig_dir" ls-files --others --ignored --exclude-standard 2>/dev/null | sort)
git branch --list
git worktree list
# remove the persisted tracking files you created for separate-shell recovery:
rm -f "${TMPDIR:-/tmp}/evalhub-bug-review-orig-ref" "${TMPDIR:-/tmp}/evalhub-bug-review-orig-dir" \
      "${TMPDIR:-/tmp}/evalhub-bug-review-before" "${TMPDIR:-/tmp}/evalhub-bug-review-before-ignored"
# if you used mktemp, remove those unique files instead: rm -f "$tmp_ref" "$tmp_dir_file"
```
