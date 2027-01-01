# Creator onboarding and agent interoperability

The maintainer repository is PlayableRelay. A creator's game has its own repository, design and release history. Start maintenance by reading the root AGENTS.md, this plan, the current branch diff and the actual test receipts. The design discussion can take place in the creator's language.

| Item | Deliverable | Evidence needed |
| --- | --- | --- |
| C01 | A versioned bootstrap Skill obtains the initial runtime from a pinned GitHub release, HTTPS mirror or verified offline ZIP on Windows without Git, Python or uv. | Download and extract a published artifact into a fresh directory, check its digest and run its plan. |
| C02 | Provision version control, native build tools, uv, tool Python, local Memory and a neutral UE 5.9 validation workspace. Guide the user through engine installation and resume in place. | Missing-engine receipt, successful build, PIE, Git/LFS and MCP receipts for the same project. |
| C03 | For implementation requests, describe assumptions or changed scope briefly and proceed. Design notes are optional. | Verify missing and revised notes, mid-task requests, progress under the same handle, handoff, and explicit pauses. |
| C04 | Native MCP, Windows shell and conversation-only clients use the same project and receipts. A conversation-only client can prepare the brief and hand work to an authorized executor. | Record real independent client and runner checks, with any UI-only limitations. Prefer inexpensive models and keep the project independent of model choice. |
| C05 | Ship English repository and project instructions and English Skill entrypoints. Distribute reusable Unreal workflows without donor-project identifiers, assets or private infrastructure. | Inspect every reusable Skill and helper, audit the packaged files and run the Skill validation and workflow regressions. |
| C06 | A GitHub checkout and a versioned release provide everything an authorized new agent needs to continue work. | Fresh checkout with Git LFS, successful Windows CI, downloadable verified release assets and a maintenance handoff on the default branch. |
| C07 | Remove the managed development environment from a conversation. Show recoverable space and the scope first, execute the approved plan and identify retained data. | Isolated removal tests, including edited assets and stale plans, followed by remote cleanup and WorkBuddy initialization. |

Environment setup ends with independent verification and a handoff of the project path and checks. C03 applies to a later request to develop a game. The human starts and playtests the game. The agent prepares the environment, implements the requested scope and records objective checks. Local memory works without a model API key. Cross-machine task synchronization requires a configured Memory Hub.
