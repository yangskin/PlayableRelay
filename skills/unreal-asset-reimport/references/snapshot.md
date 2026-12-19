## Capture a before/after snapshot

Select the saved map, asset packages and actor labels or full paths to inspect. `include_lights` records light actors and intensity. Optional `animation_samples` entries name an animation asset, bone and time in seconds. An unmatched actor or missing asset makes the snapshot fail.

```json
{"map":"/Game/Maps/Example","assets":["/Game/Art/SM_Example"],"actors":["ExampleActor"],"include_lights":true}
```

Read the schema for `project.snapshot_asset_state` on the project's UEEditor MCP. Send the selected `assets`, `map`, `actors`, and optional `animation_samples` or `include_lights`. To resolve a mesh to its saved level instances, send its package in `assets` with `find_mesh_instances=true`. The service allocates a new report for each call and returns its path. Compare the same saved assets and instances before and after reimport. For rendered appearance or playback, use the project's visual capture actions.

For saved JSON reports with matching identities run `compare-evidence` using the actual keys, for example `{"before":"Saved/before.json","after":"Saved/after.json","checks":[{"path":["slots",0,"material"]},{"path":["triangles"],"expected":2400}]}`. Omit expected for unchanged fields. Check stable identities before comparing array positions.
