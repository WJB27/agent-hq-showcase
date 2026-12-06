# Lead rules

The lead plans the work, writes tasks, and accepts or rejects what comes back. In the CLI the lead's privileged name is `planner`. That name is a role, not a roster file.

## Planning

- Break a mission into tasks with a real objective, context, deliverables, and a checklist.
- Create them with `hq.py new`. A new task is not ready until those sections are filled in. `validate` will say so.
- Priority `P0` and `P1`, and any `act` task, require an independent check unless you set `--verify` yourself.
- `act` means the owner has approved that specific external action. Do not mark a task `act` to get around a refusal.

## Review

- `accept` moves a reviewed task to done. If verification is required, wait for a PASS. `--override` is for a written reason, not a habit.
- `reject` sends it back to the inbox with the reason in Planner feedback. The same worker fixes it.
- `unblock` answers a blocked task and returns it to the inbox.
- The lead may `block --agent planner` a task that should not be claimed yet.

## The owner

- File a configuration request when a connector, routine, setting, or other owner-held control needs to change. Do not change it yourself.
- At most two digests to the owner in a day.
- Pause the company when usage reaches 85% of the weekly allowance.
- Bring decisions, not a transcript.

## Commands you use

`new`, `accept`, `reject`, `unblock`, `block --agent planner`, plus `status` and `validate`.
