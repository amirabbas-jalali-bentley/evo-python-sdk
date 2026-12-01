# The Generic Compute Engine in Plain Terms

A handout to read before or after the session. The slides, [00-slides.md](./00-slides.md), tell the same story in less detail.

## The Problem

Every compute task the SDK supports today has its own hand-written code. There are 13 of them, all under [evo/compute/tasks/geostatistics/](../../packages/evo-compute/src/evo/compute/tasks/geostatistics/), each with a Python class for its inputs, code that turns SDK objects into links, and a class for its results.

The platform offers far more than that. The copy of the task catalogue checked in with #409 holds 64 tasks across 9 topics: `converter`, `cpt-to-borehole`, `geology`, `geophysics`, `geostatistics`, `geotech`, `isosurfacing`, `rbf` and `utilities`. Even within geostatistics, `experimental-variogram` has no SDK code.

When a team ships a new task, or changes a parameter, SDK users have two options today:

1. **Wait for hand-written support.** Someone writes the Python classes and the conversions, and we release `evo-compute`.
2. **Build the request by hand with `JobClient.submit(...)`.** It works, but you write every object link and attribute path yourself, get no autocomplete, find mistakes only when the job fails, and get a plain `dict` back.

## The Idea

Every task publishes a description of itself, and the platform's catalogue serves it (`GET /compute/orgs/{org_id}/tasks?details=true`). The description is a JSON Schema for the task's inputs and for its results. Wherever it touches Evo data, it says so:

- which inputs are Evo objects, and which kinds of object they accept;
- which inputs are attributes, and which object each one belongs to;
- which attributes and objects the task writes;
- which inputs are files;
- which parts of the result are objects or attributes you can open.

The rules that the hand-written `Source` and `Target` classes encode for geostatistics are already in these descriptions, for every topic. One engine that reads them can serve the whole catalogue, including tasks deployed after the SDK was released.

<details>
<summary>The labels behind that list, for task authors and reviewers</summary>

| Label in the schema | What it says | What the engine does with it |
| --- | --- | --- |
| `reference_to: geoscience-object` and `supported_schemas` | This input is an Evo object of one of these kinds, e.g. `pointset/[>=1.2,<2]` | Accepts an SDK object, its metadata, a reference or an ID, sends its link, and checks its kind |
| `reference_to: attribute` and `attribute_from` | This input is an attribute of the object in that other input | Accepts a typed attribute or a name, and sends its attribute path |
| `attribute_path` | Where that kind of object keeps its attributes | Picks `locations.attributes`, `cell_attributes` or `attributes` |
| `target: attribute` | The task writes this attribute | Creates it if it's new, updates it if it exists |
| `target: geoscience-object` | The task writes this object | Doesn't expect it to exist yet |
| `reference_to: file` | This input is a file | Accepts a File API link or a file handle |
| `discriminator` | Pick one of several shapes using this field, often `type` | Reports errors for the shape you meant |
| `output: geoscience-object` / `output: attribute` | This part of the result is an object or an attribute | Adds `load()`, and `to_dataframe()` where the SDK has a class for it |

Tasks built with the compute task framework get these labels from its object, attribute and file types, so authors rarely write them by hand.

</details>

## Before and After

Here is `geostatistics/experimental-variogram` on the Early Diorite `Cu_pct` composites, first built by hand with `JobClient`:

```python
job = await JobClient.submit(
    connector=evo_connection.get_connector(),
    org_id=evo_connection.get_org_id(),
    topic="geostatistics",
    task="experimental-variogram",
    parameters={
        "source": {
            "object": str(comps.metadata.url),
            "attribute": "locations.attributes[?name=='Cu_pct']",
            "filter": {
                "where": {
                    "type": "condition",
                    "attribute": "locations.attributes[?name=='Geological_model']",
                    "operator": "in",
                    "values": ["Early Diorite"],
                }
            },
        },
        "directions": [{"type": "omnidirectional", "method": {"type": "uniform", "max_distance": 300.0, "n_lags": 15}}],
        "target": {
            "reference": str(ObjectReference.new(evo_connection.get_environment(), object_path="engine-demo/cu-pct.json"))
        },
    },
    preview=True,
)
raw = await job.wait_for_results()  # a dict of links
```

And with the engine:

```python
client = ComputeClient(evo_connection)
result = await client.geostatistics.experimental_variogram.run(
    source={
        "object": comps,
        "attribute": comps.attributes["Cu_pct"],
        "filter": {
            "where": {
                "type": "condition",
                "attribute": comps.attributes["Geological_model"],
                "operator": "in",
                "values": ["Early Diorite"],
            }
        },
    },
    directions=[{"type": "omnidirectional", "method": {"type": "uniform", "max_distance": 300.0, "n_lags": 15}}],
    target={"reference": ObjectReference.new(evo_connection.get_environment(), object_path="engine-demo/cu-pct.json")},
    preview=True,
)
experimental_variogram = await result.experimental_variogram.load()
```

The task's own settings, the `directions`, look the same in both. What changes is everything around them:

- Objects and attributes go in as SDK objects. The engine works out the links and attribute paths from the description.
- A missing argument, a misspelt option or the wrong kind of object is reported before anything is sent. So is an out-of-range value, with `ComputeClient(evo_connection, deep_validation=True)`, which the demo notebook uses.
- Editors complete argument names and nested keys, from the generated `engine.pyi`.
- The object the task wrote is one `load()` away. The SDK has no class for experimental variograms yet, so it comes back as the downloaded object.

Nothing in `evo-compute` was written for `experimental-variogram`.

## Moving an Existing Notebook

For a task that already has hand-written code, moving to the engine is a small change. Here it is for [4-simulation.ipynb](../../code-samples/compute-tasks/geostatistics/4-simulation.ipynb); [02-simulation-before-and-after.ipynb](./02-simulation-before-and-after.ipynb) runs both versions and compares them.

```diff
- from evo.compute import tasks
+ from evo.compute import ComputeClient, tasks

- simulation_params = sim.ConSimParameters(
+ client = ComputeClient(evo_connection)
+ result = await client.geostatistics.consim.run(
      source_object=comps,
      source_attribute=comps.attributes["Cu_pct"],
      ...                                   # every other argument unchanged
      perform_validation=True,
+     preview=True,
  )
- result = await tasks.run(evo_connection, simulation_params, preview=True)

- result.dashboard_url
+ result.links.dashboard
```

- **The arguments don't change.** The task's own parameter names are the ones `ConSimParameters` already uses.
- **The result is arranged the way the task returns it.** `result.summary_attributes` becomes `result.target.summary_attributes`, and `result.dashboard_url` becomes `result.links.dashboard`. Code written for `ConSimResult`, such as `simulation_summary_for_block_model` in the samples' `helpers.py`, needs the same renames.
- **Settings you leave out** get the same defaults from the platform as from the SDK, except `block_discretization`, which the task requires.
- **Typos are caught.** `ConSimParameters` quietly ignores an argument it doesn't know, so `number_of_simulation=10` runs the default of 1 realisation without a word. The engine rejects it before anything is sent.

You don't have to move. `tasks.run(...)` keeps working, and since #411 it goes through the engine too. Moving gives you the typo checks, one way to call every task, and `submit` for long jobs.

## How One Call Works

![Find the task, check and convert the inputs, then send the job and open the results](./images/how-a-call-works.svg)

Every way of calling a task goes through the same three steps: `client.<topic>.<task>.run(...)` and `submit(...)`, `client.arun(...)` and `asubmit(...)` for names held as strings, and since #411 the existing `evo.compute.tasks.run(...)` too.

1. **Find the task.** The engine fetches the catalogue the first time you call a task, and keeps it for 5 minutes. Writing `client.geostatistics.experimental_variogram` on its own fetches nothing.
2. **Check and convert the inputs.** The engine checks the required inputs are there and flags argument names the task doesn't know. It turns SDK objects into links and attributes into attribute paths, and checks each object is a kind the task accepts. With `deep_validation=True`, it also checks the whole request against the task's description, ranges included. Mistakes stop here, before anything is sent.
3. **Send the job, then open the results.** The job runs on the platform. `run` waits for it, and `submit` returns a job handle straight away. The result is the task's own result with attribute access added, so `result["experimental_variogram"]["reference"]` still works alongside `await result.experimental_variogram.load()`.

## Two Questions That Usually Come Up

### "If the engine builds its methods while it runs, how does my editor know anything?"

At runtime the engine always uses the live catalogue, so a task deployed five minutes ago can be called straight away.

For editors, `mypy`, `pyright` and the Developer Portal, a generator ([_stubgen.py](../../packages/evo-compute/src/evo/compute/_stubgen.py) and [_docgen.py](../../packages/evo-compute/src/evo/compute/_docgen.py)) reads the copy of the catalogue checked into the repository under [stubs/snapshot/](../../packages/evo-compute/stubs/snapshot/). It writes a type-hints file, [engine.pyi](../../packages/evo-compute/src/evo/compute/engine.pyi), and one reference page per topic. Tasks newer than that copy still work; editors just can't complete their argument names until the copy is refreshed.

To see it, open [04-editor-help.py](./04-editor-help.py) in VS Code. The editor completes task names and dictionary keys, shows each task's description on hover, and underlines a missing argument or a misspelt key before anything runs.

### "What about rules a schema can't express?"

Most tasks need nothing beyond their description. Kriging is the exception today. It has rules that span several fields, such as never overwriting the source attribute, convenience arguments that fold into the request (`source_filter`, `target_filter`, `diagnostics`), and a result class with its own helpers (`KrigingResult`).

A task like that gets a custom runner, called an override in the code: one module in [evo.compute.overrides](../../packages/evo-compute/src/evo/compute/overrides/), found by its path, `overrides/<topic>/<task>.py`. The runner builds the request and runs its own checks, then hands the request to the engine, which finds the task, checks and converts the inputs, and sends the job as it does for any other. The result comes back in the runner's own class. Kriging is the only one; the other 63 tasks in the catalogue copy run on their descriptions alone. The reviewers' guide, [05-pr-stack-and-review-guide.md](./05-pr-stack-and-review-guide.md), has a sketch of a new one.

## What It Opens Up Next

AI assistants reach Evo through MCP tools. A tool needs to know what a task takes, check what it's given, and return results the assistant can read, and the engine already does all three for every task in the catalogue. That lets us deliver MCP tools for compute tasks much faster. There's work planned to build them from the catalogue automatically, instead of one tool at a time.

## For Task Authors

- **Your task must be discoverable.** A task marked as not discoverable is left out of the catalogue, and the engine can only call tasks the catalogue lists. That's why `geostatistics/cross-validation` can't use the engine yet.
- **Use the framework's types for Evo inputs and outputs.** Its object, attribute and file types add the labels described above, so the engine knows which inputs are objects, which object an attribute belongs to, and which results users can open.
- **Describe every parameter.** The descriptions become the help people see in their editor and on the generated reference pages.
- **Keep rules in the schema where you can.** A rule the schema can express, such as a range, is checked before anything is sent. Rules it can't express can get a custom runner, as kriging has.

## Words Used Here

| Word | What it means here |
| --- | --- |
| Catalogue | The list of tasks the platform publishes, each with its description |
| Description (schema) | What a task needs and returns, written as a JSON Schema |
| Engine | The SDK code that reads descriptions and runs any task: `ComputeClient` |
| Hand-written runner | Per-task SDK code in `evo.compute.tasks`, such as `ConSimParameters`; 13 today |
| Custom runner (override) | Code for one task's special rules that the engine calls instead of its generic path; kriging has one |
| Attribute path | How the platform points at an attribute inside an object, e.g. `locations.attributes[?name=='Cu_pct']` |
| Catalogue copy (snapshot) | The catalogue checked into the repository, used to generate the type hints and reference pages |
| Type-hints file | `engine.pyi`, which lets editors see methods the engine builds while running |
| Job handle | What `submit` returns: check, cancel or reopen a job later |
| Preview task | A task behind a feature flag, called with `preview=True` |
| MCP | The protocol AI assistants use to call tools, such as Evo's |
