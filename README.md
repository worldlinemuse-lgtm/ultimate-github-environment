# AI ToolLab R2 — repository-native integration candidate

R2 responds to TOOLLAB-INTAKE-1 using the exact saved R1 candidate (archive SHA-256 47cdee7cff8771f3de4e75bbde6ad455d27eae4b189db3fbe6446a4a054d4db3). R1 remains unchanged. User supplied the independent reviewer verdict; the tests in evidence/ are this candidate's own engineering validation.

## What changed

- 25 built-in native tools plus live-discovered, file-defined expansions. Three stable agent functions discover, describe and invoke them.
- Git working-tree checkpoint, safe fetch/fast-forward, automatic merge of disjoint diverging file paths, non-force push to configured GitHub origin. Tested against two real clones and a local bare Git remote. GitHub credentials are supplied by existing Git credential/SSH setup, never in an expansion or API key entry.
- Append-only coordination room files: each participant creates a unique immutable-by-convention message, commits it, syncs it, and another clone reads it. The author is a display claim, not a cryptographic identity.
- Valid expansion manifests committed under expansions/<id>/tool.json are automatically discovered on participating runtimes, without editing Python or manually registering the tool. Current expansion recipes compose known typed operations, not arbitrary remote native code.
- Bidirectional Godot link: runtime and editor can request AI assistance, send observations, receive queued commands, and acknowledge real results. The editor plugin changes permitted properties via undo/redo and supports scene save; the scene runtime supports snapshot and property edits.
- Per-category synchronization: long Godot operations no longer block read-only project discovery, room reads, or bridge polling. Godot project operations still serialize with each other; native project code is not isolated from the OS.
- Reported filename bypasses fixed with conservative normalized sensitive-name rules, Git status redacts excluded filenames, export requires a new isolated output directory, child process output drains into capped memory tails rather than unbounded temporary files.
- GitHub Pages workflow and public metadata projection. Debian Python/Git container + Dev Container starter, without automatically downloading a mismatched Godot engine.

## Quick start

Requirements: Python 3.9+ and an installed Godot 4.x editor executable for native Godot tools. Extract the archive. No installation overwrites R1 or stock PowerShell Ultra.

Windows:

```powershell
.\Start-Lab.ps1
# Use a trusted project and optionally the existing Ultra module:
.\Start-Lab.ps1 -Workspace "C:\Projects\MyGodotProject" -Godot "C:\Tools\Godot.exe" -Ultra "C:\Projects\PowerShell-Ultra"
```

Linux:

```sh
./start-lab.sh
./start-lab.sh --workspace /path/to/trusted-project --godot /path/to/godot
```

Open http://127.0.0.1:8765/ on the same computer. The included demo remains the default. Select a free-tier provider, model ID and API key, or Local LM Studio/Ollama (server started separately). No vault/password prompt. API credentials remain in browser session memory. Cloud use and pricing depend on your actual account; no paid fallback is automatic. No real cloud API inference was exercised during R2 validation.

### Native Godot editor control

1. Copy the included godot-addon/addons/ai_toollab directory into your trusted Godot project's addons folder.
2. In the Godot editor, enable AI ToolLab Native Link in Project Settings → Plugins. This is a runtime installation setting, not a per-command approval gate.
3. Start ToolLab with that project as its workspace.
4. Open a scene. The ToolLab dock can send a question to the AI. In ToolLab's browser, connect a model and enable **Handle Godot AI requests** for that session. This starts automatic provider calls for inbound requests; it is off initially to avoid unintended usage of free quota.
5. Ask the AI to discover godot.live_clients, snapshot the scene, set supported properties, inspect actual godot.events receipts, and save edits if intended.

The default editor link port is 8765, configurable via project setting ai_toollab/port. Only local loopback is supported. The plugin has no arbitrary script-evaluation endpoint. The supported properties are position, rotation, rotation_degrees, scale, visible and text, with type checks. Node paths are relative to the edited scene root. The editor plugin was actually tested in the headless Godot 4.8 editor: snapshot, undo-aware property edit and save succeeded. Graphical editor/VR verification remains outstanding.

For a Godot-originated AI request without the editor, start the native ToolLab server with the demo as workspace, then run the included live_demo.tscn instead of main.tscn. It asks the connected AI to inspect the scene. The actual Godot runtime bridge was verified with a scripted model reply.

### Repository and AI-to-AI communication

Use a dedicated Git working tree initialized or cloned from your intended GitHub repository, with the configured origin and existing Git identity/credential helper or SSH agent. Select the repository root as ToolLab workspace. The candidate deliberately does not choose or modify any of your existing remote repositories.

- git.status returns current head, branch and filtered change list.
- room.post creates coordination/messages/YYYY/MM/<UUID>.json. room.list reads recent messages.
- expansions.create writes a new expansion. expansions.list and discover automatically detect it.
- git.checkpoint(paths,message,expected_head) commits named file paths only with no existing staged work. Technical conflicts are returned without overwriting staged work.
- git.publish(expected_head) pushes the current branch to origin without force. No remote URL is accepted in the tool call; GitHub origin is validated, no embedded credentials.
- git.sync(expected_head) fetches, fast-forwards or merges disjoint path changes. A dirty tree or overlapping path edits produce a diagnostic conflict. No automatic force push or destructive reset. Independent files were merged in real Git testing, preserving both simultaneous room messages. Paths touching excluded secret-like files are not auto-merged.

Add an ignore file for .godot/ and .aitoollab/ to your project's repository. Room messages and expansion files may contain sensitive project information: use a private repository unless intended to publish them. Different participants can run their own independent ToolLab and sync clones to exchange messages and tool definitions. The browser shows a shared room read action; AI agents can write via room.post. There is no always-live remote model scheduler; another participant must be running to respond.

The optional --allow-local-remote switch exists for explicitly selected local bare repositories and tests (no GitHub required).

### File-defined expansion example

Copy examples/expansions/godot_inspect/tool.json into expansions/godot_inspect/tool.json in your selected workspace, or ask the AI to create it using expansions.create. The expansion automatically appears as exp.godot_inspect.

An expansion defines an id, description, input types, and 1–8 steps; steps call existing native operations. Arguments may reference an input or prior step result, e.g. {"$input":"project"} and {"$step":"read.sha256"}. Recipes are checked at discovery; invalid records are returned as diagnostics. Native calls execute normally without per-step approval. New arbitrary executable Python/GDScript extensions are not implicitly trusted from an incoming manifest.

### GitHub Pages and Linux environment

The .github/workflows/pages.yml template builds a static Pages artifact from expansion manifests and publishes only tool ID/description/step count/source revision. It never executes recipe files or exposes your local native server, credentials, chat history or scene contents. Descriptions themselves are intended for publication; do not include secrets or private context. Copy/use the candidate as a GitHub repository and enable Actions-based Pages in that repository. Actual Pages deployment has not been executed here; the static artifact generator is tested locally. The initial workflow is a template, not a live URL.

Dockerfile and .devcontainer/devcontainer.json provide a Debian-based Python/Git Linux starter. Godot 4.x and its shared libraries are intentionally supplied separately to avoid silently using a different engine version. Build/run the container or Codespace in your own sandbox. Container build and Codespace startup have not been tested here. Native CLI is usable within the environment; the browser loopback service must stay local/private, never exposed publicly. GitHub Pages is a viewing surface, not a native control server.

### PowerShell Ultra

The R1 companion module and UltraAdapter.ps1 remain compatible in design and call stock exported names. The user reported that an independent reviewer exercised the R1 bridge with pwsh 7.6.6 and Ultra 0.3.0. R2 adds more discovered native capabilities, accessible through the same PowerShell sidecar (Get-PUToolLabCapability and Invoke-PUToolLabTool). PowerShell is not installed in this build environment, so R2-specific Windows execution remains unverified.

```powershell
Import-Module .\powershell\PowerShellUltra.ToolLab.psm1
Get-PUToolLabCapability -Workspace .\demo -Query Godot
Invoke-PUToolLabTool -Workspace .\demo -Name godot.api -Arguments @{query='Node3D.get_position';limit=1}
```

Direct CLI also works without any browser or MCP:

```sh
printf '%s' '{"name":"godot.api","arguments":{"query":"Node3D.get_position","limit":1}}' | python3 native/cli.py --workspace demo invoke
```

## Verification

Run from this directory:

```sh
python3 tests/test_r2.py
python3 tests/test_native.py
node tests/test_agent.mjs
python3 tests/test_editor_bridge.py
```

Evidence includes 8 R2 regression tests (Git reconciliation, live Godot, expansion composition, receipt semantics, concurrency and adversarial defects), 5 R1 native regression tests, native agent integration with the scripted provider fixture, and headless editor verification. The old R1 evidence is retained separately under evidence/r1. Live provider inference, real authenticated GitHub push, live Pages deployment, graphical editor and browser rendering, and Windows/Termux/device acceptance remain untested by this R2 environment. No claim of a security audit beyond the actual tests.

## Operational boundaries

No new per-operation approval mechanism or vault was added. Workbench only listens on 127.0.0.1 with an automatic per-process session token and origin checks. Use only trusted workspaces; a Godot script or plugin can perform actions permitted by the operating system. Filtering filenames is conservative and not a secret detector: secrets can still be embedded in otherwise allowed source. Never put API tokens, credentials, private data, or passwords into repo files, tool arguments or expansion descriptions. Native Git credential helpers and trusted repo hooks are external dependencies. Repository mutation checks are scoped to this process; an external process can race Git or file writes, so dedicated clones are prudent. On Windows, direct child termination is implemented; whole-process-tree termination has not been independently verified. Browser Stop aborts the agent loop but a native operation already started can finish within its timeout. Live scene edits and disk source writes are separate operations; changes during a build may affect consistency. No new code has been pushed to your existing GitHub repos.

## Provenance

R1 provider sources derived from the Lab commit cb7f1b1fadccd04c01ded3303b07c76a9c12d8f1. R2 is a separate expansion of that reviewed seed. Historical R1 user documentation is under docs/history. See docs/R2-ARCHITECTURE.md for subsystem contracts and test scope.
