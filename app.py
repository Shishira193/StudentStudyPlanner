import os
from datetime import date
from flask import Flask, render_template, request, redirect, url_for, flash, abort
from database import init_db, get_db

app = Flask(__name__, instance_relative_config=True)
app.config.update(
    SECRET_KEY=os.environ.get("SECRET_KEY", "change-this-secret-key-before-deployment"),
    DATABASE=os.path.join(app.instance_path, "study_planner.db"),
)

os.makedirs(app.instance_path, exist_ok=True)
init_db(app.config["DATABASE"])


def form_value(name):
    return request.form.get(name, "").strip()


def valid_date(value):
    try:
        date.fromisoformat(value)
        return True
    except (TypeError, ValueError):
        return False


@app.route("/")
def dashboard():
    db = get_db(app.config["DATABASE"])
    today = date.today().isoformat()
    subjects = db.execute("SELECT COUNT(*) AS n FROM subjects").fetchone()["n"]
    pending = db.execute(
        "SELECT COUNT(*) AS n FROM assignments WHERE status != 'Completed'"
    ).fetchone()["n"]
    upcoming_exams = db.execute(
        "SELECT COUNT(*) AS n FROM exams WHERE exam_date >= ?", (today,)
    ).fetchone()["n"]
    completed = db.execute(
        "SELECT COUNT(*) AS n FROM study_sessions WHERE status = 'Completed'"
    ).fetchone()["n"]
    today_sessions = db.execute("""
        SELECT s.*, sub.name AS subject_name
        FROM study_sessions s LEFT JOIN subjects sub ON sub.id = s.subject_id
        WHERE s.study_date = ? ORDER BY s.start_time
    """, (today,)).fetchall()
    assignments = db.execute("""
        SELECT a.*, sub.name AS subject_name
        FROM assignments a LEFT JOIN subjects sub ON sub.id = a.subject_id
        WHERE a.status != 'Completed'
        ORDER BY CASE WHEN a.due_date IS NULL THEN 1 ELSE 0 END, a.due_date
        LIMIT 5
    """).fetchall()
    exams = db.execute("""
        SELECT e.*, sub.name AS subject_name
        FROM exams e LEFT JOIN subjects sub ON sub.id = e.subject_id
        WHERE e.exam_date >= ? ORDER BY e.exam_date LIMIT 5
    """, (today,)).fetchall()
    return render_template(
        "dashboard.html", subjects=subjects, pending=pending,
        upcoming_exams=upcoming_exams, completed=completed,
        today_sessions=today_sessions, assignments=assignments, exams=exams,
        today=today
    )


@app.route("/subjects", methods=["GET", "POST"])
def subjects():
    db = get_db(app.config["DATABASE"])
    if request.method == "POST":
        name = form_value("name")
        code = form_value("code")
        instructor = form_value("instructor")
        color = form_value("color") or "#4f46e5"
        if not name:
            flash("Subject name is required.", "error")
        else:
            try:
                db.execute(
                    "INSERT INTO subjects (name, code, instructor, color) VALUES (?, ?, ?, ?)",
                    (name, code or None, instructor or None, color)
                )
                db.commit()
                flash("Subject added successfully.", "success")
                return redirect(url_for("subjects"))
            except Exception:
                db.rollback()
                flash("Could not add subject. Check whether the subject already exists.", "error")
    rows = db.execute("SELECT * FROM subjects ORDER BY name").fetchall()
    return render_template("subjects.html", subjects=rows)


@app.post("/subjects/<int:subject_id>/delete")
def delete_subject(subject_id):
    db = get_db(app.config["DATABASE"])
    db.execute("DELETE FROM subjects WHERE id = ?", (subject_id,))
    db.commit()
    flash("Subject deleted. Related study items will remain without a subject.", "success")
    return redirect(url_for("subjects"))


@app.route("/planner", methods=["GET", "POST"])
def planner():
    db = get_db(app.config["DATABASE"])
    if request.method == "POST":
        title = form_value("title")
        subject_id = request.form.get("subject_id") or None
        study_date = form_value("study_date")
        start_time = form_value("start_time")
        end_time = form_value("end_time")
        notes = form_value("notes")
        if not title or not valid_date(study_date) or not start_time or not end_time:
            flash("Title, valid date, start time and end time are required.", "error")
        elif end_time <= start_time:
            flash("End time must be later than start time.", "error")
        else:
            db.execute("""
                INSERT INTO study_sessions
                (title, subject_id, study_date, start_time, end_time, notes)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (title, subject_id, study_date, start_time, end_time, notes or None))
            db.commit()
            flash("Study session added.", "success")
            return redirect(url_for("planner", selected_date=study_date))

    selected_date = request.args.get("selected_date", date.today().isoformat())
    if not valid_date(selected_date):
        selected_date = date.today().isoformat()
    sessions = db.execute("""
        SELECT s.*, sub.name AS subject_name
        FROM study_sessions s LEFT JOIN subjects sub ON sub.id = s.subject_id
        WHERE s.study_date = ? ORDER BY s.start_time
    """, (selected_date,)).fetchall()
    all_sessions = db.execute("""
        SELECT s.*, sub.name AS subject_name
        FROM study_sessions s LEFT JOIN subjects sub ON sub.id = s.subject_id
        ORDER BY s.study_date DESC, s.start_time DESC LIMIT 100
    """).fetchall()
    subject_rows = db.execute("SELECT * FROM subjects ORDER BY name").fetchall()
    return render_template("planner.html", sessions=sessions, all_sessions=all_sessions,
                           subjects=subject_rows, selected_date=selected_date)


@app.post("/planner/<int:session_id>/complete")
def complete_session(session_id):
    db = get_db(app.config["DATABASE"])
    db.execute("UPDATE study_sessions SET status = 'Completed' WHERE id = ?", (session_id,))
    db.commit()
    flash("Study session marked completed.", "success")
    return redirect(request.referrer or url_for("planner"))


@app.post("/planner/<int:session_id>/delete")
def delete_session(session_id):
    db = get_db(app.config["DATABASE"])
    db.execute("DELETE FROM study_sessions WHERE id = ?", (session_id,))
    db.commit()
    flash("Study session deleted.", "success")
    return redirect(request.referrer or url_for("planner"))


@app.route("/assignments", methods=["GET", "POST"])
def assignments():
    db = get_db(app.config["DATABASE"])
    if request.method == "POST":
        title = form_value("title")
        subject_id = request.form.get("subject_id") or None
        due_date = form_value("due_date") or None
        priority = form_value("priority") or "Medium"
        description = form_value("description")
        if not title:
            flash("Assignment title is required.", "error")
        elif due_date and not valid_date(due_date):
            flash("Please enter a valid due date.", "error")
        elif priority not in ("Low", "Medium", "High"):
            flash("Invalid priority.", "error")
        else:
            db.execute("""
                INSERT INTO assignments (title, subject_id, due_date, priority, description)
                VALUES (?, ?, ?, ?, ?)
            """, (title, subject_id, due_date, priority, description or None))
            db.commit()
            flash("Assignment added.", "success")
            return redirect(url_for("assignments"))
    rows = db.execute("""
        SELECT a.*, sub.name AS subject_name
        FROM assignments a LEFT JOIN subjects sub ON sub.id = a.subject_id
        ORDER BY CASE WHEN a.status = 'Completed' THEN 1 ELSE 0 END,
                 a.due_date IS NULL, a.due_date
    """).fetchall()
    subject_rows = db.execute("SELECT * FROM subjects ORDER BY name").fetchall()
    return render_template("assignments.html", assignments=rows, subjects=subject_rows)


@app.post("/assignments/<int:assignment_id>/complete")
def complete_assignment(assignment_id):
    db = get_db(app.config["DATABASE"])
    db.execute("UPDATE assignments SET status = 'Completed' WHERE id = ?", (assignment_id,))
    db.commit()
    flash("Assignment marked completed.", "success")
    return redirect(url_for("assignments"))


@app.post("/assignments/<int:assignment_id>/delete")
def delete_assignment(assignment_id):
    db = get_db(app.config["DATABASE"])
    db.execute("DELETE FROM assignments WHERE id = ?", (assignment_id,))
    db.commit()
    flash("Assignment deleted.", "success")
    return redirect(url_for("assignments"))


@app.route("/exams", methods=["GET", "POST"])
def exams():
    db = get_db(app.config["DATABASE"])
    if request.method == "POST":
        title = form_value("title")
        subject_id = request.form.get("subject_id") or None
        exam_date = form_value("exam_date")
        exam_time = form_value("exam_time") or None
        location = form_value("location")
        if not title or not valid_date(exam_date):
            flash("Exam title and a valid exam date are required.", "error")
        else:
            db.execute("""
                INSERT INTO exams (title, subject_id, exam_date, exam_time, location)
                VALUES (?, ?, ?, ?, ?)
            """, (title, subject_id, exam_date, exam_time, location or None))
            db.commit()
            flash("Exam added to timetable.", "success")
            return redirect(url_for("exams"))
    rows = db.execute("""
        SELECT e.*, sub.name AS subject_name
        FROM exams e LEFT JOIN subjects sub ON sub.id = e.subject_id
        ORDER BY e.exam_date, e.exam_time
    """).fetchall()
    subject_rows = db.execute("SELECT * FROM subjects ORDER BY name").fetchall()
    return render_template("exams.html", exams=rows, subjects=subject_rows)


@app.post("/exams/<int:exam_id>/delete")
def delete_exam(exam_id):
    db = get_db(app.config["DATABASE"])
    db.execute("DELETE FROM exams WHERE id = ?", (exam_id,))
    db.commit()
    flash("Exam deleted.", "success")
    return redirect(url_for("exams"))


@app.errorhandler(404)
def not_found(_error):
    return render_template("404.html"), 404


if __name__ == "__main__":
    # Local development only. For deployment, use a production WSGI server.
    app.run(debug=os.environ.get("FLASK_DEBUG") == "1")
