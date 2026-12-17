---
name: unreal-python
description: Use supported Unreal Editor Python capabilities through named project MCP operations.
---

# unreal-python

Follow the [native-first editor workflow](../unreal-editor/SKILL.md). Use Epic tools first. Use the extension actions below only when the native catalog lacks the requested capability.

Check an API against the selected 5.9 editor build and enabled plugins. Python bindings, reflected property names and optional extensions vary by installation. Report a missing binding or named action with the asset, operation and observed schema. Use the project's capture actions for visual evidence and attach the engine log from the same run.

Distinguish host tool Python from the Python embedded in the running editor. Discover the action and its complete schema, and verify the selected editor, project and engine version. Use only the bounded operations exposed by that service. Read the selected asset and its property types before writing. Save and reload through the bound service and recheck the object path, values and references. Report a missing API or action with the observed version and recovery.
