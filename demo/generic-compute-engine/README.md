# Generic Compute Engine: Team Session and Review Guide

Material for the team session on the generic compute engine in `evo-compute`, and a guide for reviewing the PRs that add it. The session is for task authors, notebook users, testers and product: the slides keep to plain language, and the handouts carry the detail.

This branch, `demo/compute-generic-engine`, sits on top of the last PR in the stack (`add-compute-job-handles`, #411), so everything shown in the session runs from this checkout.

## What's Here

| File | What it is | Used for |
| --- | --- | --- |
| [00-slides.md](./00-slides.md) | The slides, written for [Marp](https://marp.app/) | Presented throughout |
| [01-concept-overview.md](./01-concept-overview.md) | The problem and the idea in plain terms, moving a notebook, custom runners, notes for task authors, and a glossary | Handout |
| [02-simulation-before-and-after.ipynb](./02-simulation-before-and-after.ipynb) | `4-simulation` run with today's code, then through the engine, with the results compared | Demo 1 |
| [03-experimental-variogram-demo.ipynb](./03-experimental-variogram-demo.ipynb) | A task with no SDK code, run end to end | Demo 2 |
| [04-editor-help.py](./04-editor-help.py) | Completion, hover help and mistakes underlined in VS Code; nothing in it runs | Demo 3 |
| [05-pr-stack-and-review-guide.md](./05-pr-stack-and-review-guide.md) | Each PR in detail: why, how, and what to check, with a sketch of a new custom runner | Handout for reviewers |
| [images/](./images/) | The diagrams used by the slides and the overview | |

## Session Plan (90 Minutes)

| Time | Part | On screen |
| --- | --- | --- |
| 0:00 | The problem, the idea, and what changes for you (10 min) | Slides 1–7 |
| 0:10 | Demo 1: an existing notebook, moved to the engine (13 min) | Slides 8–11 and [02-simulation-before-and-after.ipynb](./02-simulation-before-and-after.ipynb) |
| 0:23 | Demo 2: a task nobody wrote SDK code for (13 min) | Slides 12–14 and [03-experimental-variogram-demo.ipynb](./03-experimental-variogram-demo.ipynb) |
| 0:36 | Demo 3: help in the editor (6 min) | Slides 15–18 and [04-editor-help.py](./04-editor-help.py) in VS Code |
| 0:42 | For task authors (5 min) | Slides 19–20 |
| 0:47 | For testers and product, and what's next (6 min) | Slides 21–23 |
| 0:53 | How it works, custom runners, and the six PRs (25 min) | Slides 24–36 |
| 1:18 | Questions, and who reviews what (12 min) | Slides 37–40 |

## Before the Session

1. From the repository root, sync the workspace and check the `evo-compute` tests pass:

   ```bash
   uv sync --all-packages --all-groups
   uv run --package evo-compute --group test pytest packages/evo-compute/tests -q
   ```

2. Copy `.env.example` to `.env` in this folder and fill in your application's `client_id` and `redirect_url`. If you don't have an application registered, ask the team for the settings of the shared one. Put a copy of the same `.env` in [code-samples/compute-tasks/geostatistics/](../../code-samples/compute-tasks/geostatistics/), whose notebooks read their own. The `.env` files and the `notebook-data/` login caches are git-ignored.
3. In the Evo workspace you will demo from, run these sample notebooks once, in order:
   - [1-populate-workspace.ipynb](../../code-samples/compute-tasks/geostatistics/1-populate-workspace.ipynb) creates the `WP comps` pointset, the `Cu_pct Variogram Model` and the block model.
   - [2-declustering.ipynb](../../code-samples/compute-tasks/geostatistics/2-declustering.ipynb) adds the `IDW declus` weights to `WP comps`.
   - [4-simulation.ipynb](../../code-samples/compute-tasks/geostatistics/4-simulation.ipynb) creates the `Cu_pct NScore Variogram` and the `WP Early Diorite Cu_pct Simulation Grid`. Demo 1 only needs those two, so you can stop after the cell that creates the grid.
4. Run both demo notebooks once, from start to finish, either in JupyterLab:

   ```bash
   uv run jupyter lab demo/generic-compute-engine/
   ```

   or in VS Code, with the `.venv` kernel selected before you run any cell. If you switch kernels after running cells, close and reopen the notebook, or the sign-in widget may not load.

   After signing in, choose the instance and the workspace in the widget before running the next cell. Each notebook has its own widget, and each remembers its choice for next time.

   - Demo 1 submits two simulations of 10 realisations each, and each one replaces the summaries on the simulation grid. Note how long they take, and check the comparison shows the two runs agree.
   - Demo 2 writes, or overwrites, two experimental variogram objects under `engine-demo/` in the workspace.
5. For Demo 3, open [04-editor-help.py](./04-editor-help.py) in VS Code with the repository's `.venv` as the interpreter. The Python extension's language server, Pylance, needs no settings: the file's first line, `# pyright: basic`, turns on its type checks for that file. Once the editor has finished reading the SDK, it shows three red underlines, in `leave_out_directions`, `misspell_max_distance` and `misspell_overwrite`. Right after the window opens it can briefly report `"ComputeClient" is unknown import symbol`; that clears by itself, so open the file a minute before you need it.
6. Shortly before the session, sign in to both notebooks again and run Demo 1 up to the cell that loads the objects, so nobody waits for a login.

## Presenting the Slides

[00-slides.md](./00-slides.md) is a Marp deck. With the Marp extension for VS Code (`marp-team.marp-vscode`) installed, open the file and use **Open Preview to the Side** to see the slides.

To present full screen, export the deck to HTML (**Marp: Export Slide Deck…** in the command palette, or the command below), open the file in a browser, and press `f` for full screen. Press `p` for presenter view, which shows the speaker notes, and `o` for an overview of every slide.

```bash
npx @marp-team/marp-cli demo/generic-compute-engine/00-slides.md -o demo/generic-compute-engine/00-slides.html
```

Add `--pdf --allow-local-files` instead to get a PDF to share afterwards. Exported files are git-ignored.

## PR Stack in Review Order

Each open PR targets the branch below it, so its GitHub diff shows only that layer.

| Order | PR | Branch | What it adds |
| --- | --- | --- | --- |
| Foundation (merged) | [#387](https://github.com/SeequentEvo/evo-python-sdk/pull/387) | `add-compute-task-discovery-client` | `DiscoveryClient`: paginated catalogue fetch, TTL cache, one fetch for concurrent callers |
| 1 | [#395](https://github.com/SeequentEvo/evo-python-sdk/pull/395) | `add-generic-compute-engine` | `ComputeClient`: `client.<topic>.<task>.run(...)` and `arun(...)` |
| 2 | [#407](https://github.com/SeequentEvo/evo-python-sdk/pull/407) | `validate-compute-task-parameters` | `ParameterValidationError`, required-field checks, opt-in Draft 2020-12 validation |
| 3 | [#408](https://github.com/SeequentEvo/evo-python-sdk/pull/408) | `resolve-compute-references-and-outputs` | `ReferenceResolver` for inputs, `TaskResult` / `ResultNode` for outputs |
| 4 | [#409](https://github.com/SeequentEvo/evo-python-sdk/pull/409) | `add-compute-engine-type-stubs` | Generated `engine.pyi` and per-topic task reference pages |
| 5 | [#410](https://github.com/SeequentEvo/evo-python-sdk/pull/410) | `add-custom-compute-task-runners` | Custom runners in `evo.compute.overrides` (`KrigingOverride`) and `additionalProperties` handling |
| 6 | [#411](https://github.com/SeequentEvo/evo-python-sdk/pull/411) | `add-compute-job-handles` | `TaskJob` (`submit`, `from_url`), shared discovery cache, `tasks.run` on the engine |
