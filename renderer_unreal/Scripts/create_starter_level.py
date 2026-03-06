"""
Create a starter Unreal level for AR Pool and wire the visualizer actor.

Creates/updates:
- /Game/ARPool/Maps/L_ARPoolProjection
- Places AARPoolVisualizerActor
- Assigns /Game/ARPool/MPC_ARPoolTheme
- Sets default maps in project settings
"""

import unreal

MAP_ROOT = "/Game/ARPool/Maps"
MAP_PATH = f"{MAP_ROOT}/L_ARPoolProjection"
MPC_PATH = "/Game/ARPool/MPC_ARPoolTheme"
ACTOR_CLASS_PATH = "/Script/ARPoolBridge.ARPoolVisualizerActor"


def ensure_folder(path: str) -> None:
    if not unreal.EditorAssetLibrary.does_directory_exist(path):
        unreal.EditorAssetLibrary.make_directory(path)


def load_actor_class():
    actor_cls = unreal.load_class(None, ACTOR_CLASS_PATH)
    if actor_cls is None:
        raise RuntimeError(f"Could not load actor class: {ACTOR_CLASS_PATH}")
    return actor_cls


def create_or_load_map(map_path: str) -> None:
    if unreal.EditorAssetLibrary.does_asset_exist(map_path):
        unreal.EditorLevelLibrary.load_level(map_path)
        unreal.log(f"Loaded existing map: {map_path}")
        return

    created = unreal.EditorLevelLibrary.new_level(map_path)
    if not created:
        raise RuntimeError(f"Failed to create new level: {map_path}")

    unreal.log(f"Created new map: {map_path}")


def clear_existing_visualizer(actor_class) -> None:
    for actor in unreal.EditorLevelLibrary.get_all_level_actors():
        if actor is None:
            continue
        if actor.get_class() == actor_class or actor.is_a(actor_class):
            unreal.EditorLevelLibrary.destroy_actor(actor)


def set_actor_property(actor, prop_names: list[str], value) -> bool:
    for name in prop_names:
        try:
            actor.set_editor_property(name, value)
            return True
        except Exception:
            continue
    return False


def place_visualizer(actor_class) -> None:
    actor = unreal.EditorLevelLibrary.spawn_actor_from_class(
        actor_class,
        unreal.Vector(0.0, 0.0, 0.0),
        unreal.Rotator(0.0, 0.0, 0.0),
    )
    if actor is None:
        raise RuntimeError("Failed to spawn AARPoolVisualizerActor")

    actor.set_actor_label("ARPoolVisualizer", mark_dirty=True)

    mpc = unreal.load_asset(MPC_PATH)
    if mpc is None:
        raise RuntimeError(f"Could not load MPC asset: {MPC_PATH}")

    ok = set_actor_property(actor, ["theme_parameter_collection", "ThemeParameterCollection"], mpc)
    if not ok:
        unreal.log_warning("Could not set ThemeParameterCollection via Python property assignment")

    # Keep these explicit so behavior is stable out-of-box.
    set_actor_property(actor, ["packet_timeout_seconds", "PacketTimeoutSeconds"], 0.5)
    set_actor_property(actor, ["max_trail_components", "MaxTrailComponents"], 16)

    unreal.log("Placed ARPoolVisualizerActor and assigned MPC_ARPoolTheme")


def save_level_and_project_settings(map_path: str) -> None:
    if not unreal.EditorLevelLibrary.save_current_level():
        raise RuntimeError("Failed to save current level")

    game_maps = None
    if hasattr(unreal.GameMapsSettings, "get_game_maps_settings"):
        game_maps = unreal.GameMapsSettings.get_game_maps_settings()

    if game_maps:
        try:
            map_asset_name = map_path.split("/")[-1]
            map_ref = f"{map_path}.{map_asset_name}"
            soft_path = unreal.SoftObjectPath(map_ref)

            game_maps.set_editor_property("editor_startup_map", soft_path)
            game_maps.set_editor_property("game_default_map", soft_path)
            game_maps.set_editor_property("server_default_map", soft_path)
            game_maps.save_config()
            unreal.log("Updated GameMapsSettings default maps")
        except Exception as exc:
            unreal.log_warning(f"Could not update GameMapsSettings via Python: {exc}")
    else:
        unreal.log_warning("Could not access GameMapsSettings from Python. Set default maps in Config/DefaultEngine.ini")

    unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
    unreal.log("Saved level and project settings")


def main():
    ensure_folder("/Game/ARPool")
    ensure_folder(MAP_ROOT)

    actor_class = load_actor_class()
    create_or_load_map(MAP_PATH)
    clear_existing_visualizer(actor_class)
    place_visualizer(actor_class)
    save_level_and_project_settings(MAP_PATH)

    unreal.log(f"Starter level setup complete: {MAP_PATH}")


if __name__ == "__main__":
    main()


