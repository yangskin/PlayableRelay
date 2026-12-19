# Explicit packaging and release tasks only

For a requested standalone Windows playtest, use a committed game revision and record the ZIP digest, version and actual execution. Provide launch steps and controls. Attribute voluntary player feedback to the version played.

For PlayableRelay distribution, select only the checks relevant to the requested artifacts.

Before release maintenance, fetch origin and compare the selected worktree with origin/main. Integrate outstanding changes on the latest main, give new artifacts their own versions, and rerun local acceptance on those exact bytes. Read back the remote main SHA after an authorized push.

- Retrieve Git LFS maps before building the runtime with `uv run --locked python tools/package.py`. For environment changes run `tests/environment.ps1` against the candidate ZIP and check the local archives and C++ probe. For deployment or version changes use `tests/history.ps1` and relevant package regressions. Use `tests/acceptance.ps1` for engine integration.
- For WorkBuddy, Claude, Codex and ChatGPT, build the [client imports](../../clients/README.md) from the exact released init ZIP. Run `tests/client_skills.py` against the resulting archives. Record native skill discovery, Windows execution and hosted UI acceptance separately.
- First-install delivery is `dist/skills/playablerelay-init-<version>.zip`. Test the extracted standalone Skill outside the repository, including startup without system uv/Python, silent installation of missing dependencies, and Git/LFS push and reclone from a local private Gitea repository. System components use standard Windows authorization.
- Remote acceptance uses the [operations Skill](../../skills/playablerelay-remote-deploy/SKILL.md) and [deployment SOP](../../skills/playablerelay-remote-deploy/references/deployment-sop.md). Record every real remote failure and retest in the [incident ledger](../../skills/playablerelay-remote-deploy/references/remote-incidents.md). `uv run --locked python tools/package_remote_skill.py` packages the matching initialization ZIP, SOP and acceptance scripts.
- For an operations-only follow-up to a published initialization release, run `uv run --locked python tools/package_remote_skill.py --field-revision N` at the follow-up commit. Check the embedded initialization ZIP against the published SHA-256 and publish the distinctly named field ZIP and its checksum together.
- For naming or lookup changes run `tests/object_lookup.ps1 -Archive <candidate ZIP>` in an independent UE project, checking Chinese aliases, multiple candidates, missing objects, instance paths and project file state.
- Run `tests/handoff.ps1 -Archive <candidate ZIP>` for concurrency and cross-clone continuation; add `-TunedFixture <Restored Game from acceptance.ps1> -EngineRoot <UE directory>` to recheck manual values in two new clones.
