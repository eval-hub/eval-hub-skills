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

Record the review target before reading any code, and keep it in the report:

- repository (`owner/name`), the PR URL or a branch/commit-range/"uncommitted" target, and the base ref Step 1 resolved;
- base SHA (`git rev-parse origin/<base>`), merge base (`git merge-base origin/<base> HEAD`), and the reviewed head SHA — for a PR, `headRefOid` from `gh pr view <n> --json headRefOid`; for a branch/commit-range/"uncommitted" target, `git rev-parse HEAD` — recorded separately from the **inspected source SHA**: the `git rev-parse HEAD` of the tree the review actually reads;
- scope — a full review, a fixes-only follow-up, or a named subset — and whether it was narrowed by the user.

Check that the files and tests being inspected match the requested revision: the PR's changed-file list (`gh pr view <n> --json files`) must match `git diff --name-only $(git merge-base origin/<base> HEAD)...HEAD`, and a local probe must match the working tree you were asked to review. For a working-tree target, include staged, unstaged and relevant untracked files (`git status --porcelain`), and label that evidence as **local** — the pushed PR may differ from it. Keep local evidence and pushed-PR evidence separate in the report. This file-list match is a sanity check only — it does not bind your evidence to the pushed PR head.

Before treating local source as PR evidence, bind it to the pushed head: the inspected source SHA must equal `headRefOid` from `gh pr view <n> --json headRefOid`. Verify it (`test "$(git rev-parse HEAD)" = "$(gh pr view <n> --json headRefOid --jq .headRefOid)"`), or inspect source pinned to that SHA instead (a temporary worktree or clone at `headRefOid`, removed in Step 8, or blobs read via `git show <headRefOid>:<path>`). Matching filenames and the Step 6 remote-head re-check do not bind the evidence either — they detect drift after the fact, not what was inspected. If the local tree cannot be matched to `headRefOid` and you do not pin to it, label the evidence **local** and scope every claim to the local tree — never present it as the pushed PR. Record the inspected source SHA in the report's history block; when it differs from `headRefOid`, say so in `Coverage`.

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
base_sha=$(git rev-parse "origin/<base>")
mb=$(git merge-base "origin/<base>" HEAD)   # branch target: diff from merge base
head_sha=$(git rev-parse HEAD)              # branch/commit-range/"uncommitted" targets
# for a PR target, the reviewed head is the remote headRefOid, not HEAD:
#   head_sha=$(gh pr view <n> --json headRefOid --jq .headRefOid)
inspected_sha=$(git rev-parse HEAD)         # the tree actually inspected; for PR evidence it must equal headRefOid
gh pr view <n> --json number,title,url,state,isDraft,author,baseRefName,headRefName,body,files,headRefOid
gh pr diff <n>
gh pr view <n> --json commits --jq '.commits[] | "\(.oid[0:8]) \(.messageHeadline)"'
git diff --stat "$mb"...HEAD && git diff "$mb"...HEAD
git status --porcelain && git diff && git diff --cached && git ls-files --others --exclude-standard   # uncommitted target
```

The base branch, base SHA, merge base and head SHA resolved here (`<base>`,
`$base_sha`, `$mb`, `$head_sha`) are the review target that later steps reuse;
the inspected source SHA (`$inspected_sha`) is tracked separately and carried
into the report's history block. Do not re-resolve them against a different
repository or assume the working directory's default branch. For an
"uncommitted" target, the reviewed evidence is the local tree —
staged, unstaged and relevant untracked files — and must be labelled **local** in the
report rather than presented as if it were the pushed PR. Never infer an earlier
review's SHA from the parent commit of this head (see Step 2).

Stay read-only: never check out, stash, rebase, or reset the working tree
unasked. An empty diff — or one touching only generated or ignored files — ends
a first review in one sentence; do not invent findings. When a repeat review
has an earlier open finding, an empty diff does not end the review: continue to
Step 2's history reconciliation and to Steps 5–6 so the comparison against the
prior report is produced (see Step 2b and Step 6). What counts as ignorable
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
hunk alone rarely shows the invariant that broke. Before collecting context,
establish whether this is a repeat review.

### 2a — Establish a baseline before assessing progress

Look for the last comparable report, in priority order:

1. the conversation — a report produced earlier in this session or thread;
2. user-supplied reports (pasted, attached, or named in the request);
3. accessible PR reviews and threads —

   ```bash
   # retain the report contents (`body`) and the commit each review/inline
   # comment was made against (`commit_id`) — both are needed to decide
   # whether a candidate is a usable earlier report
   gh api repos/{owner}/{repo}/pulls/<n>/reviews --jq '.[] | {id, user: .user.login, state, submitted_at, commit_id, body}'
   gh api repos/{owner}/{repo}/pulls/<n>/comments --jq '.[] | {id, user: .user.login, path, line, in_reply_to_id, commit_id, original_commit_id, created_at, body}'
   gh api repos/{owner}/{repo}/issues/<n>/comments --jq '.[] | {id, user: .user.login, created_at, body}'
   ```

   Read the `body` of each candidate before ruling it out — it carries the
   report text (scope, findings, IDs) — and keep `commit_id` (and
   `original_commit_id` for inline comments) as the SHA that review refers to.
   If output is truncated, paginated away or otherwise missing the fields you
   need, fetch the candidate before deciding there is no usable history:
   `gh api repos/{owner}/{repo}/pulls/<n>/reviews/<review-id>` or
   `gh api repos/{owner}/{repo}/pulls/<n>/comments/<comment-id>`.

For each candidate prior report, record: its reference, the SHA it reviewed,
its scope, and its finding IDs. Then:

- **Usable history** → this is a repeat review. For every earlier finding,
  Step 5 assigns a current disposition (verified fixed / still open /
  regressed / invalidated / unverified) with evidence. Reuse the earlier IDs.
- **No usable history** → perform a complete review and establish a baseline.
  If only a previous finding is available (no reviewed SHA, no scope), recheck
  its trigger and mark its origin **unknown** — do not guess how many bugs
  earlier reviews missed.
- Never infer the prior reviewed SHA from the parent commit of the current
  head, from a merge commit's first parent, or from "whatever the PR was
  before the latest push". If you cannot name the SHA a prior report reviewed,
  it did not establish a baseline for the fixes you are checking.
- Comments are evidence to check, not verdicts. A resolved thread, a 👍, or a
  commit message ("fix: ...") cannot prove a fix — re-verify the trigger
  against the current tree before closing anything.

### 2b — Repeat reviews: map the delta against the merge base

For a repeat review, inspect both:

1. the **complete change** from merge base to current head —
   `git diff --stat "$mb"...HEAD` — because unchanged base code is not this
   PR's defect; and
2. the **delta since the previous reviewed head** —
   `git diff --stat <prior-sha> HEAD` — the two snapshots, compared directly.

Across a rebase the prior SHA may be unreachable from the current branch; that
is expected — compare the snapshots file-by-file instead of using a three-dot
range with a stale merge base. Changes that landed on the base branch between
the old and the new merge base are inherited, not introduced here: account for
them separately and never attribute them to this PR's fixes. If the user limits
scope to fixes, honor that scope, review only the fix paths, and label the
result accordingly in `Coverage` ("fixes-only re-review; the rest of the diff
was not re-reviewed").

An empty or generated-only diff does not end a repeat review the way it ends a
first one: still produce the comparison against the prior report (see Step 6
and report-template.md), even when there is nothing new to read.

### 2c — Collect context and trace each changed contract end to end

Collect:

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
   silently changes the others. Include unchanged code when the diff changes
   how it behaves: a changed default parameter, a reordered call, a narrowed
   return type or a new error path affects every caller, not just the ones in
   the hunk.

For every changed **contract** in the diff — a flag, schema field, endpoint,
SDK call, credential path, environment variable, Containerfile — record: the
expected outcome, the entry point, the downstream consumer, the relevant
failure paths and the test evidence. Then trace the success path and the
plausible failures across those boundaries, with the change in place. Select
the checks by **behavior**, not by file extension or directory: Python or
deployment code inside the Go repository (`tests/features` jsonnet, scripts,
`Containerfile`, CI YAML) is reviewed with the same rigor as the Go around it,
using the subsystem rows in Step 4. When two or more touched subsystems
interact, trace at least one affected path across their boundaries (for
example credentials through the API handler into the sidecar and out to the
job, or a provider.yaml parameter through dispatch into the framework
subprocess and back into the reported metric).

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

**Select the checks by behavior.** The rows below apply to both repositories;
pick the ones whose behavior the diff touches, including Python or deployment
code inside the Go repository. The "Check the complete behavior" column is the
full behavior to trace, not a single grep — work it end to end:

| When the change touches | Check the complete behavior |
| --- | --- |
| Credentials and private data | Trace configuration through destination selection, transport, exceptions, logs, result files and evidence. Use synthetic values. Confirm that malformed input and downstream failures preserve confidentiality. |
| Identity and tenancy | Verify effective access for an allowed and a denied case. Distinguish an explicit denial from authentication failure, missing data or a timeout. Check scope on list results and counts. |
| Policies and schemas | Compare accepted inputs with the pinned producer or consumer. Check valid examples, duplicates, unknown fields, nested values, conversions and conflicting settings. |
| SDKs and lifecycle | Read the pinned implementation for return states, pagination, cancellation and ownership. Trace partial success, retry, timeout and cleanup. Check that tests reflect actual SDK behavior. |
| Streams and subprocesses | Locate where limits take effect. Check each stream at the limit and just over it, early cancellation, exit status and cleanup. |
| Deployment and documentation | Check commands, resource kinds, fields, image versions and cross-repository assumptions against the supported environment. Identify anything requiring a live check. |

Otherwise:

- After examining individual subsystems, trace at least one affected path
  across their boundaries when they interact (see Step 2c).
- For every proposed fix, separately inspect the changed lines for **new
  failure modes**, and recheck the adjacent paths that share the same contract
  (a fixed guard in one handler is not evidence the sibling handler got it).
- Stop when the requested scope and the prior findings are accounted for.
  Never set a target finding count, and never keep reviewing until a round
  returns zero findings.

## Step 5 — Verify each finding before reporting

For every candidate: quote the exact lines; name the failure mode (input/sequence
→ wrong outcome) or downgrade it to a question; confirm it is not guarded
elsewhere (validation, middleware, storage wrapper, caller — in contrib: SDK
wrapper, sidecar, `finally` cleanup, CI workflow). Verify read-only where cheap,
and never let a tool mutate the working tree unasked. Pre-existing defects are
recorded once, labelled with their origin (5d), and excluded from the PR's
confirmed totals when unchanged since the merge base. Then run 5c and 5d before
writing the report.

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

### 5c — Verify before assigning severity

For each candidate, identify: the current file and lines; the contract it
breaks; a realistic trigger; the expected and actual outcomes; the relevant
guards (and why they do not hold); the impact; and the evidence. **Try to
disprove it before reporting** — a finding survives Step 5 only if you could
not. Distinguish three strengths of evidence, and record which one applies:
a reproduced failure, a complete static trace, or an unresolved hypothesis. The
first two may be reported as confirmed; the third goes to `Coverage` as a
hypothesis, never into the confirmed totals.

Use the existing severity rubric for confirmed defects (report-template.md §2).
For every **Critical** and **High** finding, state the prerequisites and the
actual consequence, not just the class of bug. Keep **confidence separate from
severity**: a Low-severity, high-confidence finding is routine; a
Critical-severity hypothesis is not reportable as Critical. A documented
limitation counts as a defect only when it violates a required contract —
otherwise record it as a known limitation in `Coverage`. Hypotheses, missing
runtime evidence and unrelated baseline issues are recorded outside the
confirmed totals.

**Review remains read-only.** Run applicable existing tests only when safe and
report exactly what ran (command and pass/fail counts). If the evidence
depends on a test that does not exist, describe the input and the assertion
instead of claiming it passed. When the user separately requests fixes, add a
focused regression test **first**, verify that it fails for the intended reason
and passes after the change, then run the affected suites and the repository's
own gates (Step 7). For documentation or environment-only changes, give an
equivalent verification (config validation, doc/link build) or record the
limitation explicitly. A green unrelated suite cannot close a finding.

### 5d — Reconcile findings: stable IDs and dispositions

Assign a stable ID (`F01`, `F02`, ...) to each independently actionable **root
cause**, and keep it across renames, moved lines and severity changes.
Combine duplicate symptoms into one finding that lists every affected
location. Keep distinct causes separate even when they expose the same data
(a misbound endpoint and a credential logged on the error path are two
findings). When findings merge, preserve the old IDs as aliases in the report
("`F04` — merged into `F02`") so a prior reader can map IDs to IDs.

For every finding from an earlier report, record exactly one current
disposition and the evidence:

| Disposition | Required evidence |
| --- | --- |
| Verified fixed | The original trigger now produces the required outcome. Identify the test or the exact code path that demonstrates it (file:line, and the failing→passing regression test where one exists). |
| Still open | The trigger remains reachable. State which part of any attempted fix worked and what remains. |
| Regressed | Evidence shows the defect was fixed at an intermediate revision and returned. Reuse the original ID. |
| Invalidated | The earlier claim was incorrect. Identify the overlooked guard, contract or other counterevidence. |
| Unverified | The relevant revision, environment or evidence is missing. Describe the smallest check that would resolve it. |

For a newly reported defect, classify its **origin separately** from any
disposition:

- **Introduced since the prior review** — requires evidence that the earlier
  snapshot behaved correctly or lacked the affected path. Name a fix as the
  cause only when its change explains the failure.
- **Previously missed** — requires proof that the failure existed at the
  previous reviewed SHA, fell within the reviewed scope and was absent from
  the report.
- **Previously outside scope** — the earlier report excluded the affected
  path.
- **Unknown** — the evidence cannot establish origin. Line history alone
  cannot prove when behavior changed.

Also compare each defect against the **PR merge base**: defects unchanged
since the merge base are baseline, not this PR's — exclude them from the
confirmed totals for the PR. If the PR newly exposes or worsens an existing
defect, report the incremental impact and cite the change responsible.

For a first review (no prior reviewed SHA exists), skip the origin labels
against a prior report and classify each defect only against the merge base —
`introduced since the merge base` or unchanged baseline — then say so in the
report history line. The four origin labels above apply to repeat reviews.

Mark each finding **confirmed** (provable from code or reproduced) or
**suspected** (needs runtime/cluster/network conditions).

## Step 6 — Report

**Re-check the head before writing.** For a PR target, run `gh pr view <n>
--json headRefOid` — the remote PR head, not `git rev-parse HEAD`, which only
sees the local checkout and cannot detect a push made during the review — and
compare it with the `headRefOid` recorded in Steps 0–1. Use `git rev-parse
HEAD` only for local targets (branch, commit range, "uncommitted"). If the head
moved, identify the reviewed SHA, include the required unreviewed-changes
notice in `Coverage` — the files and commits pushed since the reviewed SHA —
and never attribute findings to code you did not read. Do not re-review
silently and report as if you had.

Use [report-template.md](report-template.md): a summary line naming the
repository, the checklist range and the reviewed SHA; when an earlier report
exists, a **comparison** block (`| ID | Change since <prior-ref> | Evidence at
<head-sha> |`) even if the latest diff is empty — an empty update is not a
clean PR; a table sorted highest severity first with exactly
`Severity | Location (file:line) | Finding`, each confirmed finding prefixed
with its stable ID (`F01`, ...) in the Finding cell; a `Details` block per
actionable finding labelled with the same ID; then `Coverage`: what you
reviewed, what you could not, skipped checks and reasons, changes in scope
versus the prior review, remaining unanswered questions. An empty diff produces
the comparison against the prior report, not silence. If nothing is wrong, say
`No bugs found in this diff at <sha> (M files reviewed).` — and still include the
comparison (when a prior report exists), the reviewed SHA and the history (base
SHA, merge base, prior reviewed SHA, current head) so a later repeat review can
reuse it without writing files or posting comments.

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
- **Fix the findings** — separate pass, regression test first. Before the fix,
  add the focused test and confirm it fails for the intended reason; after the
  fix, confirm it passes; then run the affected suites and the repository's
  own gate (a green unrelated suite never closes a finding):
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
