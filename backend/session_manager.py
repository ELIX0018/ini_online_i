import uuid
from typing import Dict, Optional, List, Any
from datetime import datetime
from models import FileSession, User, FileType, LineChange, CursorUpdate
from file_parser import FileParser


class SessionManager:
    def __init__(self):
        self.sessions: Dict[str, FileSession] = {}
        self.user_colors = [
            "#FF6B6B", "#4ECDC4", "#45B7D1", "#96CEB4",
            "#FFEAA7", "#DDA0DD", "#98D8C8", "#F7DC6F",
            "#BB8FCE", "#85C1E9", "#F8B739", "#ED4245"
        ]
        self.color_index = 0

    def _get_next_color(self) -> str:
        color = self.user_colors[self.color_index % len(self.user_colors)]
        self.color_index += 1
        return color

    def create_session(
        self,
        file_name: str,
        file_content: bytes,
        file_type: Optional[FileType] = None
    ) -> FileSession:
        if file_type is None:
            file_type = FileParser.detect_type(file_name)
        
        file_id = str(uuid.uuid4())[:8].upper()
        
        parsed_content = FileParser.parse(file_content, file_type)
        
        session = FileSession(
            file_id=file_id,
            file_type=file_type,
            file_name=file_name,
            content=parsed_content,
            original_bytes=file_content if file_type == FileType.BIN else None,
            users={},
            line_locks={},
            last_modified=datetime.now(),
            created_at=datetime.now()
        )
        
        self.sessions[file_id] = session
        return session

    def get_session(self, file_id: str) -> Optional[FileSession]:
        return self.sessions.get(file_id)

    def join_session(self, file_id: str, user_name: str) -> Optional[User]:
        session = self.get_session(file_id)
        if not session:
            return None
        
        user_id = str(uuid.uuid4())[:8]
        color = self._get_next_color()
        
        user = User(
            id=user_id,
            name=user_name,
            color=color,
            cursor_line=0
        )
        
        session.users[user_id] = user
        return user

    def leave_session(self, file_id: str, user_id: str):
        session = self.get_session(file_id)
        if not session or user_id not in session.users:
            return False, False
        
        for line, lock_user_id in list(session.line_locks.items()):
            if lock_user_id == user_id:
                del session.line_locks[line]
        
        user_count_before = len(session.users)
        del session.users[user_id]
        
        if user_count_before == 1 and len(session.users) == 0:
            return True, True
        
        return True, False

    def update_cursor(self, file_id: str, user_id: str, line_number: int) -> bool:
        session = self.get_session(file_id)
        if not session or user_id not in session.users:
            return False
        
        user = session.users[user_id]
        old_line = user.cursor_line
        
        if old_line in session.line_locks and session.line_locks[old_line] == user_id:
            del session.line_locks[old_line]
        
        if line_number not in session.line_locks:
            session.line_locks[line_number] = user_id
            user.cursor_line = line_number
        else:
            user.cursor_line = line_number
        
        return True

    def is_line_locked(self, file_id: str, line_number: int, user_id: str) -> bool:
        session = self.get_session(file_id)
        if not session:
            return True
        
        if line_number not in session.line_locks:
            return False
        
        return session.line_locks[line_number] != user_id

    def get_line_owner(self, file_id: str, line_number: int) -> Optional[User]:
        session = self.get_session(file_id)
        if not session:
            return None
        
        if line_number not in session.line_locks:
            return None
        
        user_id = session.line_locks[line_number]
        return session.users.get(user_id)

    def get_session_users(self, file_id: str) -> List[User]:
        session = self.get_session(file_id)
        if not session:
            return []
        
        return list(session.users.values())

    def get_session_state(self, file_id: str) -> Optional[Dict]:
        session = self.get_session(file_id)
        if not session:
            return None
        
        user_colors = {}
        for user in session.users.values():
            user_colors[user.id] = user.color
        
        return {
            "file_id": session.file_id,
            "file_type": session.file_type.value,
            "file_name": session.file_name,
            "content": session.content,
            "users": [
                {
                    "id": u.id,
                    "name": u.name,
                    "color": u.color,
                    "cursor_line": u.cursor_line
                }
                for u in session.users.values()
            ],
            "line_locks": session.line_locks,
            "line_owners": session.line_owners,
            "user_colors": user_colors,
            "last_modified": session.last_modified.isoformat()
        }

    def update_content(self, file_id: str, new_content: Any, user_id: str, line_number: int = None) -> bool:
        session = self.get_session(file_id)
        if not session or user_id not in session.users:
            return False
        
        session.content = new_content
        session.last_modified = datetime.now()
        
        if line_number is not None:
            session.line_owners[line_number] = user_id
        
        return True

    def get_file_bytes(self, file_id: str) -> Optional[bytes]:
        session = self.get_session(file_id)
        if not session:
            return None
        
        if session.file_type == FileType.BIN:
            if isinstance(session.content, list):
                return FileParser.bin_to_bytes(session.content)
            return session.original_bytes
        else:
            content_str = FileParser.to_string(session.content, session.file_type)
            return content_str.encode('utf-8')
    
    def cleanup_empty_session(self, file_id: str) -> bool:
        session = self.get_session(file_id)
        if not session:
            return False
        
        if len(session.users) == 0:
            del self.sessions[file_id]
            return True
        
        return False
    
    def update_line_owner(self, file_id: str, line_number: int, user_id: str) -> bool:
        session = self.get_session(file_id)
        if not session or user_id not in session.users:
            return False
        
        session.line_owners[line_number] = user_id
        return True
    
    def is_session_empty(self, file_id: str) -> bool:
        session = self.get_session(file_id)
        if not session:
            return True
        return len(session.users) == 0
