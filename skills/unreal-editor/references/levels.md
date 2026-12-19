## Start with an empty level

Keep a new workspace empty until the creator requests content. A blank PIE viewport is expected. Never add a floor, sky, lights, player start, controller, HUD, input bindings or gameplay just to demonstrate readiness. Do not clear an existing level to make it match a new workspace.

When asked for a level, respect the requested UE **File > New Level** preset or build only the requested content in a new map. Verify the actual presets available in the installed engine. Search for the intended result and inspect the live schema first. A bare `CreateLevel` creates an empty level, with optional World Partition. It cannot select a populated template. If no native tool can apply the selected preset, report the missing capability and identify the preset in the New Level dialog for the creator. Preserve existing maps and unsaved edits. Change the startup or game default only when requested. Reopen and verify the saved result.
