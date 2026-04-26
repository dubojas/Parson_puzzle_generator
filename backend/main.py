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
