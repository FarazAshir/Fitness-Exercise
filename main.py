import os
import json
import hmac
import base64
import hashlib
import secrets
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Optional

import httpx
from fastapi import FastAPI, Depends, HTTPException, Header
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

BASE_DIR = Path(__file__).resolve().parent.parent
DB_PATH = BASE_DIR / "fitness.db"
SECRET_KEY = os.getenv("APP_SECRET_KEY", "change-this-development-secret-key")

app = FastAPI(title="Fitness Coaching API", version="1.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

EXERCISES = [
    {"id": 1, "name": "Bodyweight Squats", "category": "Strength", "difficulty": "Beginner", "duration": 10, "description": "A lower-body movement targeting quads and glutes."},
    {"id": 2, "name": "Push-ups", "category": "Strength", "difficulty": "Beginner", "duration": 8, "description": "A bodyweight upper-body exercise for chest, shoulders and triceps."},
    {"id": 3, "name": "Plank", "category": "Core", "difficulty": "Beginner", "duration": 5, "description": "An isometric exercise that challenges core stability."},
    {"id": 4, "name": "Reverse Lunges", "category": "Strength", "difficulty": "Intermediate", "duration": 10, "description": "A single-leg movement for balance and lower-body strength."},
    {"id": 5, "name": "Jumping Jacks", "category": "Cardio", "difficulty": "Beginner", "duration": 5, "description": "A simple full-body cardio warm-up."},
    {"id": 6, "name": "Mountain Climbers", "category": "Cardio", "difficulty": "Intermediate", "duration": 6, "description": "A dynamic core and cardio exercise."},
    {"id": 7, "name": "Glute Bridges", "category": "Strength", "difficulty": "Beginner", "duration": 8, "description": "A floor-based glute and hip extension exercise."},
    {"id": 8, "name": "Bird Dog", "category": "Core", "difficulty": "Beginner", "duration": 6, "description": "A controlled stability exercise for the trunk and hips."},
]

def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    with get_db() as db:
        db.execute("""CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT NOT NULL UNIQUE,
            password_hash TEXT NOT NULL,
            created_at TEXT NOT NULL
        )""")
        db.execute("""CREATE TABLE IF NOT EXISTS user_exercises (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            exercise_id INTEGER NOT NULL,
            created_at TEXT NOT NULL,
            UNIQUE(user_id, exercise_id),
            FOREIGN KEY(user_id) REFERENCES users(id)
        )""")
        db.execute("""CREATE TABLE IF NOT EXISTS workout_sessions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            completed_at TEXT NOT NULL,
            minutes INTEGER NOT NULL DEFAULT 0,
            FOREIGN KEY(user_id) REFERENCES users(id)
        )""")

init_db()

def hash_password(password: str, salt: Optional[bytes] = None) -> str:
    salt = salt or secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 180000)
    return base64.b64encode(salt + digest).decode()

def verify_password(password: str, stored: str) -> bool:
    raw = base64.b64decode(stored.encode())
    salt, expected = raw[:16], raw[16:]
    actual = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 180000)
    return hmac.compare_digest(actual, expected)

def b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()

def create_token(user_id: int) -> str:
    header = b64(json.dumps({"alg": "HS256", "typ": "JWT"}).encode())
    payload = b64(json.dumps({
        "sub": user_id,
        "exp": int((datetime.now(timezone.utc) + timedelta(days=7)).timestamp())
    }).encode())
    signing = f"{header}.{payload}".encode()
    signature = b64(hmac.new(SECRET_KEY.encode(), signing, hashlib.sha256).digest())
    return f"{header}.{payload}.{signature}"

def current_user(authorization: Optional[str] = Header(default=None)):
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Please log in.")
    token = authorization.split(" ", 1)[1]
    try:
        header, payload, signature = token.split(".")
        expected = b64(hmac.new(SECRET_KEY.encode(), f"{header}.{payload}".encode(), hashlib.sha256).digest())
        if not hmac.compare_digest(signature, expected):
            raise ValueError("Invalid signature")
        data = json.loads(base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4)))
        if int(data["exp"]) < int(datetime.now(timezone.utc).timestamp()):
            raise ValueError("Expired token")
        user_id = int(data["sub"])
    except Exception:
        raise HTTPException(status_code=401, detail="Session expired. Please log in again.")
    with get_db() as db:
        user = db.execute("SELECT id, name, email FROM users WHERE id=?", (user_id,)).fetchone()
    if not user:
        raise HTTPException(status_code=401, detail="User not found.")
    return dict(user)

class SignupInput(BaseModel):
    name: str = Field(min_length=2, max_length=80)
    email: str = Field(min_length=5, max_length=150)
    password: str = Field(min_length=6, max_length=100)

class LoginInput(BaseModel):
    email: str
    password: str

class ExerciseInput(BaseModel):
    exercise_id: int

class CompleteWorkoutInput(BaseModel):
    minutes: int = Field(default=20, ge=1, le=300)

@app.get("/")
def home():
    return {"message": "Fitness Coaching API is running"}

@app.get("/api/health")
def health():
    return {"status": "ok"}

@app.post("/api/auth/signup")
def signup(data: SignupInput):
    email = data.email.strip().lower()
    if "@" not in email or "." not in email.split("@")[-1]:
        raise HTTPException(status_code=400, detail="Please enter a valid email address.")
    try:
        with get_db() as db:
            cursor = db.execute(
                "INSERT INTO users(name,email,password_hash,created_at) VALUES(?,?,?,?)",
                (data.name.strip(), email, hash_password(data.password), datetime.now(timezone.utc).isoformat())
            )
            user_id = cursor.lastrowid
    except sqlite3.IntegrityError:
        raise HTTPException(status_code=409, detail="An account with this email already exists.")
    return {"token": create_token(user_id), "user": {"id": user_id, "name": data.name.strip(), "email": email}}

@app.post("/api/auth/login")
def login(data: LoginInput):
    with get_db() as db:
        user = db.execute("SELECT * FROM users WHERE email=?", (data.email.strip().lower(),)).fetchone()
    if not user or not verify_password(data.password, user["password_hash"]):
        raise HTTPException(status_code=401, detail="Incorrect email or password.")
    return {"token": create_token(user["id"]), "user": {"id": user["id"], "name": user["name"], "email": user["email"]}}

@app.get("/api/auth/me")
def me(user=Depends(current_user)):
    return {"user": user}

@app.get("/api/exercises")
def list_exercises(user=Depends(current_user)):
    with get_db() as db:
        selected = {row["exercise_id"] for row in db.execute(
            "SELECT exercise_id FROM user_exercises WHERE user_id=?", (user["id"],)
        ).fetchall()}
    return [{"id": e["id"], **{k:v for k,v in e.items() if k != "id"}, "selected": e["id"] in selected} for e in EXERCISES]

@app.post("/api/exercises/select")
def select_exercise(data: ExerciseInput, user=Depends(current_user)):
    if data.exercise_id not in [e["id"] for e in EXERCISES]:
        raise HTTPException(status_code=404, detail="Exercise not found.")
    with get_db() as db:
        db.execute("INSERT OR IGNORE INTO user_exercises(user_id,exercise_id,created_at) VALUES(?,?,?)",
                   (user["id"], data.exercise_id, datetime.now(timezone.utc).isoformat()))
    return {"message": "Exercise added to your plan."}

@app.delete("/api/exercises/{exercise_id}")
def remove_exercise(exercise_id: int, user=Depends(current_user)):
    with get_db() as db:
        db.execute("DELETE FROM user_exercises WHERE user_id=? AND exercise_id=?", (user["id"], exercise_id))
    return {"message": "Exercise removed from your plan."}

@app.post("/api/workouts/complete")
def complete_workout(data: CompleteWorkoutInput, user=Depends(current_user)):
    with get_db() as db:
        db.execute("INSERT INTO workout_sessions(user_id,completed_at,minutes) VALUES(?,?,?)",
                   (user["id"], datetime.now(timezone.utc).isoformat(), data.minutes))
    return {"message": "Workout session saved."}

def dashboard_data(user_id: int):
    with get_db() as db:
        selected_rows = db.execute(
            "SELECT exercise_id FROM user_exercises WHERE user_id=?", (user_id,)
        ).fetchall()
        sessions = db.execute(
            "SELECT * FROM workout_sessions WHERE user_id=? ORDER BY completed_at DESC", (user_id,)
        ).fetchall()
    selected_ids = {r["exercise_id"] for r in selected_rows}
    selected = [e for e in EXERCISES if e["id"] in selected_ids]
    total_minutes = sum(s["minutes"] for s in sessions)
    return {
        "selected_exercises": selected,
        "selected_count": len(selected),
        "workouts_completed": len(sessions),
        "total_minutes": total_minutes,
        "recent_sessions": [dict(s) for s in sessions[:5]],
    }

@app.get("/api/dashboard")
def dashboard(user=Depends(current_user)):
    return dashboard_data(user["id"])

@app.post("/api/coaching-report")
async def coaching_report(user=Depends(current_user)):
    stats = dashboard_data(user["id"])
    if not stats["selected_exercises"]:
        raise HTTPException(status_code=400, detail="Select at least one exercise to generate your coaching report.")
    exercise_names = [e["name"] for e in stats["selected_exercises"]]
    prompt = (
        "Create a concise, supportive beginner-friendly fitness coaching report. "
        "Do not diagnose medical conditions. Include a summary, strengths, 3 practical recommendations, "
        "and a safe next-step plan. Be realistic and do not claim exercise completion that is not recorded. "
        f"User has selected these exercises: {', '.join(exercise_names)}. "
        f"Completed workouts: {stats['workouts_completed']}. Total recorded minutes: {stats['total_minutes']}."
    )
    api_key = os.getenv("OPENAI_API_KEY")
    if api_key:
        base_url = os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1").rstrip("/")
        model = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
        try:
            async with httpx.AsyncClient(timeout=35) as client:
                response = await client.post(
                    f"{base_url}/chat/completions",
                    headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
                    json={"model": model, "messages": [
                        {"role": "system", "content": "You are a careful, encouraging fitness coach."},
                        {"role": "user", "content": prompt}
                    ], "temperature": 0.5}
                )
                response.raise_for_status()
                content = response.json()["choices"][0]["message"]["content"]
                return {"report": content, "source": "llm"}
        except Exception:
            # Keep the app usable if the optional provider is unavailable.
            pass

    recommendations = [
        "Start each session with 3–5 minutes of gentle warm-up.",
        "Use controlled technique and rest when your form begins to break down.",
        "Increase duration or difficulty gradually rather than changing everything at once."
    ]
    if stats["workouts_completed"] == 0:
        summary = "You have selected exercises, which is a good starting point. Record your first workout to establish a baseline."
        strengths = "You have begun building a personal exercise plan."
    else:
        summary = f"You have recorded {stats['workouts_completed']} workout(s) and {stats['total_minutes']} total minute(s). Consistency is the next priority."
        strengths = "You are tracking your activity and have a plan to work from."
    report = (
        f"## Your coaching summary\n{summary}\n\n"
        f"## Your selected exercises\n{', '.join(exercise_names)}\n\n"
        f"## What is going well\n{strengths}\n\n"
        "## Recommendations\n" + "\n".join(f"- {item}" for item in recommendations) +
        "\n\n## Next step\nChoose a manageable session, focus on good form, and record it when complete. "
        "Stop if you feel pain, dizziness, or unusual shortness of breath."
    )
    return {"report": report, "source": "built-in"}
