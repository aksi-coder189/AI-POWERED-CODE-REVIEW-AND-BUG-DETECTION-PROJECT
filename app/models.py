"""SQLAlchemy ORM models.

Hierarchy: User ──< Project ──< CodeFile ──1 AnalysisResult ──< BugReport
"""
from datetime import datetime
from werkzeug.security import generate_password_hash, check_password_hash
from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()


class User(db.Model):
    __tablename__ = "users"
    id            = db.Column(db.Integer, primary_key=True)
    username      = db.Column(db.String(80),  unique=True, nullable=False)
    email         = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(256), nullable=False)
    role          = db.Column(db.String(20),  default="developer")
    created_at    = db.Column(db.DateTime,    default=datetime.utcnow)
    projects      = db.relationship("Project", backref="owner", lazy=True,
                                    cascade="all, delete-orphan")

    def set_password(self, password: str) -> None:
        self.password_hash = generate_password_hash(password)

    def check_password(self, password: str) -> bool:
        return check_password_hash(self.password_hash, password)

    def to_dict(self) -> dict:
        return {"id": self.id, "username": self.username,
                "email": self.email, "role": self.role,
                "created_at": self.created_at.isoformat()}


class Project(db.Model):
    __tablename__ = "projects"
    id          = db.Column(db.Integer, primary_key=True)
    user_id     = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    name        = db.Column(db.String(120), nullable=False)
    description = db.Column(db.Text,        default="")
    language    = db.Column(db.String(20),  default="python")
    created_at  = db.Column(db.DateTime,    default=datetime.utcnow)
    files       = db.relationship("CodeFile", backref="project", lazy=True,
                                  cascade="all, delete-orphan")

    def to_dict(self) -> dict:
        return {"id": self.id, "user_id": self.user_id, "name": self.name,
                "description": self.description, "language": self.language,
                "created_at": self.created_at.isoformat(),
                "file_count": len(self.files)}


class CodeFile(db.Model):
    __tablename__ = "code_files"
    id          = db.Column(db.Integer, primary_key=True)
    project_id  = db.Column(db.Integer, db.ForeignKey("projects.id"), nullable=True)
    user_id     = db.Column(db.Integer, db.ForeignKey("users.id"),    nullable=True)
    file_name   = db.Column(db.String(256), nullable=False)
    file_path   = db.Column(db.String(512), nullable=False)
    language    = db.Column(db.String(10),  nullable=False)
    file_size   = db.Column(db.Integer,     default=0)
    uploaded_at = db.Column(db.DateTime,    default=datetime.utcnow)
    result      = db.relationship("AnalysisResult", uselist=False, backref="file",
                                  cascade="all, delete-orphan")

    def to_dict(self) -> dict:
        return {"id": self.id, "project_id": self.project_id,
                "file_name": self.file_name, "language": self.language,
                "file_size": self.file_size,
                "uploaded_at": self.uploaded_at.isoformat()}


class AnalysisResult(db.Model):
    __tablename__    = "analysis_results"
    id               = db.Column(db.Integer, primary_key=True)
    file_id          = db.Column(db.Integer, db.ForeignKey("code_files.id"),
                                 nullable=False, unique=True)
    defect_score     = db.Column(db.Float,   default=0.0)
    risk_label       = db.Column(db.String(10), default="LOW")
    complexity_score = db.Column(db.Float,   default=0.0)
    loc_count        = db.Column(db.Integer, default=0)
    function_count   = db.Column(db.Integer, default=0)
    nesting_depth    = db.Column(db.Integer, default=0)
    avg_params       = db.Column(db.Float,   default=0.0)
    ai_suggestions   = db.Column(db.Text,    default="[]")
    analysis_date    = db.Column(db.DateTime, default=datetime.utcnow)
    status           = db.Column(db.String(20), default="complete")
    bugs             = db.relationship("BugReport", backref="result", lazy=True,
                                       cascade="all, delete-orphan")

    def to_dict(self) -> dict:
        import json
        return {
            "id": self.id, "file_id": self.file_id,
            "defect_score": self.defect_score, "risk_label": self.risk_label,
            "complexity_score": self.complexity_score, "loc_count": self.loc_count,
            "function_count": self.function_count, "nesting_depth": self.nesting_depth,
            "avg_params": self.avg_params,
            "ai_suggestions": json.loads(self.ai_suggestions or "[]"),
            "analysis_date": self.analysis_date.isoformat(),
            "status": self.status,
            "bugs": [b.to_dict() for b in self.bugs],
        }


class BugReport(db.Model):
    __tablename__ = "bug_reports"
    id          = db.Column(db.Integer, primary_key=True)
    result_id   = db.Column(db.Integer, db.ForeignKey("analysis_results.id"), nullable=False)
    bug_type    = db.Column(db.String(60))
    severity    = db.Column(db.String(20), default="MEDIUM")
    line_number = db.Column(db.Integer,    default=0)
    description = db.Column(db.Text)
    suggestion  = db.Column(db.Text)
    is_resolved = db.Column(db.Boolean,   default=False)

    def to_dict(self) -> dict:
        return {
            "id": self.id, "result_id": self.result_id,
            "bug_type": self.bug_type, "severity": self.severity,
            "line_number": self.line_number, "description": self.description,
            "suggestion": self.suggestion, "is_resolved": self.is_resolved,
        }
