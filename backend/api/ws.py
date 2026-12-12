from fastapi import HTTPException, WebSocket, WebSocketDisconnect, APIRouter, Depends
from fastapi.concurrency import run_in_threadpool
from typing import Dict, Set
from sqlalchemy.orm import Session

from api.auth import get_participant_art, get_user_by_token
from db.session import get_db
router = APIRouter()

class ConnectionManager():
    def __init__(self):
        self.rooms:Dict[int,Set[WebSocket]] = {}

    #연결 수락 후 room에 추가
    async def connect(self, art_id, websocket):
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
async def join_room(art_id:int, websocket: WebSocket, session: Session = Depends(get_db)):
    #토큰 수신용으로 허용
    await websocket.accept()
    
    #사용자 인증 여부, 작품 참가 여부 확인
    try:
        token = await websocket.receive_text()
        await run_in_threadpool(check_access, token, art_id, session)
    except HTTPException:
        await websocket.close(code=1008)
        return
    except WebSocketDisconnect:
        return
    
    #인증 통과하면 room에 추가
    session.close()
    await manager.connect(art_id, websocket)
    
    #사용자마다 broadcast 가능
    while True:
        try:
            text = await websocket.receive_text()
            await manager.broadcast(art_id, text)          
        except WebSocketDisconnect:
            await manager.disconnect(art_id, websocket)
            break

#인증된 사용자인지 확인
def check_access(token, art_id, session):
    user = get_user_by_token(token, session)
    get_participant_art(art_id, user, session)