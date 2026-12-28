# Architecture and state

The execution topology is intentionally simple:

Browser AI workbench -> local loopback HTTP API -> native typed tool registry -> Godot / Git / PowerShell Ultra.

Native clients can use CLI JSON or the optional PowerShell module instead of HTTP. Each tool has a discoverable name, supported arguments, runtime dependency, and returned structured receipt. No MCP protocol or persistent external control service is required.

The browser model transport is separate from native execution: API keys only enter provider HTTP requests, never the tool registry. Local inference calls go to fixed loopback endpoints through the native service. Production-grade native sandboxing is beyond the scope of this first candidate; use a trusted project checkout.

The first three stable model-call definitions discover live tools, describe an operation, and invoke one. This keeps the model's initial context small while supporting extension of the native capability set. Dynamic availability reports truthful installed runtime state.

Godot discoveries are generated from the binary's real CLI output and its generated extension API JSON. Results identify the engine version. Project source and metadata are read separately. Each edit is an optimistic versioned operation, reporting conflict when its expected hash differs. The atomic file replacement minimizes partial write failures; an independent concurrently editing filesystem process can still race the final check.

The repository, when a selected working tree is a Git checkout, remains the durable project source. The browser is a working window and native services are transient. Initial Git functionality inspects local state only; external pushes and cross-repo asynchronous synchronization are not yet part of this candidate.

## Next engineering increments

1. Test desktop browser and PS 5.1/PS 7 on the intended machine.
2. Exercise one real cloud free-tier route and local LM Studio/Ollama independently.
3. Add a Git-backed checkpoint and sync adapter with idempotent commit identities and branch-head recovery.
4. Add live Godot editor/runtime plugin with structured scene queries and edits; add visual acceptance testing.
5. Generate richer relationship edges for discovered tool methods and link them to Ultra's semantic knowledge.
6. Extract any further original Lab organs based on demonstrated need; do not restore the vault/password UI.
