from db.models import Base, Participants
from tests.test_projects import client, engine_test, SessionLocal_test
import pytest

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
