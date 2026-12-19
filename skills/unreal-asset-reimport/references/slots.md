## Explicit imported-slot mapping after reimport

A reimport can preserve old slot labels while changing their `imported_material_slot_name` order. Before reimport, save the project and snapshot the asset and every affected component's overrides. Inspect the incoming FBX in an isolated project and obtain the creator's explicit mapping from each incoming imported slot name to its intended existing material and component override. Do not infer semantic equivalence from array order or old slot labels.

Call `project.reimport_static_mesh` with the source FBX, existing mesh package, saved map, and full instance paths from the snapshot. If slot names changed, supply `slot_mapping` from each incoming name to its previous name. Read the returned reference, collision, material and transform checks. Keep the operation log and take a new snapshot of the same saved scene.

In an open editor, the live operation copies geometry onto the selected mesh and saves it. Unreal can mark a referencing Blueprint or map as modified during the update. Inspect the package names in `additionalDirtyPackages` before deciding whether to save other editor changes. Live snapshots include the current `dirty_packages` list.

For rigged assets, use `project.import_skeletal_mesh` to create a mesh and skeleton. Use `project.import_animation` for a new sequence or `project.reimport_animation` for an existing sequence. Send the expected skeleton, mesh, bone and sample time in seconds. Check the pose, duration and references after the import. The operations run in the saved project and report a busy editor session when the project is open. Save creator edits before requesting a safe close through the bound MCP.
