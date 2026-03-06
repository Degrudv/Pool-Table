"""
Run this script inside Unreal Editor Python console to bootstrap ARPool content.
Creates:
- /Game/ARPool/MPC_ARPoolTheme
- /Game/ARPool/Materials/M_ThemeMaster
- /Game/ARPool/Materials/MI_Theme_* (8 instances)
"""

import unreal

ASSET_ROOT = "/Game/ARPool"
MATERIALS_ROOT = f"{ASSET_ROOT}/Materials"
MPC_PATH = f"{ASSET_ROOT}/MPC_ARPoolTheme"
MASTER_MAT_PATH = f"{MATERIALS_ROOT}/M_ThemeMaster"

THEMES = [
    ("water", 0.0),
    ("neon_grid", 1.0),
    ("galaxy", 2.0),
    ("lava", 3.0),
    ("cyberpunk", 4.0),
    ("blueprint", 5.0),
    ("ice", 6.0),
    ("classic_felt", 7.0),
]

SCALAR_PARAMS = [
    ("ThemeId", 0.0),
    ("ProfileQuality", 1.0),
    ("BallCount", 0.0),
    ("CueDetected", 0.0),
    ("CueConfidence", 0.0),
    ("PacketAgeSec", 0.0),
    ("FirstCollisionValid", 0.0),
]

VECTOR_PARAMS = [
    ("TableSize", (1920.0, 1080.0, 1.0 / 1920.0, 1.0 / 1080.0)),
    ("CueLine", (0.0, 0.0, 0.0, 0.0)),
    ("CueTip", (0.0, 0.0, 0.0, 0.0)),
    ("PredSeg1", (0.0, 0.0, 0.0, 0.0)),
    ("PredSeg2", (0.0, 0.0, 0.0, 0.0)),
    ("PredSeg3", (0.0, 0.0, 0.0, 0.0)),
    ("FirstCollision", (0.0, 0.0, 0.0, 0.0)),
    ("Ball01", (0.0, 0.0, 0.0, 0.0)),
    ("Ball02", (0.0, 0.0, 0.0, 0.0)),
    ("Ball03", (0.0, 0.0, 0.0, 0.0)),
    ("Ball04", (0.0, 0.0, 0.0, 0.0)),
    ("Ball05", (0.0, 0.0, 0.0, 0.0)),
    ("Ball06", (0.0, 0.0, 0.0, 0.0)),
    ("Ball07", (0.0, 0.0, 0.0, 0.0)),
    ("Ball08", (0.0, 0.0, 0.0, 0.0)),
]


def ensure_folder(path: str) -> None:
    if not unreal.EditorAssetLibrary.does_directory_exist(path):
        unreal.EditorAssetLibrary.make_directory(path)


def _scalar(name: str, default_value: float) -> unreal.CollectionScalarParameter:
    p = unreal.CollectionScalarParameter()
    p.set_editor_property("parameter_name", name)
    p.set_editor_property("default_value", float(default_value))
    return p


def _vector(name: str, value: tuple[float, float, float, float]) -> unreal.CollectionVectorParameter:
    p = unreal.CollectionVectorParameter()
    p.set_editor_property("parameter_name", name)
    p.set_editor_property("default_value", unreal.LinearColor(*value))
    return p


def _upsert_collection_params(collection) -> None:
    existing_scalars = {
        str(p.get_editor_property("parameter_name")): p
        for p in collection.get_editor_property("scalar_parameters")
    }
    existing_vectors = {
        str(p.get_editor_property("parameter_name")): p
        for p in collection.get_editor_property("vector_parameters")
    }

    scalar_params = []
    for name, default in SCALAR_PARAMS:
        p = existing_scalars.get(name)
        if p is None:
            p = _scalar(name, default)
        else:
            p.set_editor_property("default_value", float(default))
        scalar_params.append(p)

    vector_params = []
    for name, vec in VECTOR_PARAMS:
        p = existing_vectors.get(name)
        if p is None:
            p = _vector(name, vec)
        else:
            p.set_editor_property("default_value", unreal.LinearColor(*vec))
        vector_params.append(p)

    collection.set_editor_property("scalar_parameters", scalar_params)
    collection.set_editor_property("vector_parameters", vector_params)


def create_parameter_collection(path: str):
    factory = unreal.MaterialParameterCollectionFactoryNew()
    asset_tools = unreal.AssetToolsHelpers.get_asset_tools()

    if unreal.EditorAssetLibrary.does_asset_exist(path):
        collection = unreal.load_asset(path)
    else:
        collection = asset_tools.create_asset(
            asset_name="MPC_ARPoolTheme",
            package_path=ASSET_ROOT,
            asset_class=unreal.MaterialParameterCollection,
            factory=factory,
        )

    _upsert_collection_params(collection)
    unreal.EditorAssetLibrary.save_asset(path)
    return collection


def create_master_material(path: str):
    if unreal.EditorAssetLibrary.does_asset_exist(path):
        return unreal.load_asset(path)

    factory = unreal.MaterialFactoryNew()
    asset_tools = unreal.AssetToolsHelpers.get_asset_tools()
    mat = asset_tools.create_asset(
        asset_name="M_ThemeMaster",
        package_path=MATERIALS_ROOT,
        asset_class=unreal.Material,
        factory=factory,
    )

    mat.set_editor_property("two_sided", True)
    mat.set_editor_property("use_material_attributes", False)
    unreal.EditorAssetLibrary.save_asset(path)
    return mat


def create_theme_instances(master_mat):
    asset_tools = unreal.AssetToolsHelpers.get_asset_tools()
    for theme_name, theme_id in THEMES:
        inst_name = f"MI_Theme_{theme_name}"
        inst_path = f"{MATERIALS_ROOT}/{inst_name}"

        if unreal.EditorAssetLibrary.does_asset_exist(inst_path):
            inst = unreal.load_asset(inst_path)
        else:
            factory = unreal.MaterialInstanceConstantFactoryNew()
            inst = asset_tools.create_asset(
                asset_name=inst_name,
                package_path=MATERIALS_ROOT,
                asset_class=unreal.MaterialInstanceConstant,
                factory=factory,
            )

        inst.set_editor_property("parent", master_mat)
        unreal.MaterialEditingLibrary.set_material_instance_scalar_parameter_value(inst, "ThemeId", theme_id)
        unreal.EditorAssetLibrary.save_asset(inst_path)


def main():
    ensure_folder(ASSET_ROOT)
    ensure_folder(MATERIALS_ROOT)

    mpc = create_parameter_collection(MPC_PATH)
    master = create_master_material(MASTER_MAT_PATH)
    create_theme_instances(master)

    unreal.log(f"ARPool setup complete. MPC: {mpc.get_path_name()}")
    unreal.log(f"ARPool setup complete. Master Material: {master.get_path_name()}")
    unreal.log("Created 8 theme material instances under /Game/ARPool/Materials")


if __name__ == "__main__":
    main()
