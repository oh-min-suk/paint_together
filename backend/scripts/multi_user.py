import argparse
import httpx
import io
from PIL import Image
from sqlalchemy import select, func
import asyncio
import websockets
import base64
from websockets.exceptions import ConnectionClosed
import json
import random
import time

from config.settings import APP_ENV, REDIS_URL
from db.models import Base, Participants, ParticipantsArt, Arts
from db.session import engine, SessionLocal
from db.color_seed import main as init_color
from db.redis_client import redis_client
from db.color_seed import seed_colors

parser = argparse.ArgumentParser()
parser.add_argument("-u", "--users", dest = "users", action = "store", default = 20, type = int)
parser.add_argument("-p", "--paints", dest = "paints", action = "store", default = 50, type = int)
parser.add_argument("-a", "--area", dest = "area", action = "store", default = 5, type = int)
parser.add_argument("--url", dest = "url", action = "store", default = "http://127.0.0.1:8000")
args = parser.parse_args()

#서버 주소를 기억하는 HTTP 클라이언트: 요청할 때 경로만 쓰면 됨
client = httpx.Client(base_url = args.url)
tokens = {}

if(APP_ENV != "test"):
    raise ValueError

#응답 상태 코드가 기대와 다르면 내용을 출력하고 멈춤 (뒤에서 엉뚱한 KeyError로 터지지 않게)
def check(response, expected, what):
    if response.status_code != expected:
        raise SystemExit(f"{what} 실패: {response.status_code} {response.text}")
    return response

def make_img():
    #테스트용 이미지 생성
    img = Image.new("RGB", (100, 100), color="blue")
    buffer = io.BytesIO()
    img.save(buffer, format = "PNG")
    buffer.seek(0)
    return {"file": ("sample.png", buffer, "image/png")}

def make_project(owner = "user_0"):
    #테스트용 이미지, 쿼리 매개변수, 헤더파일 생성
    img =  make_img()
    params = {"title": "test", "upper": 0, "left": 0, "lower": 100,
              "right": 100, "window_level": 0, "edge_level": 0}
    header = {"Authorization": f"Bearer {tokens[owner]}"}
    
    response = client.post("/projects", headers=header, data = params, files = img)
    check(response, 201, "그림 만들기")
    art_id = response.json()["art_id"]

    return art_id

def enroll_users():
    for i in range(args.users):
        #테스트 사용자 등록
        params = {"user_id": f"user_{i}",
                  "password": "00000000",
                  "nickname": f"user_{i}"}
        url = "/users"
        check(client.post(url,json = params), 201, f"{params['user_id']} 가입")
        
        #엑세스 토큰 모으기
        params.pop("nickname", None)
        url = "/login"
        response = client.post(url, json = params)
        check(response, 200, f"{params['user_id']} 로그인")
        tokens[params["user_id"]] = response.json()["access_token"]

def invite_users(art_id, owner = "user_0"):
    #초대 토큰 발급
    url = f"/projects/{art_id}/invite"
    header = {"Authorization": f"Bearer {tokens[owner]}"}
    response = client.post(url, headers=header)
    check(response, 200, "초대 토큰 발급")
    invite_token = response.json()["invite_token"]
    
    #사용자 초대
    url = f"/projects/join"
    for user, token in tokens.items():
        if(user == owner):
            continue
        header = {"Authorization": f"Bearer {token}"}
        params = {"invite_token": invite_token}
        check(client.post(url, json = params, headers = header), 200, f"{user} 참여")

async def connect_user(art_id, token):
    base_url = args.url.replace("http", "ws")
    url = f"{base_url}/ws/projects/{art_id}"
    ws = await websockets.connect(url)
    
    #인증 후 canvas 전달 받을 때까지 반복
    try:
        await ws.send(token)
    except ConnectionClosed:
        return (ws, "verification fail")
    
    while True:
        try:
            res = await ws.recv()
        except ConnectionClosed:
            return (ws, "getting canvas fail")
        
        data = json.loads(res)
        if(data["type"] == "canvas"):
            break
    
    canvas = data["content"].encode("utf-8")
    canvas = base64.b64decode(canvas)
    return (ws, bytearray(canvas))

def verify_metadata(art_id):
    url = f"/projects/{art_id}/content"
    header = {"Authorization": f"Bearer {tokens["user_0"]}"}
    metadata = client.get(url, headers = header)
    #그림 크기, art_id 출력
    check(metadata, 200, "content 조회")
    content = metadata.json()
    print(f"art_id: {art_id}, 크기: {content['width']}x{content['height']}")
    
    #이 그림의 참여자 수가 --users와 같은지 확인
    with SessionLocal() as session:
        stmt = select(func.count()).select_from(ParticipantsArt).where(ParticipantsArt.art_id == art_id)
        count = session.scalar(stmt)
    print(f"참여자: {count}/{args.users}")
    if count != args.users:
        raise SystemExit("참여자 수가 맞지 않음")
    
    return content["width"], content["height"]

async def verify_first_canvas(art_id, result, db_width, db_height):
    answer = await redis_client.get(f"canvas:{art_id}")
    wrong = 0
    right = 0
    if(db_width * db_height == len(answer)):  
        for ws, canvas in result:
            #애초에 canvas를 받아오지도 못한 경우
            if canvas in ("verification fail", "getting canvas fail"):
                wrong += 1
                print("그림 불러오기 실패")
                continue
            #canvas가 정상인 경우
            elif canvas == answer:
                right += 1
                continue
            wrong += 1
            print("처음 그림 불일치")
            continue
        if(right == args.users):
            print(f"접속: {right}/{args.users}, 처음 그림 일치")
    else:
        print("db, redis 그림 불일치")

async def send_paints(ws, palette):
    for i in range(args.paints):
        x = random.randrange(args.area)
        y = random.randrange(args.area)
        color = random.choice(palette)
        
        msg = {"type": "paint", "content": {"x":x, "y":y, "color":color}}
        msg = json.dumps(msg)
        await ws.send(msg)
    
    #완료 메시지 보내기
    msg = {"type": "chat", "content": "done"}
    msg = json.dumps(msg)
    await ws.send(msg)
async def receive(ws, canvas, width):
    done_cnt = 0
    while done_cnt < args.users:
        res = await ws.recv()
        
        data = json.loads(res)
        if(data["type"] == "paint"):
            content = data["content"]
            x, y, color = content["x"], content["y"], content["color"]
            canvas[y * width + x] = color
        elif(data["type"] == "chat"):
            if(data["content"]["text"] == "done"):
                done_cnt += 1

    return ws, canvas

#단계마다 걸린 시간 출력: 시작 시각을 받아 경과 초를 찍고, 다음 단계의 시작 시각을 돌려줌
def lap(name, start):
    now = time.monotonic()
    print(f"[시간] {name}: {now - start:.2f}초")
    return now

async def wait_until(art_id, timeout=5):
    passed = 0
    while True:
        await asyncio.sleep(0.5)
        passed += 0.5
        if await redis_client.get(f"canvas:{art_id}") is None:
            return "ending success"
        elif passed >= timeout:
            return "ending fail"
    
async def main():
    total = start = time.monotonic()
    Base.metadata.drop_all(bind = engine)
    Base.metadata.create_all(bind = engine)

    init_color()
    await redis_client.flushdb()
    start = lap("DB·Redis 초기화", start)
    
    #사용자 등록
    enroll_users()
    start = lap("가입·로그인", start)
    
    #테스트용 이미지, 쿼리 매개변수, 헤더파일 생성
    art_id = make_project()
    start = lap("그림 만들기", start)
    
    #사용자 초대
    invite_users(art_id)
    start = lap("초대·참여", start)
    
    #확인
    db_width, db_height = verify_metadata(art_id)

    #웹소켓 연결 후 처음 받은 캔버스 일치여부 확인
    tasks = [connect_user(art_id, token) for token in tokens.values()]
    result = await asyncio.gather(*tasks)
    start = lap("접속", start)
    await verify_first_canvas(art_id, result, db_width, db_height)
    
    #그냥 시드 컬러 불러왔음
    palette = list(seed_colors.keys())
    personal_tasks = [asyncio.gather(send_paints(ws, palette), receive(ws, canvas, db_width))
                      for ws, canvas in result]
    #칠하는 도중 연결이 하나라도 끊기면 사본 비교가 의미 없으므로 바로 멈춤
    try:
        paint_result = await asyncio.gather(*personal_tasks)
    except ConnectionClosed as e:
        raise SystemExit(f"칠하는 도중 연결 끊김: {e}")
    print("칠하기 완료")
    start = lap("칠하기", start)
    
    #모든 사본이 Redis 원본과 같은지 확인, 다르면 어느 칸이 다른지 출력
    #paint_result[i]는 [send_paints 결과(None), receive 결과(ws, canvas)], 순서는 tokens 순서(user_0부터)
    answer = await redis_client.get(f"canvas:{art_id}")
    mismatch = 0
    for i, (_, (ws, canvas)) in enumerate(paint_result):
        diff = [(idx % db_width, idx // db_width)
                for idx in range(len(answer)) if canvas[idx] != answer[idx]]
        if diff:
            mismatch += 1
            print(f"user_{i}: {len(diff)}칸 다름 (x, y) {diff}")
    print(f"최종 그림 일치: {args.users - mismatch}/{args.users}")
    
    #연결 정리
    end_task = [ws.close() for ws, canvas in result]
    await asyncio.gather(*end_task)
    client.close()
    
    #서버가 저장을 마치기 전에 테이블을 지우지 않도록, 정리 실패면 여기서 멈춤
    ending = await wait_until(art_id)
    if ending == "ending fail":
        raise SystemExit("서버 정리 실패: canvas 키가 남아 있음")

    Base.metadata.drop_all(bind = engine)
    await redis_client.flushdb()
    print("정리 완료")
    lap("전체", total)
    
asyncio.run(main())