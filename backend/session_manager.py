import uuid
from typing import Dict, Optional, List, Any
from datetime import datetime
from models import FileSession, User, FileType, SessionType, FileNode, FileNodeType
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
            session_type=SessionType.FILE,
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

    def create_folder_session(
        self,
        folder_name: str,
        files: List[Dict[str, Any]]
    ) -> FileSession:
        file_id = str(uuid.uuid4())[:8].upper()
        
        root_node = FileNode(
            name=folder_name,
            path="/",
            type=FileNodeType.DIRECTORY,
            children={}
        )
        
        for file_info in files:
            relative_path = file_info.get("relative_path", file_info.get("name", ""))
            content = file_info.get("content", b"")
            name = file_info.get("name", "")
            
            path_parts = self._split_path(relative_path)
            current_node = root_node
            
            for i, part in enumerate(path_parts[:-1]):
                if part not in current_node.children:
                    dir_path = "/" + "/".join(path_parts[:i+1])
                    current_node.children[part] = FileNode(
                        name=part,
                        path=dir_path,
                        type=FileNodeType.DIRECTORY,
                        children={}
                    )
                current_node = current_node.children[part]
            
            file_name = path_parts[-1] if path_parts else name
            file_path = "/" + relative_path.replace("\\", "/")
            
            try:
                file_type = FileParser.detect_type(file_name)
                parsed_content = FileParser.parse(content, file_type)
                
                current_node.children[file_name] = FileNode(
                    name=file_name,
                    path=file_path,
                    type=FileNodeType.FILE,
                    file_type=file_type,
                    content=parsed_content,
                    original_bytes=content if file_type == FileType.BIN else None,
                    line_locks={},
                    line_owners={}
                )
            except ValueError:
                continue
        
        session = FileSession(
            file_id=file_id,
            session_type=SessionType.FOLDER,
            file_name=folder_name,
            users={},
            line_locks={},
            file_tree={"root": root_node},
            last_modified=datetime.now(),
            created_at=datetime.now()
        )
        
        self.sessions[file_id] = session
        return session

    def _split_path(self, path: str) -> List[str]:
        path = path.replace("\\", "/")
        parts = [p for p in path.split("/") if p]
        return parts

    def get_node_by_path(self, file_id: str, path: str) -> Optional[FileNode]:
        session = self.get_session(file_id)
        if not session or not session.file_tree:
            return None
        
        if path == "/" or path == "":
            return session.file_tree.get("root")
        
        root = session.file_tree.get("root")
        if not root:
            return None
        
        path_parts = self._split_path(path)
        current_node = root
        
        for part in path_parts:
            if not current_node.children or part not in current_node.children:
                return None
            current_node = current_node.children[part]
        
        return current_node

    def get_directory_children(self, file_id: str, path: str) -> Optional[List[Dict]]:
        node = self.get_node_by_path(file_id, path)
        if not node or node.type != FileNodeType.DIRECTORY:
            return None
        
        if not node.children:
            return []
        
        children = []
        for name, child_node in node.children.items():
            children.append({
                "name": child_node.name,
                "path": child_node.path,
                "type": child_node.type.value,
                "file_type": child_node.file_type.value if child_node.file_type else None
            })
        
        children.sort(key=lambda x: (0 if x["type"] == "directory" else 1, x["name"]))
        return children

    def get_file_content(self, file_id: str, path: str) -> Optional[Dict]:
        node = self.get_node_by_path(file_id, path)
        if not node or node.type != FileNodeType.FILE:
            return None
        
        return {
            "name": node.name,
            "path": node.path,
            "file_type": node.file_type.value if node.file_type else None,
            "content": node.content,
            "line_locks": node.line_locks,
            "line_owners": node.line_owners
        }

    def update_file_content(self, file_id: str, path: str, new_content: Any, user_id: str, line_number: int = None) -> bool:
        node = self.get_node_by_path(file_id, path)
        if not node or node.type != FileNodeType.FILE:
            return False
        
        node.content = new_content
        
        if line_number is not None:
            node.line_owners[line_number] = user_id
        
        session = self.get_session(file_id)
        if session:
            session.last_modified = datetime.now()
        
        return True

    def update_file_cursor(self, file_id: str, path: str, user_id: str, line_number: int) -> bool:
        session = self.get_session(file_id)
        if not session or user_id not in session.users:
            return False
        
        user = session.users[user_id]
        old_path = user.current_path
        
        if old_path and old_path != path:
            old_node = self.get_node_by_path(file_id, old_path)
            if old_node and old_node.type == FileNodeType.FILE:
                old_line = user.cursor_line
                if old_line in old_node.line_locks and old_node.line_locks[old_line] == user_id:
                    del old_node.line_locks[old_line]
        
        user.current_path = path
        
        node = self.get_node_by_path(file_id, path)
        if node and node.type == FileNodeType.FILE:
            old_line = user.cursor_line
            if old_line in node.line_locks and node.line_locks[old_line] == user_id:
                del node.line_locks[old_line]
            
            if line_number not in node.line_locks:
                node.line_locks[line_number] = user_id
            
            user.cursor_line = line_number
        
        return True

    def get_users_browsing_path(self, file_id: str, path: str) -> List[Dict]:
        session = self.get_session(file_id)
        if not session:
            return []
        
        users = []
        for user_id, user in session.users.items():
            if user.current_path == path:
                users.append({
                    "id": user.id,
                    "name": user.name,
                    "color": user.color
                })
        
        return users

    def get_session(self, file_id: str) -> Optional[FileSession]:
        return self.sessions.get(file_id)

    def join_session(self, file_id: str, user_name: str) -> Optional[User]:
        session = self.get_session(file_id)
        if not session:
            return None
        
        user_id = str(uuid.uuid4())[:8]
        color = self._get_next_color()
        
        current_path = "/"
        if session.session_type == SessionType.FOLDER:
            current_path = "/"
        
        user = User(
            id=user_id,
            name=user_name,
            color=color,
            cursor_line=0,
            current_path=current_path
        )
        
        session.users[user_id] = user
        return user

    def leave_session(self, file_id: str, user_id: str):
        session = self.get_session(file_id)
        if not session or user_id not in session.users:
            return False, False
        
        user = session.users[user_id]
        
        if user.current_path:
            node = self.get_node_by_path(file_id, user.current_path)
            if node and node.type == FileNodeType.FILE:
                for line, lock_user_id in list(node.line_locks.items()):
                    if lock_user_id == user_id:
                        del node.line_locks[line]
        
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
        
        if session.session_type == SessionType.FOLDER and user.current_path:
            return self.update_file_cursor(file_id, user.current_path, user_id, line_number)
        
        old_line = user.cursor_line
        
        if old_line in session.line_locks and session.line_locks[old_line] == user_id:
            del session.line_locks[old_line]
        
        if line_number not in session.line_locks:
            session.line_locks[line_number] = user_id
            user.cursor_line = line_number
        else:
            user.cursor_line = line_number
        
        return True

    def is_line_locked(self, file_id: str, line_number: int, user_id: str, path: str = None) -> bool:
        session = self.get_session(file_id)
        if not session:
            return True
        
        if path:
            node = self.get_node_by_path(file_id, path)
            if node and node.type == FileNodeType.FILE:
                if line_number not in node.line_locks:
                    return False
                return node.line_locks[line_number] != user_id
        
        if line_number not in session.line_locks:
            return False
        
        return session.line_locks[line_number] != user_id

    def get_line_owner(self, file_id: str, line_number: int, path: str = None) -> Optional[User]:
        session = self.get_session(file_id)
        if not session:
            return None
        
        if path:
            node = self.get_node_by_path(file_id, path)
            if node and node.type == FileNodeType.FILE:
                if line_number not in node.line_locks:
                    return None
                user_id = node.line_locks[line_number]
                return session.users.get(user_id)
        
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
        
        users_info = []
        for u in session.users.values():
            user_info = {
                "id": u.id,
                "name": u.name,
                "color": u.color,
                "cursor_line": u.cursor_line
            }
            if u.current_path:
                user_info["current_path"] = u.current_path
            users_info.append(user_info)
        
        state = {
            "file_id": session.file_id,
            "session_type": session.session_type.value,
            "file_type": session.file_type.value if session.file_type else None,
            "file_name": session.file_name,
            "content": session.content,
            "users": users_info,
            "line_locks": session.line_locks,
            "line_owners": session.line_owners,
            "user_colors": user_colors,
            "last_modified": session.last_modified.isoformat()
        }
        
        if session.session_type == SessionType.FOLDER:
            state["current_directory"] = "/"
            state["directory_children"] = self.get_directory_children(file_id, "/")
        
        return state

    def update_content(self, file_id: str, new_content: Any, user_id: str, line_number: int = None, path: str = None) -> bool:
        session = self.get_session(file_id)
        if not session or user_id not in session.users:
            return False
        
        if path:
            return self.update_file_content(file_id, path, new_content, user_id, line_number)
        
        session.content = new_content
        session.last_modified = datetime.now()
        
        if line_number is not None:
            session.line_owners[line_number] = user_id
        
        return True

    def get_file_bytes(self, file_id: str, path: str = None) -> Optional[bytes]:
        session = self.get_session(file_id)
        if not session:
            return None
        
        if path:
            node = self.get_node_by_path(file_id, path)
            if not node or node.type != FileNodeType.FILE:
                return None
            
            if node.file_type == FileType.BIN:
                if isinstance(node.content, list):
                    return FileParser.bin_to_bytes(node.content)
                return node.original_bytes
            elif node.file_type == FileType.EXCEL:
                if isinstance(node.content, dict):
                    return FileParser.excel_to_bytes(node.content)
                return node.original_bytes
            else:
                content_str = FileParser.to_string(node.content, node.file_type)
                return content_str.encode('utf-8')
        
        if session.file_type == FileType.BIN:
            if isinstance(session.content, list):
                return FileParser.bin_to_bytes(session.content)
            return session.original_bytes
        elif session.file_type == FileType.EXCEL:
            if isinstance(session.content, dict):
                return FileParser.excel_to_bytes(session.content)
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
    
    def update_line_owner(self, file_id: str, line_number: int, user_id: str, path: str = None) -> bool:
        session = self.get_session(file_id)
        if not session or user_id not in session.users:
            return False
        
        if path:
            node = self.get_node_by_path(file_id, path)
            if node and node.type == FileNodeType.FILE:
                node.line_owners[line_number] = user_id
                return True
            return False
        
        session.line_owners[line_number] = user_id
        return True
    
    def is_session_empty(self, file_id: str) -> bool:
        session = self.get_session(file_id)
        if not session:
            return True
        return len(session.users) == 0
