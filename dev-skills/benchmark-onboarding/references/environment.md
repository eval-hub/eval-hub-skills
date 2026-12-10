# Local test environment profile

Configure the target once and reuse it for benchmark requests. Resolve the
profile before switching to a clone or worktree.

## Resolution order

1. Use the profile path named in the prompt or in
   `BENCHMARK_ONBOARDING_PROFILE`, in that order. Resolve a relative path
   from the session's starting directory.
2. If neither is set, use the nearest `.evalhub/benchmark-onboarding.json`
   in the starting directory or its parents.
3. Apply explicit prompt overrides to profile values. Fill missing settings
   from unambiguous current configuration. Ask for the specific setting if
   a required target is still missing or ambiguous.

## Cluster type and disconnected targets

Select the cluster type explicitly or infer it from the selected kubeconfig
context. Profiles written for OpenShift continue to work without a
`cluster_type` field. A local kind profile uses `"cluster_type": "kind"` and
can omit `evalhub_url` and `test_image_repository`. Follow
[kind setup](kind.md) for its defaults and examples. An optional
`disconnected_profile` points to a second complete profile for disconnected
cases. Resolve it relative to the primary profile and validate each target
independently before sending jobs. Apply it once without chaining profiles.

## Profile fields

| Field | Required | Purpose |
| --- | --- | --- |
| `kube_context` | OpenShift | Context passed to `oc` and `kubectl`. |
| `tenant` | yes | EvalHub tenant. The standard kind deployment uses `system`. |
| `evalhub_url` | OpenShift | Host API endpoint for requests; optional for kind. |
| `evalhub_service_url` | disconnected | In-cluster callback endpoint for the egress allowlist. |
| `test_image_repository` | OpenShift | Writable repository for uniquely tagged test images; optional for kind. |
| `model.name`, `model.url`, `model.auth_secret_ref` | yes | Model endpoint and the Secret that holds its credential. |
| `test_data_s3.bucket`, `.endpoint_url`, `.secret_ref` | S3 fixture | Fixture location and its Secret, also used for the disconnected egress check. |
| `test_data_pvc.claim_name`, `.sub_path` | PVC fixture | Pre-staged fixture claim and optional subpath. |
| `cluster_type` | kind | Marks a local kind target. |
| `kind_cluster_name` | kind | Kind cluster to select, including its `kind-<name>` context. |
| `kubeconfig` | no | Absolute kubeconfig path; defaults to the deployment's private file. |
| `disconnected_profile` | no | Second complete profile for disconnected cases, relative to this one. |

## OpenShift example

An OpenShift profile uses settings like these:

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

Use `evalhub_url` for API requests and `evalhub_service_url` to identify the
callback service for the allowlist. Tag images uniquely in
`test_image_repository`. Use `model.auth_secret_ref` for the EvalHub
`model.auth.secret_ref` field, and use the bucket and S3 Secret for the
benchmark-specific test-data reference. The S3 endpoint is an input to the
disconnected egress check. Discover its backing Service and ports on the
cluster. If the run uses a PVC fixture, use the configured claim from the
test harness or provision a test claim in the target tenant.

## Validation and storage

Validate that the context, tenant, and referenced endpoints agree with the
logged-in environment before changing resources. Pass the selected context
to cluster commands, and keep cluster, registry, and GitHub credentials in
their existing credential stores. Store resource references only in the
profile. Keep deployment-specific profiles local to the workspace and outside
commits and PRs: they name clusters, tenants, and Secrets even when they hold
no credentials, so add `.evalhub/` to `$(git rev-parse --git-path info/exclude)` in the checkout where
the agent starts, or keep the profiles outside the repository.
