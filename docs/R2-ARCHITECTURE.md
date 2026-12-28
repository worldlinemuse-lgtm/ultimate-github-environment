# R2 distributed system contracts

## Durable state and runtime roles
- Git source tree: module/expansion definitions, project code, room messages and selected checkpoints. Git does not run the intelligence.
- Native service: live typed tool registry, bound workspace, local Git and Godot subprocess adapters. No arbitrary shell from the browser.
- Godot editor/runtime: real in-memory state and bidirectional requests, scoped scene operations. Only save operations persist the editor scene to the working tree.
- Browser: transient model loop, execution receipts, API keys in memory, inbound Godot request listener (session setting).
- Pages: generated public static registry metadata (not chat or native control).
- Dev Container: independent Linux working execution environment, with real Git.

## Data contracts
Expansion file: expansions/<id>/tool.json, schema 1, inputs typed, steps bounded, exact references $input and $step. No recursive recipe calls, no arbitrary executable manifest mechanism. Creation appends a file, then discovery scans the tree. Invalid files emit diagnostics. Git roundtrip is the distribution mechanism.
Room file: coordination/messages/YYYY/MM/<uuid>.json. Schema 1, id, author, created_at, text, reply_to. Independent messages merge by different file paths. No locks or assumed global timestamp ordering. A display name is not authenticated identity. Correction is another message.
Live bridge: client polls, command queue with UUID, acknowledged by command_result. Event cursor and bounded deque, duplicate event IDs rejected/idempotent within retention. Request_ai flows to a running selected model only while listener is enabled; reply is a queued command with actual Godot ack. Ephemeral; lost on server restart.
Git: exact selected repository root. Local checkpoint uses explicit named paths, expected HEAD, checks staged path set, no destructive reset. Publication validates existing origin, no force, no embedded credentials. Fetch reconcile checks common ancestor and path overlap including parent/child and case-folded matching. Disjoint merges are allowed, preserving independent participants. Same-path changes return conflict and must be reconciled with actual content.
Concurrency: no global invoke mutex. Mutation, Godot subprocess and API cache lanes serialize independently. Read, discovery, event polling remain available during lengthy work. This is not fully transactional against unrelated native processes or user actions.
Child processes: capped stdout/stderr memory tails, counts and truncation flags; drain streams concurrently and kill process group on POSIX timeout or lingering descendants. Windows child-tree cleanup requires future testing. Result diagnostics include detected engine errors even if omitted from output tail.

## Tests and review
All evidence records distinguish actual operations from scripted model replies. Real local Git was used for Git roundtrip (not GitHub service). Actual Godot 4.8 runtime and actual headless editor were used for linked scene mutations and scene save. The user-provided R1 reviewer verdict is context, not a re-run of the independent workflow. Test suite does not establish adversarial sandbox accreditation.
