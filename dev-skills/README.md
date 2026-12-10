# Development skills (`dev-skills/`)

Skills in this directory are **maintainer and developer workflows for the
eval-hub repositories**. They follow the same [agentskills.io](https://agentskills.io)
`SKILL.md` format and are published as **separate, opt-in marketplace plugins**,
so installing `evalhub` does not install them for end users.

## Skills

| Skill | Plugin | Use it when |
| ----- | ------ | ----------- |
| [`benchmark-onboarding`](#benchmark-onboarding) | `benchmark-onboarding@evalhub` | Onboarding a benchmark from upstream task links through catalog changes, connected/disconnected API tests, image validation, a QA report, and PRs. |
| `evalhub-bug-review` | `evalhub-bug-review@evalhub` | Reviewing an eval-hub or eval-hub-contrib pull request, branch, commit range, or working-tree change for bugs. Produces a severity-ranked findings table and never edits code. |
| `fix-fvt-test` | `fix-fvt-test@evalhub` | Diagnosing and fixing a failing FVT (godog) scenario on an OpenShift AI cluster, from the JUnit report, test log, and pod logs. |
| `golang-toolchain-update` | `golang-toolchain-update@evalhub` | Auditing a Go repository for CVEs and updating Go only when the target repository's go-toolset image (`ubi9`/`ubi10`) publishes the required tag. Two modes: minimal CVE remediation and latest-available upgrade. |
| `release-notes` | `release-notes@evalhub` | Drafting OpenSSF-compliant, human-readable GitHub release notes for a tag or version. |

## Using a dev skill

### Claude Code (recommended)

Register the marketplace once:

```text
/plugin marketplace add eval-hub/eval-hub-skills
```

Then install the skills you want with **project scope**, so the plugin is
recorded as enabled for everyone working in this repository:

```shell
claude plugin install evalhub-bug-review@evalhub --scope project
```

Inside a session, `/plugin install <skill>@evalhub` opens the plugin panel, where
you can review what it adds and choose **Install for all collaborators on this
repository (project scope)**.

A committed `.claude/settings.json` declares the marketplace and **enables** the
plugins for everyone:

```json
{
  "extraKnownMarketplaces": {
    "evalhub": { "source": { "source": "github", "repo": "eval-hub/eval-hub-skills" } }
  },
  "enabledPlugins": {
    "benchmark-onboarding@evalhub": true,
    "evalhub-bug-review@evalhub": true,
    "fix-fvt-test@evalhub": true,
    "golang-toolchain-update@evalhub": true,
    "release-notes@evalhub": true
  }
}
```

Enabling is not downloading: the plugin files live in each machine's plugin
cache, so each collaborator installs them once (`--scope project`, as above).
Claude Code also clones a declared marketplace and downloads its enabled plugins
in the background once a session starts, so the explicit install matters when you
want the skill immediately after cloning, when you are offline, or when you want
to review what a plugin adds before it runs.

### Other harnesses

`make install-all` only links the four `evalhub*` skills, so dev skills are not
installed automatically. Symlink the ones you need, or attach the skill file:

```bash
# Claude Code / any harness that reads ~/.claude/skills
ln -s "$PWD/dev-skills/evalhub-bug-review" "$HOME/.claude/skills/evalhub-bug-review"
```

```text
# Cursor / Codex: reference the skill file directly
@dev-skills/evalhub-bug-review/SKILL.md
```

Then invoke it by name (for example `/evalhub-bug-review`) from a checkout of the
repository the skill operates on.

## Benchmark onboarding

After installing the plugin, invoke `/benchmark-onboarding:benchmark-onboarding`
and sign in to GitHub. Provide the **benchmark name**, **EvalHub provider ID**,
and **upstream task URL**. Both workflows run connected and disconnected tests.
Provide an approved source for any gated dataset or tokenizer the skill needs
to stage. The skill records the results in a QA report for the onboarding PRs.

The skill resolves its target profile from the path in your request, then
`BENCHMARK_ONBOARDING_PROFILE`, then the nearest
`.evalhub/benchmark-onboarding.json` at or above the starting directory. Save a
default profile there when you do not want to repeat the path in every request.
See the [profile reference](benchmark-onboarding/references/environment.md).

Profiles name clusters, tenants, and Secrets even when they hold no credentials,
so never commit them. Add `.evalhub/` to `.git/info/exclude` in the checkout
where you start the agent, or keep the profiles outside the repository.

The validated pilot run onboards `ethics_justice` through the `lm-eval` adapter:
[`eval-hub-contrib#331`](https://github.com/eval-hub/eval-hub-contrib/pull/331)
holds the QA report and
[`eval-hub#1329`](https://github.com/eval-hub/eval-hub/pull/1329) holds the
catalog and API coverage. Reproduce it first when you want a known-good
connected and disconnected baseline. The walkthroughs below use `inspect` with
`DROP` because they run against the bundled kind mock target.

### Local kind cluster

1. Start Docker or Podman and run these commands from the `eval-hub` checkout.
   Replace `inspect` with the adapter you want to build.
   [Local deployment guide](https://github.com/eval-hub/eval-hub#local-kind-debugging)

   ```bash
   make dev-deploy ADAPTERS=inspect
   make dev-deploy ADAPTERS=inspect AIRGAP=true \
     KIND_CLUSTER_NAME=evalhub-offline EVALHUB_HOST_PORT=18444
   ```

2. Copy this block into a shell in the directory where you start your agent.
   It uses the default kind kubeconfigs and bundled mock target. Change the
   cluster names or ports if you customized the deployment. Change the PVC name
   and subpath if you have a staged fixture to reuse. Set `kubeconfig` to an
   absolute path when you use a kubeconfig outside the default location.

   ```bash
   mkdir -p .evalhub

   cat > .evalhub/kind-connected.json <<'JSON'
   {
     "cluster_type": "kind",
     "kind_cluster_name": "evalhub-dev",
     "evalhub_url": "https://127.0.0.1:18443",
     "disconnected_profile": "kind-disconnected.json",
     "model": {
       "name": "kind-target-model",
       "url": "http://evalhub-kind-mock-target.system.svc.cluster.local:8000/v1",
       "auth_secret_ref": "evalhub-kind-demo-auth"
     }
   }
   JSON

   cat > .evalhub/kind-disconnected.json <<'JSON'
   {
     "cluster_type": "kind",
     "kind_cluster_name": "evalhub-offline",
     "evalhub_url": "https://127.0.0.1:18444",
     "model": {
       "name": "kind-target-model",
       "url": "http://evalhub-kind-mock-target.system.svc.cluster.local:8000/v1",
       "auth_secret_ref": "evalhub-kind-demo-auth"
     },
     "test_data_pvc": {
       "claim_name": "onboarding-fixtures",
       "sub_path": "drop"
     }
   }
   JSON
   ```

3. Paste the prompt and replace the three benchmark inputs for your task.

   ```text
   Use benchmark-onboarding with .evalhub/kind-connected.json.
   Benchmark: DROP
   Provider: inspect
   Upstream task URL: https://github.com/UKGovernmentBEIS/inspect_evals/blob/v0.26.0/src/inspect_evals/drop/drop.py
   Run connected and disconnected API smoke tests with the bundled mock target.
   Use each mock deployment's test key to create its auth Secret if needed.
   Stage the offline assets on the configured PVC before testing.
   ```

The mock target exercises the API and scoring pipeline. For a benchmark run
against a real model, configure a compatible inference endpoint in both
profiles. [Kind profiles and offline testing](benchmark-onboarding/references/kind.md)

### Remote OpenShift cluster

1. Sign in to OpenShift and the test image registry. Use `oc config current-context`
   to find your kubeconfig context. Gather the test tenant, the host and
   in-cluster EvalHub URLs, a writable test image repository, and the model name,
   endpoint, and auth Secret name. The example uses an S3 fixture. Gather its
   bucket, endpoint URL, and Secret name. Use Secret names in the profile and keep
   credentials in their existing stores.

2. Save this template as `.evalhub/openshift.json` in your agent's starting
   directory. Replace the example values with your test environment's values.

   ```json
   {
     "kube_context": "example-test-context",
     "tenant": "evalhub-test",
     "evalhub_url": "https://evalhub-test.example.org",
     "evalhub_service_url": "https://evalhub.evalhub-test.svc.cluster.local:8443",
     "test_image_repository": "quay.io/example/evalhub-adapter-test",
     "model": {
       "name": "example-model",
       "url": "http://model.inference.svc.cluster.local:8000/v1",
       "auth_secret_ref": "model-auth"
     },
     "test_data_s3": {
       "bucket": "evalhub-test-fixtures",
       "endpoint_url": "http://minio.storage.svc.cluster.local:9000",
       "secret_ref": "test-data-s3"
     }
   }
   ```

   For a PVC fixture, replace `test_data_s3` with `test_data_pvc` containing
   `claim_name` and `sub_path`. For a separate disconnected deployment, save a
   second complete profile and add `"disconnected_profile": "openshift-disconnected.json"`
   to the connected profile. The path is relative to its directory.
   [Profile reference](benchmark-onboarding/references/environment.md)

3. Paste the prompt and replace the three benchmark inputs for your task.

   ```text
   Use benchmark-onboarding with .evalhub/openshift.json.
   Benchmark: DROP
   Provider: inspect
   Upstream task URL: https://github.com/UKGovernmentBEIS/inspect_evals/blob/v0.26.0/src/inspect_evals/drop/drop.py
   Run connected and disconnected tests. Use scoped egress restrictions for the disconnected jobs.
   ```

## Why these are separate plugins

`evalhub`, `evalhub-discovery`, `evalhub-eval`, and `evalhub-jobs` are the
default plugin skills. Each `dev-skills/` skill is published as its own plugin so
maintainer workflows are installed only by people who ask for them, and so they
can be enabled per project rather than globally.

## Linting

`skillsaw` is configured at the repository root (`.skillsaw.yaml`). Lint a skill
from its own directory:

```bash
cd dev-skills/evalhub-bug-review && uvx skillsaw lint SKILL.md
```

## Go toolchain modes

`golang-toolchain-update` replaces the earlier `golang-cve-update` and
`golang-version-update` skills, which duplicated the same go-toolset gate with
different images (`ubi9` vs `ubi10`). It resolves the image from the target
repository's container file, so one skill covers both the `ubi9` and `ubi10`
worlds:

- `cve` mode — minimal Go bump driven by `govulncheck` findings
- `latest` mode — newest available patch, or a requested major.minor

Override the image with `--image ubiX/go-toolset` or `GO_TOOLSET_IMAGE` when a
repository builds on an image that is not referenced in its container file.
