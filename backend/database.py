"""SQLite database and SQLAlchemy models for users and progress."""
import json
from datetime import datetime, timezone
from sqlalchemy import create_engine, Column, Integer, String, Float, Boolean, ForeignKey, DateTime, Text
from sqlalchemy.orm import declarative_base, relationship, sessionmaker

SQLALCHEMY_DATABASE_URL = "sqlite:///./parsons_puzzle.db"
engine = create_engine(SQLALCHEMY_DATABASE_URL, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


class User(Base):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True, index=True)
    username = Column(String(255), nullable=False, default="")
    email = Column(String(255), unique=True, index=True, nullable=False)
    password_hash = Column(String(255), nullable=False)
    role = Column(String(50), nullable=False, default="STUDENT")
    created_at = Column(DateTime, default=datetime.utcnow)


class PuzzleProgress(Base):
    __tablename__ = "puzzle_progress"
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    puzzle_id = Column(String(64), nullable=False, index=True)  # e.g. loop_1_easy
    attempts = Column(Integer, default=0)
    failures = Column(Integer, default=0)
    completed = Column(Boolean, default=False)
    avg_time = Column(Float, nullable=True)
    times_json = Column(Text, nullable=True)  # JSON array of completion times
    date_time = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    @property
    def times(self):
        if not self.times_json:
            return []
        try:
            return json.loads(self.times_json)
        except Exception:
            return []

    def append_time(self, t: float):
        times = self.times
        times.append(t)
        self.times_json = json.dumps(times)
        self.avg_time = sum(times) / len(times) if times else None
        self.completed = True


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

class Puzzle(Base):
    __tablename__ = "puzzles"
    id = Column(String(64), primary_key=True, index=True)
    puzzle_set_id = Column(String(64), nullable=False, index=True)
    title = Column(String(255), nullable=False)
    description = Column(Text, nullable=False)
    language = Column(String(50), nullable=False, default="c")
    difficulty = Column(String(50), nullable=False)
    blocks_json = Column(Text, nullable=False)  # JSON string of blocks
    correct_order_json = Column(Text, nullable=False) # JSON string of list of lists
    has_distractors = Column(Boolean, default=False)
    requires_indentation = Column(Boolean, default=False)
    fixed_indentation = Column(Boolean, default=False)
    is_simplified = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    creator_id = Column(Integer, ForeignKey("users.id"), nullable=True)


def init_db():
    Base.metadata.create_all(bind=engine)
