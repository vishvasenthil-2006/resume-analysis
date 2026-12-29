import os
import secrets
from functools import wraps
from flask import (
    Flask,
    Response,
    abort,
    flash,
    redirect,
    render_template,
    request,
    send_from_directory,
    session,
    url_for,
)
from werkzeug.security import check_password_hash, generate_password_hash

from config import Config
from db import execute_query, query_all, query_one
from services.analyzer import analyze_resume
from services.extractor import save_and_extract_resume
from services.matcher import match_resume_to_job
from services.scorer import calculate_resume_score
from services.suggestions import generate_suggestions

app = Flask(__name__)
app.config.from_object(Config)
os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)


# ---------------------------------------------------------------------------
# Security: CSRF Protection & Auth Decorators
# ---------------------------------------------------------------------------

def get_csrf_token():
    """Return the per-session CSRF token, creating one if needed."""
    if "csrf_token" not in session:
        session["csrf_token"] = secrets.token_hex(32)
    return session["csrf_token"]


@app.context_processor
def inject_globals():
    """Make csrf_token and current user info available in all templates."""
    return {
        "csrf_token": get_csrf_token,
        "current_user_id": session.get("user_id"),
        "current_user_name": session.get("user_name"),
        "current_user_role": session.get("user_role"),
    }


@app.before_request
def verify_csrf():
    """Validate CSRF token on every POST request."""
    if request.method == "POST":
        token = session.get("csrf_token")
        form_token = request.form.get("csrf_token")
        if not token or not form_token or not secrets.compare_digest(token, form_token):
            abort(403, description="Invalid or missing CSRF token.")


@app.errorhandler(413)
def file_too_large(_error):
    flash("File size exceeds the 5 MB limit.", "danger")
    return redirect(url_for("dashboard"))


def login_required(view_func):
    """Redirect unauthenticated visitors to the login page."""
    @wraps(view_func)
    def wrapped(*args, **kwargs):
        if "user_id" not in session:
            flash("Please log in to continue.", "warning")
            return redirect(url_for("login"))
        return view_func(*args, **kwargs)
    return wrapped


def admin_required(view_func):
    """Allow access only to authenticated administrators."""
    @wraps(view_func)
    def wrapped(*args, **kwargs):
        if "user_id" not in session:
            flash("Please log in to continue.", "warning")
            return redirect(url_for("login"))
        if session.get("user_role") != "admin":
            abort(403)
        return view_func(*args, **kwargs)
    return wrapped


# ---------------------------------------------------------------------------
# Public & Authentication Routes (M1)
# ---------------------------------------------------------------------------

@app.route("/")
def index():
    return render_template("index.html")


@app.route("/register", methods=["GET", "POST"])
def register():
    if "user_id" in session:
        return redirect(url_for("dashboard"))

    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        if not name or not email or not password:
            flash("All fields are required.", "danger")
            return render_template("register.html", name=name, email=email)

        if len(password) < 8:
            flash("Password must be at least 8 characters long.", "danger")
            return render_template("register.html", name=name, email=email)

        existing = query_one("SELECT id FROM users WHERE email = %s", (email,))
        if existing:
            flash("An account with this email is already registered.", "danger")
            return render_template("register.html", name=name, email=email)

        pw_hash = generate_password_hash(password)
        execute_query(
            "INSERT INTO users (name, email, password_hash, role) VALUES (%s, %s, %s, 'user')",
            (name, email, pw_hash),
        )
        flash("Registration successful! Please log in.", "success")
        return redirect(url_for("login"))

    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if "user_id" in session:
        return redirect(url_for("dashboard"))

    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        user = query_one(
            "SELECT id, name, email, password_hash, role FROM users WHERE email = %s",
            (email,),
        )
        if not user or not check_password_hash(user["password_hash"], password):
            flash("Invalid email or password.", "danger")
            return render_template("login.html", email=email)

        session.clear()
        session["user_id"] = user["id"]
        session["user_name"] = user["name"]
        session["user_role"] = user["role"]
        session["csrf_token"] = secrets.token_hex(32)
        flash(f"Welcome back, {user['name']}!", "success")
        return redirect(url_for("admin_dashboard" if user["role"] == "admin" else "dashboard"))

    return render_template("login.html")


@app.route("/logout", methods=["POST"])
def logout():
    session.clear()
    flash("You have been logged out.", "info")
    return redirect(url_for("login"))


@app.route("/profile", methods=["GET", "POST"])
@login_required
def profile():
    user_id = session["user_id"]
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        phone = request.form.get("phone", "").strip()
        new_password = request.form.get("new_password", "")

        if not name:
            flash("Name cannot be empty.", "danger")
            return redirect(url_for("profile"))

        if new_password:
            if len(new_password) < 8:
                flash("New password must be at least 8 characters long.", "danger")
                return redirect(url_for("profile"))
            pw_hash = generate_password_hash(new_password)
            execute_query(
                "UPDATE users SET name = %s, phone = %s, password_hash = %s WHERE id = %s",
                (name, phone, pw_hash, user_id),
            )
        else:
            execute_query(
                "UPDATE users SET name = %s, phone = %s WHERE id = %s",
                (name, phone, user_id),
            )

        session["user_name"] = name
        flash("Profile updated successfully.", "success")
        return redirect(url_for("profile"))

    user = query_one(
        "SELECT id, name, email, phone, role, created_at FROM users WHERE id = %s",
        (user_id,),
    )
    return render_template("profile.html", user=user)


# ---------------------------------------------------------------------------
# Dashboard & Core Analysis Workflow (M2 - M6)
# ---------------------------------------------------------------------------

@app.route("/dashboard", methods=["GET", "POST"])
@login_required
def dashboard():
    user_id = session["user_id"]
    saved_resumes = query_all(
        "SELECT id, original_filename, file_type, uploaded_at FROM resumes "
        "WHERE user_id = %s ORDER BY uploaded_at DESC",
        (user_id,),
    )
    jobs = query_all(
        "SELECT id, title, company, description FROM job_descriptions ORDER BY created_at DESC"
    )

    if request.method == "POST":
        saved_resume_id = request.form.get("saved_resume_id", "").strip()
        job_id_raw = request.form.get("job_id", "").strip()
        job_text = request.form.get("job_text", "").strip()
        uploaded_file = request.files.get("resume_file")

        # Validate job description
        selected_job = None
        job_id = None
        job_title = "Custom Job Description"
        if job_id_raw.isdigit():
            selected_job = query_one(
                "SELECT id, title, description FROM job_descriptions WHERE id = %s",
                (int(job_id_raw),),
            )
            if selected_job:
                job_id = selected_job["id"]
                job_title = selected_job["title"]
                if not job_text:
                    job_text = selected_job["description"]

        if not job_text:
            flash("Please select a job or enter a job description before analyzing.", "danger")
            return render_template("dashboard.html", saved_resumes=saved_resumes, jobs=jobs)

        # Get resume text (either new upload or previously saved resume owned by user)
        resume_id = None
        resume_name = ""
        resume_text = ""

        if uploaded_file and uploaded_file.filename:
            try:
                orig_name, stored_name, ext, extracted_text = save_and_extract_resume(
                    uploaded_file, app.config["UPLOAD_FOLDER"]
                )
            except ValueError as err:
                flash(str(err), "danger")
                return render_template("dashboard.html", saved_resumes=saved_resumes, jobs=jobs)

            resume_id = execute_query(
                "INSERT INTO resumes (user_id, original_filename, stored_filename, file_type, extracted_text) "
                "VALUES (%s, %s, %s, %s, %s)",
                (user_id, orig_name, stored_name, ext, extracted_text),
            )
            resume_name = orig_name
            resume_text = extracted_text
        elif saved_resume_id.isdigit():
            resume_row = query_one(
                "SELECT id, original_filename, extracted_text FROM resumes WHERE id = %s AND user_id = %s",
                (int(saved_resume_id), user_id),
            )
            if not resume_row:
                flash("Selected resume was not found.", "danger")
                return render_template("dashboard.html", saved_resumes=saved_resumes, jobs=jobs)
            resume_id = resume_row["id"]
            resume_name = resume_row["original_filename"]
            resume_text = resume_row["extracted_text"]
        else:
            flash("Please upload a PDF/DOCX resume or choose a saved resume.", "danger")
            return render_template("dashboard.html", saved_resumes=saved_resumes, jobs=jobs)

        # Run M3 (Analysis), M5 (Job Match), M4 (Scoring), M6 (Suggestions)
        analysis_data = analyze_resume(resume_text)
        match_data = match_resume_to_job(
            resume_text,
            job_text,
            analysis_data["technical_skills"],
            analysis_data["soft_skills"],
        )
        scores = calculate_resume_score(analysis_data, match_data["match_percentage"])
        suggestions = generate_suggestions(resume_text, analysis_data, match_data)

        # Save to resume_analysis
        analysis_id = execute_query(
            """
            INSERT INTO resume_analysis (
                user_id, resume_id, job_id, job_title, job_text,
                candidate_name, candidate_email, technical_skills, soft_skills,
                education_text, experience_text, projects_text, certifications_text,
                skills_score, education_score, experience_score, projects_score,
                relevance_score, total_score, match_percentage, suggestions
            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            """,
            (
                user_id,
                resume_id,
                job_id,
                job_title,
                job_text,
                analysis_data["candidate_name"],
                analysis_data["candidate_email"],
                ", ".join(analysis_data["technical_skills"]) or "Not found",
                ", ".join(analysis_data["soft_skills"]) or "Not found",
                analysis_data["education_text"],
                analysis_data["experience_text"],
                analysis_data["projects_text"],
                analysis_data["certifications_text"],
                scores["skills_score"],
                scores["education_score"],
                scores["experience_score"],
                scores["projects_score"],
                scores["relevance_score"],
                scores["total_score"],
                match_data["match_percentage"],
                "\n".join(suggestions),
            ),
        )

        # Save matched & missing skills
        for skill in match_data["matched_skills"]:
            execute_query(
                "INSERT INTO matched_skills (analysis_id, skill_name, status) VALUES (%s, %s, 'matched')",
                (analysis_id, skill),
            )
        for skill in match_data["missing_skills"]:
            execute_query(
                "INSERT INTO matched_skills (analysis_id, skill_name, status) VALUES (%s, %s, 'missing')",
                (analysis_id, skill),
            )

        # Save to analysis_history
        execute_query(
            "INSERT INTO analysis_history (user_id, analysis_id, resume_name, job_title, total_score, match_percentage) "
            "VALUES (%s, %s, %s, %s, %s, %s)",
            (
                user_id,
                analysis_id,
                resume_name,
                job_title,
                scores["total_score"],
                match_data["match_percentage"],
            ),
        )

        flash("Resume analysis completed!", "success")
        return redirect(url_for("view_result", analysis_id=analysis_id))

    return render_template("dashboard.html", saved_resumes=saved_resumes, jobs=jobs)


def _load_authorized_result(analysis_id):
    """Fetch an analysis record if owned by current user or if user is admin."""
    row = query_one(
        """
        SELECT ra.*, r.original_filename
        FROM resume_analysis ra
        JOIN resumes r ON ra.resume_id = r.id
        WHERE ra.id = %s
        """,
        (analysis_id,),
    )
    if not row:
        abort(404)
    if row["user_id"] != session["user_id"] and session.get("user_role") != "admin":
        abort(404)

    skills_rows = query_all(
        "SELECT skill_name, status FROM matched_skills WHERE analysis_id = %s ORDER BY id",
        (analysis_id,),
    )
    matched = [s["skill_name"] for s in skills_rows if s["status"] == "matched"]
    missing = [s["skill_name"] for s in skills_rows if s["status"] == "missing"]
    suggestions = [line for line in row["suggestions"].splitlines() if line.strip()]
    return row, matched, missing, suggestions


@app.route("/result/<int:analysis_id>")
@login_required
def view_result(analysis_id):
    result, matched, missing, suggestions = _load_authorized_result(analysis_id)
    return render_template(
        "result.html",
        result=result,
        matched_skills=matched,
        missing_skills=missing,
        suggestions=suggestions,
    )


@app.route("/report/<int:analysis_id>")
@login_required
def download_report(analysis_id):
    result, matched, missing, suggestions = _load_authorized_result(analysis_id)
    lines = [
        "AI RESUME ANALYSIS & JOB MATCHING REPORT",
        "=" * 50,
        f"Analysis ID      : {result['id']}",
        f"Date             : {result['created_at']}",
        f"Resume File      : {result['original_filename']}",
        f"Target Job       : {result['job_title']}",
        "",
        "CANDIDATE DETAILS",
        "-" * 50,
        f"Name             : {result['candidate_name']}",
        f"Email            : {result['candidate_email']}",
        f"Technical Skills : {result['technical_skills']}",
        f"Soft Skills      : {result['soft_skills']}",
        "",
        "SCORING BREAKDOWN (OUT OF 100)",
        "-" * 50,
        f"Skills           : {result['skills_score']} / 30",
        f"Education        : {result['education_score']} / 15",
        f"Experience       : {result['experience_score']} / 20",
        f"Projects         : {result['projects_score']} / 15",
        f"Job Relevance    : {result['relevance_score']} / 20",
        f"TOTAL SCORE      : {result['total_score']} / 100",
        "",
        "JOB MATCHING (TF-IDF + COSINE SIMILARITY)",
        "-" * 50,
        f"Match Percentage : {result['match_percentage']}%",
        f"Matched Skills   : {', '.join(matched) if matched else 'None'}",
        f"Missing Skills   : {', '.join(missing) if missing else 'None'}",
        "",
        "IMPROVEMENT SUGGESTIONS",
        "-" * 50,
    ]
    for idx, item in enumerate(suggestions, start=1):
        lines.append(f"{idx}. {item}")

    report_text = "\n".join(lines)
    filename = f"resume_report_{analysis_id}.txt"
    return Response(
        report_text,
        mimetype="text/plain",
        headers={"Content-Disposition": f"attachment; filename={filename}"},
    )


# ---------------------------------------------------------------------------
# History & Comparison Routes (M8)
# ---------------------------------------------------------------------------

@app.route("/history")
@login_required
def history():
    user_id = session["user_id"]
    records = query_all(
        "SELECT id, analysis_id, resume_name, job_title, total_score, match_percentage, analyzed_at "
        "FROM analysis_history WHERE user_id = %s ORDER BY analyzed_at DESC",
        (user_id,),
    )
    return render_template("history.html", records=records)


@app.route("/history/compare", methods=["POST"])
@login_required
def compare_history():
    user_id = session["user_id"]
    selected_ids = request.form.getlist("analysis_ids")
    if len(selected_ids) != 2:
        flash("Please select exactly two analyses to compare.", "warning")
        return redirect(url_for("history"))

    try:
        id1, id2 = int(selected_ids[0]), int(selected_ids[1])
    except ValueError:
        flash("Invalid selection.", "danger")
        return redirect(url_for("history"))

    if id1 == id2:
        flash("Please select two different analyses to compare.", "warning")
        return redirect(url_for("history"))

    first = query_one(
        "SELECT ra.*, r.original_filename FROM resume_analysis ra "
        "JOIN resumes r ON ra.resume_id = r.id WHERE ra.id = %s AND ra.user_id = %s",
        (id1, user_id),
    )
    second = query_one(
        "SELECT ra.*, r.original_filename FROM resume_analysis ra "
        "JOIN resumes r ON ra.resume_id = r.id WHERE ra.id = %s AND ra.user_id = %s",
        (id2, user_id),
    )
    if not first or not second:
        flash("Selected results could not be found.", "danger")
        return redirect(url_for("history"))

    # Order chronologically (older first, newer second)
    if first["created_at"] > second["created_at"]:
        first, second = second, first

    score_diff = second["total_score"] - first["total_score"]
    match_diff = round(float(second["match_percentage"]) - float(first["match_percentage"]), 2)
    return render_template(
        "compare.html",
        first=first,
        second=second,
        score_diff=score_diff,
        match_diff=match_diff,
    )


# ---------------------------------------------------------------------------
# Admin Routes (M7)
# ---------------------------------------------------------------------------

@app.route("/admin", methods=["GET", "POST"])
@admin_required
def admin_dashboard():
    if request.method == "POST":
        action = request.form.get("action", "")

        if action == "add_job":
            title = request.form.get("title", "").strip()
            company = request.form.get("company", "").strip()
            description = request.form.get("description", "").strip()
            required_skills = request.form.get("required_skills", "").strip()
            if not title or not description:
                flash("Job title and description are required.", "danger")
            else:
                execute_query(
                    "INSERT INTO job_descriptions (title, company, description, required_skills, created_by) "
                    "VALUES (%s, %s, %s, %s, %s)",
                    (title, company, description, required_skills, session["user_id"]),
                )
                flash("Job description added.", "success")

        elif action == "edit_job":
            job_id = request.form.get("job_id", "")
            title = request.form.get("title", "").strip()
            company = request.form.get("company", "").strip()
            description = request.form.get("description", "").strip()
            required_skills = request.form.get("required_skills", "").strip()
            if not job_id.isdigit() or not title or not description:
                flash("Valid job ID, title, and description are required.", "danger")
            else:
                execute_query(
                    "UPDATE job_descriptions SET title = %s, company = %s, description = %s, required_skills = %s "
                    "WHERE id = %s",
                    (title, company, description, required_skills, int(job_id)),
                )
                flash("Job description updated.", "success")

        elif action == "delete_job":
            job_id = request.form.get("job_id", "")
            if job_id.isdigit():
                execute_query("DELETE FROM job_descriptions WHERE id = %s", (int(job_id),))
                flash("Job description deleted.", "info")

        return redirect(url_for("admin_dashboard"))

    counts = {
        "users": query_one("SELECT COUNT(*) AS cnt FROM users")["cnt"],
        "resumes": query_one("SELECT COUNT(*) AS cnt FROM resumes")["cnt"],
        "analyses": query_one("SELECT COUNT(*) AS cnt FROM resume_analysis")["cnt"],
        "jobs": query_one("SELECT COUNT(*) AS cnt FROM job_descriptions")["cnt"],
    }
    jobs = query_all("SELECT * FROM job_descriptions ORDER BY created_at DESC")
    users = query_all(
        "SELECT id, name, email, phone, role, created_at FROM users ORDER BY created_at DESC"
    )
    resumes = query_all(
        """
        SELECT r.id, r.original_filename, r.file_type, r.uploaded_at, u.name AS owner_name, u.email AS owner_email
        FROM resumes r
        JOIN users u ON r.user_id = u.id
        ORDER BY r.uploaded_at DESC
        """
    )
    analyses = query_all(
        """
        SELECT ra.id, ra.job_title, ra.total_score, ra.match_percentage, ra.created_at,
               u.name AS owner_name, r.original_filename
        FROM resume_analysis ra
        JOIN users u ON ra.user_id = u.id
        JOIN resumes r ON ra.resume_id = r.id
        ORDER BY ra.created_at DESC
        """
    )
    return render_template(
        "admin.html",
        counts=counts,
        jobs=jobs,
        users=users,
        resumes=resumes,
        analyses=analyses,
    )


@app.route("/admin/resume/<int:resume_id>")
@admin_required
def admin_download_resume(resume_id):
    resume = query_one(
        "SELECT original_filename, stored_filename FROM resumes WHERE id = %s",
        (resume_id,),
    )
    if not resume:
        abort(404)
    return send_from_directory(
        app.config["UPLOAD_FOLDER"],
        resume["stored_filename"],
        as_attachment=True,
        download_name=resume["original_filename"],
    )


if __name__ == "__main__":
    app.run(debug=True, host="127.0.0.1", port=5000)
