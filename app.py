#!/usr/bin/env python3
"""Timetable Generator — web UI (Flask).

Reuses the logic in timetable.py; this file only adds HTTP routes
and pages. Run it with:

    pip install -r requirements.txt
    python app.py

Then open http://127.0.0.1:5000 in your browser.
Set the PORT environment variable to use a different port.
The command-line app still works: python3 timetable.py --help
"""

import os
import sys

from flask import Flask, flash, redirect, render_template, request, url_for

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import timetable

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "dev-only-key")

APP_NAME = "Timetable Generator"
APP_TAGLINE = "Class timetables without scheduling conflicts"


@app.context_processor
def inject_globals():
    return {"app_name": APP_NAME, "app_tagline": APP_TAGLINE}


@app.route("/")
def index():
    group_id = request.args.get("group", type=int)
    data = timetable.load_data()
    result = timetable.grid(group_id)
    return render_template("index.html", stats=timetable.stats(),
                           teachers=data["teachers"], rooms=data["rooms"],
                           groups=data["groups"], classes=data["classes"],
                           days=timetable.DAYS, slots=timetable.SLOTS,
                           cells=result["cells"], group_id=group_id)


@app.route("/teacher/add", methods=["POST"])
def add_teacher():
    try:
        teacher = timetable.add_teacher(request.form.get("name", ""))
        flash(f"Added teacher [{teacher['id']}] {teacher['name']}.",
              "success")
    except timetable.TimetableError as exc:
        flash(str(exc), "error")
    return redirect(url_for("index"))


@app.route("/room/add", methods=["POST"])
def add_room():
    try:
        room = timetable.add_room(
            request.form.get("name", ""),
            int(request.form.get("capacity", 60) or 60))
        flash(f"Added room [{room['id']}] {room['name']}.", "success")
    except (timetable.TimetableError, ValueError) as exc:
        flash(str(exc), "error")
    return redirect(url_for("index"))


@app.route("/group/add", methods=["POST"])
def add_group():
    try:
        group = timetable.add_group(
            request.form.get("name", ""),
            int(request.form.get("size", 30) or 30))
        flash(f"Added group [{group['id']}] {group['name']}.", "success")
    except (timetable.TimetableError, ValueError) as exc:
        flash(str(exc), "error")
    return redirect(url_for("index"))


@app.route("/class/add", methods=["POST"])
def add_class():
    try:
        cls = timetable.add_class(
            request.form.get("subject", ""),
            int(request.form.get("teacher_id", 0) or 0),
            int(request.form.get("group_id", 0) or 0),
            int(request.form.get("room_id", 0) or 0),
            int(request.form.get("sessions", 2) or 2))
        flash(f"Added class [{cls['id']}] {cls['subject']}.", "success")
    except (timetable.TimetableError, ValueError) as exc:
        flash(str(exc), "error")
    return redirect(url_for("index"))


@app.route("/class/<int:class_id>/delete", methods=["POST"])
def delete_class(class_id):
    try:
        cls = timetable.delete_class(class_id)
        flash(f"Deleted class [{cls['id']}] {cls['subject']}.", "success")
    except timetable.TimetableError as exc:
        flash(str(exc), "error")
    return redirect(url_for("index"))


@app.route("/generate", methods=["POST"])
def generate():
    result = timetable.generate_and_save()
    data = timetable.load_data()
    problems = timetable.check_conflicts(data["timetable"], data["classes"])
    if result["unplaced"]:
        flash(f"Generated {len(result['entries'])} session(s), but "
              f"{len(result['unplaced'])} class(es) could not be fully "
              f"placed.", "error")
    elif problems:
        flash("Generated, but conflicts were found: "
              + "; ".join(problems), "error")
    else:
        flash(f"Generated {len(result['entries'])} session(s) with no "
              f"conflicts.", "success")
    return redirect(url_for("index"))


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="127.0.0.1", port=port)
