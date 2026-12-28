from fastapi.testclient import TestClient
from api.api import app
from db.session import get_db
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from config.settings import TEST_DATABASE_URL, JWT_SECRET_KEY
from db.models import Base, ArtContent, Arts, ParticipantsArt, Color
from db.color_util import get_base_color
from sqlalchemy import select
from db.color_seed import seed_colors
from tests.test_images import make_image
import pytest
import base64
import jwt
from datetime import datetime, timedelta, timezone
from api.auth import INVITE_TTL, ALG

#테스트 db 연결 세션 생성
def get_test_db():
    session = SessionLocal_test()
    try:
        yield session
    finally:
        session.close()

#가입 후 로그인해 인증 헤더 생성 (이미 가입돼 있으면 로그인만 성공)
def auth_header(user_id:str = "tester"):
    body = {"user_id": user_id, "password": "password1"}
    client.post("/users", json = body)
    token = client.post("/login", json = body).json()["access_token"]
    return {"Authorization": f"Bearer {token}"}

def request_helper(title:str):
    img = make_image(1, 400, 300, "PNG")
    form = {"title": title, 
            "left":0, "upper":0, "right":400, "lower": 300,
            "window_level":0, "edge_level":0}
    res = client.post("/projects", files = {"file":("img_file", img.getvalue(), "PNG")}
                      , data = form, headers = auth_header())
    return res
    
    

#test database와 연결
engine_test = create_engine(TEST_DATABASE_URL)
SessionLocal_test = sessionmaker(bind=engine_test)
app.dependency_overrides[get_db] = get_test_db

#API 연결, DB 생성
client = TestClient(app)

#DB 초기화용 fixture생성
@pytest.fixture(autouse = True)
def set_test_db(monkeypatch):
    #테스트 DB의 COLOR는 비어 있으므로 팔레트를 시드 색상으로 교체
    monkeypatch.setattr("api.projects.get_base_color", lambda session: seed_colors)
    Base.metadata.create_all(bind = engine_test)
    
    yield 
    
    Base.metadata.drop_all(bind = engine_test)
    

def test_hello():
    response = client.get("/")
    assert response.status_code == 200
    assert response.json() == {"message":"hello"}

def test_create_project_success():
    #400x300 영역, window 10px -> 40x30칸
    correct = request_helper("cat")

    answer = correct.json()
    assert correct.status_code == 201
    assert ("cat", 40, 30) == (answer["title"], answer["width"], answer["height"])
    assert isinstance(answer["art_id"], int) and answer["art_id"] > 0

    #저장된 내용 확인
    with SessionLocal_test() as session:
        content = session.get(ArtContent, answer["art_id"])
        assert content is not None
        assert len(content.answer) == 40 * 30
        assert content.painted == bytes(40 * 30)

def test_get_project_success():
    #get할 데이터 생성
    res = request_helper("cat")
    art_id = res.json()["art_id"]
    
    #크기 확인
    res = client.get(f"projects/{art_id}/content", headers = auth_header())
    content = res.json()
    assert res.status_code == 200
    assert content["width"] == 40 and content["height"] == 30
    
    #문자열 원시 바이트 변환 후 모두 color_set의 값인지 확인
    answer = base64.b64decode(content["answer"].encode('utf-8'))
    answer_set = set(answer)
    
    painted = base64.b64decode(content["painted"].encode('utf-8'))
    painted_set = set(painted)
    
    assert len(answer) == len(painted) == content["width"] * content["height"]
    assert answer_set <= {int(num) for num in content["palette"].keys()}
    assert painted_set <= {0}

def test_get_content_fail():
    #빈 DB에서 조회
    result = client.get("/projects/100/content", headers = auth_header())
    assert result.status_code == 404

    #행 있는 DB에서 없는 id 조회
    art_id = request_helper("cat").json()["art_id"] + 100
    result = client.get(f"/projects/{art_id}/content", headers = auth_header())
    assert result.status_code == 404

def test_create_project_saves_participant():
    art_id = request_helper("cat").json()["art_id"]

    #만든 사람이 참여자로 저장됐는지 확인
    with SessionLocal_test() as session:
        link = session.get(ParticipantsArt, ("tester", art_id))
        assert link is not None

def test_create_project_without_token():
    img = make_image(1, 400, 300, "PNG")
    form = {"title": "cat",
            "left":0, "upper":0, "right":400, "lower": 300,
            "window_level":0, "edge_level":0}
    res = client.post("/projects", files = {"file":("img_file", img.getvalue(), "PNG")},
                      data = form)
    assert res.status_code == 401

    #아무것도 저장되지 않아야 함
    with SessionLocal_test() as session:
        assert session.scalars(select(Arts)).all() == []

def test_create_project_reversed_area():
    img = make_image(1, 400, 300, "PNG")
    form = {"title": "cat",
            "left":400, "upper":0, "right":0, "lower": 300,
            "window_level":0, "edge_level":0}
    wrong = client.post("/projects", files = {"file":("img_file", img.getvalue(), "PNG")},
                        data = form, headers = auth_header())
    assert wrong.status_code == 422

def test_get_art_id_success():
    response = request_helper("cat")

    art_id = response.json()["art_id"]
    result = client.get(f"/projects/{art_id}", headers = auth_header())
    assert result.status_code == 200
    
    result = result.json()
    assert result["art_id"] == art_id
    assert len(result["title"]) > 0 
    assert result["width"] > 0
    assert result["height"] > 0
    assert result["complete"] == False

def test_get_art_id_fail():
    #빈 DB에서 조회
    art_id = 100
    result = client.get(f"/projects/{art_id}", headers = auth_header())
    assert result.status_code == 404
    
    #행 있는 DB에서 조회
    response = request_helper("cat")

    art_id = response.json()["art_id"] + 100
    result = client.get(f"/projects/{art_id}", headers = auth_header())
    assert result.status_code == 404
    
def test_patch_art_success():
    #수정할 데이터 생성
    data = request_helper("cat").json()
    art_id = data["art_id"]
    
    #수정 요청
    fix_complete = {"complete": True}
    fix_title = {"title": "title2"}
    fix_all = {"title": "title3", "complete": False}
    
    #complete 수정
    patch_result = client.patch(f"/projects/{art_id}", json = fix_complete, headers = auth_header())
    saved_result = client.get(f"/projects/{art_id}", headers = auth_header()).json()
    data["complete"] = True
    assert patch_result.status_code == 200
    assert saved_result == data
    
    #title 수정
    patch_result = client.patch(f"/projects/{art_id}", json = fix_title, headers = auth_header())
    saved_result = client.get(f"/projects/{art_id}", headers = auth_header()).json()
    data["title"] = "title2"
    assert patch_result.status_code == 200
    assert saved_result == data
    
    #전부 수정
    patch_result = client.patch(f"/projects/{art_id}", json = fix_all, headers = auth_header())
    saved_result = client.get(f"/projects/{art_id}", headers = auth_header()).json()
    data["complete"] = False
    data["title"] = "title3"
    assert patch_result.status_code == 200
    assert saved_result == data

def test_patch_art_fail():
    #수정할 데이터 생성
    data = request_helper("cat").json()
    art_id = data["art_id"]
    
    #잘못된 id로 조회하는 경우
    fix_request = {}
    fixed_data = client.patch(f"/projects/{art_id + 100}", json = fix_request, headers = auth_header())
    assert fixed_data.status_code == 404
    
    #수정 요청이 없는 경우
    fixed_data = client.patch(f"/projects/{art_id}", json = fix_request, headers = auth_header())
    saved_result = client.get(f"/projects/{art_id}", headers = auth_header()).json()
    assert fixed_data.status_code == 200
    assert saved_result == data

def leave_helper(art_id:int, user_id:str = "tester"):
    return client.delete(f"/projects/{art_id}/participants/me", headers = auth_header(user_id))

def test_leave_art_keeps_art_for_others():
    art_id = request_helper("cat").json()["art_id"]
    token = invite_helper(art_id).json()["invite_token"]
    join_helper(token, auth_header("friend"))

    assert leave_helper(art_id, "friend").status_code == 204

    #나간 사람의 행만 사라지고 그림은 남음
    with SessionLocal_test() as session:
        assert session.get(ParticipantsArt, ("friend", art_id)) is None
        assert session.get(ParticipantsArt, ("tester", art_id)) is not None
        assert session.get(Arts, art_id) is not None
    assert client.get(f"/projects/{art_id}", headers = auth_header("friend")).status_code == 403

def test_leave_art_last_participant_deletes_art():
    #그림 2개 중 하나만 나가기
    target_id = request_helper("cat").json()["art_id"]
    other = request_helper("dog").json()

    assert leave_helper(target_id).status_code == 204

    with SessionLocal_test() as session:
        assert session.get(Arts, target_id) is None
        assert session.get(ArtContent, target_id) is None
        assert session.get(ArtContent, other["art_id"]) is not None
    assert client.get("/projects", headers = auth_header()).json() == {"projects": [other]}

def test_leave_art_fail():
    art_id = request_helper("cat").json()["art_id"]

    assert leave_helper(art_id + 100).status_code == 404
    #삭제된 그림에서 다시 나가기
    assert leave_helper(art_id).status_code == 204
    assert leave_helper(art_id).status_code == 404

def invite_helper(art_id:int, user_id:str = "tester"):
    return client.post(f"/projects/{art_id}/invite", headers = auth_header(user_id))

def join_helper(token:str, headers):
    return client.post("/projects/join", json = {"invite_token": token}, headers = headers)

def test_invite_and_join_success():
    art = request_helper("cat").json()
    token = invite_helper(art["art_id"]).json()["invite_token"]
    friend = auth_header("friend")

    res = join_helper(token, friend)
    assert res.status_code == 200
    assert res.json() == art

    with SessionLocal_test() as session:
        assert session.get(ParticipantsArt, ("friend", art["art_id"])) is not None

    #같은 초대로 다시 참여해도 에러 없음
    assert join_helper(token, friend).status_code == 200

def test_invite_fail():
    art_id = request_helper("cat").json()["art_id"]

    #참여자가 아닌 사용자, 없는 그림, 로그인 안 함
    assert invite_helper(art_id, "stranger").status_code == 403
    assert invite_helper(art_id + 100).status_code == 404
    assert client.post(f"/projects/{art_id}/invite").status_code == 401

def test_join_fail():
    art_id = request_helper("cat").json()["art_id"]
    token = invite_helper(art_id).json()["invite_token"]
    friend = auth_header("friend")
    login_token = friend["Authorization"].removeprefix("Bearer ")

    #로그인 안 함, 엉터리 문자열, 로그인 토큰을 초대 토큰으로 사용
    assert client.post("/projects/join", json = {"invite_token": token}).status_code == 401
    assert join_helper("abc", friend).status_code == 400
    assert join_helper(login_token, friend).status_code == 400

    #삭제된 그림의 초대
    leave_helper(art_id)
    assert join_helper(token, friend).status_code == 404

def test_invite_token_is_not_login_token():
    art_id = request_helper("cat").json()["art_id"]
    token = invite_helper(art_id).json()["invite_token"]

    res = client.get("/users/me", headers = {"Authorization": f"Bearer {token}"})
    assert res.status_code == 401

def test_get_projects_empty():
    res = client.get("/projects", headers = auth_header())
    assert res.status_code == 200
    assert res.json() == {"projects": []}

def test_get_projects_only_mine():
    cat = request_helper("cat").json()
    dog = request_helper("dog").json()
    friend = auth_header("friend")

    #참여하기 전에는 남의 그림이 보이지 않음
    assert client.get("/projects", headers = friend).json() == {"projects": []}

    token = invite_helper(cat["art_id"]).json()["invite_token"]
    join_helper(token, friend)

    #만든 사람은 최근 그림부터, 초대받은 사람은 참여한 그림만
    assert client.get("/projects", headers = auth_header()).json() == {"projects": [dog, cat]}
    assert client.get("/projects", headers = friend).json() == {"projects": [cat]}

def test_get_projects_without_token():
    assert client.get("/projects").status_code == 401

def test_art_requires_login_and_participation():
    art_id = request_helper("cat").json()["art_id"]
    stranger = auth_header("stranger")
    calls = [("GET", f"/projects/{art_id}", None),
             ("GET", f"/projects/{art_id}/content", None),
             ("PATCH", f"/projects/{art_id}", {"title": "hacked"}),
             ("DELETE", f"/projects/{art_id}/participants/me", None)]

    for method, url, body in calls:
        #로그인 안 함, 참여자가 아님
        assert client.request(method, url, json = body).status_code == 401
        assert client.request(method, url, json = body, headers = stranger).status_code == 403

    #거절된 요청은 아무것도 바꾸지 않아야 함
    res = client.get(f"/projects/{art_id}", headers = auth_header())
    assert res.status_code == 200
    assert res.json()["title"] == "cat"

def test_invite_with_invalid_type_token():
    art_id = request_helper("cat").json()["art_id"]
    #type 잘못된 invite 토큰 생성
    payload = {"art_id":art_id,
                "type":"invalid_type",
                "exp":datetime.now(timezone.utc) + timedelta(hours = INVITE_TTL)}
    fake_token = jwt.encode(payload, JWT_SECRET_KEY, ALG)
    
    #잘못된 타입 에러처리 하는지 확인
    res = client.post("/projects/join", headers = auth_header("friend"), json = {"invite_token" : fake_token})
    assert res.status_code == 400
    
    #DB 저장 여부 확인
    with SessionLocal_test() as session:
        link = session.get(ParticipantsArt, ("friend",art_id))
        assert link is None

def test_invite_without_exp():
    art_id = request_helper("cat").json()["art_id"]
    #진짜 초대 토큰과 exp 하나만 다름
    payload = {"art_id": art_id, "type": "invite"}
    fake_token = jwt.encode(payload, JWT_SECRET_KEY, ALG)

    res = client.post("/projects/join", headers = auth_header("friend"), json = {"invite_token": fake_token})
    assert res.status_code == 400

    with SessionLocal_test() as session:
        assert session.get(ParticipantsArt, ("friend", art_id)) is None

#진짜 get_base_color: 다른 테스트는 api 모듈이 쓰는 이름을 가짜로 바꿔 두지만, 여기서는 db에서 직접 가져와 그대로 실행
def insert_colors(session, colors):
    session.add_all([Color(color_num = num, color_code = code) for num, code in colors.items()])
    session.commit()

def test_get_base_color():
    colors = {1: 0x000000, 2: 0xFFFFFF, 3: 0xFF0000}
    with SessionLocal_test() as session:
        insert_colors(session, colors)
        assert get_base_color(session) == colors

def test_get_base_color_empty():
    with SessionLocal_test() as session:
        assert get_base_color(session) == {}

def test_get_base_color_matches_seed():
    #다른 테스트가 가짜로 돌려주는 seed_colors와 진짜 결과가 같음
    with SessionLocal_test() as session:
        insert_colors(session, seed_colors)
        assert get_base_color(session) == seed_colors
