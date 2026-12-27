import argparse
import httpx
import io
from PIL import Image
from sqlalchemy import select, func
import asyncio

from config.settings import APP_ENV, REDIS_URL
from db.models import Base, Participants, ParticipantsArt, Arts
from db.session import engine, SessionLocal
from db.color_seed import main as init_color
from db.redis_client import redis_client

parser = argparse.ArgumentParser()
parser.add_argument("-u", "--users", dest = "users", action = "store", default = 20, type = int)
parser.add_argument("-p", "--paints", dest = "paints", action = "store", default = 50, type = int)
parser.add_argument("-a", "--area", dest = "area", action = "store", default = 5, type = int)
parser.add_argument("--url", dest = "url", action = "store", default = "http://127.0.0.1:8000")
args = parser.parse_args()

#서버 주소를 기억하는 HTTP 클라이언트: 요청할 때 경로만 쓰면 됨
client = httpx.Client(base_url = args.url)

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

tokens = {}

async def main():
    Base.metadata.drop_all(bind = engine)
    Base.metadata.create_all(bind = engine)

    init_color()
    await redis_client.flushdb()
    
    #사용자 등록
    enroll_users()
    
    #테스트용 이미지, 쿼리 매개변수, 헤더파일 생성
    art_id = make_project()
    
    #사용자 초대
    invite_users(art_id)
    
    #확인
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

    client.close()
    
asyncio.run(main())