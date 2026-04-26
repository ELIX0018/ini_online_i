from fastapi import FastAPI, WebSocket, WebSocketDisconnect, UploadFile, File, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from typing import Optional, Dict, Any
from io import BytesIO
import json
from datetime import datetime

from models import FileType, SyncMessage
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


class UpdateContentRequest(BaseModel):
    file_id: str
    user_id: str
    content: Any
    line_number: int = None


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
        "file_type": session.file_type.value,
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


@app.post("/cursor")
async def update_cursor(request: UpdateCursorRequest):
    session = session_manager.get_session(request.file_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    
    if request.user_id not in session.users:
        raise HTTPException(status_code=404, detail="User not found")
    
    user = session.users[request.user_id]
    
    session_manager.update_cursor(request.file_id, request.user_id, request.line_number)
    
    await websocket_manager.broadcast_cursor_update(
        request.file_id,
        request.user_id,
        user.name,
        user.color,
        request.line_number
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
    
    if session_manager.update_content(request.file_id, request.content, request.user_id, request.line_number):
        await websocket_manager.broadcast_content_update(
            request.file_id,
            request.user_id,
            user.name,
            request.content
        )
        state = session_manager.get_session_state(request.file_id)
        return {"status": "success", "line_owners": state.get("line_owners", {})}
    else:
        raise HTTPException(status_code=403, detail="Failed to update content")


@app.get("/download/{file_id}")
async def download_file(file_id: str):
    session = session_manager.get_session(file_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    
    file_bytes = session_manager.get_file_bytes(file_id)
    if not file_bytes:
        raise HTTPException(status_code=500, detail="Failed to generate file")
    
    return StreamingResponse(
        BytesIO(file_bytes),
        media_type="application/octet-stream",
        headers={
            "Content-Disposition": f"attachment; filename={session.file_name}"
        }
    )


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
                session_manager.update_cursor(file_id, user_id, line_number)
                
                await websocket_manager.broadcast_cursor_update(
                    file_id,
                    user_id,
                    user.name,
                    user.color,
                    line_number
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
