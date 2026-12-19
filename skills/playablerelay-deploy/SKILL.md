---
name: playablerelay-deploy
description: Inspect, attach, repair or upgrade an existing Windows Unreal project.
---

# Project deployment and continuation

Use the matching release's `relay.cmd` and the exact project file. Check ownership before changes. Follow installed AGENTS.md for Memory and live UE work. For new projects use the pinned initialization Skill.

1. For environment-only setup run `agent-setup -PlanOnly`, then `agent-setup`. It starts without system Python or uv. Check local Gitea and actual Win64 compile, link and run results. Resume after `RESTART_REQUIRED`. Guide installation of UE 5.9 if needed and resume with `-EngineRoot`.
2. For an existing project, `inspect -Project "<project>"` lists rules, plugins, assets, ownership and the attach plan. After checking the selected project, run `attach`. Preserve existing root rules, default level and customized capabilities.
3. Diagnose with `doctor -Project "<project>"`. Use `install-toolchain` for missing tools with Windows authorization. Report build, PIE and visual evidence separately. Keep packaging opt-in.
4. Use the installed project sync skill for history and recovery. On older projects use `history`, then `restore -Revision "<commit>" -Files "<relative path>"` with `-Project`. Recover individual values from a separate copy. Confirm whole-project recovery first.
5. Use `plan-update -Project "<project>"` in the new package, then `update`, optionally with `-Capability deploy-skill` or `-Capability offline-tools`. Resume interrupted operations with the same command. Use `rollback` restores the previous tool set. See the release's `docs/offline.md` for interpreter and package verification.

Managed MCP runtime upgrades use the candidate package's `plan-mcp-runtime`, `update-mcp-runtime` and `rollback-mcp-runtime`, each with `-Project "<project.uproject>"`. Review the plan and preserve custom or third-party lock conflicts. After updating or rolling back, reconnect that project's UEEditorMCP stdio session and check schema in the new server process without closing other projects or editors.

Check the updated client, project binding and any preserved conflicts. See the matching release's `docs/project-api.md` for exact arguments.
