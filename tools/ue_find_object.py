"""Look up a creator's name in the editor world. Reads actors without selecting or saving."""

import json
import os
from pathlib import Path
import unicodedata


def key(text):
    return unicodedata.normalize("NFKC", text).strip().casefold()


def alias_targets(query, entries):
    query = key(query)
    if not query:
        raise ValueError("An object name is required")
    return {
        (entry["map"], key(entry["label"]))
        for entry in entries if any(key(alias) == query for alias in entry["aliases"])
    }


def lookup(unreal, query, map_path):
    levels = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    if map_path and not levels.load_level(map_path):
        raise ValueError(f"Could not open the saved map {map_path}")
    editor = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem)
    world = editor.get_editor_world().get_path_name().split(".", 1)[0]
    project = Path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()))
    names_file = project / "Design" / "ObjectNames.json"
    entries = []
    if names_file.exists():
        names = json.loads(names_file.read_text("utf-8-sig"))
        if names.get("schema") != 1:
            raise ValueError(f"Unknown naming schema in {names_file}")
        entries = names["objects"]
    targets = alias_targets(query, entries)
    exact = key(query)
    matches = []
    subsystem = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    for actor in subsystem.get_all_level_actors():
        label = actor.get_actor_label()
        level = actor.get_level().get_outer().get_path_name().split(".", 1)[0]
        if (level, key(label)) not in targets and exact not in (key(label), key(actor.get_name()), key(actor.get_path_name())):
            continue
        meshes = set()
        materials = set()
        for component in actor.get_components_by_class(unreal.StaticMeshComponent):
            mesh = component.get_editor_property("static_mesh")
            if mesh:
                meshes.add(mesh.get_path_name())
            materials.update(m.get_path_name() for m in component.get_materials() if m)
        position = actor.get_actor_location()
        matches.append({
            "label": label, "level": level, "instance": actor.get_path_name(), "type": actor.get_class().get_name(),
            "folder": str(actor.get_folder_path()), "positionCm": [position.x, position.y, position.z],
            "meshes": sorted(meshes), "materials": sorted(materials),
        })
    matches.sort(key=lambda record: record["instance"])
    status = "ambiguous" if len(matches) > 1 else "found" if matches else "missing"
    return {"schema": 1, "query": query, "map": world, "status": status, "matches": matches}


if __name__ == "__main__":
    import unreal

    request_file = Path(os.environ["PLAYABLERELAY_OBJECT_QUERY"])
    request = json.loads(request_file.read_text("utf-8-sig"))
    result = lookup(unreal, request["name"], request.get("map"))
    request_file.with_name("result.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    unreal.log("PLAYABLERELAY_OBJECT_LOOKUP_OK")
