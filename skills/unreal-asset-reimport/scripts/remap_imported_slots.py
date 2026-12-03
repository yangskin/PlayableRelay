"""Explicitly remap an isolated static mesh and one component after reimport.

Call restore_static_mesh_materials_by_imported_slot(mesh, component, mapping) in UE Editor Python. mapping maps every
imported slot name to (mesh_material, component_override_or_None). Supply only
values captured/approved by the creator; unknown or duplicate names fail before
any assignment. Snapshot and check every other component separately.
"""
def restore_static_mesh_materials_by_imported_slot(mesh, component, mapping):
    slots = list(mesh.get_editor_property('static_materials'))
    names = [str(s.get_editor_property('imported_material_slot_name')) for s in slots]
    if len(names) != len(set(names)) or set(names) != set(mapping):
        raise ValueError('Imported material slots differ or contain duplicates: incoming=%r expected=%r. Restore the pre-reimport asset, inspect source slots, and supply an explicit one-to-one mapping before retrying.' % (names, sorted(mapping)))
    if component.get_editor_property('static_mesh') != mesh:
        raise ValueError('Component does not reference the selected mesh; restore and choose the intended component.')
    for name in names:
        value = mapping[name]
        if len(value) != 2 or value[0] is None:
            raise ValueError('Each slot requires (mesh material, component override or None); no changes were made.')
    for index, name in enumerate(names):
        material, override = mapping[name]
        mesh.set_material(index, material)
        component.set_material(index, override)
    return names
