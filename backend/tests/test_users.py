from db.models import Base, Participants
from config.settings import JWT_SECRET_KEY
from tests.test_projects import client, engine_test, SessionLocal_test
import pytest
from datetime import datetime, timedelta, timezone
import time
import jwt

#DB 초기화용 fixture생성
@pytest.fixture(autouse = True)
def set_test_db():
    Base.metadata.create_all(bind = engine_test)

    yield

    Base.metadata.drop_all(bind = engine_test)

def enroll_helper(**extra):
    body = {"user_id": "tester", "password": "password1", **extra}
    return client.post("/users", json = body)

def test_enroll_success():
    res = enroll_helper(nickname = "nick")
    assert res.status_code == 201
    #비밀번호나 해시가 응답에 없는지 dict 전체로 확인
    assert res.json() == {"user_id": "tester", "nickname": "nick"}

    with SessionLocal_test() as session:
        user = session.get(Participants, "tester")
        assert user is not None
        assert user.hash_pw != "password1"

def test_enroll_without_nickname():
    res = enroll_helper()
    assert res.status_code == 201
    assert res.json() == {"user_id": "tester", "nickname": None}

def test_enroll_duplicate():
    enroll_helper(nickname = "first")

    res = enroll_helper(nickname = "second")
    assert res.status_code == 409

    #먼저 가입한 정보가 그대로인지 확인
    with SessionLocal_test() as session:
        assert session.get(Participants, "tester").nickname == "first"

def test_login_success():
    enroll_helper()
    before = int(time.time())

    res = client.post("/login", json = {"user_id": "tester", "password": "password1"})
    assert res.status_code == 200
    assert res.json()["token_type"] == "bearer"

    #서명 검증 후 내용 확인
    payload = jwt.decode(res.json()["access_token"], JWT_SECRET_KEY, algorithms = ["HS256"])
    assert payload["sub"] == "tester"
    #만료는 지금부터 1시간 뒤
    assert before + 3600 <= payload["exp"] <= int(time.time()) + 3600

def test_login_fail():
    enroll_helper()

    wrong_password = client.post("/login", json = {"user_id": "tester", "password": "password2"})
    unknown_user = client.post("/login", json = {"user_id": "nobody", "password": "password1"})
    assert wrong_password.status_code == 401
    assert unknown_user.status_code == 401
    #어느 쪽이 틀렸는지 알 수 없어야 함
    assert wrong_password.json() == unknown_user.json()

def get_me(token):
    return client.get("/users/me", headers = {"Authorization": f"Bearer {token}"})

def make_token(user_id:str, hours:int, key:str = JWT_SECRET_KEY):
    exp = datetime.now(timezone.utc) + timedelta(hours = hours)
    return jwt.encode({"sub": user_id, "exp": exp}, key, algorithm = "HS256")
    

def test_me_success():
    enroll_helper(nickname = "nick")
    token = client.post("/login", json = {"user_id": "tester", "password": "password1"}
                        ).json()["access_token"]

    res = get_me(token)
    assert res.status_code == 200
    assert res.json() == {"user_id": "tester", "nickname": "nick"}

def test_me_without_token():
    res = client.get("/users/me")
    assert res.status_code == 401

def test_me_invalid_token():
    enroll_helper()

    #만료, 다른 키로 서명, 없는 사용자
    for token in [make_token("tester", -1),
                  make_token("tester", 1, key = "x" * 32),
                  make_token("ghost", 1)]:
        assert get_me(token).status_code == 401

def test_me_token_without_exp():
    enroll_helper()
    #exp만 빠진 진짜 서명 토큰: 만료 검사를 건너뛰면 영원히 유효해지므로 거부해야 함
    token = jwt.encode({"sub": "tester"}, JWT_SECRET_KEY, algorithm = "HS256")
    assert get_me(token).status_code == 401
