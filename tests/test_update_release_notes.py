"""The notes `ion repo update` shows for the releases it crosses (ion-repo#T-45)."""

from ion_repo.update import release_lines
from ion_repo.versions import ReleaseNotes


def test_one_release_shows_its_whole_entry() -> None:
    notes = [ReleaseNotes("v0.4.1", "d", ["- A.", "- B."])]

    assert release_lines(notes) == ["v0.4.1  d", "- A.", "- B."]


def test_several_releases_give_breaking_changes_first_then_a_note_each() -> None:
    notes = [
        ReleaseNotes("v0.4.2", "d2", ["- A.", "- B."]),
        ReleaseNotes("v0.4.1", "d1", ["- **Breaking**: gone.", "- C."]),
    ]

    assert release_lines(notes) == [
        "v0.4.1: **Breaking**: gone.",
        "",
        "v0.4.2  d2  A. (+1 more)",
        "v0.4.1  d1  C.",
    ]
