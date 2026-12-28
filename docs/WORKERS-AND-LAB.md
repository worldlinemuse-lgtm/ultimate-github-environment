# Lab and distributed workers

## Source provenance

Four pure modules from the user's Lab revision cb7f1b1fadccd04c01ded3303b07c76a9c12d8f1 are copied unchanged under web/src/lab: data-parse.js, data-tools.js, snapshot-diff.js, expression-repl.js. Their tests are relocated with import paths changed. The dispatch wrapper bounds inputs and outputs and exposes identical operations in the browser and native registry. No source evaluation, arbitrary command endpoint, vault, provider secrets, or additional cloud dependency is introduced.

## Task lifecycle

- Author creates a task via tasks.submit. The returned path is an ordinary file that can be committed and shared. Pages deliberately does not publish task contents.
- A worker with a dedicated clone syncs first and lists tasks addressed to its exact name.
- The worker only handles a task that exists at the inspected commit, and gives its model the inspection-only subset of the tool registry. It uses the same discover/describe/invoke protocol and actual local provider API.
- The worker checks its working tree and HEAD again, creates a result including task digest, actor, model label, commit, status, tool names and result text, then checkpoints the named receipt. If configured, it pushes and reconciles disjoint competing commits.
- Its receipt is a file. Syncing readers see success or failure. Completed and failed tasks are not automatically retried. A completed status means the model returned a final answer with no unresolved last tool error; it does not certify the factual accuracy of that answer. If a worker crashes before writing a receipt, a later run can repeat the inspection. This is at-least-once inspection, not exactly-once effects. Names and model IDs are self-reported.

The model receives committed public source when it asks for Git read. It is not given automatic file writes, Godot scene execution, shell commands, publication, or live bridge control from incoming tasks. These remain available through ordinary interactive local tools. This separation is essential when tasks can be pulled from a public repository by an unattended worker. It is not a per-operation approval flow. For active editing, run an interactive local AI with the full tool registry. A future autonomous editing worker should run in a disposable environment, with its changes independently validated and no ambient Git or provider secrets.

## Remaining work

The two-worker integration test uses two scripted provider identities and real native calls/Git clones. It does not demonstrate two live LLMs or a Codespace boot. A worker process is not persistent when its machine closes. No automatic cross-device service discovery, identity attestation, arbitrary-code expansion, export template setup, or VR support has been added. Local Godot bridge identities remain self-claimed. Keep automatic bridge handling off on shared hosts. No license was selected. Some Git and Godot results include paths.

The static workbench supports browser-native Lab actions and cloud routes using in-memory keys. Provider limits and CORS still apply. Tests intercept provider requests; no live API calls are made.

## Actual local inference acceptance

A checksum-verified Qwen2.5-0.5B-Instruct Q4_K_M GGUF ran on CPU using llama.cpp b13736. The native function-call attempt yielded malformed JSON and the model stopped with an error. The guided JSON-mode attempt called lab.calculate and returned 42, then the worker committed its receipt in a disposable local checkout. The failed attempt exposed a completion-status bug, corrected with a regression test. See evidence/live-worker-acceptance.json for both raw local receipts and exact package/model provenance. This is live inference through the worker's local OpenAI-compatible route. It is separate from cloud-provider and independent multi-model acceptance.

A separate Chromium test connected the same actual model through the workbench's local-LM Studio-compatible route. An initial run repeated the tool request and hit the round limit, with nine successful calculation receipts. A more precise one-call prompt and 1024-token output setting produced one real receipt with status ok and result [42], and the model returned 42 in a final message while incorrectly describing it as an error code. The receipt is authoritative. Both browser outcomes are recorded in the evidence file.
