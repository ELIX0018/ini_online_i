from pydantic import BaseModel
from typing import Optional, List, Dict, Any, Union
from datetime import datetime
from enum import Enum


class FileType(str, Enum):
    INI = "ini"
    JSON = "json"
    BIN = "bin"
    EXCEL = "excel"


class SessionType(str, Enum):
    FILE = "file"
    FOLDER = "folder"


class FileNodeType(str, Enum):
    FILE = "file"
    DIRECTORY = "directory"


class FileNode(BaseModel):
    name: str
    path: str
    type: FileNodeType
    file_type: Optional[FileType] = None
    content: Optional[Any] = None
    original_bytes: Optional[bytes] = None
    line_locks: Dict[int, str] = {}
    line_owners: Dict[int, str] = {}
    children: Optional[Dict[str, "FileNode"]] = None


class User(BaseModel):
    id: str
    name: str
    color: str
    cursor_line: int = 0
    current_path: Optional[str] = None


class FileSession(BaseModel):
    file_id: str
    session_type: SessionType = SessionType.FILE
    file_type: Optional[FileType] = None
    file_name: str
    content: Optional[Any] = None
    original_bytes: Optional[bytes] = None
    users: Dict[str, User] = {}
    line_locks: Dict[int, str] = {}
    line_owners: Dict[int, str] = {}
    file_tree: Optional[Dict[str, FileNode]] = None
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
