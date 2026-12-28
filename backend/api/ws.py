from fastapi import HTTPException, WebSocket, WebSocketDisconnect, APIRouter, Depends
from fastapi.concurrency import run_in_threadpool
from typing import Dict, Set
from sqlalchemy.orm import Session
import base64
from datetime import datetime, timezone
import asyncio
from redis.exceptions import RedisError
import time

from api.auth import get_participant_art, get_user_by_token
from db.session import get_db
from db.models import Arts, ArtContent
from schemas.ws import PaintMessage, ChatMessage, MoveContent, MoveMessage, SelectMessage, TookMessage
from db.color_util import get_base_color
from db.session import SessionLocal
from db.redis_client import redis_client
from api.took import line_cells, find_target, TookCoolTimeError

SAVE_INTERVAL = 5
SYNC_INTERVAL = 300
CHANGED_KEY = "changed"
MOVE_ONLY = -1
TOOK_RANGE = 5
TOOK_DISTANCE = 4
TOOK_COOLTIME = 3

router = APIRouter()

class ConnectionManager():
    def __init__(self):
        #사용자가 참가 중인 방
        self.rooms:Dict[int,Dict[WebSocket,str]] = {}
        #현재 사용자별 위치
        self.positions:Dict[int,Dict[str,Dict[str,int]]] = {}
        #고른 색 저장(툭 기능용)
        self.selected:Dict[int,Dict[str,int]] = {}
        #툭 쿨타임
        self.last_took:Dict[int,Dict[str,float]] = {}
        #mutex lock
        self.locks:Dict[int,asyncio.Lock] = {}
        
    #연결 수락 후 room에 추가
    async def connect(self, user_id, art_id, websocket, painted):
        
        if art_id not in self.rooms:
            #방 생성
            self.rooms[art_id] = {}
            self.rooms[art_id][websocket] = user_id
            self.positions[art_id] = {}
            self.selected[art_id] = {}
            self.last_took[art_id] = {}
            self.locks[art_id] = asyncio.Lock()
        else:
            #방에 추가
            self.rooms[art_id][websocket] = user_id
        
        #redis에 최신본 저장
        await redis_client.set(get_key(art_id,"canvas"), painted, nx = True)
        
        #신규 사용자인 경우 위치 초기화
        if user_id in self.positions[art_id].keys():
            x, y = self.positions[art_id][user_id]["x"], self.positions[art_id][user_id]["y"]
            color = self.selected[art_id][user_id]
        else:
            x, y, color = 0, 0, MOVE_ONLY
        self.move(art_id, user_id, x, y)
        self.select(art_id, user_id, color)
        
        #위치 및 이미지 최신본 전달
        async with self.locks[art_id]:
            await self.send_canvas(art_id, websocket)
        await self.send_positions(art_id, websocket)
        
        #방 참가자들에게 신규 참가자 위치 전달
        message = {"type": "move", 
                   "content":{"user_id":user_id, "x":x, "y": y}}
        await self.broadcast(art_id, message)
        
        #방 참가자 수 전달
        cnt = len(self.rooms[art_id])
        message = {"type":"count", "content":cnt}
        await self.broadcast(art_id, message)
    
    #방에서 제거, 빈 방은 삭제
    async def disconnect(self, art_id, websocket):
        #특정 참가자 제거
        room = self.rooms[art_id]
        user_id = room.pop(websocket, None)
        #사용자 제거 후 broadcast
        if(user_id not in room.values()):
            self.positions[art_id].pop(user_id, None)
            self.selected[art_id].pop(user_id, None)
            self.last_took[art_id].pop(user_id, None)
            message = {"type":"leave", "content":{"user_id": user_id}}
            await self.broadcast(art_id, message)
            
            
        #마지막 사람이 나가면 저장 후 방 정리
        if len(room) == 0:
            try:
                await self.save(art_id)
                #저장에 성공했고 저장 도중 아무도 안 들어왔을 때만 최신본 삭제
                if len(room) == 0:
                    await redis_client.delete(get_key(art_id,"canvas"))
            except Exception as e:
                #실패하면 최신본은 Redis에 남기고, save_loop가 다시 저장하도록 목록에 넣음
                print(e)
                try:
                    await redis_client.sadd(CHANGED_KEY, art_id)
                except RedisError:
                    pass
            finally:
                #예외(취소 포함)가 나도 방·위치는 반드시 정리
                if len(room) == 0:
                    self.rooms.pop(art_id, None)
                    self.positions.pop(art_id, None)
                    self.selected.pop(art_id, None)
                    self.last_took.pop(art_id, None)
                    self.locks.pop(art_id, None)
            #저장 도중 아무도 안 들어왔으면 인원 알림 없이 끝
            if len(room) == 0:
                return

        #방 참가자 수 전달
        cnt = len(self.rooms[art_id])
        message = {"type":"count", "content":cnt}
        await self.broadcast(art_id,message)
    
    #DB에 canvas 저장
    async def save(self, art_id):
        await redis_client.srem(CHANGED_KEY, art_id)
        #애초에 bytes로 전송됨
        result = await redis_client.get(get_key(art_id,"canvas"))
        if result is not None:
            await run_in_threadpool(save_canvas, art_id, result)
    
    #변화 내용 전체 저장        
    async def save_all(self):
        #변화내용 있는 작품 모두 조회
        try:
            arts = await redis_client.smembers(CHANGED_KEY)
        except RedisError:
            return
        
        arts = [int(art_id) for art_id in arts]
        
        #DB에 저장, 실패시 다음 저장 타이밍에 저장되게함
        for art_id in arts:
            try:
                await self.save(art_id)
            except Exception as e:
                print(e)
                try:
                    await redis_client.sadd(CHANGED_KEY,art_id)
                except RedisError:
                    pass
                
    async def save_loop(self):
        while True:
            await asyncio.sleep(SAVE_INTERVAL)
            await self.save_all()
    
    #방의 모든 참가자들에게 전송
    async def broadcast(self, art_id, message):
        #보내는 도중 참가자 늘면 오류 생겨서 복사된 것 씀
        room = list(self.rooms[art_id].keys())
        for member in room:
            try:
                await member.send_json(message) 
            except WebSocketDisconnect:
                continue
            except RuntimeError:
                continue

    #최신 작업물 사용자에게 전달
    async def send_canvas(self, art_id, websocket):
        try:
            canvas = await redis_client.get(get_key(art_id,"canvas"))
        except RedisError:
            raise
        if canvas is None:
            raise KeyError()
        canvas = base64.b64encode(canvas).decode('utf-8')
        message = {"type":"canvas", "content":canvas}
        await websocket.send_json(message)
    
    #작업 참여자들 위치를 전달
    async def send_positions(self, art_id, websocket):
        content = self.positions[art_id]
        message = {"type":"positions", "content": content}
        await websocket.send_json(message)
        
    #작품 참여자들 간의 작업물 버전 동기화
    async def sync_all(self):
        sync_list = list(self.rooms.keys())
        for art_id in sync_list:
            try:
                room = list(self.rooms[art_id])
            except KeyError:
                continue
    
            for websocket in room:
                try:
                    async with self.locks[art_id]:
                        await self.send_canvas(art_id, websocket)
                except KeyError:
                    break
                except RedisError:
                    break
                except WebSocketDisconnect:
                    continue
                except RuntimeError:
                    continue
    
    #주기적으로 동기화
    async def sync_loop(self):
        while True:
            await asyncio.sleep(SYNC_INTERVAL)
            await self.sync_all()
        
    #색칠하기
    async def paint(self, art_id, x, y, width, color):
        loc = y * width + x
        await redis_client.setrange(get_key(art_id,"canvas"), loc, color.to_bytes(1))
        await redis_client.sadd(CHANGED_KEY, art_id)
    
    #작품에서 제외된 사용자 내보내기
    async def kick(self, art_id, user_id):
        #이미 삭제된 방에서 내보내려는 경우
        if art_id not in self.rooms.keys():
            return
        
        #user_id에 해당하는 websocket 탐색 후 삭제
        user_list = list(self.rooms[art_id].items())
        for websocket, user in user_list:
            try:
                if(user == user_id):
                    await websocket.close(code = 1008)
            except WebSocketDisconnect:
                continue
            except RuntimeError:
                continue
    
    def move(self, art_id, user_id, x, y):
        self.positions[art_id][user_id] = {"x":x, "y":y}
    
    def select(self, art_id, user_id, color):
        self.selected[art_id][user_id] = color
    
    def get_lock(self, art_id):
        return self.locks[art_id]
    
    async def paint_cells(self, art_id, cells, width, color):
        async with redis_client.pipeline(transaction = True) as pipe:
            for x, y in cells:
                loc = y * width + x
                pipe.setrange(get_key(art_id,"canvas"), loc, color.to_bytes(1))
            pipe.sadd(CHANGED_KEY, art_id)
            await pipe.execute()
    
    async def took(self, art_id, user_id, angle, width, height)->Dict:
        #쿨타임 확인
        try:
            cooltime = self.last_took[art_id][user_id]
            if(time.monotonic() - cooltime < TOOK_COOLTIME):
                raise TookCoolTimeError
        except KeyError:
            pass
            
        #직선 경로 파악, 적중자 파악
        positions = self.positions[art_id]
        x, y = positions[user_id]["x"], positions[user_id]["y"]
        
        took_path = line_cells(x, y, angle, TOOK_RANGE, width, height)
        target = find_target(took_path, positions, user_id)
        
        #미적중 시
        if(target is None):
            #쿨타임 기록
            self.last_took[art_id][user_id] = time.monotonic()
            content = {"shooter_id":user_id,
                    "target_id":target,
                    "angle": angle,
                    "bullet": took_path[-1],
                    "path": None,
                    "color": None}
            msg = {"type":"took", "content":content}
            return msg
        
        #적중 시 일정 거리 밀어냄
        positions = self.positions[art_id]
        x, y = positions[target]["x"], positions[target]["y"]
        target_path = line_cells(x, y, angle, TOOK_DISTANCE, width, height)
        color = self.selected[art_id][target]
        
        #적중자 이동 경로따라 색칠
        if(color == MOVE_ONLY):
            color = None
        else:
            await self.paint_cells(art_id, target_path, width, color)
        
        #paint_cells 도중에 target이 나가는 경우 유령 position이 생기는 것 방지
        if(target in self.positions[art_id].keys()):
            self.move(art_id, target, target_path[-1][0], target_path[-1][1])
        
        #쿨타임 기록
        self.last_took[art_id][user_id] = time.monotonic()
        content = {"shooter_id":user_id,
                    "target_id":target,
                    "angle": angle,
                    "bullet": target_path[0],
                    "path": target_path,
                    "color": color}
        msg = {"type":"took", "content":content}
        return msg
        
        
        
#저장
def save_canvas(art_id, result):
    session = SessionLocal()
    paint = session.get(ArtContent, art_id)
    edit_date = session.get(Arts, art_id)
    
    #저장
    if paint is not None:
        setattr(paint, "painted", result)
    
    #last_edit 수정
    if edit_date is not None:
        setattr(edit_date, "last_edit", datetime.now(timezone.utc))
    
    session.commit()
    session.close()

manager = ConnectionManager()

def get_key(art_id, job):
    return f"{job}:{art_id}"

@router.websocket("/ws/projects/{art_id}")
async def join_room(art_id:int, websocket: WebSocket, session: Session = Depends(get_db)):
    #토큰 수신용으로 허용
    await websocket.accept()
    
    #사용자 인증 여부, 작품 참가 여부 확인
    try:
        token = await websocket.receive_text()
        width, height, colors, painted, user_id = await run_in_threadpool(check_access, token, art_id, session)
    except HTTPException:
        await websocket.close(code=1008)
        return
    except WebSocketDisconnect:
        return
    except Exception:
        await websocket.close(code=1011)
        return
    
    #인증 통과하면 room에 추가
    await run_in_threadpool(session.close)
    
    try:
        await manager.connect(user_id, art_id, websocket, painted)
        lock = manager.get_lock(art_id)
        #사용자가 보낸 json 받아서 처리 후 broadcast
        while True:
            try:
                #수신 후 json 보냈는지 확인
                msg = await websocket.receive_json()
                if not isinstance(msg, dict):
                    raise ValueError
                
                if(msg.get("type") == "paint"):    
                    #형식 검증 후 paint
                    msg = verify_paint(msg, width, height, colors).model_dump()
                    content = msg.get("content")
                    x,y,color = content["x"], content["y"], content["color"]
                    msg["content"]["user_id"] = user_id
                    async with lock:
                        await manager.paint(art_id, x, y, width, color)
                        manager.move(art_id, user_id, x, y)
                        await manager.broadcast(art_id, msg)
                elif(msg.get("type") == "chat"):
                    #형식 검증 후 전송
                    msg = verify_chat(msg)
                    msg = {"type": msg.type, "content":{"user_id":user_id, "text":msg.content}}
                    await manager.broadcast(art_id, msg)
                elif(msg.get("type") == "move"):
                    #형식 검증
                    content = MoveMessage.model_validate(msg).content
                    x, y = content.x, content.y
                    #위치 검증
                    verify_location(x, y, width, height)
                    manager.move(art_id, user_id, x, y)
                    msg = {"type": msg.get("type"), "content":{"user_id":user_id, "x":x, "y": y}}
                    await manager.broadcast(art_id, msg)
                elif(msg.get("type") == "select"):
                    msg = SelectMessage.model_validate(msg)
                    if(msg.content != MOVE_ONLY):
                        verify_color(msg.content, colors)
                    manager.select(art_id, user_id, msg.content)
                elif(msg.get("type") == "took"):
                    msg = TookMessage.model_validate(msg)
                    async with lock:
                        msg = await manager.took(art_id, user_id, msg.content, width, height)
                        await manager.broadcast(art_id, msg)
                else:
                    raise ValueError
            except ValueError:
                message = {"type":"error", "content":"invalid message"}
                await websocket.send_json(message)
            except WebSocketDisconnect:
                break
            except RedisError:
                message = {"type":"error", "content":"server_error"}
                await websocket.send_json(message)
            except TookCoolTimeError:
                message = {"type":"error", "content":"cooltime is not yet"}
                await websocket.send_json(message)
    except Exception:
        await websocket.close(code=1011)
    finally:
        await manager.disconnect(art_id, websocket)

#인증된 사용자인지 확인, height, width, 색상 정보 추출
def check_access(token, art_id, session):
    user = get_user_by_token(token, session)
    get_participant_art(art_id, user, session)
    
    #인증 완료면 초기 메타데이터 읽어오기
    metadata = session.get(Arts, art_id)
    color_table = get_base_color(session)
    painted = session.get(ArtContent, art_id).painted
    return metadata.width, metadata.height, color_table, painted, user.user_id

#색 변경 정보 검증
def verify_paint(msg, width, height, colors):
    #형식 검증
    msg = PaintMessage.model_validate(msg)
    content = msg.content
    
    #범위 검증
    verify_location(content.x, content.y, width, height)
    
    #색상 검증
    verify_color(content.color, colors)
    
    return msg

def verify_location(x, y, width, height):    
    #범위검증
    if not((0 <= x < width) and (0 <= y < height)):
        raise ValueError
    
def verify_color(color, colors):    
    #색상 검증
    if color not in colors.keys():
        if color != 0:
            raise ValueError

def verify_chat(msg):
    msg = ChatMessage.model_validate(msg)
    content = msg.content.strip()
    if(len(content) == 0):
        raise ValueError
    return msg