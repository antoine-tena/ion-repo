import pytest

from ion_repo import doctor
from ion_repo.doctor import Finding, Level


def test_doctor_accepts_prek_or_pre_commit(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(doctor, "_tool", lambda name, **kwargs: Finding(Level.OK, name, "4.0"))

    monkeypatch.setattr(doctor, "hook_runner", lambda: "pre-commit")
    finding = doctor._hook_runner()
    assert finding.level is Level.OK
    assert "prek is faster" in finding.detail

    monkeypatch.setattr(doctor, "hook_runner", lambda: "prek")
    assert doctor._hook_runner().detail == "4.0"
