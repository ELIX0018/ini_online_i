from pydantic import BaseModel
from typing import Optional, List, Dict, Any
from datetime import datetime
from enum import Enum


class FileType(str, Enum):
    INI = "ini"
    JSON = "json"
    BIN = "bin"


class User(BaseModel):
    id: str
    name: str
    color: str
    cursor_line: int = 0


class FileSession(BaseModel):
    file_id: str
    file_type: FileType
    file_name: str
    content: Any
    original_bytes: Optional[bytes] = None
    users: Dict[str, User] = {}
    line_locks: Dict[int, str] = {}
    line_owners: Dict[int, str] = {}
    last_modified: datetime = datetime.now()
    created_at: datetime = datetime.now()


class LineChange(BaseModel):
    line_number: int
    old_content: str
    new_content: str
    user_id: str
    timestamp: datetime = datetime.now()


class CursorUpdate(BaseModel):
    user_id: str
    line_number: int
    timestamp: datetime = datetime.now()


class BinLine(BaseModel):
    offset: str
    hex_data: str
    ascii_data: str
    raw_bytes: bytes


class SyncMessage(BaseModel):
    type: str
    file_id: str
    user_id: str
    data: Optional[Dict[str, Any]] = None
    timestamp: datetime = datetime.now()
