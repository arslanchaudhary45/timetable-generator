"""Tests for timetable.py core logic."""

import pytest

import timetable
from timetable import (
    TimetableError, add_class, add_group, add_room, add_teacher,
    check_conflicts, generate,
)


@pytest.fixture(autouse=True)
def _tmp_data(tmp_path, monkeypatch):
    monkeypatch.setattr(timetable, "DATA_FILE",
                        str(tmp_path / "timetable.json"))
    monkeypatch.setattr(timetable, "demo_data", timetable.empty_data)


def _setup():
    t1 = add_teacher("Dr. Sara Ali")
    t2 = add_teacher("Mr. Ahmed Raza")
    r1 = add_room("Room 101", 60)
    r2 = add_room("Lab 201", 50)
    g1 = add_group("BSSE-7A", 45)
    g2 = add_group("BSSE-7B", 40)
    return t1, t2, r1, r2, g1, g2


def test_room_too_small_rejected():
    t1, _, _, _, g1, _ = _setup()
    small = add_room("Tiny Room", 10)
    with pytest.raises(TimetableError):
        add_class("Web Tech", t1["id"], g1["id"], small["id"], 2)


def test_generate_places_all_sessions_without_conflicts():
    t1, t2, r1, r2, g1, g2 = _setup()
    c1 = add_class("Web Tech", t1["id"], g1["id"], r2["id"], 3)
    c2 = add_class("PDC", t2["id"], g1["id"], r1["id"], 2)
    c3 = add_class("Web Tech", t1["id"], g2["id"], r2["id"], 3)
    classes = [c1, c2, c3]
    result = generate(classes)
    assert result["unplaced"] == []
    assert len(result["entries"]) == 8
    assert check_conflicts(result["entries"], classes) == []


def test_generate_reports_unplaceable_sessions():
    t1, _, r1, _, g1, _ = _setup()
    # One teacher, one group, one room, 41 sessions needed but only
    # 40 slots exist in the week (5 days x 8 slots).
    classes = [add_class("Marathon", t1["id"], g1["id"], r1["id"], 10)
               for _ in range(5)]
    result = generate(classes)
    assert result["unplaced"]
    assert sum(u["missing"] for u in result["unplaced"]) == 10


def test_check_conflicts_detects_double_booking():
    t1, _, r1, _, g1, _ = _setup()
    c1 = add_class("A", t1["id"], g1["id"], r1["id"], 1)
    c2 = add_class("B", t1["id"], g1["id"], r1["id"], 1)
    entries = [{"class_id": c1["id"], "day": "Monday",
                "slot": "08:00–09:00"},
               {"class_id": c2["id"], "day": "Monday",
                "slot": "08:00–09:00"}]
    problems = check_conflicts(entries, [c1, c2])
    assert len(problems) == 3  # teacher, room and group all clash
