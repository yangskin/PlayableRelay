---
name: unreal-visual-review
description: Compare Unreal viewport or PIE captures with an approved design, and associate visible defects with the corresponding frames and logs.
---

# Review an Unreal capture

For an implementation against an approved UI reference, follow [UI assembly](../unreal-ui-assembly/SKILL.md) and its [reference loop](../unreal-ui-assembly/references/reference-loop.md) through recapture. A comparison-only request does not authorize edits.

Follow the [native-first editor workflow](../unreal-editor/SKILL.md). Use Epic tools first. Use the extension actions below only when the native catalog lacks the requested capability.

Identify the approved reference, intended change and acceptance criterion. Record the map, camera, viewport size, aspect ratio, exposure, input, simulation time and project revision. For UMG, check the owning widget, anchors, DPI scale, text overflow, focus and input method.

Discover `project.capture_editor_viewport` or `project.capture_gameplay` on the project's UEEditor MCP. Read the schema, run the appropriate capture, and open the original PNG or decode the video. Align equivalent views and events before comparing position, scale, clipping, contrast or motion. Retain the original frames; store annotated crops separately. Use timestamps and log events to distinguish a gameplay fault from a camera or timing difference.

For a 3D import, compare the source preview, asset thumbnail and an instance in the saved map as separate observations. Discover the relevant thumbnail action before requesting it. If custom thumbnail authoring is unavailable, report that gap. For art direction, record the selected reference and intended dimensions before generating or replacing an asset. Record each observed difference, its evidence and the remaining visual decision in project Memory.
