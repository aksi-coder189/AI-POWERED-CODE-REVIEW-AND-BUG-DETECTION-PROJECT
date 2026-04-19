"""Integration tests for Flask API — uses SQLite in-memory, no PostgreSQL needed."""
import io, json, os, textwrap, pytest

os.environ.update({"DATABASE_URL": "sqlite:///:memory:", "SECRET_KEY": "test",
                   "JWT_SECRET_KEY": "jwt-test", "UPLOAD_FOLDER": "/tmp/test_uploads"})

from app import create_app
from app.models import db as _db

CLEAN = textwrap.dedent("""\
    \"\"\"Clean module.\"\"\"
    def greet(name: str) -> str:
        \"\"\"Return greeting.\"\"\"
        return f"Hello {name}"
""").encode()

BUGGY = b"def f():\n    try:\n        pass\n    except:\n        pass\n    return None.x\n"


@pytest.fixture(scope="module")
def app():
    a = create_app()
    a.config.update(TESTING=True, SQLALCHEMY_DATABASE_URI="sqlite:///:memory:",
                    JWT_SECRET_KEY="jwt-test")
    with a.app_context():
        _db.create_all()
        yield a
        _db.drop_all()


@pytest.fixture
def client(app): return app.test_client()


# ── Auth helpers ──────────────────────────────────────────────────────────────

def register(client, username="alice", password="pass123"):
    return client.post("/api/auth/register", json={
        "username": username, "email": f"{username}@test.com", "password": password})

def login(client, username="alice", password="pass123"):
    r = client.post("/api/auth/login", json={"username": username, "password": password})
    return r.get_json()["access_token"]

def headers(token): return {"Authorization": f"Bearer {token}"}

def upload(client, token, content=CLEAN, name="f.py", project_id=None):
    data = {"file": (io.BytesIO(content), name)}
    if project_id: data["project_id"] = str(project_id)
    return client.post("/api/analyze", data=data,
                       content_type="multipart/form-data", headers=headers(token))


# ── Auth ──────────────────────────────────────────────────────────────────────

class TestAuth:
    def test_register_201(self, client):
        assert register(client, "bob").status_code == 201

    def test_register_duplicate(self, client):
        register(client, "carol")
        assert register(client, "carol").status_code == 409

    def test_login_200(self, client):
        register(client, "dave")
        assert login(client, "dave") is not None

    def test_login_bad_creds(self, client):
        r = client.post("/api/auth/login", json={"username":"nobody","password":"x"})
        assert r.status_code == 401

    def test_me(self, client):
        register(client, "eve")
        tok = login(client, "eve")
        r = client.get("/api/auth/me", headers=headers(tok))
        assert r.status_code == 200
        assert r.get_json()["user"]["username"] == "eve"

    def test_protected_no_token(self, client):
        assert client.get("/api/projects").status_code == 401


# ── Analyze ───────────────────────────────────────────────────────────────────

class TestAnalyze:
    def setup_method(self):
        pass

    def test_no_file_400(self, client):
        register(client, "ana"); tok = login(client, "ana")
        assert client.post("/api/analyze", headers=headers(tok)).status_code == 400

    def test_unsupported_422(self, client):
        register(client, "ana2"); tok = login(client, "ana2")
        assert upload(client, tok, b"class X {}", "X.java").status_code == 422

    def test_valid_py_201(self, client):
        register(client, "ana3"); tok = login(client, "ana3")
        assert upload(client, tok).status_code == 201

    def test_response_keys(self, client):
        register(client, "ana4"); tok = login(client, "ana4")
        data = upload(client, tok).get_json()
        for k in ("result_id","file","metrics","defect_score","risk","bugs","suggestions"):
            assert k in data

    def test_buggy_has_bugs(self, client):
        register(client, "ana5"); tok = login(client, "ana5")
        bugs = upload(client, tok, BUGGY, "buggy.py").get_json()["bugs"]
        types = {b["bug_type"] for b in bugs}
        assert "bare_except" in types or "null_deref" in types

    def test_result_persisted(self, client):
        register(client, "ana6"); tok = login(client, "ana6")
        rid = upload(client, tok).get_json()["result_id"]
        r   = client.get(f"/api/results/{rid}", headers=headers(tok))
        assert r.status_code == 200 and r.get_json()["id"] == rid


# ── Projects ──────────────────────────────────────────────────────────────────

class TestProjects:
    def test_create_201(self, client):
        register(client, "proj1"); tok = login(client, "proj1")
        r = client.post("/api/projects", json={"name": "MyProj"}, headers=headers(tok))
        assert r.status_code == 201

    def test_list(self, client):
        register(client, "proj2"); tok = login(client, "proj2")
        client.post("/api/projects", json={"name":"P"}, headers=headers(tok))
        lst = client.get("/api/projects", headers=headers(tok)).get_json()
        assert isinstance(lst, list) and len(lst) >= 1

    def test_delete(self, client):
        register(client, "proj3"); tok = login(client, "proj3")
        pid = client.post("/api/projects", json={"name":"Del"}, headers=headers(tok)).get_json()["id"]
        assert client.delete(f"/api/projects/{pid}", headers=headers(tok)).status_code == 200

    def test_missing_name_400(self, client):
        register(client, "proj4"); tok = login(client, "proj4")
        assert client.post("/api/projects", json={}, headers=headers(tok)).status_code == 400


# ── Dashboard stats ───────────────────────────────────────────────────────────

class TestDashboard:
    def test_stats_200(self, client):
        register(client, "dash1"); tok = login(client, "dash1")
        r = client.get("/api/dashboard/stats", headers=headers(tok))
        assert r.status_code == 200
        data = r.get_json()
        for k in ("total_analyses","total_files","total_bugs","risk_distribution"):
            assert k in data
