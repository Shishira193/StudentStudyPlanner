# Student Study Planner

A Flask + SQLite student productivity web app.

## Features
- Dashboard overview
- Subject management
- Daily study sessions with completion tracking
- Assignment management with priority and due dates
- Exam timetable
- Search assignments
- Responsive layout

## Requirements
- Python 3.10+
- pip

## Run on Windows (PowerShell)
```powershell
cd StudentStudyPlanner
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
python app.py
```
Open http://127.0.0.1:5000

If PowerShell blocks activation, use Command Prompt:
```cmd
venv\Scripts\activate
```

## Database
SQLite database is created automatically at `instance/study_planner.db`.

## Deployment notes
- Set a strong random `SECRET_KEY` environment variable.
- Do not set `FLASK_DEBUG=1` in production.
- Install dependencies with `pip install -r requirements.txt`.
- Start with a production WSGI server, for example:
  ```bash
  waitress-serve --host=0.0.0.0 --port=8000 app:app
  ```
- Configure HTTPS and backups on your hosting platform.
- This starter app is intended for a single-user/local student planner and does not include user accounts or per-user data isolation.
