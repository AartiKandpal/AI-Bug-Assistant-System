
import os
import uuid
import json
import markdown
import bleach
from datetime import datetime
from functools import wraps

from flask import (
    Flask, render_template, request, redirect,
    url_for, flash, abort, send_file, jsonify, session
)
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import (
    generate_password_hash, check_password_hash
)
from werkzeug.utils import secure_filename

from analyzers.language import detect_language
from analyzers.syntax import check_syntax
from analyzers.logic import check_logic
from analyzers.security import check_security
from analyzers.performance import check_performance
from analyzers.ai_fix import generate_fixes
from analyzers.report import build_pdf
from analyzers.summary import count_by_module, count_by_severity


# --------------------------------------------------
# APPLICATION CONFIGURATION
# --------------------------------------------------

BASE_DIR = os.path.abspath(os.path.dirname(__file__))

app = Flask(__name__)

def render_markdown(value):
    if not value:
        return ""

    rendered = markdown.markdown(
        str(value),
        extensions=["fenced_code", "tables", "sane_lists"]
    )

    allowed_tags = [
        "p", "br", "hr",
        "h1", "h2", "h3", "h4", "h5", "h6",
        "strong", "em", "del",
        "ul", "ol", "li",
        "pre", "code",
        "blockquote",
        "a",
        "table", "thead", "tbody", "tr", "th", "td"
    ]

    allowed_attributes = {
        "a": ["href", "title"],
        "code": ["class"],
        "pre": ["class"]
    }

    return bleach.clean(
        rendered,
        tags=allowed_tags,
        attributes=allowed_attributes,
        protocols=["http", "https", "mailto"],
        strip=True
    )


app.jinja_env.filters["render_markdown"] = render_markdown

app.config["SECRET_KEY"] = os.environ.get(
    "SECRET_KEY", "buglens-local-development-key"
)

app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///bugassistant.db"
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

app.config["UPLOAD_FOLDER"] = os.path.join(BASE_DIR, "uploads")
app.config["MAX_CONTENT_LENGTH"] = 2 * 1024 * 1024

ALLOWED_EXTENSIONS = {
    "py", "js", "java", "c", "cpp", "php", "html", "txt"
}

MODULES = ["syntax", "logic", "security", "performance"]

os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)

db = SQLAlchemy(app)


# --------------------------------------------------
# DATABASE MODELS
# --------------------------------------------------

class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(256), nullable=False)


class Upload(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    original_name = db.Column(db.String(255), nullable=False)
    stored_name = db.Column(db.String(255), nullable=False)
    uploaded_at = db.Column(db.DateTime, default=datetime.utcnow)
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("user.id"),
        nullable=False
    )


class Analysis(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    upload_id = db.Column(
        db.Integer,
        db.ForeignKey("upload.id"),
        unique=True,
        nullable=False
    )
    language = db.Column(db.String(50))
    results = db.Column(db.Text, default="{}")
    analyzed_at = db.Column(db.DateTime, default=datetime.utcnow)


# --------------------------------------------------
# LOCAL GUEST USER
# --------------------------------------------------

def get_local_user():
    email = "local@buglens.app"

    user = User.query.filter_by(email=email).first()

    if user:
        return user

    username = "buglens-local"

    if User.query.filter_by(username=username).first():
        username = "buglens-local-" + uuid.uuid4().hex[:8]

    user = User(
        username=username,
        email=email,
        password_hash=generate_password_hash(uuid.uuid4().hex)
    )

    db.session.add(user)
    db.session.commit()

    return user


# --------------------------------------------------
# AUTHENTICATION HELPERS
# --------------------------------------------------

def get_current_user():
    user_id = session.get("user_id")

    if not user_id:
        return None

    return db.session.get(User, user_id)


def login_required(view):
    @wraps(view)
    def wrapped_view(*args, **kwargs):
        if not get_current_user():

            if request.path.startswith("/api/"):
                return jsonify({
                    "success": False,
                    "error": "Please log in to continue."
                }), 401

            return redirect(url_for("login"))

        return view(*args, **kwargs)

    return wrapped_view


# --------------------------------------------------
# HELPER FUNCTIONS
# --------------------------------------------------

def allowed_file(filename):
    return (
        "." in filename
        and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS
    )


def get_upload(upload_id):
    record = db.session.get(Upload, upload_id)

    if record is None:
        abort(404)

    user = get_current_user()

    if user is None or record.user_id != user.id:
        abort(404)

    return record


def get_file_path(record):
    path = os.path.join(
        app.config["UPLOAD_FOLDER"],
        record.stored_name
    )

    if not os.path.isfile(path):
        abort(404, description="Uploaded source file not found.")

    return path


def read_source(record):
    with open(
        get_file_path(record),
        "r",
        encoding="utf-8",
        errors="replace"
    ) as file:
        return file.read()


def get_analysis_results(analysis):
    try:
        return json.loads(analysis.results or "{}")
    except (json.JSONDecodeError, TypeError):
        return {}


def perform_analysis(record):
    code = read_source(record)

    language = detect_language(record.original_name, code)

    results = {
        "syntax": check_syntax(language, code),
        "logic": check_logic(language, code),
        "security": check_security(language, code),
        "performance": check_performance(language, code),
    }

    results["fixes"] = generate_fixes(language, code, results)

    analysis = Analysis.query.filter_by(
        upload_id=record.id
    ).first()

    if analysis is None:
        analysis = Analysis(upload_id=record.id)
        db.session.add(analysis)

    analysis.language = language
    analysis.results = json.dumps(results)
    analysis.analyzed_at = datetime.utcnow()

    db.session.commit()

    return analysis, results


def make_history():
    user = get_current_user()

    if user is None:
        return []

    uploads = (
        Upload.query
        .filter_by(user_id=user.id)
        .order_by(Upload.uploaded_at.desc())
        .all()
    )

    history = []

    for upload in uploads:
        analysis = Analysis.query.filter_by(
            upload_id=upload.id
        ).first()

        count = 0
        language = "-"
        analyzed = False

        if analysis:
            results = get_analysis_results(analysis)

            try:
                module_counts = count_by_module(results)
                count = sum(module_counts.values())
            except (AttributeError, TypeError, ValueError):
                count = 0

            language = analysis.language or "-"
            analyzed = True

        history.append({
            "upload": upload,
            "analysis": analysis,
            "language": language,
            "count": count,
            "analyzed": analyzed
        })

    return history


# --------------------------------------------------
# AUTHENTICATION ROUTES
# --------------------------------------------------

@app.route("/register", methods=["GET", "POST"])
def register():

    if get_current_user():
        return redirect(url_for("home"))

    if request.method == "POST":

        username = request.form.get("username", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        if not username or not email or not password:
            flash("All fields are required.", "error")

        elif len(username) > 80 or len(email) > 120:
            flash("Username or email is too long.", "error")

        elif len(password) < 8:
            flash("Password must be at least 8 characters.", "error")

        elif User.query.filter_by(username=username).first():
            flash("Username already exists.", "error")

        elif User.query.filter_by(email=email).first():
            flash("Email already registered.", "error")

        else:
            user = User(
                username=username,
                email=email,
                password_hash=generate_password_hash(password)
            )

            db.session.add(user)
            db.session.flush()

            # Transfer previous local guest uploads to the
            # first registered account without deleting data.
            guest = User.query.filter_by(
                email="local@buglens.app"
            ).first()

            if guest:
                Upload.query.filter_by(
                    user_id=guest.id
                ).update(
                    {"user_id": user.id},
                    synchronize_session=False
                )

            db.session.commit()

            session.clear()
            session["user_id"] = user.id

            flash("Account created successfully.", "success")

            return redirect(url_for("home"))

    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():

    if get_current_user():
        return redirect(url_for("home"))

    if request.method == "POST":

        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        user = User.query.filter_by(email=email).first()

        if user and check_password_hash(user.password_hash, password):

            session.clear()
            session["user_id"] = user.id

            flash("Welcome back!", "success")

            return redirect(url_for("home"))

        flash("Invalid email or password.", "error")

    return render_template("login.html")

@app.context_processor
def inject_current_user():
    return {"current_user": get_current_user()}

@app.route("/logout")
@login_required
def logout():

    session.clear()

    flash("You have been logged out.", "success")

    return redirect(url_for("login"))


# --------------------------------------------------
# HOME / SINGLE-PAGE DASHBOARD
# --------------------------------------------------

@app.route("/")
@login_required
def home():

    history = make_history()

    total_uploads = len(history)

    total_analyzed = sum(
        1 for item in history if item["analyzed"]
    )

    total_issues = sum(
        item["count"] for item in history
    )

    return render_template(
        "index.html",
        history=history,
        total_uploads=total_uploads,
        total_analyzed=total_analyzed,
        total_issues=total_issues
    )


@app.route("/dashboard")
@login_required
def dashboard():
    return redirect(url_for("home"))


# --------------------------------------------------
# UPLOAD API
# --------------------------------------------------

@app.route("/api/upload", methods=["POST"])
@login_required
def api_upload():

    file = request.files.get("source_file")

    if not file or not file.filename:
        return jsonify({
            "success": False,
            "error": "Please select a source file."
        }), 400

    if not allowed_file(file.filename):
        return jsonify({
            "success": False,
            "error": "Unsupported file type. Allowed: "
                     + ", ".join(sorted(ALLOWED_EXTENSIONS))
        }), 400

    original = secure_filename(file.filename)

    if not original:
        return jsonify({
            "success": False,
            "error": "Invalid filename."
        }), 400

    stored = uuid.uuid4().hex + "_" + original
    path = os.path.join(app.config["UPLOAD_FOLDER"], stored)

    try:
        file.save(path)

        user = get_current_user()

        record = Upload(
            original_name=original,
            stored_name=stored,
            user_id=user.id
        )

        db.session.add(record)
        db.session.commit()

        return jsonify({
            "success": True,
            "message": "File uploaded successfully.",
            "upload_id": record.id,
            "filename": record.original_name,
            "analyze_url": url_for(
                "api_analyze",
                upload_id=record.id
            )
        })

    except Exception:
        db.session.rollback()

        if os.path.exists(path):
            os.remove(path)

        app.logger.exception("Upload failed")

        return jsonify({
            "success": False,
            "error": "Upload failed. Please try again."
        }), 500


@app.route("/upload", methods=["GET", "POST"])
@login_required
def upload():

    if request.method == "GET":
        return redirect(url_for("home"))

    return api_upload()


# --------------------------------------------------
# ANALYSIS API
# --------------------------------------------------

@app.route("/api/analyze/<int:upload_id>", methods=["POST"])
@login_required
def api_analyze(upload_id):

    record = get_upload(upload_id)

    try:
        analysis, results = perform_analysis(record)

        return jsonify({
            "success": True,
            "upload_id": record.id,
            "filename": record.original_name,
            "language": analysis.language,
            "results": results,
            "report_url": url_for(
                "report",
                upload_id=record.id
            ),
            "result_url": url_for(
                "result",
                upload_id=record.id
            )
        })

    except Exception:
        db.session.rollback()

        app.logger.exception("Analysis failed")

        return jsonify({
            "success": False,
            "error": "Analysis failed. Check the server logs."
        }), 500


@app.route("/analyze/<int:upload_id>")
@login_required
def analyze(upload_id):

    record = get_upload(upload_id)

    try:
        perform_analysis(record)

        flash("Analysis completed successfully.", "success")

    except Exception:
        db.session.rollback()

        app.logger.exception("Analysis failed")

        flash("Analysis failed. Check the server terminal.", "error")

    return redirect(url_for("result", upload_id=record.id))


# --------------------------------------------------
# RESULT PAGE
# --------------------------------------------------

@app.route("/result/<int:upload_id>")
@login_required
def result(upload_id):

    record = get_upload(upload_id)

    analysis = Analysis.query.filter_by(
        upload_id=upload_id
    ).first()

    if analysis is None:
        return redirect(url_for("analyze", upload_id=upload_id))

    results = get_analysis_results(analysis)

    return render_template(
        "result.html",
        record=record,
        analysis=analysis,
        results=results
    )


# --------------------------------------------------
# PDF REPORT
# --------------------------------------------------

@app.route("/report/<int:upload_id>")
@login_required
def report(upload_id):

    record = get_upload(upload_id)

    analysis = Analysis.query.filter_by(
        upload_id=upload_id
    ).first()

    if analysis is None:
        return redirect(url_for("analyze", upload_id=upload_id))

    results = get_analysis_results(analysis)

    try:
        pdf = build_pdf(
            record.original_name,
            analysis.language,
            analysis.analyzed_at,
            results
        )

        filename = "BugLens_Report_" + str(record.id) + ".pdf"

        return send_file(
            pdf,
            mimetype="application/pdf",
            as_attachment=True,
            download_name=filename
        )

    except Exception:
        app.logger.exception("PDF generation failed")

        flash("Could not generate the PDF report.", "error")

        return redirect(url_for("result", upload_id=upload_id))


# --------------------------------------------------
# DELETE AN UPLOAD
# --------------------------------------------------

@app.route("/api/delete/<int:upload_id>", methods=["DELETE"])
@login_required
def delete_upload(upload_id):

    record = get_upload(upload_id)

    path = os.path.join(
        app.config["UPLOAD_FOLDER"],
        record.stored_name
    )

    try:
        Analysis.query.filter_by(
            upload_id=record.id
        ).delete()

        db.session.delete(record)
        db.session.commit()

        if os.path.isfile(path):
            os.remove(path)

        return jsonify({
            "success": True,
            "message": "Upload deleted."
        })

    except Exception:
        db.session.rollback()

        app.logger.exception("Delete failed")

        return jsonify({
            "success": False,
            "error": "Could not delete this upload."
        }), 500


# --------------------------------------------------
# ERROR HANDLERS
# --------------------------------------------------

@app.errorhandler(404)
def not_found(error):

    if request.path.startswith("/api/"):
        return jsonify({
            "success": False,
            "error": "Requested resource not found."
        }), 404

    return "Page not found.", 404


@app.errorhandler(413)
def file_too_large(error):

    message = "File is too large. Maximum size is 2 MB."

    if request.path.startswith("/api/"):
        return jsonify({
            "success": False,
            "error": message
        }), 413

    flash(message, "error")

    return redirect(url_for("home"))


# --------------------------------------------------
# START APPLICATION
# --------------------------------------------------

if __name__ == "__main__":

    with app.app_context():
        db.create_all()
        get_local_user()

    app.run(debug=True)
