---
marp: true
theme: default
paginate: true
size: 16:9
title: Every Compute Task, from Python, on Day One
style: |
  section { font-size: 27px; padding: 50px 70px; }
  h1 { color: #1d4e5f; font-size: 1.55em; margin-bottom: 0.4em; }
  strong { color: #1d4e5f; }
  section.lead { text-align: center; justify-content: center; }
  section.lead h1 { font-size: 2.1em; }
  section.lead h2 { color: #5b6b70; font-weight: normal; font-size: 1.1em; }
  table { font-size: 0.8em; }
  pre { font-size: 0.66em; }
  section.dense { font-size: 24px; }
  footer { color: #8a989c; }
---

<!-- _class: lead -->
<!-- _paginate: false -->

# Every Compute Task,<br>from Python, on Day One

## The generic compute engine in `evo-compute`

Team session · 90 minutes

<!-- Open with the one-sentence message. Any task the platform publishes can be called from Python, checked and with results you can open, without anyone writing SDK code for it. -->

---

# The Plan for Today

| Time | Part |
| --- | --- |
| 0:00 | The problem, the idea, and what changes for you |
| 0:10 | Demo 1: an existing notebook, moved to the engine |
| 0:23 | Demo 2: a task nobody wrote SDK code for |
| 0:36 | Demo 3: help in the editor |
| 0:42 | For task authors |
| 0:47 | For testers and product, and what's next |
| 0:53 | How it works, custom runners, and the six PRs |
| 1:18 | Questions, and who reviews what |

---

# How a Task Reaches Python Today

The platform publishes **64 tasks** in 9 topics. The SDK has hand-written code for **13** of them, all in geostatistics, and even there `experimental-variogram` has none.

For everything else, you have two options:

1. **Wait** for someone to write SDK code for the task (a class for its inputs, the conversion of SDK objects into links, a class for its results) and for the next SDK release.
2. **Build the request by hand** with `JobClient.submit(...)`: every object link and attribute path written out, no autocomplete, mistakes found when the job fails, and a plain `dict` back.

<!-- Ask the room how many of the tasks they work on have SDK code today. -->

---

# The Idea

Every task already publishes a description of itself, a JSON Schema that the platform's catalogue serves.

The engine reads that description, so one piece of SDK code serves every task, including tasks deployed after the SDK was released.

![w:1050](images/today-and-with-the-engine.svg)

---

# What a Task's Description Already Says

Wherever a task touches Evo data, its description says so:

- which inputs are Evo objects, and which kinds of object they accept
- which inputs are attributes, and which object each one belongs to
- which attributes and objects the task writes
- which inputs are files
- which parts of the result are objects or attributes you can open

So the rules the hand-written classes encode are already there, for every topic. Tasks built with the compute task framework get these labels from its types, so authors rarely write them by hand.

<!-- The labels behind this list are in the overview handout, for anyone who wants the detail. -->

---

<!-- _class: dense -->

# Before and After: `experimental-variogram`

**By hand**, as anyone has to today for a task without SDK code:

```python
job = await JobClient.submit(
    connector=evo_connection.get_connector(), org_id=evo_connection.get_org_id(),
    topic="geostatistics", task="experimental-variogram",
    parameters={
        "source": {"object": str(comps.metadata.url), "attribute": "locations.attributes[?name=='Cu_pct']"},
        "directions": [{"type": "omnidirectional", "method": {"type": "uniform", "max_distance": 300.0}}],
        "target": {"reference": str(ObjectReference.new(env, object_path="engine-demo/cu-pct.json"))},
    },
)
raw = await job.wait_for_results()          # a dict of links
```

**With the engine**, where nobody wrote code for this task:

```python
result = await client.geostatistics.experimental_variogram.run(
    source={"object": comps, "attribute": comps.attributes["Cu_pct"]},
    directions=[{"type": "omnidirectional", "method": {"type": "uniform", "max_distance": 300.0}}],
    target={"reference": ObjectReference.new(env, object_path="engine-demo/cu-pct.json")},
)
variogram = await result.experimental_variogram.load()
```

<!-- The directions look the same in both. Everything around them changes. SDK objects instead of links and attribute paths, mistakes caught before sending, completion in the editor, and a result that opens with load. -->

---

# What Changes for You

| If you… | What changes |
| --- | --- |
| **write notebooks** | Every task is called the same way: `client.<topic>.<task>.run(...)`. Mistakes are caught before anything is sent. Long jobs can be started now and collected later. |
| **write compute tasks** | A task can be used from Python as soon as it's deployed. No SDK change, no SDK release. |
| **test or plan the product** | New tasks reach SDK users without waiting for a release. Errors show up in the notebook instead of as failed jobs. |

---

<!-- _class: lead -->

# Demo 1

## An existing notebook, moved to the engine

`02-simulation-before-and-after.ipynb`

<!-- Sign in and load the objects before people join. Run the Before cell, then talk through the next two slides while it runs. -->

---

# What Changes in `4-simulation`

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

The arguments stay as they are: the task's own parameter names are the ones `ConSimParameters` already uses.

---

# Why Bother? One Letter

```python
sim.ConSimParameters(..., number_of_simulation=10)    # the "s" is missing
# accepted without a word: the run uses the default of 1 realisation

await client.geostatistics.consim.run(..., number_of_simulation=10)
# ParameterValidationError: unexpected parameter(s): 'number_of_simulation'
```

- Every argument is checked against the task's own description.
- The same call works for every task, including tasks with no SDK code.
- A long simulation can be started with `submit` and collected later, even from another notebook.

---

# In the Demo, Watch For

1. The inputs are set up once and shared by both runs.
2. Both runs give the same numbers: same inputs, same random seed.
3. The typo is stopped before anything is sent.

Both runs simulate 10 realisations instead of 100, so they finish during the session.

<!-- Back to the notebook. Run the After cell, then the comparison and the typo cell. -->

---

<!-- _class: lead -->

# Demo 2

## A task nobody wrote SDK code for

`03-experimental-variogram-demo.ipynb`

<!-- The notebook is already signed in. Start at the cell that loads the samples. -->

---

# Experimental Variogram

The SDK has no code for this task. In the notebook we:

1. Read what the task says about itself
2. Make four mistakes, and see what happens
3. See what actually gets sent
4. Run it and open the result
5. Start a second job, and pick it up later from its link

---

<!-- _class: dense -->

# Mistakes Caught Before Anything Is Sent

| Mistake | What you see |
| --- | --- |
| Leave out `directions` | `missing a required argument: 'directions'` |
| Misspell `max_distance` | `directions.0.method: unexpected parameter(s): 'max_distnace'` |
| A negative distance | `directions.0.method.max_distance: -300.0 is less than or equal to the minimum of 0` |
| The variogram model passed as the samples | `source.object: object schema '…/variogram/…' is not one of ['pointset/…', 'downhole-intervals/…']` |

Each message names the exact place in the request, and none of these calls reaches the platform.

<!-- Each of these messages comes from a different PR. The missing argument is 395, the typo is 410, the negative distance is 407, and the wrong kind of object is 408. Without these checks the platform accepts the job anyway, and the task reports the mistake as a failed job once it starts. -->

---

<!-- _class: lead -->

# Demo 3

## Help in the editor

`04-editor-help.py`

<!-- Open the file in VS Code a minute before, so the editor has finished reading the SDK, and check the interpreter is the repository's .venv. Nothing in the file runs. -->

---

# What the Editor Knows

Open `04-editor-help.py`. Nothing runs, and nothing is fetched while you type.

1. Type a dot after `client.geostatistics`: the editor lists the topic's tasks.
2. Hover over `run`: the task's own description.
3. Press Ctrl+Space inside a dictionary: the keys that can go there.
4. Hover over the result: what it holds, and `load()` to open it.

The first line of the file, `# pyright: basic`, turns on the editor's type checks for that file only.

---

<!-- _class: dense -->

# Mistakes Underlined as You Type

| Mistake | In the editor | When the code runs |
| --- | --- | --- |
| Leave out `directions` | Argument missing for parameter "directions" | Stopped before sending |
| Misspell `max_distance` | Underlined, but the message only says the direction fits none of its three shapes | Stopped, and the message names the key |
| Misspell `overwrite` | "overwrit" is an undefined item | Stopped before sending |
| A negative distance | Not underlined: a type can't say "at least 0" | Stopped, with the full check |
| The variogram passed as the samples | Not underlined: any object fits the type | Stopped before sending |

The editor catches what a type can describe. The engine checks the rest before anything is sent.

<!-- Hover over each red line to show the message. The last two functions in the file have no red line, and that is the point of the slide. -->

---

# Where the Hints Come From

- The repository keeps a copy of the catalogue. A generator turns it into `engine.pyi`, a type-hints file that ships with the SDK.
- CI fails when `engine.pyi` is out of date, and checks typing examples with `mypy` and `pyright`.
- A task newer than the copy still runs. The editor just can't complete its arguments until the copy is refreshed.

---

<!-- _class: lead -->

# For Task Authors

---

# What Makes Your Task Usable from Python

- **It must be discoverable.** A task marked as not discoverable is left out of the catalogue, and the engine can only call what the catalogue lists. That's why cross-validation can't use the engine yet.
- **Use the framework's types for Evo inputs and outputs.** Its object, attribute and file types label your schema for you: which inputs are objects and of which kinds, which object an attribute belongs to, and which results users can open.
- **Describe every parameter.** Those descriptions become the help people see in their editor and on the reference pages.
- **Rules a schema can't express**, such as "never overwrite the source attribute", can still get a custom runner, as kriging has.

---

<!-- _class: lead -->

# For Testers and Product

---

# What to Try, and What's Different

**Try:**
- Make the usual mistakes from a notebook: a typo, a missing input, the wrong kind of object. Are the messages clear?
- Start a job with `submit`, close the notebook, then reopen the job from its link.

**What's different:**
- `tasks.run(...)` now goes through the engine too. It fetches the task list at most once every 5 minutes, and checks the kind of each input object before sending.
- Mistakes raise `ParameterValidationError` in the notebook instead of failing the job.
- New tasks can be called from Python as soon as they're deployed and discoverable.

---

# What It Opens Up Next: MCP

- AI assistants reach Evo through MCP tools. A tool needs to know what a task takes, check what it's given, and return results the assistant can read.
- The engine already does all three, for every task in the catalogue.
- That lets us deliver MCP tools for compute tasks much faster. There's work planned to build them from the catalogue automatically, instead of one tool at a time.

---

# How It Works

![w:1100](images/how-a-call-works.svg)

Every way of calling a task goes through these three steps, including the existing `tasks.run`.

<!-- Point back to Demo 2. Step 2 is where all four mistakes were caught. -->

---

# When the Description Isn't Enough: Custom Runners

Most tasks need nothing but their description. A few want more:

- **A rule that spans two inputs**, such as "don't write the estimate over the attribute you're estimating from".
- **Arguments shaped for people**, such as kriging's `source_filter`, which is folded into the request.
- **A result class with helpers**, such as `KrigingResult` and its `to_dataframe()`.

A custom runner adds just that, for one task, and nothing else. Kriging is the only one today. In the code it's called an override.

---

# How a Custom Runner Plugs In

![w:1120](images/custom-runner.svg)

The runner changes what you call and what you get back. Finding the task, the engine's checks and conversions, and sending the job stay the same as for every other task.

---

<!-- _class: dense -->

# Kriging's Custom Runner, Trimmed

```python
# evo/compute/overrides/geostatistics/kriging.py: the file's path is the registration

class KrigingOverride:
    async def run(self, *, source, target, variogram, neighborhood, kriging_method=None,
                  source_filter=None, target_filter=None, ..., preview=False) -> KrigingResult:
        return await self.run_parameters(dict(source=source, target=target, ...))

    async def run_parameters(self, parameters, **options) -> KrigingResult:
        payload = self._prepare_parameters(parameters, "run")  # KrigingParameters, then the extra checks
        job = await self._client._submit(self._topic, self._task, payload, "run", **options)  # the engine
        return await job.map(self.convert_result).results()   # TaskResult becomes KrigingResult


def bind(client, topic, task):  # the engine calls this when you reach client.geostatistics.kriging
    return KrigingOverride(client, topic, task)
```

Adding a custom runner for another task means one module like this. When the type hints and the reference pages are regenerated, they take its signature from the runner.

---

<!-- _class: dense -->

# What the Caller Sees

```python
result = await client.geostatistics.kriging.run(       # the arguments 3-estimation passes to KrigingParameters
    source=comps.attributes["Cu_pct"],
    source_filter=early_diorite_source_filter,          # folded into the source by the runner
    target=block_model.attributes["Cu_OK"],
    variogram=variogram,
    neighborhood=srch,
    preview=True,
)
estimates = await result.to_dataframe()                 # a KrigingResult, as tasks.run returns

await client.geostatistics.kriging.run(
    source=comps.attributes["Cu_pct"],
    target=comps.attributes["Cu_pct"],                  # the same attribute
    variogram=variogram,
    neighborhood=srch,
)
# ParameterValidationError: target: '…' is also the source attribute,
#     so the estimate would overwrite its own input
```

The second call is stopped before anything is sent. A schema can't express that rule, so the runner checks it.

<!-- The first call is based on the kriging cell in 3-estimation, written against the client. KrigingParameters and tasks.run keep working too. -->

---

# The Six PRs

Each PR adds one layer. On GitHub, each one shows only its own changes. Read them in order.

| | PR | In one line |
| --- | --- | --- |
| merged | [#387](https://github.com/SeequentEvo/evo-python-sdk/pull/387) | Read the platform's task catalogue |
| 1 | [#395](https://github.com/SeequentEvo/evo-python-sdk/pull/395) | Call any task by name |
| 2 | [#407](https://github.com/SeequentEvo/evo-python-sdk/pull/407) | Catch mistakes before sending |
| 3 | [#408](https://github.com/SeequentEvo/evo-python-sdk/pull/408) | SDK objects in, results you can open out |
| 4 | [#409](https://github.com/SeequentEvo/evo-python-sdk/pull/409) | Help in the editor, and reference pages |
| 5 | [#410](https://github.com/SeequentEvo/evo-python-sdk/pull/410) | Room for tasks that need special handling |
| 6 | [#411](https://github.com/SeequentEvo/evo-python-sdk/pull/411) | Job handles, and one path for everything |

---

# #395 · Call Any Task by Name

**What it adds:** `client.<topic>.<task>.run(...)`, built from the catalogue. `experimental-variogram` becomes `experimental_variogram`.

**Why:** no hand-written code per task.

**What to check:** nothing is fetched or sent until you call `run`; only the arguments you pass are sent, so the platform applies its own defaults.

---

# #407 · Catch Mistakes Before Sending

**What it adds:** required inputs are always checked. A full check of the whole request against the task's description is optional: `ComputeClient(context, deep_validation=True)`.

**Why:** a clear message in the notebook instead of a failed job.

**What to check:** are the messages clear? Should the full check be on by default?

---

# #408 · SDK Objects In, Results You Can Open Out

**What it adds:** pass objects and attributes as SDK objects. The engine turns them into the links and attribute paths the platform expects, and checks each object is a kind the task accepts. Results that are objects or attributes open with `.load()`.

**Why:** nobody builds links by hand.

**What to check:** for the same inputs, the engine builds the same request as the hand-written code. The tests compare the two; the one difference left, who fills in settings you leave out, is in the reviewers' guide. Objects the SDK has no class for open as downloaded objects.

---

# #409 · Help in the Editor

**What it adds:** a generated type-hints file, so editors complete task and argument names and underline mistakes, as in Demo 3, and one generated reference page per topic.

**Why:** the engine builds its methods while it runs, so editors can't see them otherwise.

**What to check:** 95% of this PR is generated. Review the two generators and their tests; skip the generated files.

---

# #410 · Room for Special Cases

**What it adds:** custom runners, for tasks with rules their description can't express. Kriging is the only one so far, and takes the same arguments as `KrigingParameters`.

Unknown fields now follow each task's own rule: rejected, checked, or passed on with a warning.

**What to check:** kriging behaves as it did before, and the runner leaves finding, checking and sending to the engine.

---

# #411 · Job Handles, and One Path for Everything

**What it adds:** `submit` returns a job you can check, cancel, or reopen later from its link. `tasks.run` now goes through the engine too.

**Why:** long jobs, and one code path to maintain.

**What to check:** the behaviour change for `tasks.run`. Hand-written runners now need their task in the catalogue. Cross-validation's runner ([#413](https://github.com/SeequentEvo/evo-python-sdk/pull/413)) is on `main`, but its task is hidden today.

---

# Reviewing a Stacked PR

- **Files changed** shows only that PR's layer.
- Each PR is two commits: the change, then "Update to MkDocs documentation" from the docs workflow. Review the first one.
- In #409, also skip the schema snapshot and `engine.pyi`; both are generated.
- The PRs merge in order, starting with #395.
- For more detail, read `05-pr-stack-and-review-guide.md` in the demo folder.

---

<!-- _class: dense -->

# Questions We Expect

- **A task is deployed before our next SDK release. Can I use it?** Yes, as long as it's discoverable: the engine reads the live catalogue.
- **Do I have to change my notebooks?** No. `tasks.run` keeps working, and already goes through the engine. Switch when you want the extras.
- **What if a rule can't be written in the schema?** The task gets a custom runner, as kriging has.
- **Couldn't the old parameter models catch these too?** Only by copying each task's rules by hand, for the 14 tasks that have models, and keeping the copies current. 12 of the 14 drop unknown arguments today.
- **Why is the full check optional?** The task checks the same rules anyway, once its job has started. Turning it on gives earlier, clearer errors at a small cost.
- **Why can't cross-validation use the engine?** It's marked as not discoverable, so it isn't in the catalogue.

---

# Who Reviews What

| PR | Reviewers |
| --- | --- |
| #395 · Call any task by name | |
| #407 · Catch mistakes before sending | |
| #408 · SDK objects in, results out | |
| #409 · Help in the editor | |
| #410 · Room for special cases | |
| #411 · Job handles, one path | |

Reviews done by: ____________

<!-- Fill this in together before anyone leaves. Pair someone who writes tasks with someone who knows the SDK on 408 and 410. -->

---

<!-- _class: dense -->

# Words We Used

| Word | What it means here |
| --- | --- |
| Catalogue | The list of tasks the platform publishes, each with its description |
| Description (schema) | What a task needs and returns, written as a JSON Schema |
| Engine | The SDK code that reads descriptions and runs any task |
| Hand-written runner | Per-task SDK code in `evo.compute.tasks`; 14 today |
| Custom runner | Code for one task's special rules that the engine calls instead of its generic path; kriging has one |
| Attribute path | How the platform points at an attribute inside an object |
| Type-hints file | `engine.pyi`, which lets editors see methods built while running |
| Job handle | What `submit` returns: check, cancel or reopen a job later |
| MCP | The protocol AI assistants use to call tools, such as Evo's |

---

<!-- _class: lead -->
<!-- _paginate: false -->

# Thank You

Questions and reviews on GitHub, #395 to #411

Demo material: `demo/generic-compute-engine/`
