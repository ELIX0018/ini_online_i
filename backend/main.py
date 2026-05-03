from fastapi import FastAPI, WebSocket, WebSocketDisconnect, UploadFile, File, HTTPException, Form
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from typing import Optional, Dict, Any, List
from io import BytesIO
import json
from datetime import datetime

from models import FileType, SyncMessage, SessionType, FileNodeType
from session_manager import SessionManager
from websocket_manager import WebSocketManager
from file_parser import FileParser


app = FastAPI(title="Online INI Collaborative Editor")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

session_manager = SessionManager()
websocket_manager = WebSocketManager()


class JoinSessionRequest(BaseModel):
    file_id: str
    user_name: str


class UpdateCursorRequest(BaseModel):
    file_id: str
    user_id: str
    line_number: int
    path: Optional[str] = None


class UpdateContentRequest(BaseModel):
    file_id: str
    user_id: str
    content: Any
    line_number: int = None
    path: Optional[str] = None


class NavigatePathRequest(BaseModel):
    file_id: str
    user_id: str
    path: str


@app.post("/upload")
async def upload_file(file: UploadFile = File(...)):
    content = await file.read()
    
    try:
        session = session_manager.create_session(
            file_name=file.filename,
            file_content=content
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    
    return {
        "file_id": session.file_id,
        "session_type": session.session_type.value,
        "file_type": session.file_type.value if session.file_type else None,
        "file_name": session.file_name
    }


@app.post("/upload-folder")
async def upload_folder(
    files: List[UploadFile] = File(...),
    folder_name: str = Form("uploaded_folder")
):
    files_info = []
    
    for file in files:
        content = await file.read()
        relative_path = file.filename or ""
        
        files_info.append({
            "name": file.filename.split("/")[-1] if "/" in file.filename else file.filename,
            "relative_path": relative_path,
            "content": content
        })
    
    try:
        session = session_manager.create_folder_session(
            folder_name=folder_name,
            files=files_info
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    
    return {
        "file_id": session.file_id,
        "session_type": session.session_type.value,
        "file_name": session.file_name
    }


@app.post("/join")
async def join_session(request: JoinSessionRequest):
    session = session_manager.get_session(request.file_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    
    user = session_manager.join_session(request.file_id, request.user_name)
    if not user:
        raise HTTPException(status_code=500, detail="Failed to join session")
    
    state = session_manager.get_session_state(request.file_id)
    
    return {
        "user_id": user.id,
        "user_name": user.name,
        "user_color": user.color,
        "session_state": state
    }


@app.post("/leave")
async def leave_session(file_id: str, user_id: str):
    session = session_manager.get_session(file_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    
    user = session.users.get(user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    
    websocket_manager.broadcast_user_leave(file_id, user_id, user.name)
    
    success, was_last_user = session_manager.leave_session(file_id, user_id)
    
    if was_last_user:
        session_manager.cleanup_empty_session(file_id)
        await websocket_manager.broadcast_last_user_leave(file_id, user_id, user.name)
    
    websocket_manager.disconnect(file_id, user_id)
    
    return {"status": "success", "was_last_user": was_last_user}


@app.get("/session/{file_id}")
async def get_session(file_id: str):
    state = session_manager.get_session_state(file_id)
    if not state:
        raise HTTPException(status_code=404, detail="Session not found")
    
    return state


@app.get("/directory/{file_id}")
async def get_directory(file_id: str, path: str = "/"):
    session = session_manager.get_session(file_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    
    if session.session_type != SessionType.FOLDER:
        raise HTTPException(status_code=400, detail="Not a folder session")
    
    children = session_manager.get_directory_children(file_id, path)
    if children is None:
        raise HTTPException(status_code=404, detail="Directory not found")
    
    browsing_users = session_manager.get_users_browsing_path(file_id, path)
    
    return {
        "path": path,
        "children": children,
        "browsing_users": browsing_users
    }


@app.get("/file/{file_id}")
async def get_file(file_id: str, path: str):
    session = session_manager.get_session(file_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    
    file_content = session_manager.get_file_content(file_id, path)
    if file_content is None:
        raise HTTPException(status_code=404, detail="File not found")
    
    browsing_users = session_manager.get_users_browsing_path(file_id, path)
    
    return {
        **file_content,
        "browsing_users": browsing_users
    }


@app.post("/navigate")
async def navigate_path(request: NavigatePathRequest):
    session = session_manager.get_session(request.file_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    
    if request.user_id not in session.users:
        raise HTTPException(status_code=404, detail="User not found")
    
    node = session_manager.get_node_by_path(request.file_id, request.path)
    if node is None:
        raise HTTPException(status_code=404, detail="Path not found")
    
    user = session.users[request.user_id]
    old_path = user.current_path
    
    if node.type == FileNodeType.DIRECTORY:
        user.current_path = request.path
        children = session_manager.get_directory_children(request.file_id, request.path)
        browsing_users = session_manager.get_users_browsing_path(request.file_id, request.path)
        
        await websocket_manager.broadcast_navigate_update(
            request.file_id,
            request.user_id,
            user.name,
            user.color,
            request.path,
            old_path
        )
        
        return {
            "path": request.path,
            "type": "directory",
            "children": children,
            "browsing_users": browsing_users
        }
    else:
        user.current_path = request.path
        file_content = session_manager.get_file_content(request.file_id, request.path)
        browsing_users = session_manager.get_users_browsing_path(request.file_id, request.path)
        
        await websocket_manager.broadcast_navigate_update(
            request.file_id,
            request.user_id,
            user.name,
            user.color,
            request.path,
            old_path
        )
        
        return {
            **file_content,
            "type": "file",
            "browsing_users": browsing_users
        }


@app.get("/browsing-users/{file_id}")
async def get_browsing_users(file_id: str, path: str):
    session = session_manager.get_session(file_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    
    users = session_manager.get_users_browsing_path(file_id, path)
    return {"users": users}


@app.post("/cursor")
async def update_cursor(request: UpdateCursorRequest):
    session = session_manager.get_session(request.file_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    
    if request.user_id not in session.users:
        raise HTTPException(status_code=404, detail="User not found")
    
    user = session.users[request.user_id]
    
    if request.path:
        session_manager.update_file_cursor(request.file_id, request.path, request.user_id, request.line_number)
    else:
        session_manager.update_cursor(request.file_id, request.user_id, request.line_number)
    
    await websocket_manager.broadcast_cursor_update(
        request.file_id,
        request.user_id,
        user.name,
        user.color,
        request.line_number,
        request.path
    )
    
    return {"status": "success"}


@app.post("/content")
async def update_content(request: UpdateContentRequest):
    session = session_manager.get_session(request.file_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    
    if request.user_id not in session.users:
        raise HTTPException(status_code=404, detail="User not found")
    
    user = session.users[request.user_id]
    
    if session_manager.update_content(request.file_id, request.content, request.user_id, request.line_number, request.path):
        await websocket_manager.broadcast_content_update(
            request.file_id,
            request.user_id,
            user.name,
            request.content,
            request.path
        )
        return {"status": "success"}
    else:
        raise HTTPException(status_code=403, detail="Failed to update content")


@app.get("/download/{file_id}")
async def download_file(file_id: str, path: str = None, format: str = None):
    session = session_manager.get_session(file_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    
    if format == "csv":
        return await export_to_csv(file_id, path)
    
    file_bytes = session_manager.get_file_bytes(file_id, path)
    if not file_bytes:
        raise HTTPException(status_code=500, detail="Failed to generate file")
    
    filename = session.file_name
    if path:
        path_parts = path.replace("\\", "/").split("/")
        filename = path_parts[-1] if path_parts else session.file_name
    
    return StreamingResponse(
        BytesIO(file_bytes),
        media_type="application/octet-stream",
        headers={
            "Content-Disposition": f"attachment; filename={filename}"
        }
    )


async def export_to_csv(file_id: str, path: str = None, sheet_index: int = 0):
    from models import FileType
    from file_parser import FileParser
    
    session = session_manager.get_session(file_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    
    content = None
    filename_base = session.file_name
    
    if path:
        node = session_manager.get_node_by_path(file_id, path)
        if not node or node.type != FileNodeType.FILE:
            raise HTTPException(status_code=404, detail="File not found")
        
        if node.file_type != FileType.EXCEL:
            raise HTTPException(status_code=400, detail="Only Excel files can be exported to CSV")
        
        content = node.content
        filename_base = node.name
    else:
        if session.file_type != FileType.EXCEL:
            raise HTTPException(status_code=400, detail="Only Excel files can be exported to CSV")
        
        content = session.content
    
    if not content or not isinstance(content, dict):
        raise HTTPException(status_code=500, detail="Invalid Excel content")
    
    csv_content = FileParser.excel_to_csv(content, sheet_index)
    
    if filename_base.endswith(('.xlsx', '.xls', '.xlsm')):
        csv_filename = filename_base.rsplit('.', 1)[0] + '.csv'
    else:
        csv_filename = filename_base + '.csv'
    
    return StreamingResponse(
        BytesIO(csv_content.encode('utf-8-sig')),
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": f"attachment; filename={csv_filename}"
        }
    )


@app.get("/export-csv/{file_id}")
async def export_csv_endpoint(file_id: str, path: str = None, sheet_index: int = 0):
    return await export_to_csv(file_id, path, sheet_index)


@app.websocket("/ws/{file_id}/{user_id}")
async def websocket_endpoint(websocket: WebSocket, file_id: str, user_id: str):
    session = session_manager.get_session(file_id)
    if not session:
        await websocket.close(code=4001, reason="Session not found")
        return
    
    if user_id not in session.users:
        await websocket.close(code=4002, reason="User not authorized")
        return
    
    user = session.users[user_id]
    
    await websocket_manager.connect(websocket, file_id, user_id)
    
    await websocket_manager.broadcast_user_join(
        file_id,
        user_id,
        user.name,
        user.color
    )
    
    try:
        while True:
            data = await websocket.receive_text()
            message_data = json.loads(data)
            
            if message_data.get("type") == "ping":
                await websocket.send_json({
                    "type": "pong",
                    "timestamp": datetime.now().isoformat()
                })
            
            elif message_data.get("type") == "cursor_update":
                line_number = message_data.get("line_number", 0)
                path = message_data.get("path")
                
                if path:
                    session_manager.update_file_cursor(file_id, path, user_id, line_number)
                else:
                    session_manager.update_cursor(file_id, user_id, line_number)
                
                await websocket_manager.broadcast_cursor_update(
                    file_id,
                    user_id,
                    user.name,
                    user.color,
                    line_number,
                    path
                )
            
            elif message_data.get("type") == "sync_request":
                state = session_manager.get_session_state(file_id)
                if state:
                    sync_message = SyncMessage(
                        type="sync_response",
                        file_id=file_id,
                        user_id=user_id,
                        data=state,
                        timestamp=datetime.now()
                    )
                    await websocket_manager.send_to_user(sync_message, user_id, file_id)
            
            elif message_data.get("type") == "navigate":
                path = message_data.get("path", "/")
                node = session_manager.get_node_by_path(file_id, path)
                
                if node:
                    old_path = user.current_path
                    user.current_path = path
                    
                    await websocket_manager.broadcast_navigate_update(
                        file_id,
                        user_id,
                        user.name,
                        user.color,
                        path,
                        old_path
                    )
    
    except WebSocketDisconnect:
        websocket_manager.disconnect(file_id, user_id)
        
        if user_id in session.users:
            await websocket_manager.broadcast_user_leave(file_id, user_id, user.name)
            success, was_last_user = session_manager.leave_session(file_id, user_id)
            
            if was_last_user:
                session_manager.cleanup_empty_session(file_id)
    
    except Exception:
        websocket_manager.disconnect(file_id, user_id)


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
