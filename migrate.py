import sys
from unittest.mock import MagicMock
sys.modules['httpx'] = MagicMock()
sys.modules['websockets'] = MagicMock()

import json
from backend.database import SessionLocal, Puzzle, User, init_db
from backend.main import puzzle_sets, initialize_puzzles

def migrate():
    print("Initializing Database...")
    init_db()
    initialize_puzzles()
    
    db = SessionLocal()
    try:
        users = db.query(User).all()
        for user in users:
            if not user.role:
                user.role = "STUDENT"
        
        for set_id, diffs in puzzle_sets.items():
            for difficulty, p in diffs.items():
                existing = db.query(Puzzle).filter(Puzzle.id == p["id"]).first()
                if not existing:
                    print(f"Adding puzzle {p['id']}...")
                    puzzle = Puzzle(
                        id=p["id"],
                        puzzle_set_id=set_id,
                        title=p["title"],
                        description=p["description"],
                        language="c",
                        difficulty=difficulty,
                        blocks_json=json.dumps(p["blocks"]),
                        correct_order_json=json.dumps(p["correct_order"]),
                        has_distractors=any(b.get("is_distractor") for b in p["blocks"]),
                        requires_indentation=p.get("requires_indentation", False),
                        fixed_indentation=p.get("fixed_indentation", False),
                        is_simplified=p.get("is_simplified", False)
                    )
                    db.add(puzzle)
        db.commit()
        print("Migration complete!")
    finally:
        db.close()

if __name__ == "__main__":
    migrate()
