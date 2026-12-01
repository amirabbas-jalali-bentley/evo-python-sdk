# The PR Stack: A Guide for Reviewers

This is the detailed companion to the slides, for whoever reviews the PRs. For the plain-language version, see [00-slides.md](./00-slides.md) and [01-concept-overview.md](./01-concept-overview.md), which also explains the terms used here.

The engine arrives as a stack of PRs: #387, already merged, then six open PRs from #395 to #411. Together they add about 73,100 lines. Roughly 59,000 of those are generated output and schema data; the hand-written part is about 4,900 lines of source and 7,700 lines of tests. Splitting it this way means each PR can be read for one idea at a time.

## Reviewing a Stacked PR on GitHub

Each open PR targets the branch below it: #407 targets #395's branch, #408 targets #407's, and so on.

1. The **Files changed** tab of any PR shows only that layer's changes.
2. Each PR is two commits: the change itself, then an "Update to MkDocs documentation" commit from the docs workflow, which touches only generated files under `mkdocs/`. Picking the first commit in **Files changed** leaves those out. In #409, also collapse `packages/evo-compute/stubs/snapshot/**` and `engine.pyi`, which are generated too.
3. PRs merge bottom-up. When one lands on `main`, the next is rebased onto `main` and becomes ready to merge.

```mermaid
flowchart TD
    M["main"] --> P0["#387 DiscoveryClient (merged)"]
    P0 --> P1["#395 ComputeClient<br/>engine.py: run() and arun()"]
    P1 --> P2["#407 Parameter validation<br/>validation.py"]
    P2 --> P3["#408 References and results<br/>resolution.py, outputs.py"]
    P3 --> P4["#409 Stubs and task pages<br/>_stubgen.py, _docgen.py, engine.pyi"]
    P4 --> P5["#410 Custom runners<br/>overrides/, KrigingOverride"]
    P5 --> P6["#411 Job handles<br/>jobs.py, TaskJob, tasks.run"]
```

Preparing the demo, and rebasing onto the latest `main`, turned up four gaps. Each is fixed, with its own tests, in the PR it belongs to (#407, #408 and #409), and described under that PR as a follow-up fix.

---

## The PRs

### Foundation, merged: [#387 Add a discovery client for compute tasks](https://github.com/SeequentEvo/evo-python-sdk/pull/387)

**Why.** `GET /compute/orgs/{org_id}/tasks` lists every task an organization can run, with its version, feature flag and, when `details=true`, the JSON Schemas of its parameters and results. `evo-compute` had `TasksApi` and `JobsApi`, but nothing that read the catalogue.

**How.**

- [discovery_api.py](../../packages/evo-compute/src/evo/compute/endpoints/api/discovery_api.py) wraps the endpoint. `TaskResource` in [models.py](../../packages/evo-compute/src/evo/compute/endpoints/models.py) keeps fields the service adds later (`extra="allow"`) instead of dropping them.
- [discovery.py](../../packages/evo-compute/src/evo/compute/discovery.py) fetches every page (100 tasks at a time) and caches the result for `cache_ttl_seconds` (300 by default). Concurrent calls on a cold cache share one fetch, and the accessors return copies, so callers can't change the cache by accident.

---

### 1 of 6: [#395 Add a generic compute client driven by task discovery](https://github.com/SeequentEvo/evo-python-sdk/pull/395)

**Why.** With the catalogue readable, running a task that has no hand-written runner still meant `JobClient.submit(...)` with a raw parameter dict: no keyword arguments, no tab-completion, nothing checked until the job ran.

**How.**

- [engine.py](../../packages/evo-compute/src/evo/compute/engine.py) adds `ComputeClient(context)`. `client.<topic>.<task>.run(...)` goes through lazy `_TopicProxy` and `_TaskProxy` objects, and `client.arun(topic, task, parameters)` does the same for names held as strings. `arun` takes the parameters exactly as the task's schema names them, hyphens included, so a dictionary built from the published schema can be passed as it is; `preview` is a keyword argument, not a parameter.
- Platform names map to Python names by replacing hyphens with underscores (`experimental-variogram` becomes `experimental_variogram`). If a schema's parameter names can't all be keyword arguments, `run` falls back to `**parameters` and still checks the required ones.
- Attribute access never makes a request. The catalogue is fetched on the first `run`; after that, `dir()` lists topics and tasks, and `run` carries a signature and docstring built from the schema. `client.fetch_catalogue()` fetches it up front, so completion and `help()` work before any task has run.
- Only the arguments the caller passes are sent, so the platform applies its own defaults, while an explicit `None` or `0` still goes on the wire.
- Preview tasks need `preview=True`; nothing is opted in by default.

**Also in this PR.** The docs workflow now builds from the committed lockfile, picks up new and deleted pages, and lets its bot commit only `mkdocs/`; before, it could commit a relocked `uv.lock` along with the docs. And the filter example in `kriging_multiple.ipynb`, which used the removed `RegionFilter`, now uses `Filter`.

**Where to look.** [engine.py](../../packages/evo-compute/src/evo/compute/engine.py), `peek_tasks` in [discovery.py](../../packages/evo-compute/src/evo/compute/discovery.py), [test_engine.py](../../packages/evo-compute/tests/test_engine.py), [gen_api_docs.py](../../mkdocs/gen_api_docs.py), and for the workflow, [mkdocs-build.yaml](../../.github/workflows/mkdocs-build.yaml) and [.github/scripts](../../.github/scripts).

**Worth a close look.** That attribute access has no side effects (including dunder and private names), how the signature is attached before and after the catalogue is cached, and the Python-name to wire-name mapping, including the `**parameters` fallback.

---

### 2 of 6: [#407 Validate compute task parameters against their schema](https://github.com/SeequentEvo/evo-python-sdk/pull/407)

**Why.** Binding the signature catches missing or unknown top-level arguments and nothing else. Nested typos, `None` where null isn't allowed, out-of-range numbers and invalid union values all went to the service, and came back later as harder-to-read job failures.

**How.**

- `ParameterValidationError`, a `ValueError` with `.task` and `.errors`, in [exceptions.py](../../packages/evo-compute/src/evo/compute/exceptions.py). A published schema that is itself invalid raises `TaskSchemaError` instead, and engine options such as `validate=` passed to `run` as if they were task parameters get a message pointing to `ComputeClient` or `arun`.
- [validation.py](../../packages/evo-compute/src/evo/compute/validation.py) has two levels:
  - **Required parameters** (on by default, `validate=True`): every required top-level parameter is present, and not `None` unless its schema allows null, following `$ref`s and nullable unions. Nested fields are left to deep validation.
  - **Deep validation** (opt-in, `deep_validation=True`): the whole payload against JSON Schema Draft 2020-12 with `jsonschema`.
- **Union errors.** `jsonschema` reports a failed `oneOf` as "not valid under any of the given schemas", or picks the wrong branch to complain about. `_describe_union` uses the discriminator to find the branch the caller meant and reports that branch's errors, or lists the allowed tag values if the tag itself is wrong.
- **Reference leaves.** A leaf marked `reference_to` keeps its scalar wire type, a URL string, so passing a reference still validates before resolution has run.
- **Known annotations.** `KNOWN_SCHEMA_ANNOTATIONS` and `unknown_annotation_keys` define the closed set of annotations the engine understands, so new ones can be detected.

**Follow-up fix: catalogue-style discriminators.** `_describe_union` only read the OpenAPI form, `"discriminator": {"propertyName": "type"}`. Every published task schema uses the plain form, `"discriminator": "type"`, so the targeted messages never appeared for real tasks. A bad azimuth in an experimental variogram direction now reports `directions.0.azimuth: 400.0 is greater than or equal to the maximum of 360` instead of a dump of the whole direction.

**Where to look.** [validation.py](../../packages/evo-compute/src/evo/compute/validation.py), [exceptions.py](../../packages/evo-compute/src/evo/compute/exceptions.py), [test_validation.py](../../packages/evo-compute/tests/test_validation.py).

**Worth a close look.** How `validate` and `deep_validation` interact (`validate=False` turns both off), and that `_iter_schema_nodes` never mistakes property names, `$defs` keys or `enum`/`default` values for schema keywords.

---

### 3 of 6: [#408 Resolve compute references and hydrate task results generically](https://github.com/SeequentEvo/evo-python-sdk/pull/408)

**Why.** Callers still had to pass URL strings and JMESPath expressions, and got plain `dict`s back. The hand-written runners hide both behind `Source`, `Target` and their result classes; the engine needs to do the same from the schema annotations alone.

**How, inputs.** [resolution.py](../../packages/evo-compute/src/evo/compute/resolution.py) adds `ReferenceResolver`, which walks the parameters against the schema (following `$ref`s, nullable unions and discriminated branches):

- `reference_to: geoscience-object` accepts a typed object, `DownloadedObject`, `ObjectMetadata`, `ObjectReference`, UUID or URL, and checks `supported_schemas` such as `pointset/[>=1.2,<2]`. If an input object can't be loaded to check it, a warning is logged and the platform is left to decide.
- `reference_to: attribute` accepts a typed attribute, a JMESPath expression or a bare name. `attribute_from` and `attribute_path` choose the container for the owning object's family: `locations.attributes`, `cell_attributes` or `attributes`.
- `target: attribute` becomes `{"operation": "update", ...}` if the attribute exists and `{"operation": "create", ...}` if it doesn't. Shorthands such as `target=block_model.attributes["Cu_OK"]` or `grid=block_model` expand into their `{object, attribute}` or `{object}` frames.
- It reuses the helpers in [source_target.py](../../packages/evo-compute/src/evo/compute/tasks/common/source_target.py), so the engine and the hand-written runners produce the same payloads.

**How, results.** [outputs.py](../../packages/evo-compute/src/evo/compute/outputs.py) adds `TaskResult` and `ResultNode`. They subclass `dict`, so `result["target"]["reference"]` and equality still work, and add attribute access plus `load()` and `to_dataframe()` on `output` nodes. When an attribute result names the wrong container for the object family actually written, `_healed` corrects it.

**Parity.** [test_payload_parity.py](../../packages/evo-compute/tests/test_payload_parity.py) and [test_behavior_parity.py](../../packages/evo-compute/tests/test_behavior_parity.py) compare the engine with the hand-written runners, payload by payload and error by error.

**Follow-up fixes.**

- **Results without a typed class.** `load()` went through `object_from_reference`, which raises `ValueError` for object families `evo.objects.typed` has no class for. The snapshot has 25 such object outputs, among them every experimental variogram and triangle mesh. `load()` now returns a `DownloadedObject` for them, chosen from the `schema_id` the platform returns, and `to_dataframe()` says to use `load()` instead.
- **Targets that don't exist yet.** The `supported_schemas` check loaded the reference in every `target: geoscience-object` slot, so each first run warned "could not load … submitting unchecked" about an object that was simply not created yet. "Not found" is now expected there, and isn't cached, so the next run checks the object the first one created. Missing or unreadable inputs are still warned about.
- **Unset fields sent as `null`.** SDK parameter models passed straight to the engine, such as `tasks.Filter` or `SearchNeighborhood`, went out with every unset optional field as `null`. For a filter's `threshold` that was harmless, but since #416 removed `SearchNeighborhood`'s own serializer it also covered fields the schemas don't allow to be null, such as `min_samples`. `_dump_model` now serializes these models the way `TaskRunner` does, by alias and without unset fields, and the IDW, KNN and kriging parameter models fold their filters the same way, so neither path sends an unset field as `null`.

**Where to look.** [resolution.py](../../packages/evo-compute/src/evo/compute/resolution.py), [outputs.py](../../packages/evo-compute/src/evo/compute/outputs.py), [test_resolution.py](../../packages/evo-compute/tests/test_resolution.py), [test_outputs.py](../../packages/evo-compute/tests/test_outputs.py), and the two parity suites.

**Worth a close look.** The order in `ComputeClient._submit` (required parameters, then resolution, then deep validation of the resolved payload). Also `attribute_from` pointers when sibling parameters arrive in either order, and that values already in wire form pass through unchanged.

---

### 4 of 6: [#409 Generate static type stubs and per-topic task reference docs](https://github.com/SeequentEvo/evo-python-sdk/pull/409)

**Why.** `ComputeClient` builds its namespace at runtime, so `mypy`, `pyright`, editor completion and the Developer Portal have nothing to read.

**About the size.** This PR adds about 57,900 lines, but 94.9% of them are the schema snapshot (64 tasks in 9 topics), generated `mkdocs/site` output, the generated task pages and `engine.pyi`. The code to review is `_stubgen.py` (964 lines) and `_docgen.py` (396 lines), plus about 1,300 lines of tests and typing fixtures.

**How.**

- [_stubgen.py](../../packages/evo-compute/src/evo/compute/_stubgen.py):
  - `python -m evo.compute._stubgen import-schemas <path>` refreshes the snapshot from exported task schemas, offline. It skips scratch `test*` topics and tasks that aren't discoverable, and strips deployment-specific keys.
  - `python -m evo.compute._stubgen generate` writes `engine.pyi` reproducibly (formatted with `ruff`); `--check` fails in CI when the stub is stale. `py.typed` ships alongside it.
  - The stub describes inputs with shorthands that match what resolution accepts (`ObjectInput`, `AttributeInput`, `FileInput`, `SearchNeighborhood`, `SimpleSearchNeighborhood`), uses per-topic `TypedDict`s for nested parameters and `TaskResult` / `ResultNode` subclasses for results, and adds `__getattr__` fallbacks so tasks newer than the snapshot aren't type errors.
  - The neighborhood models, which #416 moved to [search.py](../../packages/evo-compute/src/evo/compute/tasks/geostatistics/search.py), now declare their optional fields with `default=None` as a keyword, so `mypy` and `pyright` treat those fields as optional.
- [_docgen.py](../../packages/evo-compute/src/evo/compute/_docgen.py) writes one reference page per topic during `mkdocs build`. [test_docgen.py](../../packages/evo-compute/tests/test_docgen.py) checks the pages follow the Developer Portal's Markdown rules.
- CI gets `make stubs-compute`, `make check-stubs-compute` and `make check-types-compute`. [usage_ok.py](../../packages/evo-compute/stubs/checks/usage_ok.py) and [usage_bad.py](../../packages/evo-compute/stubs/checks/usage_bad.py) are checked with both `mypy` and `pyright`. [test_schema_conformance.py](../../packages/evo-compute/tests/test_schema_conformance.py) fails if any snapshot schema uses an annotation the engine doesn't know.

**Follow-up fix: what the task pages promise.** The pages listed `.load()` and `.to_dataframe(*keys)` for every object a task returns. They now list `.load()` alone, returning a `DownloadedObject`, for object families without a typed class, and say which families can be read when an output may be one of several (`converter/kml-import`, `converter/shp-import`).

**Where to look.** [_stubgen.py](../../packages/evo-compute/src/evo/compute/_stubgen.py), [_docgen.py](../../packages/evo-compute/src/evo/compute/_docgen.py), the two `stubs/checks` files, [test_stubgen.py](../../packages/evo-compute/tests/test_stubgen.py), [test_docgen.py](../../packages/evo-compute/tests/test_docgen.py), [test_schema_conformance.py](../../packages/evo-compute/tests/test_schema_conformance.py).

**Try it.** Open [04-editor-help.py](./04-editor-help.py) in VS Code with the repository's `.venv` selected. It shows completion of task and argument names, hover help, and three mistakes underlined. Its first line, `# pyright: basic`, turns on the editor's type checks for that file only.

**Worth a close look.** That the stub never promises more than resolution and hydration do at runtime, and that `generate --check` is reproducible offline.

---

### 5 of 6: [#410 Use custom runners for compute tasks and honor schema extra-field rules](https://github.com/SeequentEvo/evo-python-sdk/pull/410)

**Why.** Most tasks need nothing beyond their schema. Kriging needs more:

- rules a JSON Schema can't express: never updating the source attribute in place, and `min_samples <= max_samples` (which `SearchNeighborhood` itself has also checked since #416);
- convenience arguments that fold into the wire payload: `source_filter`, `target_filter`, `diagnostics`, and both spellings of `block_discretization`;
- its own result class, `KrigingResult`.

Separately, unknown fields needed a consistent rule tied to each schema's `additionalProperties`.

**How a custom runner plugs in.** The code calls a custom runner an override.

1. Reaching `client.geostatistics.kriging` looks for the module `evo/compute/overrides/geostatistics/kriging.py`. Its path is the registration: no decorator, nothing to keep in step with the catalogue, and still no request on attribute access. A module that exists but fails to import raises, rather than quietly falling back to the generic path.
2. The module's `bind(client, topic, task)` returns the runner, here `KrigingOverride`. Its `run` and `submit` are what callers see; `client.arun` and `client.asubmit` call its `run_parameters` and `submit_parameters`.
3. The runner builds the request with `KrigingParameters` and runs its own checks.
4. It hands the request to the engine's `_submit`, so discovery, validation, reference resolution and submission are the same as for any other task.
5. `job.map(convert_result)` turns the `TaskResult` into a `KrigingResult`, for `run`, `submit` and jobs reopened with `TaskJob.from_url`.

**How.**

- [overrides/\_\_init\_\_.py](../../packages/evo-compute/src/evo/compute/overrides/__init__.py) provides `load_override(topic, task)` and `overridden_tasks()`. When a task has an override, both `client.<topic>.<task>.run(...)` and `client.arun(...)` go through it, still without any request on attribute access.
- [overrides/geostatistics/kriging.py](../../packages/evo-compute/src/evo/compute/overrides/geostatistics/kriging.py) adds `KrigingOverride`. It keeps `KrigingParameters` and `KrigingResult`, and hands discovery, validation, resolution and submission back to the engine.
- `_stubgen.py` and `_docgen.py` read `overridden_tasks()`, find the runner class from `bind`'s return annotation, and take its `run` signature and docstring, so the stub and the geostatistics page show `KrigingOverride`'s own signature and `KrigingResult`.
- **Unknown fields.** `additionalProperties: false` raises `ParameterValidationError`. A schema-valued `additionalProperties` validates the value. `true` accepts it silently. When `additionalProperties` is absent, the field is forwarded unchanged with a warning on `compute.validation`, so fields the service adds later aren't dropped.

**Adding a custom runner.** A sketch for a made-up task, with kriging's module as the worked example:

```python
# evo/compute/overrides/<topic>/<task>.py: the path is the registration


class MyTaskRunner:
    def __init__(self, client: ComputeClient, topic: str, task: str) -> None:
        self._client, self._topic, self._task = client, topic, task

    async def run(self, *, source: Source, target: Target, preview: bool = False) -> MyResult:
        """This signature and docstring become the type hints and the reference page."""
        return await self.run_parameters(dict(source=source, target=target, preview=preview))

    async def submit(self, *, source: Source, target: Target, preview: bool = False) -> TaskJob[MyResult]:
        return await self.submit_parameters(dict(source=source, target=target, preview=preview))

    async def run_parameters(self, parameters: dict[str, Any], **options: Any) -> MyResult:  # client.arun
        return await (await self._submit_parameters(parameters, "run", **options)).results()

    async def submit_parameters(self, parameters: dict[str, Any], **options: Any) -> TaskJob[MyResult]:  # client.asubmit
        return await self._submit_parameters(parameters, "submit", **options)

    async def _submit_parameters(self, parameters: dict[str, Any], operation: str, **options: Any) -> TaskJob[MyResult]:
        check_my_rule(parameters)  # raise ParameterValidationError for what the schema can't state
        job = await self._client._submit(self._topic, self._task, parameters, operation, **options)
        return job.map(self.convert_result)

    async def convert_result(self, result: TaskResult) -> MyResult:  # also used by TaskJob.from_url
        ...


def bind(client: ComputeClient, topic: str, task: str) -> MyTaskRunner:  # the return type names the runner
    return MyTaskRunner(client, topic, task)
```

Then run `make stubs-compute`; CI's stub check fails until the type hints include the new signature.

**Where to look.** [overrides/\_\_init\_\_.py](../../packages/evo-compute/src/evo/compute/overrides/__init__.py), [kriging.py](../../packages/evo-compute/src/evo/compute/overrides/geostatistics/kriging.py), [test_overrides.py](../../packages/evo-compute/tests/test_overrides.py).

**Worth a close look.** How `_preserve_extra_fields` keeps unknown keys through Pydantic parsing, so the schema's rule decides. And `_same_object`, which recognizes the same object written two ways (case, fragment, version) when guarding against overwriting the source.

---

### 6 of 6: [#411 Add compute job handles and unify task execution on ComputeClient](https://github.com/SeequentEvo/evo-python-sdk/pull/411)

**Why.** `run(...)` always waited for the job, with no way to submit, poll, cancel or come back to a job later. And `evo.compute.tasks.run(...)` still had its own submission path beside the engine.

**How.**

- [jobs.py](../../packages/evo-compute/src/evo/compute/jobs.py) adds `TaskJob`, returned by `client.<topic>.<task>.submit(...)` and `client.asubmit(...)`. It has `.id`, `.url`, `.topic` and `.task`, plus `status()`, `cancel()`, `results(fb=..., polling_interval_seconds=..., retry=...)` and `map(...)`. `TaskJob.from_url(context, url, preview=...)` reopens a saved job, with the same result conversion: `TaskResult` for generic tasks, `KrigingResult` for kriging.
- Progress feedback is set on `ComputeClient(context, fb=...)` or per wait with `job.results(fb=...)`, never as a `run(...)` argument, where it could clash with a task parameter. Without either, a wait uses the same default as `tasks.run`: in a notebook that has run `%load_ext evo.widgets`, a progress bar labelled with the task, such as `geostatistics/consim`, and nothing elsewhere.
- `DiscoveryClient.from_context` shares one catalogue cache per context, hub, organization and TTL. It holds weak references, so contexts and connectors are still released. Repeated `TaskRunner` calls and `tasks.run([...])` batches fetch the catalogue once.
- `TaskRunner.__call__` in [runner.py](../../packages/evo-compute/src/evo/compute/tasks/common/runner.py) now submits through `ComputeClient.asubmit`. Parameter models, native result classes and batch progress are unchanged.
- [estimation_engine.ipynb](../../packages/evo-compute/docs/examples/estimation_engine.ipynb) runs the same estimations through `tasks.run(...)` and through `ComputeClient` / `TaskJob`, and checks the results match.

**Where to look.** [jobs.py](../../packages/evo-compute/src/evo/compute/jobs.py), `_context_catalogues` in [discovery.py](../../packages/evo-compute/src/evo/compute/discovery.py), [runner.py](../../packages/evo-compute/src/evo/compute/tasks/common/runner.py), [test_jobs.py](../../packages/evo-compute/tests/test_jobs.py), [estimation_engine.ipynb](../../packages/evo-compute/docs/examples/estimation_engine.ipynb).

**Worth a close look.** The weak-reference cache lifecycle (including unhashable contexts and recreating the lock per event loop), and that the default progress bar is only created when a wait starts, so a `submit` cell shows nothing and `tasks.run` still shows one bar for a whole batch. Also the behaviour change for `tasks.run`: it now fetches the catalogue once per context TTL and, by default, checks `supported_schemas`. Because the parameter models reach the engine as URLs, that costs one metadata request per referenced object. And a consequence of the shared path: a hand-written runner now needs its task in the catalogue. Every runner has one except cross-validation. #413 added its runner to `main`, where it still sends jobs directly, but `geostatistics/cross-validation` is marked as not discoverable today. Once #411 lands, `tasks.run(CrossValidationParameters(...))` fails with `no task 'cross_validation'` until the task is made discoverable. The tests add the task to a mocked catalogue, so they don't show it.

---

## Questions We Expect

### A team deploys a new task, or adds a parameter, before we release the SDK. What happens?

It works straight away. At runtime the engine builds signatures and resolves references from the live catalogue, not from `engine.pyi`. In an editor, the stub's `__getattr__` fallbacks (on `ComputeClient` and on every topic) and the string-based `arun` / `asubmit` keep `mypy` and `pyright` quiet until the snapshot is refreshed.

### What if the platform adds a schema annotation this SDK doesn't know?

At runtime, `DiscoveryClient` logs one warning per unknown annotation and the task still runs; passing that part of the payload in wire form always works. In our CI, `test_schema_conformance.py` fails when the refreshed snapshot contains it, so the engine learns the annotation before a release ships stubs for it.

### Why are required parameters always checked, but deep validation is opt-in?

The required-parameter check is cheap, runs before any request, and catches the most common mistakes. Deep validation runs the full JSON Schema over the resolved payload. The task applies the same rules anyway once its job has started, so turning it on reports a mistake before any job exists, and more clearly, at the cost of a local `jsonschema` pass. Whether it should become the default is a fair question for the #407 review.

### Couldn't the hand-written parameter models catch these mistakes too?

Partly, and they already catch some. `ConSimParameters` copies 36 of the 38 value limits in consim's schema by hand; it misses the 0 to 1 range for `location_wise_quantiles`. What a hand-written copy can't do well is keep the whole contract:

- **Unknown arguments are dropped.** 12 of the 14 parameter models ignore arguments they don't know; only `KrigingParameters` and `CrossValidationParameters` reject them. consim's schema rejects unknown fields in every object, but `ConSimParameters` only does so inside the search neighbourhood. That's why `number_of_simulation=10` runs one realisation: the model drops the typo before anything else sees it. Since #411, `tasks.run` sends the model's output through the engine, but by then the typo is gone.
- **A copy can't tell a typo from a new parameter.** When a task adds a parameter after our release, a lenient model drops it as silently as a typo, and a strict one like `KrigingParameters` rejects it. Either way it can't be used until the model is updated and released. The engine checks the task's live description, so it rejects the typo and accepts the new parameter.
- **Only 13 of the 64 tasks have a model.** For the rest, nothing on our side knows the rules. The platform accepts the job as it is, and the task checks its inputs when the job starts, so a mistake comes back as a failed job.

So the old approach could get most of the way for the 14 tasks with models, one model at a time, and would have to keep every copy current. The engine gets there for every task, from the description the platform already publishes.

### Why does an object that can't be loaded only produce a warning?

Because not being able to read an object is not the same as the job being wrong: the object may be in another hub, or the objects service may be briefly unavailable. When the schema is known (the caller passed a typed object, or the metadata loaded) and the family isn't supported, the call fails immediately. An object the task writes is a separate case: it usually doesn't exist yet, so "not found" there is expected and nothing is logged.

### When should a task get a custom runner instead of relying on its schema?

Rarely. Typed inputs, completions, validation and `load()` all come from the schema already. A custom runner is worth it for rules JSON Schema can't express, for SDK-side convenience arguments that differ from the wire layout, or for a result class with domain helpers, which is exactly kriging's situation.

### Why isn't progress feedback a `run(...)` argument?

`run(**parameters)` shares its keyword namespace with every parameter of every task. Only `preview` is reserved there. Keeping `fb` on the client and on `job.results(...)` means no task parameter can ever clash with it. In a notebook you rarely need to set it: like `tasks.run`, every wait shows a progress bar once `%load_ext evo.widgets` has run. `ComputeClient(context, fb=NoFeedback)` turns it off.

### Why does `TaskJob.from_url` need `preview=True` again?

The job's status URL doesn't record whether it was a preview job, and the status and result requests need the same `API-Preview: opt-in` header as the submission.

### What happens to `KrigingParameters`, `IDWParameters` and `tasks.run`?

Their API doesn't change, and they're still tested; since #411 they run through `ComputeClient`. Two behaviours do change, both noted in #411: the catalogue is fetched once per context TTL, and `supported_schemas` is checked by default. Callers who can't afford the extra metadata requests can run the task through `ComputeClient(context, check_schemas=False)` instead.

### Why can't cross-validation use the engine?

Its task is marked as not discoverable, so the platform leaves it out of the catalogue, and the engine has no description to work from: `client.geostatistics.cross_validation.run(...)` fails with `no task 'cross_validation' in topic 'geostatistics'`. The same applies to the hand-written runner #413 added to `main`, once it runs on the #411 path. Making the task discoverable fixes both, and also puts it in the next catalogue copy.

### Does moving a notebook to the engine send exactly the same request?

For the inputs, yes: the parity suites compare the two paths, and neither sends an unset field as `null`. One small difference remains. Settings the caller leaves out are filled in by the hand-written models but left to the platform by the engine; for conditional simulation the defaults match, except that the task requires `block_discretization`. `4-simulation` passes it, so in Demo 1 the two requests differ only in the grid's version, because the first run saves a new one.
