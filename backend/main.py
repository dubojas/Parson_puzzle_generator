from fastapi import FastAPI, HTTPException, Depends
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, EmailStr
from typing import List, Optional
import random
import time
from datetime import datetime, timezone
from sqlalchemy.orm import Session

from database import init_db, get_db, User, PuzzleProgress
from auth import hash_password, verify_password, create_access_token, get_current_user

app = FastAPI(title="Parsons Puzzle Generator")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

puzzle_sets = {}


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


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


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
    initialize_puzzles()


@app.get("/")
def root():
    return {"message": "Parsons Puzzle Generator API"}


# ---------- Auth ----------
@app.post("/api/auth/signup")
def signup(body: SignupRequest, db: Session = Depends(get_db)):
    if db.query(User).filter(User.email == body.email).first():
        raise HTTPException(status_code=400, detail="Email already registered")
    user = User(username=body.email, email=body.email, password_hash=hash_password(body.password))
    db.add(user)
    db.commit()
    db.refresh(user)
    token = create_access_token(data={"sub": str(user.id)})
    return {"access_token": token, "token_type": "bearer", "user": {"id": user.id, "email": user.email}}


@app.post("/api/auth/login")
def login(body: LoginRequest, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == body.email).first()
    if not user or not verify_password(body.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid email or password")
    token = create_access_token(data={"sub": str(user.id)})
    return {"access_token": token, "token_type": "bearer", "user": {"id": user.id, "email": user.email}}


@app.get("/api/auth/me")
def me(user: User = Depends(get_current_user)):
    return {"id": user.id, "email": user.email}


# ---------- Puzzle (protected) ----------
@app.get("/api/puzzle-sets")
def list_puzzle_sets():
    return {
        "puzzle_sets": [
            {"id": "loop_1", "title": "Simple Loop (C)", "description": "Learn basic for-loop in C"},
            {"id": "conditional_1", "title": "Conditional Logic (C)", "description": "Master if-else in C"},
            {"id": "nested_loop_1", "title": "Nested Loops (C)", "description": "Work with nested loops in C"},
        ]
    }


@app.get("/api/puzzle/{puzzle_set_id}")
def get_puzzle(
    puzzle_set_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    if puzzle_set_id not in puzzle_sets:
        raise HTTPException(status_code=404, detail="Puzzle set not found")
    print(puzzle_set_id)
    difficulty = get_difficulty_level(db, user.id, puzzle_set_id)
    puzzle_data = puzzle_sets[puzzle_set_id][difficulty].copy()
    if should_add_scaffolding(db, user.id, puzzle_data["id"]):
        blocks = puzzle_data["blocks"]
        if blocks:
            blocks[0]["is_locked"] = True
            blocks[-1]["is_locked"] = True
    if difficulty in ["easy", "medium"]:
        puzzle_data["blocks"] = [b for b in puzzle_data["blocks"] if not b.get("is_distractor", False)]
    blocks = puzzle_data["blocks"].copy()
    unlocked = [b for b in blocks if not b.get("is_locked", False)]
    locked = [b for b in blocks if b.get("is_locked", False)]
    random.shuffle(unlocked)
    correct_orders = puzzle_data["correct_order"]
    locked_ids = {b["id"] for b in locked}
    result_blocks = []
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
    puzzle_data["blocks"] = result_blocks
    puzzle_data["difficulty"] = difficulty
    return puzzle_data


@app.post("/api/puzzle/check")
def check_answer(
    submission: PuzzleSubmission,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    puzzle_id = submission.puzzle_id
    puzzle_data = None
    for ps in puzzle_sets.values():
        for diff in ["easy", "medium", "hard"]:
            if ps[diff]["id"] == puzzle_id:
                puzzle_data = ps[diff]
                break
        if puzzle_data:
            break
    if not puzzle_data:
        raise HTTPException(status_code=404, detail="Puzzle not found")
    progress = get_or_create_progress(db, user.id, puzzle_id)
    progress.attempts += 1
    correct_orders = puzzle_data["correct_order"]
    order_correct = False
    for correct_order in correct_orders:
        correct_set = set(correct_order)
        submitted_order = [b.id for b in submission.blocks if b.id in correct_set]
        order_correct = order_correct or (submitted_order == correct_order)
        
    indent_correct = True
    if order_correct:
        if puzzle_data.get("requires_indentation", False) and not puzzle_data.get("fixed_indentation", False):
            for block in submission.blocks:
                orig = next((b for b in puzzle_data["blocks"] if b["id"] == block.id), None)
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
    feedback = []
    for i, block_id in enumerate(correct_order):
        submitted_idx = submitted_order.index(block_id) if block_id in submitted_order else -1
        pos_ok = submitted_idx == i
        indent_ok = True
        if puzzle_data.get("requires_indentation", False):
            sub_block = next((b for b in submission.blocks if b.id == block_id), None)
            orig = next((b for b in puzzle_data["blocks"] if b["id"] == block_id), None)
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
