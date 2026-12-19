# Layout, input and shared components

## Reuse and safe cleanup

Inspect the project's component index, existing WBP tree, styles and input prompts. Record reusable roles, package paths, exposed parameters, supported states and consumers in the existing asset index. Reuse the same button and input prompt across pages. Express variants through style and instance data. Check the effect on all consumers before changing shared defaults. Use CommonUI conventions when the project already uses them.

For legacy cleanup inspect references in C++, Blueprint events, MVVM, animations, navigation, named slots and dynamic creation. Remove an in-scope element only when it has no live dependencies, no reachable production state displays it and the change preserves behavior. Hidden or unbound alone is insufficient. Preserve unrelated overrides.

## Layout and text

- Derive logical units from the approved design viewport and the project's DPI curve. Give each dimension one owner. Use rows, columns, overlays and grids for flow. Reserve Canvas for deliberate anchoring. Avoid compensating offsets, nested free positioning and runtime rewrites of slot values.
- Define content margins, safe areas, min/max sizes, stretch behavior and clipping. Check the smallest supported size, target resolution and alternate aspect ratios. Keep text inside the legible region. Test the longest supported locale and large dynamic values. Wrap prose, reserve space for critical values and use ellipsis only with an accessible way to read the full text. Keep strings in the project's localization system.
- Reuse supplied slices and record source, intended brush, texture package and each use. Preserve logical size on high-resolution replacements, including runtime brush changes. Recheck after streaming settles. Inspect transparency and halos over actual light and dark backgrounds at fractional scale. Inspect fixed borders for nine-slice brushes.

## Input and focus

Use the same semantic action for keyboard, mouse and controller. Reuse current mappings and prompt data. Test initial and restored focus, navigation around disabled entries, confirm/cancel, modal isolation, scrolling and closing. Passive HUDs should not steal focus or block world clicks. Exercise press, drag, release and endpoints for sliders. Verify real controller input separately from icon changes or keyboard tests. Record untested devices explicitly.

## Verify texture replacements

For a set of replacements, run `python -B .agents/skills/unreal-ui-assembly/scripts/verify_textures.py textures.json observed.json` outside UE. File paths resolve relative to their JSON. Replace the digest with the approved PNG's SHA-256. Use matching keys for all textures and uses.

```json
{"Arrow":{"png":"Arrow.png","pixels":[64,32],"sha256":"<digest>","texture":"/Game/UI/T_Arrow","uses":{"Menu/Idle":{"target":[32,16]}}}}
```

```json
{"Arrow":{"texture":"/Game/UI/T_Arrow","first":[32,16],"loaded":[64,32],"uses":{"Menu/Idle":{"layout":[32,16],"render":[32,16],"evidence":"Menu.png"}}}}
```

Use pixel dimensions for first and stable texture reads. Measure layout and visible render in design units. For clipping measure the full extent. For nine-slice or tile compare a fixed patch using `sample` for its source dimensions. Record `mode` and `reason` for clip, nine-slice, tile or intentional stretching. Leave unverified measurements absent. Exit 0 means measured checks passed, 1 requires correction, 2 means evidence is incomplete. This check does not evaluate color, halos or behavior.
