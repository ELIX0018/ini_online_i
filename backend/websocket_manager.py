from typing import Dict, List
from fastapi import WebSocket
import json
from datetime import datetime
from models import SyncMessage


class WebSocketManager:
    def __init__(self):
        self.active_connections: Dict[str, Dict[str, WebSocket]] = {}

    async def connect(self, websocket: WebSocket, file_id: str, user_id: str):
        await websocket.accept()
        
        if file_id not in self.active_connections:
            self.active_connections[file_id] = {}
        
        self.active_connections[file_id][user_id] = websocket

    def disconnect(self, file_id: str, user_id: str):
        if file_id in self.active_connections:
            if user_id in self.active_connections[file_id]:
                del self.active_connections[file_id][user_id]
            
            if not self.active_connections[file_id]:
                del self.active_connections[file_id]

    async def send_to_user(self, message: SyncMessage, user_id: str, file_id: str):
        if file_id not in self.active_connections:
            return
        
        if user_id not in self.active_connections[file_id]:
            return
        
        websocket = self.active_connections[file_id][user_id]
        
        try:
            message_dict = message.model_dump()
            message_dict['timestamp'] = message.timestamp.isoformat()
            await websocket.send_json(message_dict)
        except Exception:
            self.disconnect(file_id, user_id)

    async def broadcast_to_file(self, message: SyncMessage, file_id: str, exclude_user_id: str = None):
        if file_id not in self.active_connections:
            return
        
        message_dict = message.model_dump()
        message_dict['timestamp'] = message.timestamp.isoformat()
        
        for user_id, websocket in list(self.active_connections[file_id].items()):
            if exclude_user_id and user_id == exclude_user_id:
                continue
            
            try:
                await websocket.send_json(message_dict)
            except Exception:
                self.disconnect(file_id, user_id)

    async def broadcast_cursor_update(
        self,
        file_id: str,
        user_id: str,
        user_name: str,
        user_color: str,
        line_number: int,
        path: str = None
    ):
        message = SyncMessage(
            type="cursor_update",
            file_id=file_id,
            user_id=user_id,
            data={
                "user_name": user_name,
                "user_color": user_color,
                "line_number": line_number,
                "path": path
            },
            timestamp=datetime.now()
        )
        
        await self.broadcast_to_file(message, file_id, exclude_user_id=user_id)

    async def broadcast_content_update(
        self,
        file_id: str,
        user_id: str,
        user_name: str,
        content: any,
        path: str = None
    ):
        message = SyncMessage(
            type="content_update",
            file_id=file_id,
            user_id=user_id,
            data={
                "user_name": user_name,
                "content": content,
                "path": path
            },
            timestamp=datetime.now()
        )
        
        await self.broadcast_to_file(message, file_id, exclude_user_id=user_id)

    async def broadcast_navigate_update(
        self,
        file_id: str,
        user_id: str,
        user_name: str,
        user_color: str,
        new_path: str,
        old_path: str = None
    ):
        message = SyncMessage(
            type="navigate_update",
            file_id=file_id,
            user_id=user_id,
            data={
                "user_name": user_name,
                "user_color": user_color,
                "new_path": new_path,
                "old_path": old_path
            },
            timestamp=datetime.now()
        )
        
        await self.broadcast_to_file(message, file_id, exclude_user_id=user_id)

    async def broadcast_user_join(
        self,
        file_id: str,
        user_id: str,
        user_name: str,
        user_color: str
    ):
        message = SyncMessage(
            type="user_join",
            file_id=file_id,
            user_id=user_id,
            data={
                "user_name": user_name,
                "user_color": user_color,
                "cursor_line": 0
            },
            timestamp=datetime.now()
        )
        
        await self.broadcast_to_file(message, file_id, exclude_user_id=user_id)

    async def broadcast_user_leave(
        self,
        file_id: str,
        user_id: str,
        user_name: str
    ):
        message = SyncMessage(
            type="user_leave",
            file_id=file_id,
            user_id=user_id,
            data={
                "user_name": user_name
            },
            timestamp=datetime.now()
        )
        
        await self.broadcast_to_file(message, file_id, exclude_user_id=user_id)
    
    async def broadcast_last_user_leave(
        self,
        file_id: str,
        user_id: str,
        user_name: str
    ):
        message = SyncMessage(
            type="last_user_leave",
            file_id=file_id,
            user_id=user_id,
            data={
                "user_name": user_name,
                "message": f"用户 {user_name} 已退出，当前会话已无用户在线，会话即将关闭"
            },
            timestamp=datetime.now()
        )
        
        await self.broadcast_to_file(message, file_id)

    async def broadcast_sync_request(
        self,
        file_id: str,
        user_id: str
    ):
        message = SyncMessage(
            type="sync_request",
            file_id=file_id,
            user_id=user_id,
            timestamp=datetime.now()
        )
        
        await self.send_to_user(message, user_id, file_id)

    def get_connected_users(self, file_id: str) -> List[str]:
        if file_id not in self.active_connections:
            return []
        return list(self.active_connections[file_id].keys())

    def is_user_connected(self, file_id: str, user_id: str) -> bool:
        if file_id not in self.active_connections:
            return False
        return user_id in self.active_connections[file_id]
