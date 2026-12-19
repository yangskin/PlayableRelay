# Scoped recovery

Use `history` to find a version. Before `save`, verify manually tuned editor packages are on disk; after Save All, pass `-EditorSaved` when the editor remains open. Use `save -Files "<relative path>" -Message "<recognizable description>"`, or `-PathsFile` for a UTF-8 JSON array. Use `-PlayerTested` only when the player explicitly says they personally played that version; automated PIE is development validation. Restore with `restore -Revision "<commit>" -Files "<relative path>"`. To recover a single property in a shared asset, read it from a separate restored copy and apply only that property. Confirm scope before `-WholeProject`. Version commands require `-Project`.

When asked to save, before changing confirmed work, or after a coherent change, check that editor adjustments are saved to disk and save relevant files on the current personal mainline using a creator-friendly description. Create a branch when the creator explicitly requests parallel alternatives.
