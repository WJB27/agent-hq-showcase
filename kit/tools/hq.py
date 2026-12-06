#!/usr/bin/env python3
"""hq: command-line tool for an Agent HQ mission board.

The board is a folder of Markdown task files. A task's column is the folder it
sits in (board/<column>/), and every move is written to the task's own History
section, so two agents never need to edit the same file.

The tool lives in the configuration repository, next to the roster and the
templates it reads. It operates on the board repository: the current directory,
or the HQ_BOARD environment variable if that is set.

    python3 tools/hq.py status

Standard library only. Runs wherever Python 3.10 or newer is available,
including on the Grok Bot cloud computer.

Worker commands:   next, claim, submit, block
Verifier commands: next --verify, verify (never on the verifier's own work)
Lead commands:     new, accept, reject, unblock, block --agent planner
Anyone:            status, validate
"""
from __future__ import annotations

import argparse
import datetime as dt
import os
import re
import sys
from pathlib import Path

# abspath, not resolve(): resolving a link can turn a short path into one that
# exceeds a platform path limit.
CONFIG_ROOT = Path(os.path.abspath(__file__)).parent.parent
AGENTS_DIR = CONFIG_ROOT / "agents"
TASK_TEMPLATE = CONFIG_ROOT / "templates" / "task.md"


def board_root() -> Path:
    """Board repository: HQ_BOARD if set, otherwise the working directory."""
    return Path(os.path.abspath(os.environ.get("HQ_BOARD") or os.getcwd()))


def board_dir() -> Path:
    return board_root() / "board"

COLUMNS = ["inbox", "active", "review", "blocked", "done"]
PRIORITIES = ["P0", "P1", "P2", "P3"]
AUTONOMY_LEVELS = ["read", "act"]
VERIFY_LEVELS = ["required", "optional"]
VERDICTS = ["pass", "fail"]
REQUIRED_FIELDS = ["id", "title", "status", "assignee", "priority", "autonomy", "created"]
ANY_AGENT = "any"
PLANNER = "planner"
REPORT_PLACEHOLDER = "_Worker: replace this line with your report._"
STAMP_FORMAT = "%Y-%m-%dT%H:%MZ"

FRONTMATTER_RE = re.compile(r"\A---\n(.*?)\n---\n(.*)\Z", re.S)
TASK_ID_RE = re.compile(r"^T-(\d{4,})$")
COMMENT_RE = re.compile(r"<!--.*?-->", re.S)


class HQError(Exception):
    """An error for the user: printed as one line, without a traceback."""


# --------------------------------------------------------------------------- helpers

def now_stamp() -> str:
    return dt.datetime.now(dt.timezone.utc).strftime(STAMP_FORMAT)


def age_hours(stamp: str) -> float | None:
    try:
        then = dt.datetime.strptime(stamp, STAMP_FORMAT).replace(tzinfo=dt.timezone.utc)
    except ValueError:
        return None
    return (dt.datetime.now(dt.timezone.utc) - then).total_seconds() / 3600


def format_age(hours: float | None) -> str:
    if hours is None:
        return "?"
    return f"{hours:.0f}h" if hours < 48 else f"{hours / 24:.0f}d"


def parse_list(value: str) -> list[str]:
    return [item.strip() for item in value.strip().strip("[]").split(",") if item.strip()]


def one_line(text: str) -> str:
    return " ".join(text.split())


def rel(path: Path) -> str:
    return path.relative_to(board_root()).as_posix()


def normalize_id(raw: str) -> str:
    digits = raw.strip().upper()
    if digits.startswith("T-"):
        digits = digits[2:]
    if not digits.isdigit():
        raise HQError(f"not a task id: {raw!r} (expected something like T-0007)")
    return f"T-{int(digits):04d}"


def roster() -> list[str]:
    return sorted(
        p.stem for p in AGENTS_DIR.glob("*.md")
        if not p.stem.startswith("_") and p.stem.lower() != "readme"
    )


def require_agent(name: str, allow_planner: bool = False) -> str:
    name = name.strip().lower()
    if allow_planner and name == PLANNER:
        return name
    agents = roster()
    if name not in agents:
        raise HQError(f"unknown agent {name!r}; the roster is: {', '.join(agents) or '(empty)'}")
    return name


# --------------------------------------------------------------------------- tasks

class Task:
    def __init__(self, path: Path, meta: dict[str, str], body: str):
        self.path = path
        self.meta = meta
        self.body = body

    @classmethod
    def load(cls, path: Path) -> Task:
        # utf-8-sig drops the byte-order mark some Windows editors add.
        text = path.read_text(encoding="utf-8-sig").replace("\r\n", "\n")
        match = FRONTMATTER_RE.match(text)
        if not match:
            raise HQError(f"{rel(path)}: missing or malformed frontmatter")
        meta: dict[str, str] = {}
        for line in match.group(1).splitlines():
            if not line.strip() or line.lstrip().startswith("#"):
                continue
            key, sep, value = line.partition(":")
            if not sep:
                raise HQError(f"{rel(path)}: bad frontmatter line {line!r}")
            meta[key.strip()] = value.strip()
        return cls(path, meta, match.group(2))

    def save(self, target: Path | None = None) -> None:
        target = target or self.path
        target.parent.mkdir(parents=True, exist_ok=True)
        front = "\n".join(f"{key}: {value}".rstrip() for key, value in self.meta.items())
        with open(target, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(f"---\n{front}\n---\n{self.body}")
        if target != self.path:
            self.path.unlink()
            self.path = target

    @property
    def id(self) -> str:
        return self.meta.get("id", "")

    @property
    def column(self) -> str:
        return self.path.parent.name

    @property
    def depends(self) -> list[str]:
        return parse_list(self.meta.get("depends_on", ""))

    def sort_key(self) -> tuple[int, str]:
        priority = self.meta.get("priority", "")
        rank = PRIORITIES.index(priority) if priority in PRIORITIES else len(PRIORITIES)
        return (rank, self.id)

    def section(self, heading: str) -> str | None:
        pattern = rf"^## {re.escape(heading)}[ \t]*\n(.*?)(?=^## |\Z)"
        match = re.search(pattern, self.body, re.M | re.S)
        return match.group(1).strip() if match else None

    def append_to_section(self, heading: str, line: str) -> None:
        pattern = re.compile(rf"(^## {re.escape(heading)}[ \t]*\n.*?)(?=^## |\Z)", re.M | re.S)
        match = pattern.search(self.body)
        if match is None:
            # New sections go just above History, which always stays last.
            block = f"## {heading}\n\n{line}\n\n"
            history = re.search(r"^## History[ \t]*$", self.body, re.M)
            if history and heading != "History":
                self.body = self.body[: history.start()] + block + self.body[history.start():]
            else:
                self.body = self.body.rstrip("\n") + "\n\n" + block.rstrip("\n") + "\n"
            return
        block = match.group(1).rstrip("\n") + f"\n{line}\n"
        if match.end() < len(self.body):
            block += "\n"
        self.body = self.body[: match.start()] + block + self.body[match.end():]

    def log(self, event: str) -> None:
        self.append_to_section("History", f"- {now_stamp()} | {event}")


def load_board() -> list[Task]:
    tasks: list[Task] = []
    board = board_dir()
    for column in COLUMNS:
        tasks.extend(Task.load(path) for path in sorted((board / column).glob("T-*.md")))
    return tasks


def find_task(tasks: list[Task], raw_id: str) -> Task:
    task_id = normalize_id(raw_id)
    matches = [t for t in tasks if t.id == task_id]
    if not matches:
        raise HQError(f"{task_id} is not on the board")
    if len(matches) > 1:
        raise HQError(f"{task_id} appears more than once: " + ", ".join(rel(t.path) for t in matches))
    return matches[0]


def done_ids(tasks: list[Task]) -> set[str]:
    return {t.id for t in tasks if t.column == "done"}


def active_for(tasks: list[Task], agent: str) -> list[Task]:
    return [t for t in tasks if t.column == "active" and t.meta.get("claimed_by") == agent]


def expect_column(task: Task, *columns: str) -> None:
    if task.column not in columns:
        raise HQError(f"{task.id} is in {task.column}; this command needs it in {' or '.join(columns)}")


def move(task: Task, column: str, event: str) -> None:
    task.meta["status"] = column
    task.log(event)
    task.save(board_dir() / column / task.path.name)


def verify_level(task: Task) -> str:
    # Tasks created before verification existed have no level; treat them as optional.
    level = task.meta.get("verify", "")
    return level if level in VERIFY_LEVELS else "optional"


def needs_verification(task: Task) -> bool:
    return verify_level(task) == "required" and task.meta.get("verified") != "pass"


def readiness_issues(task: Task) -> list[str]:
    """Reasons an inbox task is not specified well enough to hand to a worker."""
    issues = []
    for heading in ("Objective", "Context", "Deliverables", "Acceptance criteria"):
        if not COMMENT_RE.sub("", task.section(heading) or "").strip():
            issues.append(f"{heading} is empty")
    if "/...`" in (task.section("Deliverables") or ""):
        issues.append("Deliverables still has the template placeholder")
    criteria = COMMENT_RE.sub("", task.section("Acceptance criteria") or "")
    if not re.search(r"^- \[ \] \S", criteria, re.M):
        issues.append("Acceptance criteria has no filled-in checklist item")
    return issues


# --------------------------------------------------------------------------- commands

def describe(task: Task, done: set[str], stale_hours: float) -> str:
    meta = task.meta
    who = meta.get("claimed_by") or meta.get("assignee", "?")
    notes = []
    if task.column == "active":
        hours = age_hours(meta.get("claimed_at", ""))
        notes.append(f"claimed {format_age(hours)} ago")
        if hours is not None and hours > stale_hours:
            notes.append("STALE")
    if task.column == "inbox":
        waiting = [d for d in task.depends if d not in done]
        if waiting:
            notes.append("waits on " + ", ".join(waiting))
    if task.column == "review" and verify_level(task) == "required":
        verdict = meta.get("verified")
        notes.append({"pass": "verified", "fail": "verification FAILED"}.get(verdict, "awaiting verification"))
    if task.column == "blocked" and meta.get("blocked_reason"):
        notes.append("reason: " + meta["blocked_reason"])
    if meta.get("rework", "0") not in ("", "0"):
        notes.append(f"rework {meta['rework']}")
    suffix = f"  [{'; '.join(notes)}]" if notes else ""
    return f"{task.id}  {meta.get('priority', '?'):<3} {who:<9} {meta.get('title', '')}{suffix}"


def cmd_status(args: argparse.Namespace) -> int:
    tasks = load_board()
    agent = args.agent.strip().lower() if args.agent else None
    done = done_ids(tasks)
    print(f"AGENT HQ BOARD  {now_stamp()}")
    print("  ".join(f"{c}: {sum(t.column == c for t in tasks)}" for c in COLUMNS))
    for column in COLUMNS:
        if column == "done" and not args.all:
            continue
        rows = [t for t in tasks if t.column == column]
        if agent:
            rows = [t for t in rows if agent in (t.meta.get("assignee"), t.meta.get("claimed_by"))]
        if rows:
            print(f"\n{column.upper()}")
            for task in sorted(rows, key=Task.sort_key):
                print("  " + describe(task, done, args.stale_hours))
    return 0


def cmd_new(args: argparse.Namespace) -> int:
    assignee = args.assignee.strip().lower()
    if assignee != ANY_AGENT:
        require_agent(assignee)
    tasks = load_board()
    existing = {t.id for t in tasks}
    depends = [normalize_id(d) for d in parse_list(args.depends or "")]
    unknown = [d for d in depends if d not in existing]
    if unknown:
        raise HQError("depends_on refers to unknown tasks: " + ", ".join(unknown))
    numbers = [int(m.group(1)) for t in tasks for m in [TASK_ID_RE.match(t.id)] if m]
    task_id = f"T-{max(numbers, default=0) + 1:04d}"
    title = one_line(args.title)
    slug = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")[:32].strip("-") or "task"
    verify = args.verify
    if verify is None:  # high-stakes work gets an independent check by default
        verify = "required" if args.priority in ("P0", "P1") or args.autonomy == "act" else "optional"
    values = {
        "id": task_id,
        "title": title,
        "assignee": assignee,
        "priority": args.priority,
        "autonomy": args.autonomy,
        "verify": verify,
        "mission": args.mission or "none",
        "depends_on": "[" + ", ".join(depends) + "]",
        "due": args.due or "none",
        "created": dt.date.today().isoformat(),
        "created_stamp": now_stamp(),
    }
    text = TASK_TEMPLATE.read_text(encoding="utf-8-sig").replace("\r\n", "\n")
    for key, value in values.items():
        text = text.replace("{{" + key + "}}", value)
    path = board_dir() / "inbox" / f"{task_id}-{slug}.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as handle:
        handle.write(text)
    print(f"Created {task_id}: {rel(path)}")
    print("Fill in Objective, Context, Deliverables and Acceptance criteria before dispatching.")
    return 0


def cmd_next(args: argparse.Namespace) -> int:
    agent = require_agent(args.agent)
    tasks = load_board()
    if args.verify:
        waiting = [
            t for t in tasks
            if t.column == "review"
            and verify_level(t) == "required"
            and not t.meta.get("verified")
            and t.meta.get("claimed_by") != agent
        ]
        waiting.sort(key=lambda t: (t.sort_key()[0], t.meta.get("submitted_at", ""), t.id))
        if not waiting:
            print("NO_WORK  Nothing in review is waiting for verification.")
            return 0
        for task in waiting if args.all else waiting[:1]:
            print(f"VERIFY {task.id}  {task.meta.get('priority')}  {rel(task.path)}")
        return 0
    mine = active_for(tasks, agent)
    if mine:
        print(f"ACTIVE {mine[0].id}  {rel(mine[0].path)}")
        print("Finish and submit (or block) this task before claiming another.")
        return 0
    done = done_ids(tasks)
    ready = [
        t for t in tasks
        if t.column == "inbox"
        and t.meta.get("assignee") in (agent, ANY_AGENT)
        and all(d in done for d in t.depends)
    ]
    # Highest priority first; within a priority, work assigned by name beats "any".
    ready.sort(key=lambda t: (t.sort_key()[0], t.meta.get("assignee") != agent, t.id))
    if not ready:
        print(f"NO_WORK  Nothing in the inbox is ready for {agent}.")
        return 0
    for task in ready if args.all else ready[:1]:
        print(f"NEXT {task.id}  {task.meta.get('priority')}  {rel(task.path)}")
    return 0


def cmd_claim(args: argparse.Namespace) -> int:
    agent = require_agent(args.agent)
    tasks = load_board()
    task = find_task(tasks, args.task_id)
    expect_column(task, "inbox")
    if task.meta.get("assignee") not in (agent, ANY_AGENT):
        raise HQError(f"{task.id} is assigned to {task.meta.get('assignee')}, not {agent}")
    mine = active_for(tasks, agent)
    if mine:
        raise HQError(f"{agent} already has {mine[0].id} active; one task at a time")
    waiting = [d for d in task.depends if d not in done_ids(tasks)]
    if waiting:
        raise HQError(f"{task.id} is waiting on {', '.join(waiting)}")
    task.meta["claimed_by"] = agent
    task.meta["claimed_at"] = now_stamp()
    move(task, "active", f"claimed by {agent}")
    print(f"Claimed {task.id}: {rel(task.path)}")
    return 0


def cmd_submit(args: argparse.Namespace) -> int:
    agent = require_agent(args.agent)
    task = find_task(load_board(), args.task_id)
    expect_column(task, "active")
    if task.meta.get("claimed_by") != agent:
        raise HQError(f"{task.id} is claimed by {task.meta.get('claimed_by')}, not {agent}")
    report = COMMENT_RE.sub("", task.section("Report") or "").strip()
    if not report or REPORT_PLACEHOLDER in report:
        raise HQError(f"fill in the Report section of {rel(task.path)} before submitting")
    task.meta["submitted_at"] = now_stamp()
    move(task, "review", f"submitted by {agent}")
    print(f"Submitted {task.id} for review: {rel(task.path)}")
    return 0


def cmd_block(args: argparse.Namespace) -> int:
    agent = require_agent(args.agent, allow_planner=True)
    task = find_task(load_board(), args.task_id)
    if agent == PLANNER:
        expect_column(task, "inbox", "active")
    else:
        expect_column(task, "active")
        if task.meta.get("claimed_by") != agent:
            raise HQError(f"{task.id} is claimed by {task.meta.get('claimed_by')}, not {agent}")
        if task.meta.get("assignee") == ANY_AGENT:
            task.meta["assignee"] = agent  # the agent with the context resumes it
    reason = one_line(args.reason)
    task.meta["blocked_reason"] = reason
    move(task, "blocked", f"blocked by {agent}: {reason}")
    print(f"Blocked {task.id}: {rel(task.path)}")
    return 0


def cmd_unblock(args: argparse.Namespace) -> int:
    task = find_task(load_board(), args.task_id)
    expect_column(task, "blocked")
    if args.note:
        task.append_to_section("Planner feedback", f"- {now_stamp()} | unblocked: {one_line(args.note)}")
    for key in ("blocked_reason", "claimed_by", "claimed_at"):
        task.meta[key] = ""
    move(task, "inbox", "unblocked by planner")
    print(f"Unblocked {task.id}; back in the inbox: {rel(task.path)}")
    return 0


def cmd_verify(args: argparse.Namespace) -> int:
    agent = require_agent(args.agent)
    task = find_task(load_board(), args.task_id)
    expect_column(task, "review")
    if task.meta.get("claimed_by") == agent:
        raise HQError(f"{agent} did {task.id}; verification must come from another agent")
    stamp = now_stamp()
    task.meta["verified"] = args.verdict
    task.meta["verified_by"] = agent
    task.meta["verified_at"] = stamp
    task.append_to_section("Verification", f"- {stamp} | {agent}: {args.verdict.upper()}: {one_line(args.note)}")
    task.log(f"verified by {agent}: {args.verdict}")
    task.save()
    print(f"Recorded {args.verdict.upper()} for {task.id}: {rel(task.path)}")
    return 0


def cmd_accept(args: argparse.Namespace) -> int:
    task = find_task(load_board(), args.task_id)
    expect_column(task, "review")
    event = "accepted by planner"
    if needs_verification(task):
        state = {"fail": "verification failed"}.get(task.meta.get("verified", ""), "not verified yet")
        if not args.override:
            raise HQError(f"{task.id} needs a passing verification first ({state}); "
                          "wait for sentinel, or use --override \"<reason>\"")
        task.append_to_section("Planner feedback",
                               f"- {now_stamp()} | accepted without passing verification ({state}): "
                               f"{one_line(args.override)}")
        event = "accepted by planner, verification overridden"
    if args.note:
        task.append_to_section("Planner feedback", f"- {now_stamp()} | accepted: {one_line(args.note)}")
    task.meta["accepted_at"] = now_stamp()
    move(task, "done", event)
    print(f"Accepted {task.id}: {rel(task.path)}")
    return 0


def cmd_reject(args: argparse.Namespace) -> int:
    task = find_task(load_board(), args.task_id)
    expect_column(task, "review")
    rework = int(task.meta.get("rework") or 0) + 1
    task.meta["rework"] = str(rework)
    if task.meta.get("assignee") == ANY_AGENT and task.meta.get("claimed_by"):
        task.meta["assignee"] = task.meta["claimed_by"]  # same worker fixes it
    # Reworked output is new output, so it needs a fresh verification.
    for key in ("claimed_by", "claimed_at", "submitted_at", "verified", "verified_by", "verified_at"):
        if key in task.meta:
            task.meta[key] = ""
    task.append_to_section("Planner feedback", f"- {now_stamp()} | rework {rework}: {one_line(args.reason)}")
    move(task, "inbox", f"sent back for rework {rework} by planner")
    print(f"Rejected {task.id} (rework {rework}); back in the inbox: {rel(task.path)}")
    return 0


def cmd_validate(args: argparse.Namespace) -> int:
    problems: list[str] = []
    tasks: list[Task] = []
    for column in COLUMNS:
        for path in sorted((board_dir() / column).glob("*.md")):
            try:
                tasks.append(Task.load(path))
            except HQError as exc:
                problems.append(str(exc))
    agents = set(roster()) | {ANY_AGENT}
    locations: dict[str, list[str]] = {}
    for task in tasks:
        where = rel(task.path)
        meta = task.meta
        missing = [field for field in REQUIRED_FIELDS if not meta.get(field)]
        if missing:
            problems.append(f"{where}: missing fields: {', '.join(missing)}")
        if not TASK_ID_RE.match(task.id):
            problems.append(f"{where}: bad id {task.id!r}")
        elif not task.path.name.startswith(task.id + "-"):
            problems.append(f"{where}: filename should start with {task.id}-")
        locations.setdefault(task.id, []).append(where)
        if meta.get("status") != task.column:
            problems.append(f"{where}: status is {meta.get('status')!r} but the file is in {task.column}/")
        if meta.get("priority") not in PRIORITIES:
            problems.append(f"{where}: priority must be one of {', '.join(PRIORITIES)}")
        if meta.get("autonomy") not in AUTONOMY_LEVELS:
            problems.append(f"{where}: autonomy must be one of {', '.join(AUTONOMY_LEVELS)}")
        if meta.get("assignee") not in agents:
            problems.append(f"{where}: assignee {meta.get('assignee')!r} is not on the roster")
        if "verify" in meta and meta["verify"] not in VERIFY_LEVELS:
            problems.append(f"{where}: verify must be one of {', '.join(VERIFY_LEVELS)}")
        if meta.get("verified") and meta["verified"] not in VERDICTS:
            problems.append(f"{where}: verified must be one of {', '.join(VERDICTS)}")
        if task.column == "active" and not meta.get("claimed_by"):
            problems.append(f"{where}: active but has no claimed_by")
        if task.column == "inbox":
            problems.extend(f"{where}: {issue}" for issue in readiness_issues(task))
    for task_id, wheres in locations.items():
        if len(wheres) > 1:
            problems.append(f"{task_id} appears {len(wheres)} times: {', '.join(wheres)}")
    for task in tasks:
        for dep in task.depends:
            if dep not in locations:
                problems.append(f"{rel(task.path)}: depends on unknown task {dep}")
    if problems:
        print(f"{len(problems)} problem(s):")
        for problem in problems:
            print(f"  - {problem}")
        return 1
    print(f"Board OK: {len(tasks)} task(s); agents: {', '.join(sorted(agents - {ANY_AGENT}))}")
    return 0


# --------------------------------------------------------------------------- CLI

def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="hq", description="Agent HQ mission board.")
    sub = parser.add_subparsers(dest="command", required=True, metavar="command")

    p = sub.add_parser("status", help="show the board")
    p.add_argument("--agent", help="only show tasks for this agent")
    p.add_argument("--all", action="store_true", help="include done tasks")
    p.add_argument("--stale-hours", type=float, default=24,
                   help="flag active tasks claimed longer ago than this (default 24)")
    p.set_defaults(func=cmd_status)

    p = sub.add_parser("validate", help="check every task file; exit 1 on problems")
    p.set_defaults(func=cmd_validate)

    p = sub.add_parser("new", help="planner: create a task in the inbox")
    p.add_argument("title")
    p.add_argument("--assignee", required=True, help="agent name, or 'any'")
    p.add_argument("--priority", default="P2", choices=PRIORITIES)
    p.add_argument("--autonomy", default="read", choices=AUTONOMY_LEVELS)
    p.add_argument("--mission", help="mission id, e.g. M-001")
    p.add_argument("--depends", help="comma-separated task ids, e.g. T-0003,T-0004")
    p.add_argument("--due", help="YYYY-MM-DD")
    p.add_argument("--verify", choices=VERIFY_LEVELS,
                   help="independent check before acceptance (default: required for P0/P1 and act)")
    p.set_defaults(func=cmd_new)

    p = sub.add_parser("next", help="worker: show the next task to work on")
    p.add_argument("--agent", required=True)
    p.add_argument("--all", action="store_true", help="list every ready task, not just the first")
    p.add_argument("--verify", action="store_true",
                   help="verifier: list submitted tasks waiting for verification instead")
    p.set_defaults(func=cmd_next)

    p = sub.add_parser("verify", help="verifier: record a pass or fail for a task in review")
    p.add_argument("task_id")
    p.add_argument("--agent", required=True)
    p.add_argument("--verdict", required=True, choices=VERDICTS)
    p.add_argument("--note", required=True, help="one line; details go in verifications/T-XXXX.md")
    p.set_defaults(func=cmd_verify)

    p = sub.add_parser("claim", help="worker: move a task from inbox to active")
    p.add_argument("task_id")
    p.add_argument("--agent", required=True)
    p.set_defaults(func=cmd_claim)

    p = sub.add_parser("submit", help="worker: move your active task to review")
    p.add_argument("task_id")
    p.add_argument("--agent", required=True)
    p.set_defaults(func=cmd_submit)

    p = sub.add_parser("block", help="worker or planner: park a task with a question")
    p.add_argument("task_id")
    p.add_argument("--agent", required=True, help="agent name, or 'planner'")
    p.add_argument("--reason", required=True)
    p.set_defaults(func=cmd_block)

    p = sub.add_parser("unblock", help="planner: return a blocked task to the inbox")
    p.add_argument("task_id")
    p.add_argument("--note", help="the answer or change that unblocks it")
    p.set_defaults(func=cmd_unblock)

    p = sub.add_parser("accept", help="planner: move a reviewed task to done")
    p.add_argument("task_id")
    p.add_argument("--note")
    p.add_argument("--override", help="reason to accept a required task without a passing verification")
    p.set_defaults(func=cmd_accept)

    p = sub.add_parser("reject", help="planner: send a reviewed task back for rework")
    p.add_argument("task_id")
    p.add_argument("--reason", required=True)
    p.set_defaults(func=cmd_reject)

    return parser


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    args = build_parser().parse_args(argv)
    if not board_dir().is_dir():
        print(f"ERROR: no board/ folder in {board_root()}. Run hq from the board repository, "
              "or set HQ_BOARD.", file=sys.stderr)
        return 1
    try:
        return args.func(args)
    except HQError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
