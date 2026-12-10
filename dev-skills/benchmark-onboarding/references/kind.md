# Benchmark onboarding on kind

Reuse an EvalHub test deployment in the chosen kind cluster. If it is missing
and the request includes provisioning the local test environment, use
[EvalHub's local kind setup](https://github.com/eval-hub/eval-hub#local-kind-debugging)
and its `make dev-deploy-help` for the checkout in use. Select the adapter to
build with `ADAPTERS`. Check which providers that target actually deploys. If
the target does not support the requested adapter, build it from its contrib
checkout and register a temporary provider for the API run. Record the actual
provider and image used.

## Profile and API access

Example profile for the standard `make dev-deploy` stack without a host API URL:

```json
{
  "cluster_type": "kind",
  "kind_cluster_name": "evalhub-dev",
  "model": {
    "name": "kind-target-model",
    "url": "http://evalhub-kind-mock-target.system.svc.cluster.local:8000/v1",
    "auth_secret_ref": "evalhub-kind-demo-auth"
  },
  "test_data_pvc": {
    "claim_name": "onboarding-fixtures",
    "sub_path": "example-benchmark"
  }
}
```

This example uses the bundled mock for API smoke tests. Set `model` to a
compatible real inference service reachable from the evaluation pod for
full validation. Configure a real grader too if the benchmark requires one.
`test_data_pvc` is optional. If it names a claim, verify the claim is bound
and contains this benchmark's fixture before using it.

1. Find the kind cluster by `kind_cluster_name` or the selected `kind-<name>`
   context. For the standard deployment, the cluster defaults to
   `evalhub-dev` and the tenant to `system`. Use the profile's `kubeconfig`
   path if set. Otherwise, prefer the selected cluster's private kubeconfig at
   `${XDG_CONFIG_HOME:-$HOME/.config}/evalhub/kubeconfigs/<name>.yaml`
   when present. If using an existing kubeconfig, select and verify its exact
   kind context. Pass the kubeconfig and context explicitly to `kubectl`.
   Set `KCFG` to the selected path. For the default deployment:

   ```bash
   KCFG="${XDG_CONFIG_HOME:-$HOME/.config}/evalhub/kubeconfigs/evalhub-dev.yaml"
   ```

2. Use the configured `evalhub_url` if present. By default, `make dev-deploy`
   publishes the API at `https://127.0.0.1:18443`. Use the deployment's
   `EVALHUB_HOST_PORT` if it was customized. Verify the port belongs to the
   selected cluster and check `/api/v1/health` before using it.

   If no host endpoint is available, port-forward the selected HTTPS Service
   to an available loopback port. For the standard dev stack:

   ```bash
   kubectl --kubeconfig "$KCFG" --context kind-evalhub-dev -n system \
     port-forward --address 127.0.0.1 svc/evalhub-local-nodeport :8443
   ```

   Wait for the forward to print its port, then call
   `https://127.0.0.1:<port>/api/v1/health`. Keep the tunnel open through
   status polling. With a custom deployment, discover its Service and
   HTTP/HTTPS scheme. Use the in-cluster Service URL for evaluation pod
   callbacks and NetworkPolicy checks. Keep the loopback URL for the tester
   on the host.
3. Follow the deployment's API authentication. For the standard kind stack,
   use an existing authorized credential or mint a short-lived token with
   `kubectl --kubeconfig "$KCFG" --context kind-evalhub-dev -n system create token evalhub-local-service`.
   Choose a duration that covers polling. Capture the token privately and send
   it as a bearer token with `X-Tenant: system`. If using curl, use a private
   temporary config file for the header. Check the provider API before posting
   any jobs. Use trusted TLS when available. For the standard self-signed
   dev deployment, allow curl's `--insecure` only for the verified loopback
   endpoint of this cluster and keep authenticated requests from following
   redirects. Stop only a tunnel started by the run and remove its temporary
   token file.

## Images and test cases

- Use the same container engine backing kind. Check the
  `<name>.runtime` record beside the private kubeconfig when present and
  verify it matches the owner. See the upstream dev setup for engine
  selection. Build a unique adapter tag for the selected nodes' architecture.
  Prefer the deployment's kind-local image registry if configured. If no
  registry is configured, save the image as an archive with the build engine
  and import it using the kind engine that owns the cluster:

  ```bash
  KIND_CLUSTER_NAME="<kind_cluster_name from selected profile>"  # e.g., evalhub-dev for the standard deployment
  IMAGE_ARCHIVE=/tmp/adapter-image.tar
  KIND_EXPERIMENTAL_PROVIDER="<verified-engine (docker or podman) that owns the cluster>" kind load image-archive --name "$KIND_CLUSTER_NAME" "$IMAGE_ARCHIVE"
  ```

  For a node-loaded image, set the temporary provider runtime to the exact tag
  and use `if_not_present` where supported. Verify the resulting Pod's image and
  pull policy.
- The bundled mock target and judge can verify job submission, routing, and
  result reporting. Label their results as mock API smoke evidence.
  `make dev-demo` or `make test-benchmarks-kind` can exercise the stack, but
  the onboarding checks must submit the new benchmark's own API payloads.
  Before full runs, check that the configured real model supports the task's
  required API, such as completions with echo and logprobs.
- For disconnected runs, stage assets before starting the job. Prefer a PVC
  accessible in this cluster and tenant. Map `test_data_pvc` to the job's
  `test_data_ref.pvc`. Verify dataset and tokenizer paths and pass the
  adapter's offline options. Use S3 only if the selected kind deployment has
  an approved, reachable endpoint and Secret.
- A disconnected pass requires proven egress enforcement. EvalHub's
  `make dev-deploy AIRGAP=true` sets up Calico for a new cluster and adds a
  policy for evaluation pods in `system` that allows DNS and traffic to
  `system` services. Check other matching policies and verify that an
  allowed service is reachable and a disallowed destination is blocked from
  the evaluation pod. Apply the [egress rules](egress-policy.md) and record
  the actual boundary. If the user needs narrower egress, a policy added by
  the skill cannot narrow that existing namespace-wide allowance. Mark the
  case blocked when the target cannot enforce the required boundary. Keep
  the test result scoped to the pod.
- For a single kind cluster that supports NetworkPolicy, use a scoped policy
  for the disconnected jobs and verify the connected case can reach its
  approved sources. If the cluster-wide dev setup already restricts every
  job in the tenant, use a separate connected target. To use both standard
  dev deployments, give the air-gap cluster a different name and host port
  and reference its own profile through `disconnected_profile`. Resolve the
  context, endpoint, auth, image, and assets independently for each target.
