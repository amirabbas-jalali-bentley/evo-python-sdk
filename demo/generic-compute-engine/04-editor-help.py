# pyright: basic
"""Demo 3: help in the editor.

Open this file in VS Code with the evo-sdk interpreter selected. Nothing here needs to run.
Everything the editor shows comes from engine.pyi, the type-hints file the SDK generates from
its copy of the task catalogue. The comment on the first line turns on the editor's type
checks for this file only.
"""

from evo.common import IContext
from evo.compute import ComputeClient
from evo.objects import ObjectReference
from evo.objects.typed import PointSet, Variogram


async def what_the_editor_knows(context: IContext, comps: PointSet) -> None:
    client = ComputeClient(context)
    target = ObjectReference.new(context.get_environment(), object_path="engine-demo/cu-pct.json")

    # 1. Delete "experimental_variogram" below and type a dot after "geostatistics":
    #    the editor lists the topic's tasks.
    # 2. Hover over "run" to read what the task does.
    # 3. Inside any of the dictionaries, press Ctrl+Space to see which keys can go there.
    result = await client.geostatistics.experimental_variogram.run(
        source={"object": comps, "attribute": comps.attributes["Cu_pct"]},
        directions=[{"type": "omnidirectional", "method": {"type": "uniform", "max_distance": 300.0, "n_lags": 15}}],
        target={"reference": target},
        preview=True,
    )

    # 4. Hover over "experimental_variogram": the result says what it holds, and load() opens it.
    print(result.experimental_variogram.name)
    await result.experimental_variogram.load()


# Mistakes the editor underlines as you type. Hover over the red line to read why.


async def leave_out_directions(client: ComputeClient, comps: PointSet, target: ObjectReference) -> None:
    await client.geostatistics.experimental_variogram.run(
        source={"object": comps, "attribute": comps.attributes["Cu_pct"]},
        target={"reference": target},
    )


async def misspell_max_distance(client: ComputeClient, comps: PointSet, target: ObjectReference) -> None:
    # A direction can take three shapes, so the editor says none of them fit rather than
    # naming the key. The engine's message at run time names it.
    await client.geostatistics.experimental_variogram.run(
        source={"object": comps, "attribute": comps.attributes["Cu_pct"]},
        directions=[{"type": "omnidirectional", "method": {"type": "uniform", "max_distnace": 300.0}}],
        target={"reference": target},
    )


async def misspell_overwrite(client: ComputeClient, comps: PointSet, target: ObjectReference) -> None:
    await client.geostatistics.experimental_variogram.run(
        source={"object": comps, "attribute": comps.attributes["Cu_pct"]},
        directions=[{"type": "omnidirectional", "method": {"type": "uniform", "max_distance": 300.0}}],
        target={"reference": target, "overwrit": True},
    )


# These two look fine to the editor: a type can't say "at least 0", or "a pointset, not a
# variogram". The engine catches both when the code runs, as Demo 2 showed.


async def use_a_negative_distance(client: ComputeClient, comps: PointSet, target: ObjectReference) -> None:
    await client.geostatistics.experimental_variogram.run(
        source={"object": comps, "attribute": comps.attributes["Cu_pct"]},
        directions=[{"type": "omnidirectional", "method": {"type": "uniform", "max_distance": -300.0}}],
        target={"reference": target},
    )


async def pass_the_variogram_as_the_samples(
    client: ComputeClient, variogram: Variogram, target: ObjectReference
) -> None:
    await client.geostatistics.experimental_variogram.run(
        source={"object": variogram, "attribute": "Cu_pct"},
        directions=[{"type": "omnidirectional", "method": {"type": "uniform", "max_distance": 300.0}}],
        target={"reference": target},
    )
