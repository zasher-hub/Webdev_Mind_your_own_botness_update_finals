"""Mind Your Botness - FastAPI backend.
Authentication: bcrypt-hashed passwords + JWT bearer tokens.
Authorization : roles ("user" / "admin") + ownership checks."""
import os, secrets, sqlite3, datetime as dt
from pathlib import Path
import bcrypt, jwt
from fastapi import FastAPI, Depends, HTTPException
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

BASE = Path(__file__).parent
DB_PATH = BASE / "botness.db"
FRONTEND = BASE.parent / "frontend"
ALGO, TOKEN_HOURS = "HS256", 2

def load_secret():
    if os.getenv("SECRET_KEY"):
        return os.environ["SECRET_KEY"]
    f = BASE / ".secret"
    if not f.exists():
        f.write_text(secrets.token_hex(32))
    return f.read_text().strip()
SECRET = load_secret()

def db():
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    return con

def init_db():
    con = db()
    con.executescript("""
    CREATE TABLE IF NOT EXISTS users(
        id INTEGER PRIMARY KEY, username TEXT UNIQUE NOT NULL, email TEXT NOT NULL,
        password_hash TEXT NOT NULL, bio TEXT DEFAULT '', role TEXT DEFAULT 'user',
        created TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS posts(
        id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        content TEXT NOT NULL, created TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS likes(
        user_id INTEGER REFERENCES users(id) ON DELETE CASCADE,
        post_id INTEGER REFERENCES posts(id) ON DELETE CASCADE,
        PRIMARY KEY(user_id, post_id));
    """)
    if con.execute("SELECT COUNT(*) FROM posts").fetchone()[0] == 0:
        now = now_iso()
        for name, text in [("Privacy Defender", "Your data belongs to you."),
                           ("Ryan's Privacy Corner", "If an AI asks for your data, tell it to mind its botness.")]:
            cur = con.execute("INSERT OR IGNORE INTO users(username,email,password_hash,bio,created) VALUES(?,?,?,?,?)",
                              (name, "bot@none", "!", "Official Mind Your Botness account", now))
            uid = cur.lastrowid or con.execute("SELECT id FROM users WHERE username=?", (name,)).fetchone()[0]
            con.execute("INSERT INTO posts(user_id,content,created) VALUES(?,?,?)", (uid, text, now))
    con.commit(); con.close()

def now_iso():
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")

# ---------- schemas ----------
class SignupIn(BaseModel):
    username: str = Field(min_length=3, max_length=20, pattern=r"^[A-Za-z0-9_]+$")
    email: str = Field(max_length=100, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
    password: str = Field(min_length=6, max_length=72)
class LoginIn(BaseModel):
    username: str
    password: str
class PostIn(BaseModel):
    content: str = Field(min_length=1, max_length=280)
class ProfileIn(BaseModel):
    bio: str = Field(max_length=160)

# ---------- auth helpers ----------
bearer = HTTPBearer(auto_error=False)

def make_token(user):
    exp = dt.datetime.now(dt.timezone.utc) + dt.timedelta(hours=TOKEN_HOURS)
    return jwt.encode({"sub": str(user["id"]), "role": user["role"], "exp": exp}, SECRET, ALGO)

def current_user(cred: HTTPAuthorizationCredentials = Depends(bearer)):
    """AUTHENTICATION: who are you? Rejects missing/invalid/expired tokens with 401."""
    if not cred:
        raise HTTPException(401, "Login required")
    try:
        data = jwt.decode(cred.credentials, SECRET, algorithms=[ALGO])
    except jwt.PyJWTError:
        raise HTTPException(401, "Invalid or expired token")
    con = db()
    user = con.execute("SELECT * FROM users WHERE id=?", (int(data["sub"]),)).fetchone()
    con.close()
    if not user:
        raise HTTPException(401, "Account no longer exists")
    return user

def admin_only(user=Depends(current_user)):
    """AUTHORIZATION: are you allowed? Only role=admin passes, others get 403."""
    if user["role"] != "admin":
        raise HTTPException(403, "Admins only")
    return user

def public_user(u):
    return {"id": u["id"], "username": u["username"], "email": u["email"], "bio": u["bio"], "role": u["role"]}

# ---------- app ----------
app = FastAPI(title="Mind Your Botness API",
              description="Privacy-first social media API. Click Authorize and paste a token from /api/login.")
init_db()

@app.post("/api/signup", status_code=201, tags=["Auth"])
def signup(body: SignupIn):
    con = db()
    if con.execute("SELECT 1 FROM users WHERE username=? COLLATE NOCASE", (body.username,)).fetchone():
        raise HTTPException(409, "Username already taken")
    has_admin = con.execute("SELECT 1 FROM users WHERE role='admin'").fetchone()
    role = "user" if has_admin else "admin"  # first real account becomes admin
    pw = bcrypt.hashpw(body.password.encode(), bcrypt.gensalt()).decode()
    cur = con.execute("INSERT INTO users(username,email,password_hash,role,created) VALUES(?,?,?,?,?)",
                      (body.username, body.email, pw, role, now_iso()))
    con.commit()
    user = con.execute("SELECT * FROM users WHERE id=?", (cur.lastrowid,)).fetchone()
    con.close()
    return {"token": make_token(user), "user": public_user(user)}

@app.post("/api/login", tags=["Auth"])
def login(body: LoginIn):
    con = db()
    user = con.execute("SELECT * FROM users WHERE username=? COLLATE NOCASE", (body.username,)).fetchone()
    con.close()
    ok = False
    if user:
        try:
            ok = bcrypt.checkpw(body.password.encode(), user["password_hash"].encode())
        except ValueError:
            ok = False
    if not ok:
        raise HTTPException(401, "Wrong username or password")
    return {"token": make_token(user), "user": public_user(user)}

@app.get("/api/me", tags=["Profile"])
def me(user=Depends(current_user)):
    return public_user(user)

@app.put("/api/me", tags=["Profile"])
def update_me(body: ProfileIn, user=Depends(current_user)):
    con = db(); con.execute("UPDATE users SET bio=? WHERE id=?", (body.bio, user["id"])); con.commit()
    user = con.execute("SELECT * FROM users WHERE id=?", (user["id"],)).fetchone(); con.close()
    return public_user(user)

@app.delete("/api/me", tags=["Profile"])
def delete_me(user=Depends(current_user)):
    con = db(); con.execute("DELETE FROM users WHERE id=?", (user["id"],)); con.commit(); con.close()
    return {"detail": "Account and all your posts deleted"}

POST_SQL = """SELECT p.id, p.content, p.created, u.username, p.user_id,
              (SELECT COUNT(*) FROM likes l WHERE l.post_id=p.id) AS likes,
              EXISTS(SELECT 1 FROM likes l WHERE l.post_id=p.id AND l.user_id=?) AS liked
              FROM posts p JOIN users u ON u.id=p.user_id """

@app.get("/api/posts", tags=["Posts"])
def list_posts(user=Depends(current_user)):
    con = db()
    rows = con.execute(POST_SQL + "ORDER BY p.id DESC", (user["id"],)).fetchall(); con.close()
    return [{**dict(r), "liked": bool(r["liked"]),
             "can_delete": r["user_id"] == user["id"] or user["role"] == "admin"} for r in rows]

@app.post("/api/posts", status_code=201, tags=["Posts"])
def create_post(body: PostIn, user=Depends(current_user)):
    text = body.content.strip()
    if not text:
        raise HTTPException(422, "Post cannot be empty")
    con = db()
    cur = con.execute("INSERT INTO posts(user_id,content,created) VALUES(?,?,?)", (user["id"], text, now_iso()))
    con.commit(); con.close()
    return {"id": cur.lastrowid}

@app.delete("/api/posts/{post_id}", tags=["Posts"])
def delete_post(post_id: int, user=Depends(current_user)):
    con = db()
    post = con.execute("SELECT * FROM posts WHERE id=?", (post_id,)).fetchone()
    if not post:
        raise HTTPException(404, "Post not found")
    if post["user_id"] != user["id"] and user["role"] != "admin":   # authorization check
        raise HTTPException(403, "You can only delete your own posts")
    con.execute("DELETE FROM posts WHERE id=?", (post_id,)); con.commit(); con.close()
    return {"detail": "Post deleted"}

@app.post("/api/posts/{post_id}/like", tags=["Posts"])
def toggle_like(post_id: int, user=Depends(current_user)):
    con = db()
    if not con.execute("SELECT 1 FROM posts WHERE id=?", (post_id,)).fetchone():
        raise HTTPException(404, "Post not found")
    if con.execute("DELETE FROM likes WHERE user_id=? AND post_id=?", (user["id"], post_id)).rowcount == 0:
        con.execute("INSERT INTO likes(user_id,post_id) VALUES(?,?)", (user["id"], post_id))
    con.commit(); con.close()
    return {"detail": "ok"}

@app.get("/api/admin/users", tags=["Admin"])
def all_users(admin=Depends(admin_only)):
    con = db()
    rows = con.execute("SELECT id,username,email,role,created FROM users WHERE password_hash!='!' ORDER BY id").fetchall()
    con.close()
    return [dict(r) for r in rows]

@app.delete("/api/admin/users/{user_id}", tags=["Admin"])
def admin_delete_user(user_id: int, admin=Depends(admin_only)):
    if user_id == admin["id"]:
        raise HTTPException(400, "Use DELETE /api/me to delete your own account")
    con = db()
    if con.execute("DELETE FROM users WHERE id=?", (user_id,)).rowcount == 0:
        raise HTTPException(404, "User not found")
    con.commit(); con.close()
    return {"detail": "User deleted"}

app.mount("/", StaticFiles(directory=FRONTEND, html=True), name="frontend")
