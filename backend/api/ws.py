from fastapi import WebSocket, WebSocketDisconnect, APIRouter
from typing import Dict, Set

router = APIRouter()

class ConnectionManager():
    def __init__(self):
        self.rooms:Dict[int,Set[WebSocket]] = {}

    #연결 수락 후 room에 추가
    async def connect(self, art_id, websocket):
        await websocket.accept()
        
        if art_id not in self.rooms:
            self.rooms[art_id] = {websocket}
        else:
            self.rooms[art_id].add(websocket)
        
        cnt = len(self.rooms[art_id])
        await self.broadcast(art_id,f"참가자 {cnt}명")
    
    #방에서 제거, 빈 방은 삭제
    async def disconnect(self, art_id, websocket):
        room = self.rooms[art_id]
        room.discard(websocket)
        
        cnt = len(self.rooms[art_id])
        await self.broadcast(art_id,f"참가자 {cnt}명")
        
        if len(room) == 0:
            self.rooms.pop(art_id,None)
    
    #방의 모든 참가자들에게 전송
    async def broadcast(self, art_id, message):
        for member in self.rooms[art_id]:
            await member.send_text(message) 

manager = ConnectionManager()

@router.websocket("/ws/projects/{art_id}")
async def echo(art_id:int, websocket: WebSocket):
    #room에 추가
    await manager.connect(art_id, websocket)
    
    while True:
        try:
            text = await websocket.receive_text()
            await manager.broadcast(art_id, text)          
        except WebSocketDisconnect:
            await manager.disconnect(art_id, websocket)
            break