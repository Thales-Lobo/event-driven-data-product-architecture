"""The PLAN.md / GitHub agreement check (#67): parsing and rules, no network."""

from __future__ import annotations

from typing import Any

import check_plan_sync as cps

PLAN = """\
- Active issue: #67 ci: the check
- Last merged PR: #72 test: pytest scaffold
- Done: #11 ✓ and #72 ✓; open: #12
- Not refs: &#35;5 http://x/y#9 abc#4
"""


def _state(**overrides: Any) -> cps.GitHubState:
    values: dict[str, Any] = {
        "states": {67: "OPEN", 11: "CLOSED", 72: "MERGED", 12: "OPEN"},
        "head_pr": 72,
        "head_pr_closes": frozenset({11}),
    }
    values.update(overrides)
    return cps.GitHubState(**values)


def _messages(problems: list[cps.Problem]) -> list[str]:
    return [problem.message for problem in problems]


def test_parse_collects_refs_with_ticks_and_lines_but_not_the_last_merged_line() -> None:
    plan = cps.parse_plan(PLAN)
    assert plan.last_merged == 72
    assert plan.last_merged_line == 2
    assert [(r.number, r.ticked, r.line) for r in plan.refs] == [
        (67, False, 1),
        (11, True, 3),
        (72, True, 3),
        (12, False, 3),
    ]


def test_a_plan_that_matches_github_has_no_problems() -> None:
    assert cps.evaluate(cps.parse_plan(PLAN), _state(), pr=None) == []


def test_a_bare_reference_to_a_merged_pr_is_drift() -> None:
    # The incident that motivated #67: a merged Dependabot PR still listed as pending.
    plan = cps.parse_plan("- Last merged PR: #72 x\n- Pending: Dependabot #2\n")
    problems = cps.evaluate(plan, _state(states={2: "MERGED"}), pr=None)
    assert [(p.line, "#2 is closed or merged" in p.message) for p in problems] == [
        (2, True)
    ]


def test_a_ticked_reference_to_an_open_issue_is_drift() -> None:
    plan = cps.parse_plan("- Last merged PR: #72 x\n- #12 ✓\n")
    assert _messages(cps.evaluate(plan, _state(), pr=None)) == ["#12 ✓ but it is open"]


def test_an_unknown_number_is_reported() -> None:
    plan = cps.parse_plan("- Last merged PR: #72 x\n- #999\n")
    assert _messages(cps.evaluate(plan, _state(), pr=None)) == ["#999 does not exist"]


def test_last_merged_must_be_the_tip_of_main() -> None:
    plan = cps.parse_plan("- Last merged PR: #62 x\n")
    assert _messages(cps.evaluate(plan, _state(), pr=None)) == [
        "Last merged PR is #62, expected #72"
    ]


def test_a_missing_last_merged_line_is_reported() -> None:
    assert _messages(cps.evaluate(cps.parse_plan("- #12\n"), _state(), pr=None)) == [
        "no '- Last merged PR: #N' line"
    ]


def test_issues_closed_by_the_tip_pr_count_as_closed_before_github_catches_up() -> None:
    plan = cps.parse_plan("- Last merged PR: #72 x\n- #11 ✓\n")
    lagging = _state(states={11: "OPEN"}, head_pr_closes=frozenset({11}))
    assert cps.evaluate(plan, lagging, pr=None) == []


def test_on_a_pr_the_plan_describes_the_state_after_the_merge() -> None:
    plan = cps.parse_plan("- Last merged PR: #73 x\n- #67 ✓ (#73 ✓); next #12\n")
    pr_state = _state(
        states={67: "OPEN", 73: "OPEN", 12: "OPEN"},
        pr_files=frozenset({"docs/PLAN.md"}),
        pr_closes=frozenset({67}),
    )
    assert cps.evaluate(plan, pr_state, pr=73) == []


def test_on_a_pr_the_plan_must_name_the_pr_as_last_merged() -> None:
    plan = cps.parse_plan("- Last merged PR: #72 x\n")
    pr_state = _state(pr_files=frozenset({"docs/PLAN.md"}))
    assert _messages(cps.evaluate(plan, pr_state, pr=73)) == [
        "Last merged PR is #72, expected #73"
    ]


def test_on_a_pr_that_does_not_touch_the_plan_the_check_fails() -> None:
    plan = cps.parse_plan("- Last merged PR: #73 x\n")
    problems = cps.evaluate(plan, _state(pr_files=frozenset({"README.md"})), pr=73)
    assert len(problems) == 1
    assert "does not change docs/PLAN.md" in problems[0].message


def test_on_a_pr_an_issue_it_closes_must_be_ticked() -> None:
    plan = cps.parse_plan("- Last merged PR: #73 x\n- Active issue: #67\n")
    pr_state = _state(pr_files=frozenset({"docs/PLAN.md"}), pr_closes=frozenset({67}))
    assert [p.line for p in cps.evaluate(plan, pr_state, pr=73)] == [2]


def test_query_asks_for_each_number_once_and_the_pr_only_when_given() -> None:
    query = cps.build_query([12, 11, 12], pr=None)
    assert query.count("issueOrPullRequest") == 2
    assert "n11:" in query
    assert "pr: pullRequest" not in query
    assert "pr: pullRequest(number: 73)" in cps.build_query([], pr=73)


def test_response_parsing_maps_states_tip_and_pr_details() -> None:
    body = {
        "data": {
            "repository": {
                "n11": {"state": "CLOSED"},
                "n999": None,
                "main": {
                    "target": {
                        "history": {
                            "nodes": [
                                {
                                    "associatedPullRequests": {
                                        "nodes": [
                                            {
                                                "number": 72,
                                                "closingIssuesReferences": {
                                                    "nodes": [{"number": 11}]
                                                },
                                            }
                                        ]
                                    }
                                }
                            ]
                        }
                    }
                },
                "pr": {
                    "files": {"nodes": [{"path": "docs/PLAN.md"}]},
                    "closingIssuesReferences": {"nodes": [{"number": 67}]},
                },
            }
        },
        "errors": [{"type": "NOT_FOUND", "path": ["repository", "n999"]}],
    }
    state = cps.parse_response(body)
    assert state.states == {11: "CLOSED"}
    assert state.head_pr == 72
    assert state.head_pr_closes == frozenset({11})
    assert state.pr_files == frozenset({"docs/PLAN.md"})
    assert state.pr_closes == frozenset({67})


RELEASE_BRANCH = "release-please--branches--main"


def _history(*prs: tuple[int, str] | None) -> dict[str, Any]:
    """A response whose main history is these commits, newest first; None = no PR yet."""
    nodes = [
        {
            "associatedPullRequests": {
                "nodes": []
                if pr is None
                else [
                    {
                        "number": pr[0],
                        "headRefName": pr[1],
                        "closingIssuesReferences": {"nodes": [{"number": pr[0] - 61}]},
                    }
                ]
            }
        }
        for pr in prs
    ]
    return {"data": {"repository": {"main": {"target": {"history": {"nodes": nodes}}}}}}


def test_the_tip_of_main_skips_release_merges() -> None:
    # Merging a release PR changes nothing PLAN.md records (#21).
    state = cps.parse_response(_history((90, RELEASE_BRANCH), (72, "test/m1-x")))
    assert (state.head_pr, state.head_pr_closes) == (72, frozenset({11}))


def test_a_merge_not_yet_associated_with_its_pr_stops_the_search() -> None:
    # Skipping it would mistake the newest merge for the one before it.
    state = cps.parse_response(_history(None, (72, "test/m1-x")))
    assert state.head_pr is None


def test_a_release_pr_is_recognised_by_its_branch() -> None:
    body = _history((72, "test/m1-x"))
    body["data"]["repository"]["pr"] = {"headRefName": RELEASE_BRANCH, "files": None}
    assert cps.parse_response(body).pr_is_release
    body["data"]["repository"]["pr"] = {"headRefName": "ci/m1-x", "files": None}
    assert not cps.parse_response(body).pr_is_release


def test_a_release_pr_is_checked_like_main_and_need_not_touch_the_plan() -> None:
    # release-please rewrites its branch, so it cannot carry a post-merge PLAN.md commit.
    release = _state(pr_files=frozenset({"CHANGELOG.md"}), pr_is_release=True)
    assert cps.evaluate(cps.parse_plan(PLAN), release, pr=90) == []
    assert _messages(cps.evaluate(cps.parse_plan(PLAN), release, pr=None)) == []


def test_a_release_pr_named_in_the_plan_is_rejected_whatever_its_state() -> None:
    # A bare #N for an open release PR turns main red the moment it merges (#104).
    plan = cps.parse_plan("- Last merged PR: #72 x\n- Release: #86\n- Done: #85 ✓\n")
    state = _state(states={86: "OPEN", 85: "MERGED"}, release_prs=frozenset({86, 85}))
    assert [
        (p.line, "is a release PR" in p.message)
        for p in cps.evaluate(plan, state, pr=None)
    ] == [(2, True), (3, True)]


def test_referenced_release_prs_are_recognised_by_their_branch() -> None:
    body = _history((72, "test/m1-x"))
    body["data"]["repository"]["n86"] = {"state": "OPEN", "headRefName": RELEASE_BRANCH}
    body["data"]["repository"]["n12"] = {"state": "OPEN"}  # an issue has no branch
    state = cps.parse_response(body)
    assert state.release_prs == frozenset({86})
    assert state.states == {86: "OPEN", 12: "OPEN"}
