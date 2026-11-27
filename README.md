# Timetable Generator

Automatically generate class timetables while avoiding scheduling conflicts. Data is stored in `timetable.json` next to the code. Use it from the
command line or from the web app below. The project ships with a
small amount of realistic demo data so the interface is not empty
on first run.

## Web app

```bash
cd timetable-generator
pip install -r requirements.txt
python app.py
```

Then open http://127.0.0.1:5000 in your browser. Add teachers, rooms and class groups; define classes with weekly sessions; generate a conflict-free timetable and view it as a day-by-time grid, filtered by group. Set the `PORT`
environment variable to run on a different port.

## Requirements

- Python 3.12+
- Flask (for the web app only; see `requirements.txt`)

## Command line

```bash
cd timetable-generator
python3 timetable.py --help
```

## Commands

### Setup

```bash
python3 timetable.py teacher add --name "Dr. Sara Ali"
python3 timetable.py room add --name "Room 101" --capacity 60
python3 timetable.py group add --name "BSSE-7A" --size 45
python3 timetable.py class add --subject "Advanced Web Technologies" --teacher 1 --group 1 --room 2 --sessions 3
python3 timetable.py class list
```

### Generate and view

```bash
python3 timetable.py generate
python3 timetable.py show
python3 timetable.py show --group 1
```

## Tests

```bash
pip install pytest
python3 -m pytest tests/ -q
```

## Data

Data is saved in `timetable.json` in this folder: teachers, rooms, groups, classes and the generated timetable. The generator places each class's sessions in the first free slot where the teacher, the room and the group are all free (5 days × 8 slots, 08:00–16:00); sessions that cannot be placed are reported instead of silently dropped.
