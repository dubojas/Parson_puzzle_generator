# Parsons Puzzle Generator (C)

An adaptive Parsons Puzzle learning system for **C code** with login/signup, database-backed progress, and a drag-and-drop interface.

## Features

### Frontend
- **Login / Sign up**: Email and password; JWT stored in localStorage
- **Drag-and-Drop**: Reorder code blocks vertically
- **Indentation**: Toggle indent (→/←) or click the indent bar
- **Check Answer**: Instant feedback with correct/incorrect highlighting per block

### Backend
- **Auth**: Signup, login, JWT (Bearer token)
- **Database**: SQLite (via SQLAlchemy) for users and per-user puzzle progress
- **Adaptive difficulty**: Distractors, scaffolding after 2 failures, simplification for nested loops
- **Progress**: Time-to-complete, attempts, and failures stored per user and puzzle

### Content (all in C)
- **3 puzzle sets**, each with Easy / Medium / Hard:
  1. **Simple Loop** – `for` loop, `printf`
  2. **Conditional Logic** – `if` / `else`
  3. **Nested Loops** – nested `for` loops (simplified to single loop on Easy)

## Setup

### Prerequisites
- Python 3.8+

### Backend

```bash
pip install -r requirements.txt
cd backend
uvicorn main:app --reload --port 8000
```

API: `http://localhost:8000`  
DB file: `backend/parsons_puzzle.db` (created on first run).

### Frontend

Serve the frontend (e.g. on port 8080):

```bash
cd frontend
python3 -m http.server 8080
```

Open `http://localhost:8080`, sign up or log in, then pick a puzzle set.

## Usage

1. **Sign up** or **log in** with email and password.
2. **Select a puzzle set** (Simple Loop, Conditional Logic, or Nested Loops).
3. **Reorder blocks** by dragging; use **→/←** or the indent bar for indentation.
4. **Check Answer** to see which lines are correct/incorrect.
5. Progress (attempts, failures, completion time) is saved in the DB and used to adjust difficulty.

## API (authenticated with `Authorization: Bearer <token>`)

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/auth/signup` | Register (email, password) |
| POST | `/api/auth/login` | Login (email, password) |
| GET | `/api/auth/me` | Current user (id, email) |
| GET | `/api/puzzle-sets` | List puzzle sets |
| GET | `/api/puzzle/{puzzle_set_id}` | Get puzzle (adaptive difficulty) |
| POST | `/api/puzzle/check` | Submit answer (puzzle_id, blocks, time_elapsed) |
| GET | `/api/progress` | Current user’s progress for all puzzles |

## Project layout

```
parson_puzzle_gen/
├── backend/
│   ├── main.py       # FastAPI, C puzzles, auth, progress
│   ├── database.py   # SQLAlchemy models (User, PuzzleProgress)
│   ├── auth.py      # Password hashing, JWT
│   └── parsons_puzzle.db   # SQLite DB (created at runtime)
├── frontend/
│   ├── index.html   # Auth screen + puzzle UI
│   ├── style.css
│   └── app.js       # Auth, API calls with token, drag-and-drop
├── requirements.txt
└── README.md
```

## Security note

For production, set a strong `SECRET_KEY` in `backend/auth.py` and use HTTPS.
