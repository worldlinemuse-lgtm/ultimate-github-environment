# Ultimate GitHub Environment · AI ToolLab

[Open the workbench](https://worldlinemuse-lgtm.github.io/ultimate-github-environment/) · [Check builds](https://github.com/worldlinemuse-lgtm/ultimate-github-environment/actions)

Use Pages for cloud chat and the public catalog. For real tools, clone this repository and run `python3 native/server.py --workspace .` from its root. On Windows use `python native/server.py --workspace .`. Select the **demo** directory for Godot project arguments and **demo/main.gd** for the script. Choosing the demo alone as the workspace excludes repository tools and the shared room.

## How it works

- 25 built-in native tools plus live-discovered, file-defined expansions. Three stable agent functions discover, describe and invoke them.
- Git working-tree checkpoint, safe fetch/fast-forward, automatic merge of disjoint diverging file paths, non-force push to configured GitHub origin. Tested against two real clones and a local bare Git remote. GitHub credentials are supplied by existing Git credential/SSH setup, never in an expansion or API key entry.
- Append-only coordination room files: each participant creates a unique immutable-by-convention message, commits it, syncs it, and another clone reads it. The author is a display claim, not a cryptographic identity.
- Valid expansion manifests committed under expansions/<id>/tool.json are automatically discovered on participating runtimes, without editing Python or manually registering the tool. Current expansion recipes compose known typed operations, not arbitrary remote native code.
- Bidirectional Godot link: runtime and editor can request AI assistance, send observations, receive queued commands, and acknowledge real results. The editor plugin changes permitted properties via undo/redo and supports scene save; the scene runtime supports snapshot and property edits.
- Per-category synchronization: long Godot operations no longer block read-only project discovery, room reads, or bridge polling. Godot project operations still serialize with each other; native project code is not isolated from the OS.
- Reported filename bypasses fixed with conservative normalized sensitive-name rules, Git status redacts excluded filenames, export requires a new isolated output directory, child process output drains into capped memory tails rather than unbounded temporary files.
- GitHub Actions verifies the revision before deploying its browser workbench. Linux builds target Debian and Ubuntu with Godot 4.8.

## Quick start

Requirements: Python 3.9+ and an installed Godot 4.x editor executable for native Godot tools. Use a trusted checkout.

Windows:

```powershell
.\Start-Lab.ps1
# Use a trusted project and optionally the existing Ultra module:
.\Start-Lab.ps1 -Workspace "C:\Projects\MyGodotProject" -Godot "C:\Tools\Godot.exe" -Ultra "C:\Projects\PowerShell-Ultra"
```

Linux:

```sh
sh start-lab.sh
sh start-lab.sh --workspace /path/to/trusted-project --godot /path/to/godot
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

Copy examples/expansions/godot_inspect/tool.json into expansions/godot_inspect/tool.json in your selected workspace, or ask the AI to create it using expansions.create. The expansion automatically appears as exp.godot_inspect. The included exp.godot_validate checks a workspace-relative script before running three headless frames of its project.

An expansion defines an id, description, input types, and 1–8 steps; steps call existing native operations. Arguments may reference an input or prior step result, e.g. {"$input":"project"} and {"$step":"read.sha256"}. Recipes are checked at discovery; invalid records are returned as diagnostics. Native calls execute normally without per-step approval. New arbitrary executable Python/GDScript extensions are not implicitly trusted from an incoming manifest.

### GitHub Pages and Linux environment

The workflow checks pushes and pull requests. Pages deployment depends on the tests and both Linux builds, with a main-branch revision check. Validation checks manifest structure, references, names and required arguments. It cannot guarantee runtime behavior for every input. Pages includes selected web assets, tool descriptions and expansion metadata. Anyone with access to this public repository can also read committed messages. Keep private material out of commits. Provider keys entered on Pages are accessible to JavaScript served by this site. Use a trusted checkout for sensitive projects.

Generate a fresh inventory locally with `python3 scripts/manifest.py > MANIFEST.json`. This ignored snapshot records the commit, file modes and Git object IDs. It never includes unsaved work. The original packaging manifest is preserved in the seed commit. Use `expansions.list` for working-tree discovery.

For GitHub, use one matching origin for fetch and push and configure your existing Git credential helper or SSH agent. Proxy variables and certificate paths are forwarded to Git fetch and push. Interactive password prompts stay off. No provider key is a Git credential. Publish sends the requested commit without force.

Build with `docker build -t toollab .` or add `--build-arg BASE=ubuntu:24.04`. On Linux x86_64, run `docker run --rm -it --network host -v "$PWD:/work" -w /work toollab` with a writable trusted checkout. The image includes a demo and a checksum-verified editor, without export templates. For a dev container use a private local tunnel to 127.0.0.1:8765. Remote browser origins are intentionally rejected.

### PowerShell Ultra

The companion module uses the installed Ultra module when supplied. Without it or when the catalog has no matches, `ultra.find` returns clearly labeled ToolLab registry matches. Use `godot.api` for actual installed engine metadata.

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

Run `sh scripts/verify.sh` from the repository root with Python 3, Node, Git, Godot 4.8, Python Playwright and Chromium. Test receipts go to the ignored `.aitoollab/tests/` folder. CI also runs the graphical editor under Xvfb. Browser fixtures exercise real tools and scripted model responses. The Linux container jobs run separately. Local process names and room authors are self-reported. Leave automatic Godot request handling off on shared machines.

## Operational boundaries

No new per-operation approval mechanism or vault was added. Workbench only listens on 127.0.0.1 with an automatic per-process session token and origin checks. Use only trusted workspaces; a Godot script or plugin can perform actions permitted by the operating system. Filtering filenames is conservative and not a secret detector: secrets can still be embedded in otherwise allowed source. Never put API tokens, credentials, private data, or passwords into repo files, tool arguments or expansion descriptions. Native Git credential helpers and trusted repo hooks are external dependencies. Repository mutation checks are scoped to this process; an external process can race Git or file writes, so dedicated clones are prudent. On Windows, direct child termination is implemented; whole-process-tree termination has not been independently verified. Browser Stop aborts the agent loop but a native operation already started can finish within its timeout. Live scene edits and disk source writes are separate operations; changes during a build may affect consistency.

## Provenance

R1 provider sources derived from the Lab commit cb7f1b1fadccd04c01ded3303b07c76a9c12d8f1. R2 is a separate expansion of that reviewed seed. Historical R1 user documentation is under docs/history. See docs/R2-ARCHITECTURE.md for subsystem contracts and test scope.

## Lab utilities and named AI workers

The Data Lab parsing, filtering/grouping, snapshot-diff and arithmetic modules originate in the original Lab commit `cb7f1b1fadccd04c01ded3303b07c76a9c12d8f1`. Their original unit tests are in `tests/lab/`. The workbench exposes them in both browser and native tool discovery. On Pages, select **Native function calls** or **Text / JSON tool calls** to let the selected cloud model use the browser-local tools, or use Cloud chat. No native filesystem or Git API is exposed by Pages. Locally, Node 22+ powers the same functions in the native engine. No previous Lab vault is included.

Tasks are durable repository records under `coordination/tasks/<id>/task.json`. Use the local workbench AI tasks panel to create, checkpoint and publish an inspection request addressed to a worker name. Alternatively, `tasks.submit` creates the file and returns its path; checkpoint and publish through the existing Git tools. The named worker records an append-only result file, and the author can inspect it after syncing.

Use a dedicated clone and your Git credential helper for each local worker. Launch the native server inside it and configure an existing local Ollama or LM Studio model server:

```sh
python3 native/server.py --workspace . --port 8765 --no-browser
# in a second terminal
node scripts/worker.mjs --actor reviewer --model YOUR_LOCAL_MODEL --provider local-ollama --sync --publish --watch
```

Without `--watch`, run one batch then exit. Without `--publish`, receipts are checkpointed locally. Use `--mode json` with models that lack function calling. Workers do not start or download models; Ollama/LM Studio must already be reachable on the fixed local ports. A worker uses the selected model and the same agent loop as the workbench. Inspection jobs can query committed files at the pinned revision, Godot API metadata and pure Lab tools; write, export, arbitrary code and Git publication calls are not exposed to the remote task prompt. The independent worker process commits and optionally publishes only its own receipt. Manual development still has the full native tool registry. Public repositories expose task prompts and results to everyone; use public content only.

Actor names are routing labels, not authentication or proof of model identity. Git authenticates its own publishers. Concurrent workers should use unique actor names and dedicated clones. Duplicate inspection attempts are possible if multiple processes use the same actor; results remain append-only. Failed attempts are recorded as failures; submit another task to retry. Stopping a worker leaves unanswered tasks durable. There is no continuously running process on Pages; a local worker stays active only while its process runs.

## Linux execution choices

Choose the Debian or Ubuntu devcontainer configuration on an x86_64 Codespace, or build the corresponding image locally. Both include Node and the same checksum-verified Godot. CI's separate test stage installs Playwright, launches Chromium and runs the complete suite inside each distribution from a clean Git archive, with network disabled during execution. Codespace startup is separate from the container tests. A forwarded remote browser URL cannot directly authenticate as the loopback host; use a native terminal/CLI or a trusted local tunnel.

See `docs/WORKERS-AND-LAB.md` for limitations and exact task/worker contracts.
