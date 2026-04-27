from fastapi import FastAPI, HTTPException, Depends, WebSocket, WebSocketDisconnect, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, EmailStr
from typing import List, Optional
import random
import time
import asyncio
from datetime import datetime, timezone
import os
import httpx
import json
from sqlalchemy.orm import Session

from database import init_db, get_db, User, PuzzleProgress, Puzzle
from auth import hash_password, verify_password, create_access_token, get_current_user, get_admin_user

app = FastAPI(title="Parsons Puzzle Generator")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

puzzle_sets = {}

# ---------- Real-Time Leaderboard WebSockets ----------
class ConnectionManager:
    def __init__(self):
        self.active_connections: List[WebSocket] = []

    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active_connections.append(websocket)

    def disconnect(self, websocket: WebSocket):
        self.active_connections.remove(websocket)

    async def broadcast(self, message: dict):
        for connection in list(self.active_connections):
            try:
                await connection.send_json(message)
            except Exception:
                pass

manager = ConnectionManager()


# ---------- Pydantic models ----------
class PuzzleBlock(BaseModel):
    id: str
    content: str
    indent_level: int
    is_distractor: bool = False
    is_locked: bool = False


class PuzzleSubmission(BaseModel):
    puzzle_id: str
    blocks: List[PuzzleBlock]
    time_elapsed: float


class SignupRequest(BaseModel):
    email: EmailStr
    password: str
    role: str = "STUDENT"
    admin_code: str = ""

class LoginRequest(BaseModel):
    email: EmailStr
    password: str

class PuzzleCreateRequest(BaseModel):
    id: str
    puzzle_set_id: str
    title: str
    description: str
    language: str
    difficulty: str
    blocks_json: str
    correct_order_json: str
    has_distractors: bool
    requires_indentation: bool
    fixed_indentation: bool
    is_simplified: bool


class ExecuteRequest(BaseModel):
    code: str
    language_id: int = 50  # Default to C (GCC 9.2.0) in Judge0


# ---------- C Puzzle content ----------
def initialize_puzzles():
    """C code puzzle sets: Hard / Medium / Easy per set."""
    # Puzzle Set 1: Simple for-loop
    puzzle_sets["loop_1"] = {
        "easy": {
            "id": "loop_1_easy",
            "title": "Simple Loop - Easy (C)",
            "description": "Print numbers 1 to 5 using a for loop",
            "blocks": [
                {"id": "b1", "content": "for (int i = 1; i <= 5; i++) {", "indent_level": 0, "is_distractor": False},
                {"id": "b2", "content": "    printf(\"%d\\n\", i);", "indent_level": 1, "is_distractor": False},
                {"id": "b3", "content": "}", "indent_level": 0, "is_distractor": False},
            ],
            "correct_order": [["b1", "b2", "b3"]],
            "has_distractors": False,
            "requires_indentation": False,
            "fixed_indentation": True,
        },
        "medium": {
            "id": "loop_1_medium",
            "title": "Simple Loop - Medium (C)",
            "description": "Print numbers 1 to 5 using a for loop",
            "blocks": [
                {"id": "b1", "content": "for (int i = 1; i <= 5; i++) {", "indent_level": 0, "is_distractor": False},
                {"id": "b2", "content": "printf(\"%d\\n\", i);", "indent_level": 1, "is_distractor": False},
                {"id": "b3", "content": "}", "indent_level": 0, "is_distractor": False},
            ],
            "correct_order": [["b1", "b2", "b3"]],
            "has_distractors": False,
            "requires_indentation": True,
            "fixed_indentation": False,
        },
        "hard": {
            "id": "loop_1_hard",
            "title": "Simple Loop - Hard (C)",
            "description": "Print numbers 1 to 5 using a for loop",
            "blocks": [
                {"id": "b1", "content": "for (int i = 1; i <= 5; i++) {", "indent_level": 0, "is_distractor": False},
                {"id": "b2", "content": "printf(\"%d\\n\", i);", "indent_level": 1, "is_distractor": False},
                {"id": "b3", "content": "}", "indent_level": 0, "is_distractor": False},
                {"id": "d1", "content": "int i = 0;", "indent_level": 0, "is_distractor": True},
                {"id": "d2", "content": "while (i < 5) {", "indent_level": 0, "is_distractor": True},
            ],
            "correct_order": [["b1", "b2", "b3"]],
            "has_distractors": True,
            "requires_indentation": True,
            "fixed_indentation": False,
        },
    }

    # Puzzle Set 2: if-else
    puzzle_sets["conditional_1"] = {
        "easy": {
            "id": "conditional_1_easy",
            "title": "If-Else - Easy (C)",
            "description": "Check if a number is positive",
            "blocks": [
                {"id": "b1", "content": "if (x > 0) {", "indent_level": 0, "is_distractor": False},
                {"id": "b2", "content": "    printf(\"Positive\\n\");", "indent_level": 1, "is_distractor": False},
                {"id": "b3", "content": "} else {", "indent_level": 0, "is_distractor": False},
                {"id": "b4", "content": "    printf(\"Not positive\\n\");", "indent_level": 1, "is_distractor": False},
                {"id": "b5", "content": "}", "indent_level": 0, "is_distractor": False},
            ],
            "correct_order": [["b1", "b2", "b3", "b4", "b5"]],
            "has_distractors": False,
            "requires_indentation": False,
            "fixed_indentation": True,
        },
        "medium": {
            "id": "conditional_1_medium",
            "title": "If-Else - Medium (C)",
            "description": "Check if a number is positive",
            "blocks": [
                {"id": "b1", "content": "if (x > 0) {", "indent_level": 0, "is_distractor": False},
                {"id": "b2", "content": "printf(\"Positive\\n\");", "indent_level": 1, "is_distractor": False},
                {"id": "b3", "content": "} else {", "indent_level": 0, "is_distractor": False},
                {"id": "b4", "content": "printf(\"Not positive\\n\");", "indent_level": 1, "is_distractor": False},
                {"id": "b5", "content": "}", "indent_level": 0, "is_distractor": False},
            ],
            "correct_order": [["b1", "b2", "b3", "b4", "b5"]],
            "has_distractors": False,
            "requires_indentation": True,
            "fixed_indentation": False,
        },
        "hard": {
            "id": "conditional_1_hard",
            "title": "If-Else - Hard (C)",
            "description": "Check if a number is positive",
            "blocks": [
                {"id": "b1", "content": "if (x > 0) {", "indent_level": 0, "is_distractor": False},
                {"id": "b2", "content": "printf(\"Positive\\n\");", "indent_level": 1, "is_distractor": False},
                {"id": "b3", "content": "} else {", "indent_level": 0, "is_distractor": False},
                {"id": "b4", "content": "printf(\"Not positive\\n\");", "indent_level": 1, "is_distractor": False},
                {"id": "b5", "content": "}", "indent_level": 0, "is_distractor": False},
                {"id": "d1", "content": "if (x < 0) {", "indent_level": 0, "is_distractor": True},
                {"id": "d2", "content": "printf(\"Negative\\n\");", "indent_level": 1, "is_distractor": True},
            ],
            "correct_order": [["b1", "b2", "b3", "b4", "b5"]],
            "has_distractors": True,
            "requires_indentation": True,
            "fixed_indentation": False,
        },
    }

    # Puzzle Set 3: Nested loop (can simplify to single loop)
    puzzle_sets["nested_loop_1"] = {
        "easy": {
            "id": "nested_loop_1_easy",
            "title": "Single Loop - Easy (C)",
            "description": "Print numbers 1 to 3",
            "blocks": [
                {"id": "b1", "content": "for (int i = 1; i <= 3; i++) {", "indent_level": 0, "is_distractor": False},
                {"id": "b2", "content": "    printf(\"%d\\n\", i);", "indent_level": 1, "is_distractor": False},
                {"id": "b3", "content": "}", "indent_level": 0, "is_distractor": False},
            ],
            "correct_order": [["b1", "b2", "b3"]],
            "has_distractors": False,
            "requires_indentation": False,
            "fixed_indentation": True,
            "is_simplified": True,
        },
        "medium": {
            "id": "nested_loop_1_medium",
            "title": "Nested Loop - Medium (C)",
            "description": "Print a 3x3 grid of (i,j) pairs",
            "blocks": [
                {"id": "b1", "content": "for (int i = 0; i < 3; i++) {", "indent_level": 0, "is_distractor": False},
                {"id": "b2", "content": "    for (int j = 0; j < 3; j++) {", "indent_level": 1, "is_distractor": False},
                {"id": "b3", "content": "        printf(\"%d %d\\n\", i, j);", "indent_level": 2, "is_distractor": False},
                {"id": "b4", "content": "    }", "indent_level": 1, "is_distractor": False},
                {"id": "b5", "content": "}", "indent_level": 0, "is_distractor": False},
            ],
            "correct_order": [["b1", "b2", "b3", "b4", "b5"], ["b1", "b2", "b3", "b5", "b4"]],
            "has_distractors": False,
            "requires_indentation": True,
            "fixed_indentation": False,
            "is_simplified": False,
        },
        "hard": {
            "id": "nested_loop_1_hard",
            "title": "Nested Loop - Hard (C)",
            "description": "Print a 3x3 grid of (i,j) pairs",
            "blocks": [
                {"id": "b1", "content": "for (int i = 0; i < 3; i++) {", "indent_level": 0, "is_distractor": False},
                {"id": "b2", "content": "    for (int j = 0; j < 3; j++) {", "indent_level": 1, "is_distractor": False},
                {"id": "b3", "content": "        printf(\"%d %d\\n\", i, j);", "indent_level": 2, "is_distractor": False},
                {"id": "b4", "content": "    }", "indent_level": 1, "is_distractor": False},
                {"id": "b5", "content": "}", "indent_level": 0, "is_distractor": False},
                {"id": "d1", "content": "for (int k = 0; k < 3; k++) {", "indent_level": 0, "is_distractor": True},
                {"id": "d2", "content": "    printf(\"%d\\n\", k);", "indent_level": 1, "is_distractor": True},
            ],
            "correct_order": [["b1", "b2", "b3", "b4", "b5"], ["b1", "b2", "b3", "b5", "b4"]],
            "has_distractors": True,
            "requires_indentation": True,
            "fixed_indentation": False,
            "is_simplified": False,
        },
    }


def get_puzzle_set_id(puzzle_id: str) -> str:
    """e.g. loop_1_easy -> loop_1"""
    return puzzle_id.rsplit("_", 1)[0]


def get_progress(db: Session, user_id: int, puzzle_id: str) -> Optional[PuzzleProgress]:
    return db.query(PuzzleProgress).filter(
        PuzzleProgress.user_id == user_id,
        PuzzleProgress.puzzle_id == puzzle_id,
    ).first()


def get_or_create_progress(db: Session, user_id: int, puzzle_id: str) -> PuzzleProgress:
    p = get_progress(db, user_id, puzzle_id)
    if p:
        return p
    p = PuzzleProgress(user_id=user_id, puzzle_id=puzzle_id)
    db.add(p)
    db.commit()
    db.refresh(p)
    return p


def get_difficulty_level(db: Session, user_id: int, puzzle_set_id: str) -> str:
    """Determine difficulty from stored progress for this set (any variant)."""
    # Look at progress for any puzzle in this set (easy/medium/hard)
    progress_list = (
        db.query(PuzzleProgress)
        .filter(PuzzleProgress.user_id == user_id)
        .all()
    )
    # Filter to this set
    history = [p for p in progress_list if get_puzzle_set_id(p.puzzle_id) == puzzle_set_id]
    if not history:
        return "medium"
    history.sort(key = lambda p:p.date_time, reverse=True)
    difficulties = ["easy", "medium", "hard"]
    # Use the first record's stats (we track per puzzle_id; for difficulty we care about failures in set)
    failures = {diff : 0 for diff in difficulties}
    attempts = {diff : 0 for diff in difficulties}
    for diff in difficulties:
        considered_attempts = 0
        for p in history:
            if p.puzzle_id == puzzle_set_id+"_"+diff:
                failures[diff] += p.failures
                attempts[diff] += p.attempts
                considered_attempts += 1
            if considered_attempts >= 10:
                break
    times = []
    for p in history:
        times.extend(p.times)

    
    c = (attempts["hard"] - failures["hard"]) / (attempts["hard"] + 1)
    if (c >= 0.4):
        difficulty = "hard"
    else:
        c = (attempts["medium"] - failures["medium"]) / (attempts["medium"] + 1)
        if c >= 0.7:
            difficulty = "hard"
        elif c >= 0.4:
            difficulty = "medium"
        else:
            c = (attempts["easy"] - failures["easy"]) / (attempts["easy"] + 1)
            if c >= 0.7:
                difficulty = "medium"
            else:
                difficulty = "easy"
    
    return difficulty
        

def get_leaderboard_data(db: Session):
    users = db.query(User).all()
    progress = db.query(PuzzleProgress).all()
    
    user_map = {u.id: {"username": u.username or u.email.split("@")[0], "solved": 0, "failures": 0, "times": []} for u in users}
    
    for p in progress:
        if p.user_id in user_map:
            if p.completed:
                user_map[p.user_id]["solved"] += 1
            user_map[p.user_id]["failures"] += p.failures
            if p.avg_time is not None:
                user_map[p.user_id]["times"].append(p.avg_time)
                
    leaderboard = []
    for uid, data in user_map.items():
        # Only include active users
        if data["solved"] > 0 or data["failures"] > 0:
            avg_time = round(sum(data["times"]) / len(data["times"]), 2) if data["times"] else None
            score = (data["solved"] * 10) - (data["failures"] * 2)
            leaderboard.append({
                "user_id": uid,
                "username": data["username"],
                "solved": data["solved"],
                "failures": data["failures"],
                "avg_time": avg_time,
                "score": score
            })
            
    # Sort: Score (desc), Avg Time (asc), Failures (asc)
    leaderboard.sort(key=lambda x: (-x["score"], x["avg_time"] if x["avg_time"] is not None else float('inf'), x["failures"]))
    
    for i, user in enumerate(leaderboard):
        user["rank"] = i + 1
        
    return leaderboard


def should_add_scaffolding(db: Session, user_id: int, puzzle_id: str) -> bool:
    puzzle_set_id = get_puzzle_set_id(puzzle_id)
    progress_list = (
        db.query(PuzzleProgress)
        .filter(PuzzleProgress.user_id == user_id)
        .all()
    )
    history = [p for p in progress_list if get_puzzle_set_id(p.puzzle_id) == puzzle_set_id]
    failures = sum(p.failures for p in history)
    return failures >= 2


@app.on_event("startup")
def startup():
    init_db()
    # We no longer rely on in-memory dictionary initialize_puzzles() as they are in DB


@app.get("/")
def root():
    return {"message": "Parsons Puzzle Generator API"}


# ---------- Auth ----------
@app.post("/api/auth/signup")
def signup(body: SignupRequest, db: Session = Depends(get_db)):
    if db.query(User).filter(User.email == body.email).first():
        raise HTTPException(status_code=400, detail="Email already registered")
    
    if body.role == "STUDENT":
        if body.admin_code != "secret_admin":
            raise HTTPException(status_code=403, detail="Invalid secret key")

    role = "STUDENT"
    if body.role == "ADMIN":
        if body.admin_code != "secret_admin":
            raise HTTPException(status_code=403, detail="Invalid secret key")
        role = "ADMIN"

    hashed = hash_password(body.password)
    username = body.email.split("@")[0]
    user = User(email=body.email, username=username, password_hash=hashed, role=role)
    db.add(user)
    db.commit()
    db.refresh(user)
    token = create_access_token(data={"sub": str(user.id)})
    return {"access_token": token, "token_type": "bearer", "user": {"id": user.id, "email": user.email, "role": user.role}}


@app.post("/api/auth/login")
def login(body: LoginRequest, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == body.email).first()
    if not user or not user.password_hash or not verify_password(body.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid email or password")
    token = create_access_token(data={"sub": str(user.id)})
    return {"access_token": token, "token_type": "bearer", "user": {"id": user.id, "email": user.email, "role": user.role}}


@app.get("/api/auth/me")
def me(user: User = Depends(get_current_user)):
    return {"id": user.id, "email": user.email, "role": user.role}


@app.get("/api/admin/puzzles")
def list_admin_puzzles(db: Session = Depends(get_db), user: User = Depends(get_admin_user)):
    puzzles = db.query(Puzzle).all()
    return [{
        "id": p.id,
        "puzzle_set_id": p.puzzle_set_id,
        "title": p.title,
        "difficulty": p.difficulty,
        "description": p.description,
        "blocks_json": p.blocks_json,
        "correct_order_json": p.correct_order_json,
        "has_distractors": p.has_distractors,
        "requires_indentation": p.requires_indentation,
        "fixed_indentation": p.fixed_indentation,
        "is_simplified": p.is_simplified
    } for p in puzzles]

@app.post("/api/admin/puzzle")
def create_or_update_puzzle(
    req: PuzzleCreateRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_admin_user)
):
    # Validate JSON fields before saving to prevent unreadable puzzles
    try:
        parsed_blocks = json.loads(req.blocks_json)
        if not isinstance(parsed_blocks, list):
            raise HTTPException(status_code=400, detail="blocks_json must be a JSON array")
    except json.JSONDecodeError as e:
        raise HTTPException(status_code=400, detail=f"blocks_json is not valid JSON: {e}")

    try:
        parsed_order = json.loads(req.correct_order_json)
        if not isinstance(parsed_order, list) or not all(isinstance(o, list) for o in parsed_order):
            raise HTTPException(status_code=400, detail="correct_order_json must be a JSON array of arrays, e.g. [[\"b1\", \"b2\"]]")
    except json.JSONDecodeError as e:
        raise HTTPException(status_code=400, detail=f"correct_order_json is not valid JSON: {e}")

    puzzle = db.query(Puzzle).filter(Puzzle.id == req.id).first()

    if puzzle:
        puzzle.puzzle_set_id = req.puzzle_set_id
        puzzle.title = req.title
        puzzle.description = req.description
        puzzle.language = req.language
        puzzle.difficulty = req.difficulty
        puzzle.blocks_json = req.blocks_json
        puzzle.correct_order_json = req.correct_order_json
        puzzle.has_distractors = req.has_distractors
        puzzle.requires_indentation = req.requires_indentation
        puzzle.fixed_indentation = req.fixed_indentation
        puzzle.is_simplified = req.is_simplified
    else:
        puzzle = Puzzle(
            id=req.id,
            puzzle_set_id=req.puzzle_set_id,
            title=req.title,
            description=req.description,
            language=req.language,
            difficulty=req.difficulty,
            blocks_json=req.blocks_json,
            correct_order_json=req.correct_order_json,
            has_distractors=req.has_distractors,
            requires_indentation=req.requires_indentation,
            fixed_indentation=req.fixed_indentation,
            is_simplified=req.is_simplified,
            creator_id=user.id
        )
        db.add(puzzle)
    db.commit()
    db.refresh(puzzle)
    return {"message": "Puzzle created successfully", "id": puzzle.id}

@app.delete("/api/admin/puzzle/{puzzle_id}")
def delete_puzzle(
    puzzle_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_admin_user)
):
    puzzle = db.query(Puzzle).filter(Puzzle.id == puzzle_id).first()
    if not puzzle:
        raise HTTPException(status_code=404, detail="Puzzle not found")
    db.delete(puzzle)
    db.commit()
    return {"message": "Puzzle deleted"}

# ---------- Puzzle (protected) ----------
@app.get("/api/puzzle-sets")
def list_puzzle_sets(db: Session = Depends(get_db)):
    # Group by puzzle_set_id
    puzzles = db.query(Puzzle).all()
    sets_dict = {}
    for p in puzzles:
        if p.puzzle_set_id not in sets_dict:
            sets_dict[p.puzzle_set_id] = {
                "id": p.puzzle_set_id,
                "title": p.title.split("-")[0].strip() if p.title else p.puzzle_set_id,
                "description": p.description
            }
    return {"puzzle_sets": list(sets_dict.values())}

@app.get("/api/puzzle/{puzzle_set_id}")
def get_puzzle(
    puzzle_set_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    difficulty = get_difficulty_level(db, user.id, puzzle_set_id)
    # Find puzzle matching set and difficulty
    puzzle_model = db.query(Puzzle).filter(
        Puzzle.puzzle_set_id == puzzle_set_id,
        Puzzle.difficulty == difficulty
    ).first()
    
    if not puzzle_model:
        # Fallback to any puzzle in set if difficulty missing
        puzzle_model = db.query(Puzzle).filter(Puzzle.puzzle_set_id == puzzle_set_id).first()
        if not puzzle_model:
            raise HTTPException(status_code=404, detail="Puzzle set not found")

    try:
        blocks = json.loads(puzzle_model.blocks_json)
    except (json.JSONDecodeError, TypeError):
        raise HTTPException(status_code=422, detail="Puzzle data is corrupted: blocks_json is not valid JSON. An admin must edit and re-save this puzzle.")

    try:
        correct_orders = json.loads(puzzle_model.correct_order_json)
    except (json.JSONDecodeError, TypeError):
        raise HTTPException(status_code=422, detail="Puzzle data is corrupted: correct_order_json is not valid JSON. An admin must edit and re-save this puzzle.")
    
    if should_add_scaffolding(db, user.id, puzzle_model.id):
        if blocks:
            blocks[0]["is_locked"] = True
            blocks[-1]["is_locked"] = True
    if difficulty in ["easy", "medium"]:
        blocks = [b for b in blocks if not b.get("is_distractor", False)]
        
    unlocked = [b for b in blocks if not b.get("is_locked", False)]
    locked = [b for b in blocks if b.get("is_locked", False)]
    random.shuffle(unlocked)
    
    locked_ids = {b["id"] for b in locked}
    result_blocks = []
    
    if correct_orders and correct_orders[0]:
        for block_id in correct_orders[0]:
            if block_id in locked_ids:
                for b in blocks:
                    if b["id"] == block_id:
                        result_blocks.append(b)
                        break
            else:
                if unlocked:
                    result_blocks.append(unlocked.pop(0))
    result_blocks.extend(unlocked)
    
    return {
        "id": puzzle_model.id,
        "title": puzzle_model.title,
        "description": puzzle_model.description,
        "difficulty": difficulty,
        "blocks": result_blocks,
        "requires_indentation": puzzle_model.requires_indentation,
        "fixed_indentation": puzzle_model.fixed_indentation
    }


@app.post("/api/puzzle/check")
def check_answer(
    submission: PuzzleSubmission,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    puzzle_id = submission.puzzle_id
    puzzle_model = db.query(Puzzle).filter(Puzzle.id == puzzle_id).first()
    
    if not puzzle_model:
        raise HTTPException(status_code=404, detail="Puzzle not found")
        
    blocks = json.loads(puzzle_model.blocks_json)
    correct_orders = json.loads(puzzle_model.correct_order_json)
    progress = get_or_create_progress(db, user.id, puzzle_id)
    progress.attempts += 1
    order_correct = False
    for correct_order in correct_orders:
        correct_set = set(correct_order)
        submitted_order = [b.id for b in submission.blocks if b.id in correct_set]
        order_correct = order_correct or (submitted_order == correct_order)
        
    indent_correct = True
    if order_correct:
        if puzzle_model.requires_indentation and not puzzle_model.fixed_indentation:
            for block in submission.blocks:
                orig = next((b for b in blocks if b["id"] == block.id), None)
                if orig and block.indent_level != orig["indent_level"]:
                    indent_correct = False
                    break

    is_correct = order_correct and indent_correct
    if not is_correct:
        progress.failures += 1
    else:
        progress.append_time(submission.time_elapsed)
    db.commit()
    db.refresh(progress)
    
    # Broadcast leaderboard updates in background
    leaderboard_data = get_leaderboard_data(db)
    async def send_updates():
        await manager.broadcast({"leaderboard": leaderboard_data})
    background_tasks.add_task(send_updates)
    
    feedback = []
    for i, block_id in enumerate(correct_order):
        submitted_idx = submitted_order.index(block_id) if block_id in submitted_order else -1
        pos_ok = submitted_idx == i
        indent_ok = True
        if puzzle_model.requires_indentation:
            sub_block = next((b for b in submission.blocks if b.id == block_id), None)
            orig = next((b for b in blocks if b["id"] == block_id), None)
            if sub_block and orig:
                indent_ok = sub_block.indent_level == orig["indent_level"]
        feedback.append({"block_id": block_id, "position_correct": pos_ok, "indent_correct": indent_ok})
    return {
        "correct": is_correct,
        "feedback": feedback,
        "attempts": progress.attempts,
        "failures": progress.failures,
    }


@app.get("/api/progress")
def get_progress_list(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Return all puzzle progress for the current user."""
    rows = db.query(PuzzleProgress).filter(PuzzleProgress.user_id == user.id).all()
    return {
        "progress": [
            {
                "puzzle_id": p.puzzle_id,
                "attempts": p.attempts,
                "failures": p.failures,
                "completed": p.completed,
                "avg_time": p.avg_time,
            }
            for p in rows
        ]
    }


@app.get("/api/profile")
def get_profile(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Return user info and aggregated stats for the profile page."""
    rows = db.query(PuzzleProgress).filter(PuzzleProgress.user_id == user.id).all()
    completed = [p for p in rows if p.completed]
    puzzles_completed = len(completed)
    total_attempts = sum(p.attempts for p in rows)
    avg_attempts = round(total_attempts / len(rows), 1) if rows else None
    times = []
    for p in rows:
        times.extend(p.times)
    avg_time_seconds = round(sum(times) / len(times), 1) if times else None
    return {
        "user": {
            "id": user.id,
            "email": user.email,
            "username": getattr(user, "username", None) or user.email,
        },
        "stats": {
            "puzzles_completed": puzzles_completed,
            "avg_attempts": avg_attempts,
            "avg_time_seconds": avg_time_seconds,
        },
    }


@app.get("/api/admin/profile")
def get_admin_profile(user: User = Depends(get_admin_user), db: Session = Depends(get_db)):
    """Return admin user info and puzzle-creation stats grouped by difficulty."""
    created = db.query(Puzzle).filter(Puzzle.creator_id == user.id).all()
    return {
        "user": {
            "id": user.id,
            "email": user.email,
            "username": getattr(user, "username", None) or user.email.split("@")[0],
        },
        "stats": {
            "total_created": len(created),
            "easy_created":   sum(1 for p in created if p.difficulty == "easy"),
            "medium_created": sum(1 for p in created if p.difficulty == "medium"),
            "hard_created":   sum(1 for p in created if p.difficulty == "hard"),
        },
    }


# ---------- Leaderboard API ----------
@app.get("/api/leaderboard")
def get_leaderboard(db: Session = Depends(get_db)):
    return {"leaderboard": get_leaderboard_data(db)}


@app.websocket("/api/leaderboard/ws")
async def websocket_leaderboard(websocket: WebSocket):
    await manager.connect(websocket)
    try:
        while True:
            # Keep connection alive
            await websocket.receive_text()
    except WebSocketDisconnect:
        manager.disconnect(websocket)


@app.post("/api/execute")
async def execute_code(
    body: ExecuteRequest,
    user: User = Depends(get_current_user)
):
    """
    Safely executes code via the public Judge0 CE API.
    Does not run arbitrary code on the local server.
    """
    # Using the public Judge0 CE endpoint. 
    # For production, consider self-hosting or using a RapidAPI key.
    url = "https://ce.judge0.com/submissions?base64_encoded=false&wait=true"
    payload = {
        "source_code": body.code,
        "language_id": body.language_id,
    }
    
    try:
        async with httpx.AsyncClient() as client:
            response = await client.post(url, json=payload, timeout=15.0)
            
            if response.status_code not in (200, 201):
                raise HTTPException(
                    status_code=500, 
                    detail=f"Execution service error: {response.status_code}"
                )
            
            result = response.json()
            return {
                "stdout": result.get("stdout"),
                "stderr": result.get("stderr"),
                "compile_output": result.get("compile_output"),
                "message": result.get("message"),
                "status": result.get("status", {}).get("description"),
                "time": result.get("time"),
                "memory": result.get("memory")
            }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Execution failed: {str(e)}")
