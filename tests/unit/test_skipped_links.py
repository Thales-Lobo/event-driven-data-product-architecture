"""The links the link check skips (#250): each one listed, with why, and none dead."""

from __future__ import annotations

import check_skipped_links as skipped
import pytest

CONFIG = """
exclude = [
  '^https://a\\.example/', # skips one link
  '^https?://(127\\.0\\.0\\.1|localhost)',
]
exclude_path = ["CHANGELOG.md"]
"""

RECORD = """# Testing

### Links the check skips

| Exclusion | What it skips | Why | Checked instead |
|---|---|---|---|
| `^https://a\\.example/` | 1 link | down from the runners | 200 from a workstation |
| `^https?://(127\\.0\\.0\\.1\\|localhost)` | the stack | off | Compose |

## Next
"""

TEXTS = {
    "README.md": "See <https://a.example/page> and <http://localhost:8000/docs>.\n",
}


def test_the_record_and_the_config_agree_and_every_exclusion_skips_a_link() -> None:
    assert skipped.problems(CONFIG, RECORD, TEXTS) == []


def test_an_exclusion_the_record_does_not_list_fails() -> None:
    # The negative control: a pattern added to silence a failing link, and nothing else.
    config = CONFIG.replace("exclude = [", "exclude = [\n  '^https://b\\.example/',")
    texts = {**TEXTS, "docs/X.md": "<https://b.example/x>\n"}
    (problem,) = skipped.problems(config, RECORD, texts)
    assert (
        "excludes '^https://b\\\\.example/', which docs/TESTING.md does not list"
        in problem
    )


def test_a_row_the_config_does_not_have_fails() -> None:
    record = RECORD.replace(
        "| `^https://a\\.example/` |", "| `^https://gone\\.example/` |"
    )
    problems = skipped.problems(CONFIG, record, TEXTS)
    assert any("lists '^https://gone\\\\.example/'" in p for p in problems)


def test_an_exclusion_that_skips_no_link_fails() -> None:
    texts = {"README.md": "Only <http://localhost:8000/docs>.\n"}
    (problem,) = skipped.problems(CONFIG, RECORD, texts)
    assert problem.endswith("which skips no link: remove it")


@pytest.mark.parametrize(
    "text",
    [
        "```sh\ncurl https://a.example/page\n```\n",
        "Run `curl https://a.example/page`.\n",
    ],
)
def test_a_link_in_code_is_not_a_link(text: str) -> None:
    # lychee reads no link inside code, so an exclusion for one would skip nothing.
    assert skipped.links({"README.md": text}) == {}


def test_a_link_in_prose_is_found_without_its_trailing_punctuation() -> None:
    found = skipped.links(
        {"a.md": "See https://a.example/page.", "b.md": "<https://a.example/page>"}
    )
    assert found == {"https://a.example/page": {"a.md", "b.md"}}


def test_the_repository_lists_every_exclusion_and_each_skips_a_link() -> None:
    # The committed config and record, as the unit job checks them on every PR.
    config = (skipped.ROOT / skipped.CONFIG).read_text(encoding="utf-8")
    record = (skipped.ROOT / skipped.RECORD).read_text(encoding="utf-8")
    assert skipped.problems(config, record, skipped.markdown(skipped.ROOT, config)) == []
    assert skipped.listed(record), "the record's table was not found"
