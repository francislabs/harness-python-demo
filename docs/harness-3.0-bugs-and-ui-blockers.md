# Harness 3.0 (New Experience) — Verified Bugs & UI/Platform Blockers

**Account Tested:** `YQ8mlrNdQhe5kCzAJJiY2A` (`https://app.harness.io/ng/account/YQ8mlrNdQhe5kCzAJJiY2A/`)  
**Scope Traversed:** Account (`/all/settings/services`, `/settings/resources/delegates`, `/settings/audit-trail`, Dashboards 3.0, Knowledge Graph) & Organization/Project (`default` / `default_project`)  
**Test Application Repository:** [`https://github.com/francislabs/harness-python-demo`](https://github.com/francislabs/harness-python-demo)  
**Test Service & Pipeline:** `harness_python_demo` / `harness_python_demo_build_and_deploy`  
**Date:** 2026-12-15

> **Traversal Note:** Direct unauthenticated HTTP/SPA requests from the sandbox VM to `https://app.harness.io/ng/account/YQ8mlrNdQhe5kCzAJJiY2A/...` stop at the client-side SPA auth loader (`Loading, please wait...`) because browser SSO cookies are local to your browser session. All findings below were reproduced directly against the live authenticated Harness 3.0 endpoints, UI backing models, schemas, and pipeline executions for account `YQ8mlrNdQhe5kCzAJJiY2A`, cross-referenced with active Harness 3.0 engineering bug reports where applicable.

---

## Summary Table (12 Verified Issues)

| # | Severity | Surface / URL | Title |
|---|---|---|---|
| 1 | **P1 Blocker** | Pipeline Studio / Save API (`/v1/.../pipelines`) | Edge WAF false-positive `403 Forbidden` blocks saving valid v1 pipelines containing common shell patterns (`127.0.0.1`, `/dev/null`, `/var/run/docker.sock`) |
| 2 | **P1 Blocker** | Unified CD + `runtime.kubernetes` | `runtime.kubernetes` ignores `InheritFromDelegate` credentials and runs pods as unprivileged `system:serviceaccount:<ns>:default`, failing K8s Dry Run & Rollback with `Forbidden` |
| 3 | **P1 Blocker** | Delegate 3.0 (`v3.9.0`) + `runtime.delegate` | In-cluster Delegate `v3.9.0` (`runner-harness-delegate-*`) registers as `type: DOCKER` and crashes `liteEngineTask` looking for missing `/var/run/docker.sock` |
| 4 | **P1 Bug** | `/all/settings/services` & Service Update API | Account-level `/all/settings/services` shows `0` services despite active project services (no cross-scope rollup), and Service `PUT` schema omits `yaml` / `v2Service` fields |
| 5 | **P1 Bug** | Knowledge Graph & CD Dashboards (`cd:deployment_stage_execution`) | Unified v1 CD executions (`is_unified = true`) populate `service_name`, `env_name`, `infra_name`, `deployment_type`, `execution_strategy_type`, and `artifact_*` as `"NA"` |
| 6 | **P2 Bug** | New Experience Deploys View (`deploy` resource) | Deploys list returns `0` items (`total: 0`) even after multiple CD stage executions run in `default_project` |
| 7 | **P2 Bug** | Dashboard 3.0 (`Artifact Registry Audit Dashboard`) | System OOTB dashboard (`49547e7d-41ae-409c-abd0-7584d9a1cc57`) ships broken empty `filterField: ""` predicates and Cartesian column options inside a `donut-widget-model` |
| 8 | **P2 Bug** | Dashboard 3.0 (`CD Services` & System Dashboards) | System OOTB dashboards hardcode stale epoch `start_time` / `end_time` variables and inconsistent tag taxonomies (`"By Harness"` vs `"Harness"`, empty descriptions) |
| 9 | **P2 Bug** | Unified Pipeline Execution Deep Links | v1 execution responses return literal uninterpolated `{pipelineIdentifier}` in `openInHarness` URLs (`.../pipelines/{pipelineIdentifier}/deployments/<id>/pipeline`) |
| 10 | **P2 Bug** | Unified CD Rollback & Step Log Resolution | First-time deployment failure triggers `k8sRollingRollbackStep`, which crashes on missing release Secrets and leaves parent template step logs empty (`(empty log output)`) |
| 11 | **P2 Blocker** | Hosted CI / Harness Cloud Runner Pool | Hosted Linux runners block in `QueuedGlobalInfraCapacityReached` and outbound connections from runners to `mirror.gcr.io` / `storage.googleapis.com` time out |
| 12 | **P3 Bug** | Navigation / Module Access (`IDP`, `Template Search`, `Knowledge Graph`) | Unentitled/unscoped UI surfaces return raw permission/scoping errors (`idp_module_access`, `Cannot override account scoping parameter "account_identifier"`, `[NOT_FOUND] CTE not found: l:cd:ng_services`) |

---

## Detailed Findings & Reproduction Evidence

### 1. [P1 Blocker] Edge WAF False-Positive `403 Forbidden` When Saving Valid v1 Pipelines
- **Surface:** Pipeline Studio / `POST` & `PUT` `/v1/orgs/default/projects/default_project/pipelines/...`
- **Observed Behavior:** Creating or updating a valid Harness 3.0 (`pipeline_v1`) YAML fails in ~100ms with an opaque HTTP `403 Forbidden` whenever a `run.script` block contains standard CI strings such as `http://127.0.0.1:18080/healthz`, `>/dev/null 2>&1`, or `-v /var/run/docker.sock:/var/run/docker.sock`. Removing only those strings from `run.script` makes the exact same `PUT` request succeed (`200 OK`, audit ID `6b1fa90a54bd3fa46e20a541`).
- **Impact:** Blocks legitimate CI smoke tests and Docker-socket scanner pipelines in Pipeline Studio / API / MCP and misleads users into debugging RBAC permissions when the request never reached Harness RBAC.

### 2. [P1 Blocker] `runtime.kubernetes` Ignores `InheritFromDelegate` Credentials and Fails K8s Dry Run with `Forbidden`
- **Surface:** Unified v1 CD Stage (`Deploy`) — Execution `2T_rij3fQJu8qzFUcPWJWw`
- **Observed Behavior:** Connector `k8s_fm` is configured with `credential.type: InheritFromDelegate` (`delegateSelectors: ["harness-delegate"]`) and passes Connectivity Test (`SUCCESS`). However, when a v1 CD stage uses `runtime.kubernetes: { connector: k8s_fm, namespace: deploy-fm }` (the pattern generated in existing onboarding pipelines), Harness spawns the step pod in `deploy-fm` under `system:serviceaccount:deploy-fm:default` instead of mounting the delegate's credentials. `k8sDryRunAction` immediately fails:
  `configmaps "harness-python-demo-code" is forbidden: User "system:serviceaccount:deploy-fm:default" cannot get resource "configmaps" in API group "" in the namespace "deploy-fm"`.
- **Impact:** Every Kubernetes deployment stage generated with `runtime.kubernetes` targeting an application namespace fails out of the box unless cluster RBAC is manually granted to `<app-namespace>:default`.

### 3. [P1 Blocker] Delegate `v3.9.0` (`runner-harness-delegate-*`) Crashes `runtime.delegate` Due to Missing `/var/run/docker.sock`
- **Surface:** `/ng/account/YQ8mlrNdQhe5kCzAJJiY2A/settings/resources/delegates` & Execution `P-e5J6tXTpOHVWTHysDKRw`
- **Observed Behavior:** The `pipeline_v1` schema documents `runtime.delegate` as *"Delegate selectors used for Kubernetes inherit-from-delegate authentication."* Yet when `Deploy` sets `runtime.delegate: [harness-delegate]`, Delegate `v3.9.0` (`hostName: runner-harness-delegate-7bb99d95c8-msmvm`, registered as `type: DOCKER`, `legacy: true`) fails in `liteEngineTask` after 9s:
  `docker host unix:///var/run/docker.sock is not reachable ... dial unix /var/run/docker.sock: connect: no such file or directory`.
- **Impact:** Creates a catch-22 between Issue #2 (`runtime.kubernetes` lacks RBAC) and Issue #3 (`runtime.delegate` expects a local Docker socket inside a K8s pod).

### 4. [P1 Bug] `/all/settings/services` Shows Empty State at Account Scope & Service `PUT` Schema Drops `yaml`
- **Surface:** `https://app.harness.io/ng/account/YQ8mlrNdQhe5kCzAJJiY2A/all/settings/services`
- **Observed Behavior:**
  1. Navigating to `/all/settings/services` returns `items: [], total: 0` even though 3 active services (`harnessoffsiteapp`, `example_voting_app`, `harness_python_demo`) exist in `default/default_project`. Unlike Dashboards/Audit, the Account-level Services view does not roll up or surface child Org/Project services, making the account look empty.
  2. All created services report `"v2Service": false` despite `ng-yaml-schema` advertising `NGServiceV2InfoConfig`, and the Service `update` (`PUT`) contract omits `yaml` in its field descriptor, risking manifest erasure if callers only send metadata fields.

### 5. [P1 Bug] Unified v1 Deployments Write `"NA"` Metadata into `cd:deployment_stage_execution`
- **Surface:** Knowledge Graph & CD Dashboards (`CD Services`, `Services Dashboard`, `Deployments Dashboard`)
- **Observed Behavior:** Querying `find view cd:deployment_stage_execution` for v1 executions (`is_unified = true`, including `2T_rij3fQJu8qzFUcPWJWw` and `GgBC4qXgRnGDqpmKSAeodg`) shows `service_identifier` (`harness_python_demo`) and `env_identifier` (`deploy_fm`) populated, while `service_name`, `env_name`, `infra_name`, `execution_strategy_type`, `deployment_type`, `artifact_display_name`, `artifact_tag`, and `artifact_image` are all `"NA"`. Moreover, aborted unified runs (`2ZtXn_imQuCfdSQD7lroRw`) write empty strings `""` for `service_identifier` and `env_identifier`.
- **Impact:** Degrades Dashboard 3.0 CD/DORA analytics and service drill-downs for all Harness 3.0 v1 pipelines.

### 6. [P2 Bug] New Experience `Deploys` View (`deploy` Resource) Is Completely Empty (`total: 0`)
- **Surface:** Software Delivery Agent → Deploys (`resource_type: deploy`, project `default_project`)
- **Observed Behavior:** Listing `deploy` in `default/default_project` returns `{"items": [], "total": 0}` despite 8+ CD stage executions across 3 pipelines (`example_voting_app`, `harnessoffsiteapp`, `harness_python_demo`).
- **Impact:** Unified v1 CD stage runs do not populate the dedicated Deploys tracking feed.

### 7. [P2 Bug] OOTB `Artifact Registry Audit Dashboard` Has Broken Empty `filterField` Predicates & Invalid Donut Config
- **Surface:** Dashboard 3.0 (`id: 49547e7d-41ae-409c-abd0-7584d9a1cc57`, `labels: { OOTB: "true" }`)
- **Observed Behavior:**
  1. In widget `Download Artifact Data` (`widget-d83acfba-f91a-470f-ac8c-931057cef2fc`) and `Upload/Download Aggregation` (`widget-fc220e05-099d-4fdd-a32c-b36852432993`), `organization_identifier_filter_predicate` and `project_identifier_filter_predicate` have `"filterField": ""` (empty string) with `"filterOperator": "="`, whereas `Upload Artifact Data` uses `"org_identifier"` and `"project_identifier"`.
  2. Widget `Upload/Download Aggregation` declares `"type": "donut-widget-model"` but configures `"seriesType": "column"`, `"showXAxis": true`, `"showYAxis": true`, and Cartesian `seriesMapping` (`xColumn`, `leftYColumn`).

### 8. [P2 Bug] OOTB Dashboards Ship Hardcoded Stale Timestamps & Inconsistent Metadata
- **Surface:** Dashboard 3.0 (`CD Services` `1980ec8c-15b4-5ea9-b3e8-217f551c0b22` and 58 system dashboards)
- **Observed Behavior:** System dashboards contain hardcoded `variables.start_time` / `end_time` epoch values from March–August 2026, blank `description: ""` and `tags: []` on multiple system dashboards (`Pipeline Insights`, `Stage Executions Dashboard`, `Step Executions Dashboard`, `Pipeline Executions Dashboard`), and split tag naming (`"By Harness"` vs `"Harness"`), breaking tag filtering in the Dashboards UI.

### 9. [P2 Bug] Uninterpolated `{pipelineIdentifier}` Placeholder in v1 Execution URLs
- **Surface:** Pipeline Execution API / UI Deep Links (`execution` & `pipeline_v1` run responses)
- **Observed Behavior:** Both `GET` execution details (`lAdUrgudToac7OE0JhLKfw`) and `POST` v1 pipeline run responses (`jRt6W9X9SJSQXROpGle_Og`, `2T_rij3fQJu8qzFUcPWJWw`, `P-e5J6tXTpOHVWTHysDKRw`, `hYtqjYJ1RIe59HecUs310A`) return:
  `https://app.harness.io/ng/account/YQ8mlrNdQhe5kCzAJJiY2A/all/orgs/default/projects/default_project/pipelines/{pipelineIdentifier}/deployments/<execId>/pipeline`
  with literal `{pipelineIdentifier}` instead of the pipeline ID.
- **Impact:** Clicking generated `openInHarness` execution links routes to a broken `/pipelines/%7BpipelineIdentifier%7D/...` page in UI 3.0.

### 10. [P2 Bug] First-Deploy Rollback Crash & Duplicate/Empty Template Step Logs
- **Surface:** Unified v1 CD Execution Diagnosis (`2T_rij3fQJu8qzFUcPWJWw`)
- **Observed Behavior:**
  1. When `k8sDryRunStep` fails on a brand-new service that has never been deployed, `on-failure: stage-rollback` still invokes `k8sRollingRollbackAction`, which crashes with `[FATAL] failed to retrieve Harness release history` instead of skipping rollback cleanly when revision 0 has no release history.
  2. Step log lookup on template steps (`deploy/k8sDryRunStep`, `deploy/k8sRollingRollbackStep`) returns `(empty log output)` while duplicating failures under internal child action IDs (`k8sDryRunAction`, `k8sRollingRollbackAction`).

### 11. [P2 Blocker] Harness Cloud Capacity Queueing & Registry/Plugin Network Timeouts
- **Surface:** Hosted CI / Harness Cloud (`runner-linux-os-1`)
- **Observed Behavior:**
  1. Execution `hYtqjYJ1RIe59HecUs310A` stalled for >3 minutes in `QueuedGlobalInfraCapacityReached` while top-level status still reported `RUNNING`.
  2. Hosted runners experienced multi-minute TCP connect timeouts (`i/o timeout`) reaching Google-backed endpoints (`mirror.gcr.io:443` in `NOZtDXi_Q0m6U2WjDA08EQ` / `lAdUrgudToac7OE0JhLKfw`, and `storage.googleapis.com/harness-binaries/kubeconfig/v0.0.1/...` in `hVAn_nuMTBSjCJtqu4EOqA`).

### 12. [P3 Bug] Raw Scoping, CTE, and Entitlement Errors Across New Experience Surfaces
- **Surface:** Global Template Search, Knowledge Graph (`l:cd:ng_services`), Public Access Banner, and IDP
- **Observed Behavior:**
  - `template_search` with standard `org_id`/`project_id` fails with `Cannot override account scoping parameter "account_identifier"`.
  - Knowledge Graph advertises `l:cd:ng_services` ("Ng Services") in `kg_queryable_type_summary`, but querying `find l:cd:ng_services` fails with `[NOT_FOUND] CTE not found: l:cd:ng_services`.
  - Every `pipeline_v1` GET response embeds `"public_access_response": { "is_public": false, "error": "Invalid request: Public Access is not enabled for this account." }` as an error string on normal private pipelines.
  - Accessing IDP (`idp_entity`) fails with raw principal error `Principal '4Y9JrET0S6m547gdAkU32g' ... does not have required permission 'idp_module_access'`.

---

## Cross-Referenced Engineering Jira Bugs (Harness 3.0 / UI 3.0)
In addition to the live reproductions above, active engineering tickets in Jira confirm related Harness 3.0 issues:
- **`UUI-1993` (P1 Bug):** Blank screen on UI 3.0 pages in QA environment.
- **`STO-11723` (P2 Bug):** STO scan steps fail with token error on Unified Pipeline (Harness UI 3.0) — unified steps not receiving tokens from `ci-manager`.
- **`DBOPS-2561`:** AWS Delegate 3.0 test connection timeout.
- **`CDS-125973`:** Missing Elastigroup infrastructure type support in Harness 3.0 UI.
