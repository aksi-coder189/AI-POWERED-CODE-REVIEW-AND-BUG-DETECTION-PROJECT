"""Main API Blueprint.

All routes require a valid JWT in the Authorization header:
    Authorization: Bearer <access_token>

Endpoints
---------
POST   /api/analyze                                  – upload & analyse a file
GET    /api/results/<id>                             – fetch result by id
PATCH  /api/results/<result_id>/bugs/<bug_id>/resolve – mark bug resolved
DELETE /api/results/<id>                             – delete a result
GET    /api/projects                                 – list user's projects
POST   /api/projects                                 – create project
GET    /api/projects/<id>                            – get single project
DELETE /api/projects/<id>                            – delete project
GET    /api/projects/<id>/files                      – list files in project
GET    /api/dashboard/stats                          – aggregate stats
"""
import os, uuid, json
from flask import Blueprint, request, jsonify, current_app
from flask_jwt_extended import jwt_required, get_jwt_identity
from werkzeug.utils import secure_filename

from app.models import db, User, Project, CodeFile, AnalysisResult, BugReport
from analyzer.metrics import extract_metrics
from ml.predictor import DefectPredictor
from ai.suggestions import SuggestionEngine

api = Blueprint("api", __name__, url_prefix="/api")

_predictor: DefectPredictor | None = None
_engine = SuggestionEngine()
ALLOWED = {".py", ".cpp", ".h", ".hpp"}


def _get_predictor() -> DefectPredictor | None:
    global _predictor
    if _predictor is None:
        try:
            _predictor = DefectPredictor()
        except FileNotFoundError:
            pass
    return _predictor


def _current_user() -> User:
    return db.session.get(User, int(get_jwt_identity()))


# ── POST /api/analyze ─────────────────────────────────────────────────────────

@api.route("/analyze", methods=["POST"])
@jwt_required()
def analyze():
    """Upload a source file and receive a full analysis report."""
    if "file" not in request.files:
        return jsonify({"error": "No file in request"}), 400

    f   = request.files["file"]
    ext = os.path.splitext(f.filename)[1].lower()
    if ext not in ALLOWED:
        return jsonify({"error": f"Unsupported type '{ext}'. Allowed: {sorted(ALLOWED)}"}), 422

    upload_dir = current_app.config["UPLOAD_FOLDER"]
    saved_name = secure_filename(f"{uuid.uuid4().hex}{ext}")
    fpath      = os.path.join(upload_dir, saved_name)
    f.save(fpath)

    pid        = request.form.get("project_id", type=int)
    user       = _current_user()

    code_file = CodeFile(
        project_id=pid, user_id=user.id,
        file_name=secure_filename(f.filename),
        file_path=fpath,
        language=ext.lstrip("."),
        file_size=os.path.getsize(fpath),
    )
    db.session.add(code_file)
    db.session.flush()

    # ── Pipeline ───────────────────────────────────────────────────────────────
    try:
        metrics = extract_metrics(fpath)
    except SyntaxError as e:
        db.session.rollback()
        os.remove(fpath)
        return jsonify({"error": f"Syntax error: {e}"}), 422

    predictor    = _get_predictor()
    defect_score = predictor.predict(fpath)      if predictor else 0.0
    risk         = predictor.risk_label(defect_score) if predictor else "UNKNOWN"

    suggestions = _engine.generate(fpath)
    bugs        = _engine.detect_bugs(fpath)

    result = AnalysisResult(
        file_id=code_file.id,
        defect_score=defect_score, risk_label=risk,
        complexity_score=float(metrics.get("complexity", 0)),
        loc_count=metrics.get("loc", 0),
        function_count=metrics.get("functions", 0),
        nesting_depth=metrics.get("nesting", 0),
        avg_params=float(metrics.get("avg_params", 0)),
        ai_suggestions=json.dumps(suggestions),
    )
    db.session.add(result)
    db.session.commit()

    for bug in bugs:
        db.session.add(BugReport(result_id=result.id, **bug))

    db.session.commit()

    return jsonify({
        "result_id":    result.id,
        "file":         code_file.to_dict(),
        "metrics":      metrics,
        "defect_score": defect_score,
        "risk":         risk,
        "bugs":         bugs,
        "suggestions":  suggestions,
    }), 201


# ── GET /api/results/<id> ─────────────────────────────────────────────────────

@api.route("/results/<int:rid>", methods=["GET"])
@jwt_required()
def get_result(rid: int):
    result = db.session.get(AnalysisResult, rid)
    if not result:
        return jsonify({"error": "Result not found"}), 404
    return jsonify(result.to_dict()), 200


# ── PATCH /api/results/<rid>/bugs/<bid>/resolve ───────────────────────────────

@api.route("/results/<int:rid>/bugs/<int:bid>/resolve", methods=["PATCH"])
@jwt_required()
def resolve_bug(rid: int, bid: int):
    bug = BugReport.query.filter_by(id=bid, result_id=rid).first_or_404()
    bug.is_resolved = True
    db.session.commit()
    return jsonify(bug.to_dict()), 200


# ── DELETE /api/results/<id> ──────────────────────────────────────────────────

@api.route("/results/<int:rid>", methods=["DELETE"])
@jwt_required()
def delete_result(rid: int):
    result = db.session.get(AnalysisResult, rid)
    if not result:
        return jsonify({"error": "Not found"}), 404
    db.session.delete(result)
    db.session.commit()
    return jsonify({"message": "Deleted"}), 200


# ── GET/POST /api/projects ────────────────────────────────────────────────────

@api.route("/projects", methods=["GET"])
@jwt_required()
def list_projects():
    user = _current_user()
    projects = Project.query.filter_by(user_id=user.id)\
                             .order_by(Project.created_at.desc()).all()
    return jsonify([p.to_dict() for p in projects]), 200


@api.route("/projects", methods=["POST"])
@jwt_required()
def create_project():
    user = _current_user()
    data = request.get_json(silent=True) or {}
    name = (data.get("name") or "").strip()
    if not name:
        return jsonify({"error": "Project name is required"}), 400
    p = Project(user_id=user.id, name=name,
                description=data.get("description", ""),
                language=data.get("language", "python"))
    db.session.add(p)
    db.session.commit()
    return jsonify(p.to_dict()), 201


# ── GET /api/projects/<id> ────────────────────────────────────────────────────

@api.route("/projects/<int:pid>", methods=["GET"])
@jwt_required()
def get_project(pid: int):
    user = _current_user()
    p    = Project.query.filter_by(id=pid, user_id=user.id).first_or_404()
    return jsonify(p.to_dict()), 200


# ── DELETE /api/projects/<id> ─────────────────────────────────────────────────

@api.route("/projects/<int:pid>", methods=["DELETE"])
@jwt_required()
def delete_project(pid: int):
    user = _current_user()
    p    = Project.query.filter_by(id=pid, user_id=user.id).first_or_404()
    db.session.delete(p)
    db.session.commit()
    return jsonify({"message": "Project deleted"}), 200


# ── GET /api/projects/<id>/files ──────────────────────────────────────────────

@api.route("/projects/<int:pid>/files", methods=["GET"])
@jwt_required()
def project_files(pid: int):
    user = _current_user()
    p    = Project.query.filter_by(id=pid, user_id=user.id).first_or_404()
    return jsonify([f.to_dict() for f in p.files]), 200


# ── GET /api/dashboard/stats ──────────────────────────────────────────────────

@api.route("/dashboard/stats", methods=["GET"])
@jwt_required()
def dashboard_stats():
    """Return aggregate statistics for the current user's analyses."""
    user    = _current_user()
    files   = CodeFile.query.filter_by(user_id=user.id).all()
    file_ids = [f.id for f in files]

    results = AnalysisResult.query.filter(
        AnalysisResult.file_id.in_(file_ids)
    ).all() if file_ids else []

    all_bugs   = []
    risk_counts = {"LOW": 0, "MEDIUM": 0, "HIGH": 0, "UNKNOWN": 0}
    scores     = []

    for r in results:
        scores.append(r.defect_score)
        label = r.risk_label if r.risk_label in risk_counts else "UNKNOWN"
        risk_counts[label] += 1
        all_bugs.extend(r.bugs)

    bug_types: dict = {}
    for b in all_bugs:
        bug_types[b.bug_type] = bug_types.get(b.bug_type, 0) + 1

    return jsonify({
        "total_analyses": len(results),
        "total_files":    len(files),
        "total_bugs":     len(all_bugs),
        "resolved_bugs":  sum(1 for b in all_bugs if b.is_resolved),
        "avg_defect_score": round(sum(scores) / len(scores), 4) if scores else 0.0,
        "risk_distribution": risk_counts,
        "bug_type_distribution": bug_types,
    }), 200
