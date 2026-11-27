#!/usr/bin/env python3
"""Timetable Generator — automatically generate class timetables
while avoiding scheduling conflicts.

Service layer: pure functions owning the data and rules. The CLI and
the Flask app (``app.py``) both call these functions.

The generator is a greedy scheduler: each class needs a number of
weekly sessions; a session is placed in the first free slot where
neither the teacher, the room nor the class group is already busy.
Conflicts that cannot be placed are reported instead of silently
dropped. Data lives in ``timetable.json``. Standard library only.
"""

from __future__ import annotations

import argparse
import json
import os
import sys

DATA_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                         "timetable.json")

DAYS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday")
SLOTS = ("08:00–09:00", "09:00–10:00", "10:00–11:00", "11:00–12:00",
         "12:00–13:00", "13:00–14:00", "14:00–15:00", "15:00–16:00")


class TimetableError(ValueError):
    """Raised on invalid input or a missing record."""


def demo_data() -> dict:
    """Small realistic demo dataset (clearly marked demo data)."""
    return {
        "teachers": [
            {"id": 1, "name": "Dr. Sara Ali"},
            {"id": 2, "name": "Mr. Ahmed Raza"},
            {"id": 3, "name": "Ms. Fatima Noor"},
        ],
        "rooms": [
            {"id": 1, "name": "Room 101", "capacity": 60},
            {"id": 2, "name": "Lab 201", "capacity": 50},
            {"id": 3, "name": "Room 102", "capacity": 60},
        ],
        "groups": [
            {"id": 1, "name": "BSSE-7A", "size": 45},
            {"id": 2, "name": "BSSE-7B", "size": 40},
        ],
        "classes": [
            {"id": 1, "subject": "Advanced Web Technologies",
             "teacher_id": 1, "group_id": 1, "room_id": 2,
             "sessions_per_week": 3},
            {"id": 2, "subject": "Parallel & Distributed Computing",
             "teacher_id": 2, "group_id": 1, "room_id": 1,
             "sessions_per_week": 2},
            {"id": 3, "subject": "Communication Skills",
             "teacher_id": 3, "group_id": 1, "room_id": 3,
             "sessions_per_week": 2},
            {"id": 4, "subject": "Advanced Web Technologies",
             "teacher_id": 1, "group_id": 2, "room_id": 2,
             "sessions_per_week": 3},
        ],
        "timetable": [],
    }


def empty_data() -> dict:
    """Return an empty store."""
    return {"teachers": [], "rooms": [], "groups": [], "classes": [],
            "timetable": []}


def load_data() -> dict:
    """Load the store, seeding demo data on first run."""
    if not os.path.exists(DATA_FILE):
        data = demo_data()
        save_data(data)
        return data
    with open(DATA_FILE, "r", encoding="utf-8") as f:
        try:
            data = json.load(f)
        except json.JSONDecodeError:
            print(f"Warning: {DATA_FILE} is corrupted; starting fresh.",
                  file=sys.stderr)
            return empty_data()
    for key in empty_data():
        data.setdefault(key, [])
    return data


def save_data(data: dict) -> None:
    """Persist the store as indented JSON."""
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)


def _next_id(items: list[dict]) -> int:
    return max((i["id"] for i in items), default=0) + 1


def _find(items: list[dict], item_id: int) -> dict | None:
    return next((i for i in items if i["id"] == item_id), None)


def _require(items: list[dict], item_id: int, what: str) -> dict:
    item = _find(items, item_id)
    if item is None:
        raise TimetableError(f"No {what} with id {item_id}.")
    return item


def _non_empty(value: str, name: str) -> str:
    value = (value or "").strip()
    if not value:
        raise TimetableError(f"{name} is required.")
    return value


# ---------------------------------------------------------------------------
# Setup data
# ---------------------------------------------------------------------------

def add_teacher(name: str) -> dict:
    """Add a teacher and return them."""
    data = load_data()
    teacher = {"id": _next_id(data["teachers"]), "name": _non_empty(name, "Name")}
    data["teachers"].append(teacher)
    save_data(data)
    return teacher


def add_room(name: str, capacity: int) -> dict:
    """Add a room and return it."""
    if capacity < 1:
        raise TimetableError("Capacity must be at least 1.")
    data = load_data()
    room = {"id": _next_id(data["rooms"]), "name": _non_empty(name, "Name"),
            "capacity": capacity}
    data["rooms"].append(room)
    save_data(data)
    return room


def add_group(name: str, size: int) -> dict:
    """Add a class group and return it."""
    if size < 1:
        raise TimetableError("Group size must be at least 1.")
    data = load_data()
    group = {"id": _next_id(data["groups"]), "name": _non_empty(name, "Name"),
             "size": size}
    data["groups"].append(group)
    save_data(data)
    return group


def add_class(subject: str, teacher_id: int, group_id: int, room_id: int,
              sessions_per_week: int) -> dict:
    """Add a class (subject + teacher + group + room) and return it."""
    subject = _non_empty(subject, "Subject")
    if sessions_per_week < 1 or sessions_per_week > 10:
        raise TimetableError("Sessions per week must be 1–10.")
    data = load_data()
    teacher = _require(data["teachers"], teacher_id, "teacher")
    group = _require(data["groups"], group_id, "group")
    room = _require(data["rooms"], room_id, "room")
    if room["capacity"] < group["size"]:
        raise TimetableError(
            f"Room {room['name']} (capacity {room['capacity']}) is too "
            f"small for group {group['name']} ({group['size']} students).")
    cls = {"id": _next_id(data["classes"]), "subject": subject,
           "teacher_id": teacher["id"], "group_id": group["id"],
           "room_id": room["id"], "sessions_per_week": sessions_per_week}
    data["classes"].append(cls)
    save_data(data)
    return cls


def delete_class(class_id: int) -> dict:
    """Delete a class."""
    data = load_data()
    cls = _require(data["classes"], class_id, "class")
    data["classes"].remove(cls)
    save_data(data)
    return cls


# ---------------------------------------------------------------------------
# Generator (pure: takes classes, returns entries + unplaced)
# ---------------------------------------------------------------------------

def generate(classes: list[dict]) -> dict:
    """Generate a conflict-free timetable for ``classes``.

    Returns ``{"entries": [...], "unplaced": [...]}``. An entry is
    ``{"class_id", "day", "slot"}``. A class is unplaced when no free
    slot exists for one of its sessions (teacher, room and group
    must all be free in that slot).
    """
    busy_teacher: set[tuple[str, str, int]] = set()
    busy_room: set[tuple[str, str, int]] = set()
    busy_group: set[tuple[str, str, int]] = set()
    entries: list[dict] = []
    unplaced: list[dict] = []
    # Hardest first: most sessions per week.
    for cls in sorted(classes, key=lambda c: -c["sessions_per_week"]):
        placed = 0
        for day in DAYS:
            if placed >= cls["sessions_per_week"]:
                break
            for slot in SLOTS:
                if placed >= cls["sessions_per_week"]:
                    break
                key_t = (day, slot, cls["teacher_id"])
                key_r = (day, slot, cls["room_id"])
                key_g = (day, slot, cls["group_id"])
                if key_t in busy_teacher or key_r in busy_room \
                        or key_g in busy_group:
                    continue
                busy_teacher.add(key_t)
                busy_room.add(key_r)
                busy_group.add(key_g)
                entries.append({"class_id": cls["id"], "day": day,
                                "slot": slot})
                placed += 1
        if placed < cls["sessions_per_week"]:
            unplaced.append({"class_id": cls["id"],
                             "subject": cls["subject"],
                             "missing": cls["sessions_per_week"] - placed})
    return {"entries": entries, "unplaced": unplaced}


def generate_and_save() -> dict:
    """Generate from the stored classes, save and return the result."""
    data = load_data()
    result = generate(data["classes"])
    data["timetable"] = result["entries"]
    save_data(data)
    return result


def check_conflicts(entries: list[dict], classes: list[dict]) -> list[str]:
    """Verify a timetable: return a list of conflict descriptions."""
    by_id = {c["id"]: c for c in classes}
    seen: dict[tuple, int] = {}
    problems = []
    for entry in entries:
        cls = by_id.get(entry["class_id"])
        if cls is None:
            problems.append(f"Entry for unknown class {entry['class_id']}.")
            continue
        for kind, who in (("teacher", cls["teacher_id"]),
                          ("room", cls["room_id"]),
                          ("group", cls["group_id"])):
            key = (kind, who, entry["day"], entry["slot"])
            if key in seen:
                problems.append(
                    f"{kind} {who} double-booked on {entry['day']} "
                    f"{entry['slot']} (classes {seen[key]} and "
                    f"{cls['id']}).")
            seen[key] = cls["id"]
    return problems


def grid(group_id: int | None = None) -> dict:
    """Return the timetable as a day x slot grid for one group (or all)."""
    data = load_data()
    by_id = {c["id"]: c for c in data["classes"]}
    teachers = {t["id"]: t["name"] for t in data["teachers"]}
    rooms = {r["id"]: r["name"] for r in data["rooms"]}
    groups = {g["id"]: g["name"] for g in data["groups"]}
    cells: dict[tuple[str, str], list[dict]] = {}
    for entry in data["timetable"]:
        cls = by_id.get(entry["class_id"])
        if cls is None:
            continue
        if group_id is not None and cls["group_id"] != group_id:
            continue
        cells.setdefault((entry["day"], entry["slot"]), []).append(
            {"subject": cls["subject"],
             "teacher": teachers.get(cls["teacher_id"], "?"),
             "room": rooms.get(cls["room_id"], "?"),
             "group": groups.get(cls["group_id"], "?")})
    return {"cells": cells, "groups": data["groups"]}


def stats() -> dict[str, int]:
    """Return headline counts."""
    data = load_data()
    return {"teachers": len(data["teachers"]),
            "rooms": len(data["rooms"]),
            "groups": len(data["groups"]),
            "classes": len(data["classes"]),
            "sessions": len(data["timetable"])}


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def cmd_teacher(args) -> int:
    try:
        if args.action == "add":
            t = add_teacher(args.name)
            print(f"Added teacher [{t['id']}] {t['name']}.")
        else:
            data = load_data()
            for t in data["teachers"]:
                print(f"[{t['id']}] {t['name']}")
    except TimetableError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    return 0


def cmd_room(args) -> int:
    try:
        if args.action == "add":
            r = add_room(args.name, args.capacity)
            print(f"Added room [{r['id']}] {r['name']} "
                  f"(capacity {r['capacity']}).")
        else:
            data = load_data()
            for r in data["rooms"]:
                print(f"[{r['id']}] {r['name']} (capacity {r['capacity']})")
    except TimetableError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    return 0


def cmd_group(args) -> int:
    try:
        if args.action == "add":
            g = add_group(args.name, args.size)
            print(f"Added group [{g['id']}] {g['name']} "
                  f"({g['size']} students).")
        else:
            data = load_data()
            for g in data["groups"]:
                print(f"[{g['id']}] {g['name']} ({g['size']} students)")
    except TimetableError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    return 0


def cmd_class(args) -> int:
    try:
        if args.action == "add":
            c = add_class(args.subject, args.teacher, args.group,
                          args.room, args.sessions)
            print(f"Added class [{c['id']}] {c['subject']} "
                  f"({c['sessions_per_week']} sessions/week).")
        elif args.action == "delete":
            c = delete_class(args.id)
            print(f"Deleted class [{c['id']}] {c['subject']}.")
        else:
            data = load_data()
            if not data["classes"]:
                print("No classes yet.")
            for c in data["classes"]:
                print(f"[{c['id']}] {c['subject']} — teacher "
                      f"{c['teacher_id']}, group {c['group_id']}, room "
                      f"{c['room_id']}, {c['sessions_per_week']}/week")
    except TimetableError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    return 0


def cmd_generate(args) -> int:
    result = generate_and_save()
    data = load_data()
    problems = check_conflicts(data["timetable"], data["classes"])
    print(f"Generated {len(result['entries'])} session(s).")
    if result["unplaced"]:
        print("Could not place all sessions:")
        for u in result["unplaced"]:
            print(f"  {u['subject']} (class {u['class_id']}): "
                  f"{u['missing']} session(s) unplaced")
    if problems:
        print("Conflicts found:")
        for p in problems:
            print(f"  {p}")
    else:
        print("No conflicts.")
    return 0


def cmd_show(args) -> int:
    data = load_data()
    result = grid(args.group)
    if not data["timetable"]:
        print("No timetable yet — run 'generate' first.")
        return 0
    for day in DAYS:
        print(day)
        for slot in SLOTS:
            for cell in result["cells"].get((day, slot), []):
                print(f"  {slot}  {cell['subject']} — {cell['teacher']} "
                      f"({cell['room']}, {cell['group']})")
    return 0


def build_parser() -> argparse.ArgumentParser:
    """Build the command-line argument parser."""
    parser = argparse.ArgumentParser(
        prog="timetable.py",
        description="Timetable Generator — generate class timetables "
                    "while avoiding scheduling conflicts.")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("teacher", help="Add or list teachers.")
    p.add_argument("action", choices=("add", "list"))
    p.add_argument("--name")
    p.set_defaults(func=cmd_teacher)

    p = sub.add_parser("room", help="Add or list rooms.")
    p.add_argument("action", choices=("add", "list"))
    p.add_argument("--name"); p.add_argument("--capacity", type=int, default=60)
    p.set_defaults(func=cmd_room)

    p = sub.add_parser("group", help="Add or list class groups.")
    p.add_argument("action", choices=("add", "list"))
    p.add_argument("--name"); p.add_argument("--size", type=int, default=30)
    p.set_defaults(func=cmd_group)

    p = sub.add_parser("class", help="Add, list or delete classes.")
    p.add_argument("action", choices=("add", "list", "delete"))
    p.add_argument("--subject"); p.add_argument("--teacher", type=int)
    p.add_argument("--group", type=int); p.add_argument("--room", type=int)
    p.add_argument("--sessions", type=int, default=2)
    p.add_argument("--id", type=int)
    p.set_defaults(func=cmd_class)

    p = sub.add_parser("generate", help="Generate the timetable.")
    p.set_defaults(func=cmd_generate)

    p = sub.add_parser("show", help="Show the generated timetable.")
    p.add_argument("--group", type=int, help="Filter to one group id.")
    p.set_defaults(func=cmd_show)
    return parser


def main(argv: list[str] | None = None) -> int:
    """Entry point for the command-line app."""
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
