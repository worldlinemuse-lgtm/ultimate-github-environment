# AI ToolLab R1 — Native Godot development candidate

An experimental derivative of the useful AI Lab portions, with the original free-provider request adapters and provider setup guides, a compact new chat workbench, runtime-discovered native development tools, and a PowerShell Ultra bridge. No MCP, no separate vault password, and no per-tool approval prompts.

**Do not replace your existing Lab or PowerShell Ultra H1 installation.** This is independent and can be run beside them.

## Quick start on Windows

Requirements: Python 3.9 or newer, a browser, and Godot 4.x editor for Godot tools. PowerShell Ultra and PowerShell are optional. Godot export templates are needed only to export.

Extract this archive. Open PowerShell in the extracted AI_ToolLab_R1 directory.

```powershell
.\Start-Lab.ps1
```

This starts with the included, original demonstration project. If the browser does not open automatically, open http://127.0.0.1:8765/ on the same device. Stop the server with Ctrl+C in its terminal.

To use your own project and a manually installed Godot executable:

```powershell
.\Start-Lab.ps1 -Workspace "C:\Projects\MyGodotProject" -Godot "C:\Tools\Godot.exe"
```

To connect an independently extracted PowerShell Ultra R3-H1 reviewed project (not required for Godot tools):

```powershell
.\Start-Lab.ps1 -Workspace "C:\Projects\MyGodotProject" -Godot "C:\Tools\Godot.exe" -Ultra "C:\Projects\PowerShell-Ultra"
```

Use real paths on your machine. Do not bypass Windows Application Control or alter your existing PowerShell profile. If local script execution is restricted, invoke Python directly, subject to existing machine controls:

```powershell
python native/server.py --workspace "C:\Projects\MyGodotProject" --godot "C:\Tools\Godot.exe" --ultra "C:\Projects\PowerShell-Ultra"
```

## Linux / Termux

```sh
./start-lab.sh
# Or use a trusted existing project:
./start-lab.sh --workspace /path/to/project --godot /path/to/godot
```

Native Godot must be executable in that environment. A Termux proot installation can have its own binary, dependencies and restrictions. This specific phone setup has not been tested.

## Model connection

Select one of the eight inherited free-provider API routes, enter a current eligible model ID and your free-tier API key, then Send. There is no vault or app password. The page remembers configured routes **in memory while open**; keys are not written to localStorage, project files, Git, or exported chats. Reloading the page clears keys. Local chat display history is saved in browser localStorage, and can be exported or cleared.

The Lab's existing eight provider transports are retained with a focused fix to preserve system messages in text-based tool rounds. Free-provider availability, eligibility and remaining quota are not independently guaranteed. The user must select genuinely free account/model routes; OpenRouter's free-model restriction is retained. Cloud browser requests can be blocked by provider CORS. No paid fallback is automatic.

Local Ollama (127.0.0.1:11434) and LM Studio (127.0.0.1:1234) are optional OpenAI-compatible routes. Start your own model server, choose the matching route and enter its actual model name. Their actual installed models and server APIs have not been exercised on your laptop.

- Native function calling is exposed for the original OpenAI-compatible routes; actual support is model-dependent.
- Gemini and Cloudflare default to text/JSON tool protocol. A provider response must return the expected JSON to invoke tools; otherwise it is treated as conversation. Other routes can explicitly switch to that protocol if their model does not support native tool calls.
- Remote inference sends the requested conversation and relevant tool output to the selected AI API. Use a trusted, non-secret workspace. No model receives the API key as conversation content.
- Each round is bounded, and native processes have timeouts. Stop cancels the model loop but an already started native operation may continue until its timeout.

## First task

Ask:

> Inspect the Godot project. Discover the native tools and identify the installed engine version, the real Node3D position API, and any compiler errors. Validate and run the sample scene. Report actual tool receipts.

Without any model key you can still click **Inspect Godot engine** or list and read project files. Actual engine class and method information comes from the configured Godot binary, not an editable catalog or model guesses.

## Native capabilities

The browser agent receives three stable tools: discover_tools, describe_tool and invoke_tool. The native registry currently has 15 concrete operations:

- File list, read, literal search, atomic write, exact-text patch.
- Godot version and supported CLI flags, engine API extraction and search, project inspection, script syntax checks, project import, headless run, and export.
- Local Git status/diff.
- PowerShell Ultra command discovery via its exported commands.

For Godot API search, use class names, method names, or qualified names such as Node3D.get_position. The GDExtension dump contains installed native engine API metadata; project-specific scripting and runtime objects require separate inspection. The export tool requires a correct preset and installed templates; graphical/VR testing is not equivalent to a headless run.

All file edits use the current SHA-256 to prevent ordinary stale overwrites. New-file creation requires null hash. Exact-text patch requires a unique match. Replaced text is retained under .aitoollab/backup/ keyed by content hash. Keep this folder ignored in Git. Conflicts are reported to the AI for reread and correction, not approval.

## PowerShell Ultra sidecar

Stock R3-H1 remains read-only. The included optional sidecar calls the new development engine without modifying any existing Ultra module or installation.

```powershell
Import-Module .\powershell\PowerShellUltra.ToolLab.psm1
Get-PUToolLabCapability -Workspace .\demo -Query Godot
Get-PUToolLabToolDetail -Workspace .\demo -Name godot.api
Invoke-PUToolLabTool -Workspace .\demo -Name godot.api -Arguments @{query='Node3D.get_position';limit=1}
```

If Godot is not on PATH, add -Godot with the real executable path. For the available ultra.find tool, point -Ultra at the independently extracted Ultra module. The bridge invokes Get-PUStatus and Find-PUCommand without inventing executable authority from catalog metadata. These are actual stock exported functions. PowerShell is not installed in the validation environment, so the bridge and Windows launcher are source-reviewed but untested on PS 5.1/7.

No MCP server or browser is needed for direct JSON CLI:

```sh
printf '%s' '{"name":"godot.api","arguments":{"query":"Node3D.get_position","limit":1}}' | python3 native/cli.py --workspace demo invoke
```

## Trust boundary

This is a development tool, not an adversarial sandbox. Start only against a trusted project you intend the AI to modify, ideally a disposable checkout. The HTTP endpoint is loopback-only, validates the local request origin and has a per-process automatic session token. It does not expose arbitrary shell commands or accept remote credentials. Paths are workspace-relative; common secret paths, symlinks and Git internals are excluded. A running Godot project or editor plugin can execute code with your operating-system privileges and may access data outside the workspace. These checks are safeguards, not an OS-level sandbox. Do not expose the server through a reverse proxy, LAN binding, public tunnel or port forward.

## What's not yet implemented

- Live GitHub synchronization/push, Pages hosting of this native console, and multi-AI cross-device room orchestration. Git status/diff and ordinary local Git working tree integration are present.
- Running Godot editor plugin for live visual object control; graphical, VR, export-template and mobile-native acceptance remain future phases.
- Arbitrary shell and OS automation via Ultra, automatic full capability knowledge graph synchronization, replacing Ultra's existing guarded execution policy.
- Complete original Lab IDE, browser JS/Pyodide tools, vault, all archive and media panels. This is a deliberate first derivative with native text/project tools.
- Genuine cloud API inference and local model inference have not been tested with account keys or running model servers.

## Evidence and tests

```sh
python3 tests/test_native.py
node tests/test_agent.mjs
```

See evidence/ for actual engine output, compiler-error repair, runtime receipts, direct CLI proof and integrated agent/native tests. The model in integration testing is a deterministic test fixture; real execution is through the actual Godot engine. Browser test is supplied at tests/browser_smoke.py. Chromium was unavailable in the build environment; the recorded browser test attempt failed at browser launch before UI acceptance. Install your own Playwright/Chromium to run it, or test manually. No live account calls made.

## Provenance

The eight provider definitions, direct provider API adapter, capped response reader, output token validation and onboarding guide data derive from worldlinemuse-lgtm/multi-model-ai-platform-lab at commit cb7f1b1fadccd04c01ded3303b07c76a9c12d8f1. Source preservation: provider API patched for plain-message system-context retention; core reduced to provider registry; UI, native service and agent tool discovery implemented for this independent candidate. PowerShell Ultra bridge targets PowerShell_Ultra_R3_H1_Reviewed.zip, module 0.3.0; no old source replacement. No actual credentials included.
