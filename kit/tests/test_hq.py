"""Tests for the agent-hq board CLI. Each test gets its own copy of the example board."""

from __future__ import annotations

import importlib.util
import shutil
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("hq", ROOT / "tools" / "hq.py")
hq = importlib.util.module_from_spec(spec)
spec.loader.exec_module(hq)


@pytest.fixture
def board(tmp_path, monkeypatch):
    dest = tmp_path / "boardrepo"
    shutil.copytree(ROOT / "example-board", dest)
    monkeypatch.setenv("HQ_BOARD", str(dest))
    return dest


def run(argv):
    return hq.main(argv)


def task_path(board: Path, column: str, task_id: str) -> Path:
    matches = list((board / "board" / column).glob(f"{task_id}-*.md"))
    assert len(matches) == 1, matches
    return matches[0]


def fill_report(path: Path, text: str = "Drafted the sketch in the report.") -> None:
    body = path.read_text(encoding="utf-8")
    body = body.replace("_Worker: replace this line with your report._", text)
    path.write_text(body, encoding="utf-8")


def test_example_board_validates(board, capsys):
    assert run(["validate"]) == 0
    out = capsys.readouterr().out
    assert "Board OK: 3 task(s)" in out
    for name in ("chief", "forge", "ledger", "merchant", "scout", "sentinel"):
        assert name in out


def test_status_lists_open_columns(board, capsys):
    assert run(["status"]) == 0
    out = capsys.readouterr().out
    assert "inbox: 1" in out
    assert "active: 1" in out
    assert "review: 1" in out
    assert "T-0001" in out
    assert "T-0002" in out
    assert "T-0003" in out


def test_status_filters_by_agent(board, capsys):
    assert run(["status", "--agent", "forge"]) == 0
    out = capsys.readouterr().out
    assert "T-0002" in out
    assert "T-0001" not in out


def test_next_for_scout_is_the_inbox_task(board, capsys):
    assert run(["next", "--agent", "scout"]) == 0
    assert "NEXT T-0001" in capsys.readouterr().out


def test_next_for_forge_is_the_active_task(board, capsys):
    assert run(["next", "--agent", "forge"]) == 0
    assert "ACTIVE T-0002" in capsys.readouterr().out


def test_next_for_merchant_is_empty(board, capsys):
    assert run(["next", "--agent", "merchant"]) == 0
    assert "NO_WORK" in capsys.readouterr().out


def test_next_verify_skips_own_work(board, capsys):
    assert run(["next", "--verify", "--agent", "scout"]) == 0
    assert "NO_WORK" in capsys.readouterr().out
    assert run(["next", "--verify", "--agent", "sentinel"]) == 0
    assert "VERIFY T-0003" in capsys.readouterr().out


def test_claim_moves_inbox_task_and_blocks_a_second(board, capsys):
    assert run(["claim", "T-0001", "--agent", "scout"]) == 0
    assert task_path(board, "active", "T-0001").is_file()
    assert run(["new", "Second note", "--assignee", "scout"]) == 0
    capsys.readouterr()
    assert run(["claim", "T-0004", "--agent", "scout"]) == 1
    err = capsys.readouterr().err
    assert "already has T-0001 active" in err


def test_claim_rejects_the_wrong_agent(board, capsys):
    assert run(["claim", "T-0001", "--agent", "forge"]) == 1
    assert "assigned to scout" in capsys.readouterr().err


def test_submit_requires_a_report_then_moves_to_review(board, capsys):
    assert run(["submit", "T-0002", "--agent", "forge"]) == 1
    assert "Report" in capsys.readouterr().err
    fill_report(task_path(board, "active", "T-0002"))
    assert run(["submit", "T-0002", "--agent", "forge"]) == 0
    path = task_path(board, "review", "T-0002")
    assert "status: review" in path.read_text(encoding="utf-8")


def test_verifier_cannot_pass_their_own_work(board, capsys):
    assert run(["verify", "T-0003", "--agent", "scout", "--verdict", "pass", "--note", "looks fine"]) == 1
    assert "another agent" in capsys.readouterr().err


def test_accept_waits_for_a_passing_verification(board, capsys):
    assert run(["accept", "T-0003"]) == 1
    assert "passing verification" in capsys.readouterr().err
    assert run(["verify", "T-0003", "--agent", "sentinel", "--verdict", "pass", "--note", "checklist met"]) == 0
    assert run(["accept", "T-0003", "--note", "ship it"]) == 0
    text = task_path(board, "done", "T-0003").read_text(encoding="utf-8")
    assert "status: done" in text
    assert "verified: pass" in text


def test_accept_override_is_recorded(board, capsys):
    assert run(["accept", "T-0003", "--override", "owner asked to close the sample"]) == 0
    text = task_path(board, "done", "T-0003").read_text(encoding="utf-8")
    assert "verification overridden" in text
    assert "owner asked to close the sample" in text


def test_reject_returns_work_to_the_inbox(board, capsys):
    assert run(["reject", "T-0003", "--reason", "checklist item two is missing"]) == 0
    text = task_path(board, "inbox", "T-0003").read_text(encoding="utf-8")
    assert "status: inbox" in text
    assert "rework: 1" in text
    assert "claimed_by:" in text
    assert "checklist item two is missing" in text


def test_block_and_unblock(board, capsys):
    assert run(["block", "T-0002", "--agent", "forge", "--reason", "need a term defined"]) == 0
    text = task_path(board, "blocked", "T-0002").read_text(encoding="utf-8")
    assert "blocked_reason: need a term defined" in text
    assert run(["unblock", "T-0002", "--note", "use the glossary in the brief"]) == 0
    text = task_path(board, "inbox", "T-0002").read_text(encoding="utf-8")
    assert "status: inbox" in text
    assert "claimed_by: forge" not in text
    assert "blocked_reason:" in text


def test_planner_can_block_from_the_inbox(board, capsys):
    assert run(["block", "T-0001", "--agent", "planner", "--reason", "hold for the owner"]) == 0
    assert task_path(board, "blocked", "T-0001").is_file()


def test_new_task_uses_the_template_and_the_next_id(board, capsys):
    assert run(["new", "Name the audience", "--assignee", "merchant", "--priority", "P2"]) == 0
    out = capsys.readouterr().out
    assert "Created T-0004" in out
    text = task_path(board, "inbox", "T-0004").read_text(encoding="utf-8")
    assert "{{" not in text
    assert "assignee: merchant" in text
    assert "/...`" in text
    assert run(["validate"]) == 1
    assert "Acceptance criteria" in capsys.readouterr().out


def test_new_rejects_an_unknown_dependency(board, capsys):
    assert run(["new", "Later", "--assignee", "any", "--depends", "T-0099"]) == 1
    assert "unknown tasks" in capsys.readouterr().err


def test_validate_reports_a_bad_priority(board, capsys):
    path = task_path(board, "inbox", "T-0001")
    path.write_text(path.read_text(encoding="utf-8").replace("priority: P2", "priority: P9"), encoding="utf-8")
    assert run(["validate"]) == 1
    assert "priority" in capsys.readouterr().out


def test_fail_verdict_stays_in_review(board, capsys):
    assert run(["verify", "T-0003", "--agent", "sentinel", "--verdict", "fail", "--note", "item three is vague"]) == 0
    text = task_path(board, "review", "T-0003").read_text(encoding="utf-8")
    assert "verified: fail" in text
    assert "FAIL" in text


def test_missing_board_is_an_error(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("HQ_BOARD", str(tmp_path))
    assert run(["status"]) == 1
    assert "no board/ folder" in capsys.readouterr().err
