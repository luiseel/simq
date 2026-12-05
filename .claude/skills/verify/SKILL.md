---
name: verify
description: How to verify simq end to end with a real xcodebuild test on a pool simulator.
---

# Verify simq

Always isolate state: `export SIMQ_HOME=<scratch>/simq-verify`. Never touch `~/.simq`.
The tool is `bin/simq`. To check the plugin, run `claude -p "<prompt>" --plugin-dir <repo> --allowedTools Bash` (the prompt must come before `--allowedTools`) and ask it to run `command -v simq`.

1. Make a tiny Swift package in scratch (`platforms: [.iOS(.v17)]`, one target, one XCTest), then `git init` it so the agent name is its root.
   Do not name the function `add`: XCTestCase has an `add` method, so the test does not compile.
2. `simq init --builds 1 --sims 2`, then `UDID=$(simq sim acquire)`.
3. `simq run -- xcodebuild -scheme Demo -derivedDataPath <scratch>/dd test` → expect `added: -parallel-testing-enabled NO -destination id=<UDID>` and `** TEST SUCCEEDED **`.
4. While it runs, start `SIMQ_AGENT=other simq run -- echo hi` → it must wait, then run.
5. Probes worth repeating: 3 agents racing `sim acquire --timeout 4` for 1 free sim; lease expiry (set `expires` to 1 in state.json, then `simq status`); `kill -TERM` on `simq run` (exit 143, child gone); `kill -TERM` on a waiter (queue empties).
   Background jobs in a script ignore SIGINT, so use SIGTERM to probe signals.
6. Clean up: `simq destroy`, then check `xcrun simctl list devices | grep simq` is empty.
