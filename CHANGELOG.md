# Changelog

## [0.2.0] — unreleased

### Added

- Three focused sub-skills: `evalhub-discovery`, `evalhub-eval`, `evalhub-jobs`
- `evalhub/scripts/state.py` — key-value state persistence for long-running
  jobs (survives context compression)
- `AGENTS.md` — guidance for AI agents working on the plugin itself
- `.skillsaw.yaml` — skillsaw linter config with context budget thresholds
- `.claude/settings.json` — committed scoped permissions and `SessionStart`
  recovery hook
- `.mcp.json` — EvalHub MCP server registration via `EVALHUB_MCP_URL`
- MCP mode section in `evalhub/SKILL.md` with tool and resource mapping tables
- `--dry-run` flag on `evalhub_eval.py` — inspect request JSON without
  submitting
- `eval/` directory with 10 evaluation scenarios (input + expected pairs)
- Makefile targets: `install-all`, `uninstall-all`, `update-all`
- skillsaw added to `make lint`
- `dev-skills/golang-toolchain-update` — CVE-aware Go toolchain update with
  go-toolset image auto-detection (`ubi9`/`ubi10`), `cve` and `latest` modes,
  and unit tests
- `dev-skills/benchmark-onboarding` — onboard benchmarks from upstream tasks
  and validate them with connected and disconnected API tests on local kind or
  remote OpenShift clusters
- `benchmark-onboarding@evalhub`, `evalhub-bug-review@evalhub`,
  `fix-fvt-test@evalhub`, and `release-notes@evalhub` published as opt-in
  marketplace plugins, joining `golang-toolchain-update@evalhub`, so every
  `dev-skills/` skill can be installed with `/plugin install <skill>@evalhub`
- `dev-skills/evalhub-bug-review/checklists-contrib.md` — §13–§22 probes for
  `eval-hub-contrib`: the `FrameworkAdapter`/JobPhase contract,
  `provider.yaml` catalog drift, credential roles and offline assets,
  subprocess lifecycle, results/artifacts/MLflow, dependencies and
  Containerfile, tests and CI wiring, cross-repo coupling, the high-yield
  quick scan and the repository's own conventions
- `tests/test_skill_structure.py` — structural guard for `dev-skills/`
  registration: every skill directory must appear in
  `.claude-plugin/marketplace.json` with an existing path and a valid version,
  be listed in both skill indexes and the `CHANGELOG`, carry front matter
  whose `name` matches its directory, and keep the dev-skill plugins in
  alphabetical order, so a new dev skill cannot land half-registered
- `dev-skills/evalhub-bug-review` now reconciles across review rounds: the
  report records the review target and reviewed SHA, and every confirmed
  finding carries a stable ID (`F01`, …) reused across renames, moved lines
  and severity changes
- `dev-skills/evalhub-bug-review/procedure.md` — Step 2a (establish a
  baseline: conversation, user-supplied reports, accessible PR
  reviews/threads; never infer a prior reviewed SHA from a parent commit),
  Step 2b (repeat reviews inspect the merge-base→head change and the delta
  since the prior reviewed SHA as snapshots, across rebases, with base-branch
  changes separated), Step 2c (trace each changed contract end to end —
  expected outcome, entry point, downstream consumer, failure paths and test
  evidence — including unchanged callers and Python/deployment code in the Go
  repository), Step 4 (behavior-selected subsystem rows: credentials/private
  data, identity and tenancy, policies and schemas, SDKs and lifecycle,
  streams and subprocesses, deployment and documentation), Step 5c (try to
  disprove before reporting; distinguish a reproduced failure from a complete
  static trace and an unresolved hypothesis; prerequisites and actual
  consequence required for Critical/High; confidence kept separate from
  severity; documented limitations count only when they violate a required
  contract), Step 5d (stable IDs per root cause; one disposition per earlier
  finding — verified fixed / still open / regressed / invalidated / unverified
  — with the evidence each requires; a separate origin classification for new
  defects — introduced since the prior review / previously missed / previously
  outside scope / unknown; unchanged baseline defects excluded from PR totals
  via merge-base comparison), and the stop rule: stop when the requested scope
  and the prior findings are accounted for, never set a target finding count,
  never review until a round returns zero
- `dev-skills/evalhub-bug-review/report-template.md` — summary line gains the
  reviewed SHA and a reusable `History:` block (merge base, prior reviewed
  SHA, reviewed head, inspected source SHA); confirmed findings are prefixed
  with their stable ID in the table and in `Details`; new §2A "Comparison with
  the prior review" (one disposition per earlier ID, evidence at the head,
  plus an origin for each new defect; included even for an empty update — an
  empty diff is not a clean PR and cannot close earlier findings); `Coverage`
  now requires the checks run with counts (or **not run** and why), skipped
  checks and reasons, any scope change, remaining unanswered questions, the
  history block for reuse, and confirmation that each confirmed open ID was
  counted once and totals were verified against the table; hypotheses,
  missing-runtime-evidence candidates and unchanged baseline defects are
  recorded outside the confirmed totals
- `dev-skills/evalhub-bug-review/SKILL.md` — Steps 0, 1, 2, 4, 5 and 6 updated
  as a compact index into the references; the read-only boundaries, explicit
  follow-up permissions and unconditional Step 8 cleanup are unchanged
- `dev-skills/evalhub-bug-review/checklists.md` and `checklists-contrib.md` —
  new "End-to-end subsystem checks (behavior-selected)" section in both files;
  select rows by behavior, trace the complete behavior, and trace at least one
  path across subsystem boundaries when they interact

### Changed

- `dev-skills/evalhub-bug-review` (marketplace `0.3.0`) now reconciles repeat
  reviews end to end: Steps 0–2 record the review target, base/merge/head SHAs
  and scope (working-tree evidence labelled **local**), establish a baseline
  from the last comparable report instead of inferring the prior SHA from a
  parent commit, and re-check the PR head before reporting; Steps 2, 4 and 5
  trace each changed contract end to end across subsystem boundaries, verify
  findings before assigning severity, and require one disposition (verified
  fixed / still open / regressed / invalidated / unverified) per earlier
  finding plus a separate origin classification for each new defect; Step 6
  and the report template carry a mandatory `History:` block, stable finding
  IDs in the table and `Details`, a §2A comparison section even for an empty
  update, and ID-count verification against the totals. The plugin is bumped
  to `0.3.0`, but a bump alone does not refresh an existing cache: 0.2.0
  installs must update the marketplace and then the plugin, and reload plugins
  or start a new session before the new content is loaded. Automatic updates
  only apply when plugin auto-update is enabled
- `dev-skills/evalhub-bug-review` (marketplace `0.3.0`, unreleased) addresses
  PR #17 review feedback: Step 0 records the inspected source SHA separately
  from the reviewed head and requires it to equal `headRefOid` (or source
  pinned to that SHA) before local source counts as PR evidence — a matching
  changed-file list or the Step 6 remote re-check no longer suffice; Step 1's
  empty-diff early exit now applies only to first reviews, so a repeat review
  with an earlier open finding continues into history reconciliation and
  reporting and still produces the §2A comparison; Step 2a's `gh api`
  projections retain `body` and `commit_id` (plus `original_commit_id` for
  inline comments) so report contents and reviewed commits survive baseline
  selection, with a per-candidate fetch when the output is incomplete; Step 6
  re-checks the remote `headRefOid` for PR targets so a push during the review
  is detected (`git rev-parse HEAD` is restricted to local targets); the Step
  1 command block, the report template's `History:` block and the skill index
  carry the inspected source SHA
- `dev-skills/evalhub-bug-review` and this changelog are markdownlint-clean:
  table separator rows are padded (`| --- |`), ATX headings and lists are
  surrounded by blank lines, and stray multiple blank lines are removed;
  `<prior-ref>` in a `report-template.md` table header is backticked; the
  skill directory carries `.markdownlint.json` disabling `MD013` (line length
  — `SKILL.md` is line-budget-constrained and the prose is deliberately
  long-lined); two fenced blocks nested in `checklists.md` task-list items
  are wrapped in a scoped `MD046` directive (markdownlint parses the
  6-space indent as an indented code block); this changelog's long bullets
  are folded at 78 columns with the word stream unchanged; duplicate
  `### Added` headings are allowed across release sections with a directive
- `settings.local.json` simplified (permissions moved to committed
  `settings.json`)
- `golang-cve-update` renamed to `golang-toolchain-update`: the go-toolset
  image is resolved from the target repository (or `--image` /
  `GO_TOOLSET_IMAGE`) instead of being hardcoded to `ubi9`, and a `latest`
  mode was added. The marketplace plugin name changed accordingly, so existing
  plugin installs must be reinstalled
- `make lint`, CI, and pre-commit now cover `dev-skills/`
- `dev-skills/README.md` and the README development-skills section now
  document the plugin install path (plus project-level
  `extraKnownMarketplaces` / `enabledPlugins`) instead of describing dev
  skills as unpublished
- install docs now note that Claude Code also clones a declared marketplace
  and downloads enabled plugins in the background, so the explicit
  project-scope install is the immediate/offline path
- `dev-skills/evalhub-bug-review` now reviews cross-repo adapter and catalog
  coupling: a PR body note such as "deploy its images together with these
  catalog changes" is verified against the referenced `eval-hub-contrib` PR's
  merge state, the adapter code on contrib's default branch, and the provider
  YAML it still declares. The adapter probes fetch the catalog before grepping
  it, so an HTTP error or transport failure is reported as an unverified
  contract instead of catalog drift
- `dev-skills/evalhub-bug-review/SKILL.md` is back under the 150-line limit:
  step detail lives in `checklists.md`, and the severity rubric and rating
  rules moved to `report-template.md`
- `dev-skills/golang-toolchain-update` now moves the `golangci-lint` pin with
  `go.mod`: Step 6 covers `GOLANGCI_LINT_VERSION` in the `Makefile` and
  `version` in `.github/workflows/golangci-lint.yml`, and the straggler sweep
  greps for both. A linter that lags the target Go version fails `make lint`
  with an export-data error that reads as pre-existing, which is how eval-hub
  shipped a Go bump without the matching linter bump
- `dev-skills/golang-toolchain-update` picks that pin from the binary and the
  release notes instead of from release metadata: a release's `go.mod`
  directive only bounds the toolchain that can build it, and its bundled
  `golang.org/x/tools` version says nothing about export-data support, so Step
  6 checks `golangci-lint version` on the binary that CI actually runs (it
  reports `built with goX.Y.Z`) and the compatibility notes for the target Go
  release before recording the pin and the oldest supported release
- `dev-skills/evalhub-bug-review` no longer claims `"/review-bugbot"` as a
  trigger, so it stops competing with the harness's own `/review-bugbot` for
  the same request; the body still cites it as the workflow it adapts. Step 5
  now verifies formatting read-only with `gofmt -l` plus `git diff --stat`
  instead of `make fmt`, which rewrote files and contradicted the skill's
  no-mutation guarantee
- `dev-skills/evalhub-bug-review` reviews `eval-hub-contrib` as well as
  `eval-hub`: Step 0 picks the repository from the PR URL or the tree, then
  Steps 1, 2, 4, 5, 6 and 7 take the contrib half — `.venv/`/`__pycache__/`
  diffs are ignorable and lockfile-only bumps stay in scope for the dependency
  checks, `provider.yaml` → `main.py` → tests → image → CI → docs is the
  review order, `make test-<adapter>` is not run just to see output (an
  existing adapter venv is reused and a suite with no venv is reported **not
  run**), and commitizen's `<type>(<adapter>)` scope plus the repository's own
  `Assisted-by:`/`Signed-off-by:` trailers replace `make fmt lint` and `make
  -s assisted-by-trailer`. Declared-but-unimplemented `provider.yaml` entries,
  out-of-order JobPhase emissions and env-var credential fallbacks are named
  as the recurring adapter defects. The marketplace plugin is bumped to 0.2.0,
  but a bump alone does not refresh an existing cache: 0.1.0 installs must
  update the marketplace and then the plugin, and reload plugins or start a
  new session before the new content is loaded. Automatic updates only apply
  when plugin auto-update is enabled
- `dev-skills/evalhub-bug-review` now leaves the reviewed checkout as it found
  it: both §12 catalog probes delete the `mktemp` file they download into (the
  §20 probe already did), Step 5b runs an adapter suite with
  `PYTHONDONTWRITEBYTECODE=1` and `-p no:cacheprovider` so `pytest` no longer
  leaves `.pytest_cache/` or `__pycache__/` in the adapter tree, and Step 5
  captures a `git status --porcelain --ignored` baseline before the probes and
  diffs it afterwards (plain `git status` omits ignored paths), removing only
  the caches the review created instead of pre-existing ones. Step 5a also
  records that `make lint` installs golangci-lint under `bin/tools/` and `make
  verify-api-docs` runs `npm i @redocly/cli` when `node_modules/` is missing
  (which can rewrite the tracked `package-lock.json`), and Step 7 documents
  the commands that retract a posted review: `DELETE .../pulls/comments/<id>`
  for a comment, and `PUT .../reviews/<id>/dismissals` with its required
  `message` body field for a submitted review
- `dev-skills/benchmark-onboarding` (marketplace `0.1.1`) docs now show the
  invocation path, document profile resolution (`BENCHMARK_ONBOARDING_PROFILE`
  and the `.evalhub/benchmark-onboarding.json` fallback), warn that profiles
  name clusters, tenants, and Secrets and must stay out of Git, point at the
  validated `lm-eval`/`ethics_justice` pilot run (`eval-hub-contrib#331`,
  `eval-hub#1329`) so the walkthrough's `inspect`/`DROP` path is not the only
  example, add a profile field table, complete the undefined `kind load
  image-archive` snippet, and split the long workflow and reference sections
  so each reference loads by task. A version bump alone does not refresh an
  existing cache: `0.1.0` installs must update the marketplace and then the
  plugin, and reload plugins or start a new session before the new content is
  loaded
- `AGENTS.md` documents how to register a new `dev-skills/` skill (marketplace
  entry, both indexes, `CHANGELOG`, plugin version, `SKILL_NAMES`), lists
  `BENCHMARK_ONBOARDING_PROFILE`, and records that per-step detail and
  environment profiles belong in `references/` rather than `SKILL.md`

### Removed

- `golang-version-update` skill and its `fetch-go-toolset-tags.sh` script
  (merged into `golang-toolchain-update`)

## [0.1.0] — initial release

<!-- markdownlint-disable-next-line MD024 -->
### Added

- `evalhub` skill with `SKILL.md` covering discovery, evaluation, and job
  lifecycle
- Python scripts: `evalhub_check.py`, `evalhub_collections.py`,
  `evalhub_eval.py`, `evalhub_logs.py`, `evalhub_providers.py`,
  `evalhub_status.py`
- References: `API.md`, `EDD.md`
- Assets: `eval-job-template.json`
- Makefile: `lint`, `test`, `install`, `uninstall`, `update`, `check`
- Unit tests (no live service required)
- CI: ruff, shellcheck
