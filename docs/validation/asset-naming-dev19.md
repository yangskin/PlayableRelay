# Asset naming and design traceability

On 2026-12-07, client 1.0.12 was tested with the dev19 Windows runtime and an independent Unreal Engine 5.9 project. The [project guide](../../seed/AGENTS.md) routes asset tasks to [the naming skill](../../skills/unreal-asset-naming/SKILL.md). The [design index](../../seed/Design/Assets.md) records what each asset supports, its source, usage and verification.

The defaults draw on [Epic's naming recommendations](https://dev.epicgames.com/documentation/unreal-engine/recommended-asset-naming-conventions-in-unreal-engine-projects) and [redirector guidance](https://dev.epicgames.com/documentation/en-us/unreal-engine/asset-redirectors-in-unreal-engine). Existing project conventions take precedence.

| Check | Observed result |
| --- | --- |
| `tests/asset_naming.py`, source and installed skill | Passed 30 asset classes, the five planned AssetCustoms paths, collision and invalid input checks. The checker only assesses proposed names. Live dependencies require project MCP queries. |
| `tests/reusable_skill_audit.py` | Matched 14 UE skills to the release ZIP. Scanned the creator guide, design index and skill files for project-specific terms. |
| `tests/project_navigation_upgrade.ps1` | Passed from dev16, dev17 and dev18. Stock guides gained the link, staged edits blocked updates and customized guides were preserved. Reapplying the upgrade produced no new commit. |
| Standalone init and `tests/ue59_project_capabilities.py` | Provision and independent verification both returned ready. Editor, project Memory and C++ navigation checks passed. |
| `tests/object_lookup.ps1` | Built a separate fixture via UEEditor MCP. A Chinese alias resolved to one instance, a shared alias returned two candidates, a missing query returned none and the selected instance path resolved. Git status was unchanged. |
| `tests/client_skills.py` and `tests/public_install.py --candidate` | Four archive layouts passed. Codex discovered the deployed skill. Claude Code discovered the onboarding skill. The WorkBuddy ZIP passed Windows planning, local payload integrity and resource checks at 2,972,822 bytes. Existing installer edits were preserved. |

WorkBuddy native import and marketplace approval for this version remain unverified. The tests did not move or rename existing project packages.
