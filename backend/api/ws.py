from fastapi import WebSocket, WebSocketDisconnect, APIRouter
from typing import Dict, Set

router = APIRouter()

class ConnectionManager():
    __init__():
        self.rooms:Dict[int,Set[WebSocket]] = {}

    #연결 수락 후 room에 추가
    async def connect(art_id, websocket):
        await websocket.accept()
        self.rooms[art_id].add(websocket)
    
    #방에서 제거, 빈 방은 삭제
    def disconnect(art_id, websocket):
        room = self.rooms[art_id]
        room.discard(websocket)
        
        if len(room) == 0:
            self.rooms.pop(art_id,None)
    
    #방의 모든 참가자들에게 전송
    async def broadcast(art_id, message):
        for member in self.rooms[art_id]:
            await member.send_text(text) 
            
@router.websocket("/ws/projects/{art_id}")
async def echo(websocket: WebSocket):
    await websocket.accept()                 # 연결 수락
    while True:
        try:
            text = await websocket.receive_text()    # 메시지가 올 때까지 대기
            await websocket.send_text(text)          # 보내기
        except WebSocketDisconnect:
            break