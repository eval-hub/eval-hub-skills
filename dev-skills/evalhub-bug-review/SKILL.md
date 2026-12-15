---
name: evalhub-bug-review
description: >
  Bug-focused review of an eval-hub or eval-hub-contrib PR, branch, commit range,
  or uncommitted change. Covers eval-hub's Go service (SQL storage, runtimes,
  sidecar, MCP, OpenAPI) and eval-hub-contrib's Python FrameworkAdapter packages
  (provider.yaml catalog, JobPhase contract, credentials, Containerfiles,
  per-adapter CI). Returns a severity-ranked findings table with file:line
  locations; finds defects only and never edits code. Use for a "bug review",
  "review this PR", a pre-merge review, or a second pair of eyes on a change.
allowed-tools:
  - Bash
  - Read
  - Glob
  - Grep
  - WebFetch
  # No Write / Edit: this skill reports findings and never changes the code
user-invocable: true
---

# EvalHub Bug Review

Defect-finding review of an eval-hub family PR, branch, commit range, or working tree. Covers two repositories; pick the checklist before reading code:

| Repository | What it is | Checklist | Dominant bug classes |
| --- | --- | --- | --- |
| `eval-hub/eval-hub` | Go service, SQL storage, runtimes, sidecar, MCP, OpenAPI | [checklists.md](checklists.md) §1–§12 | tenant scoping, context lifetime, rollback, job state machine, k8s leaks, generated-doc drift |
| `eval-hub/eval-hub-contrib` | Python `FrameworkAdapter` packages, `provider.yaml` catalog, collections, Containerfiles, per-adapter CI | [checklists-contrib.md](checklists-contrib.md) §13–§22 | JobPhase contract, provider/benchmark drift, credential roles, offline assets, subprocess/artifact lifecycle, dependency pinning |

Both share §12/§20: a catalog change and an adapter change are correct only together, so a cross-repo claim is a finding to verify, never context to trust.

Invoke from **Cursor** with "review PR 1234 with the evalhub-bug-review skill" or `@dev-skills/evalhub-bug-review/SKILL.md`, from **Claude Code** with `/evalhub-bug-review`, from **Codex CLI** with the same file attached. A failing CI FVT scenario belongs to `fix-fvt-test`, a threat-model pass to `review-security`, style nits to the repository's formatter/linter.

## Procedure

Follow the steps in order. Do not skip Step 0, Step 2, Step 5 or Step 8.

### Step 0 — Identify the repository under review

Never assume the working directory matches the target: read the PR URL it was supplied with, and run `gh pr view` against that URL or an explicit `--repo <owner>/<repo>`. Record the repository, target, base SHA, merge base, reviewed head SHA, the inspected source SHA (which must equal `headRefOid` before local source counts as PR evidence) and scope; label working-tree (staged / unstaged / untracked) evidence as **local**, not as the pushed PR. Path signals: [procedure.md](procedure.md#step-0--identify-the-repository-under-review).

### Step 1 — Resolve the review target

Accept a PR number/URL, branch, commit range, or "uncommitted". Validate a PR number with `^[0-9]+$`, resolve the base branch, diff from the merge base, and for a working-tree target include staged, unstaged and relevant untracked files. Record `$base_sha`, `$mb` and `$head_sha`. Stay read-only. An empty or generated-only diff ends a first review in one sentence — except a contrib `requirements.lock`-only bump, which keeps the §18 dependency checks. In a repeat review, an empty diff still produces the §2A comparison against the prior report (Step 6). Commands and ignorable paths: [procedure.md](procedure.md#step-1--resolve-the-review-target).

### Step 2 — Establish the baseline, then context beyond the diff hunks

First look for the last comparable report (this conversation, user-supplied reports, or accessible PR reviews/threads). Record its reference, reviewed SHA, scope and finding IDs; comments and commit messages are evidence to check, never proof of a fix; never infer a prior reviewed SHA from a parent commit. Repeat review → inspect the merge-base→head change **and** the delta since the prior reviewed SHA (snapshots, across rebases), separate inherited base-branch changes, honor a fixes-only scope. Without usable history, do a full review; a single available previous finding is rechecked and its origin marked **unknown**.

Then read the surrounding file and its test file for every changed file, and trace each changed contract end to end — expected outcome, entry point, downstream consumer, failure paths, test evidence, including unchanged callers. Detail: [procedure.md](procedure.md#step-2--build-context-beyond-the-diff-hunks).

### Step 3 — Fast path: Bugbot subagent (Cursor only)

If a `bugbot` subagent exists, launch exactly one (not in the background unless asked) without computing the
diff first; retry once, then continue with Step 4. Reconcile its output (de-duplicate, re-verify); without the
subagent, go to Step 4. Inputs: [procedure.md](procedure.md#step-3--fast-path-bugbot-subagent-cursor-only).

### Step 4 — Run the checklist for the repository

Select checks by **behavior**, not file type (Python or deployment code in a Go repo is in scope). Work through [checklists.md](checklists.md) §1–§12 / [checklists-contrib.md](checklists-contrib.md) §13–§22, plus the end-to-end subsystem rows (credentials, identity/tenancy, policies/schemas, SDKs/lifecycle, streams/subprocesses, deployment) for every touched behavior. Trace at least one path across subsystem boundaries when they interact; for every proposed fix, inspect the changed lines for new failure modes and recheck adjacent paths sharing the contract. Stop when the requested scope and prior findings are accounted for — never set a target finding count, never review until a round returns zero. Each set has three easy-to-miss classes:

- eval-hub: identity (`h.getStorage(ctx)`, `s.canContinueRequest(...)`, tenant/owner on lists and `total_count`,
  `--local`); the cross-repo adapter contract (§12); and contract/generated docs (`docs/src/openapi.yaml` is the
  only hand-edit target).
- contrib: declared ≠ implemented (`benchmarks[].id`, `benchmarks[].metrics` and `parameters[].name` must be
  dispatched and read by `main.py`); the JobPhase contract (ordered phases, `PERSISTING_ARTIFACTS` only with
  `config.exports.oci`, no manual `COMPLETED`, FAILED carries `MessageInfo`, only `status`/`phase` forwarded);
  and credential substitution (`model.auth.secret_ref` via `read_model_auth_key`, never env-var or inline-URL
  fallbacks).

Checklist order and probes: [procedure.md](procedure.md#step-4--run-the-checklist-for-the-repository).

### Step 5 — Verify each finding before reporting

For every candidate: quote the exact lines; name the failure mode (input/sequence → wrong outcome) or downgrade
it to a question; confirm nothing guards it elsewhere; try to disprove it before reporting; distinguish a
reproduced failure from a complete static trace and an unresolved hypothesis (only the first two are confirmed).
Assign a stable ID (`F01`, …) per root cause and reuse it across reviews; for every earlier finding record one
disposition — **verified fixed / still open / regressed / invalidated / unverified** — with evidence; classify
each new defect's **origin** — introduced since the prior review / previously missed / previously outside scope
/ unknown — and compare against the merge base to exclude unchanged baseline defects from the totals. Critical
and High must state prerequisites and actual consequence; confidence is separate from severity. Verify
read-only. Probes: `gofmt -l`, `make lint`, targeted `go test`, `make verify-api-docs` (eval-hub); `ast.parse`,
the `provider.yaml` dump and an existing adapter venv's `pytest` (contrib — no venv means **not run**, never
`make test-<adapter>` just to see output).
[procedure.md](procedure.md#step-5--verify-each-finding-before-reporting).

### Step 6 — Report

Re-check the PR head before writing (`gh pr view <n> --json headRefOid`); if it moved, identify the reviewed SHA and list the unreviewed changes in `Coverage`. Use [report-template.md](report-template.md): summary line with repository, checklist range and reviewed SHA, plus a reusable history block (merge base, prior reviewed SHA, reviewed head, inspected source SHA); a severity-sorted table (`Severity | Location | Finding`) with each finding prefixed by its stable ID; IDs reused in `Details` blocks; a **comparison** section (`| ID | Change since <prior-ref> | Evidence at <head-sha> |`) whenever a prior report exists — even if the latest diff is empty; then `Coverage` with checks run/skipped and reasons. Count each open ID once and verify totals; resolved items appear only in the comparison; never claim improved coverage from lower totals. If nothing is wrong, say `No bugs found in this diff at <sha> (M files reviewed).` with no padding.

### Step 7 — Optional follow-ups (only when asked)

Only when asked: **post to the PR** (`gh pr review` or the review-comments API, showing the text first), **fix
the findings** (separate pass, regression test first, then the repository's own gate), or **commit**
(Conventional Commits, adapter scope for contrib, and the repository's own sign-off/trailer rules — never guess
the trailer). Detail: [procedure.md](procedure.md#step-7--optional-follow-ups-only-when-asked).

### Step 8 — Clean up temporary resources

Delete every temporary resource created for this review — workspaces, worktrees, cloned checkouts, temporary
branches, temp files/dirs and downloaded artifacts — and restore the original branch/checkout. Runs
unconditionally at the end of the review, even if findings were empty or a step failed. This procedure creates
no stashes, so do not delete or pop any stash that existed before the review. Detail:
[procedure.md](procedure.md#step-8--clean-up-temporary-resources).

## Additional resources

- eval-hub rules: [AGENTS.md](https://github.com/eval-hub/eval-hub/blob/main/AGENTS.md), [ARCHITECTURE.md](https://github.com/eval-hub/eval-hub/blob/main/ARCHITECTURE.md), [openapi.yaml](https://github.com/eval-hub/eval-hub/blob/main/docs/src/openapi.yaml), [FVT tags](https://github.com/eval-hub/eval-hub/blob/main/tests/features/README.md)
- contrib rules: [CLAUDE.md](https://github.com/eval-hub/eval-hub-contrib/blob/main/CLAUDE.md), [CONTRIBUTING.md](https://github.com/eval-hub/eval-hub-contrib/blob/main/CONTRIBUTING.md), [JobPhase lifecycle](https://github.com/eval-hub/eval-hub-contrib/blob/main/README.md#jobphase-lifecycle), [model-role-auth.md](https://github.com/eval-hub/eval-hub-contrib/blob/main/docs/model-role-auth.md)
- Depth: [procedure.md](procedure.md) (commands and signals), [checklists.md](checklists.md), [checklists-contrib.md](checklists-contrib.md); output: [report-template.md](report-template.md)
