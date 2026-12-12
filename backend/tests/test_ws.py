from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect
from api.api import app
from tests.test_projects import client, set_test_db, request_helper, auth_header
import pytest

def get_token(user_id:str = "tester"):
    return auth_header(user_id)["Authorization"].removeprefix("Bearer ")

#with로 열어야 모든 연결이 실제 서버처럼 이벤트 루프 하나를 공유함
@pytest.fixture
def ws_client():
    with TestClient(app) as shared:
        yield shared

def test_join_room_and_broadcast(ws_client):
    art_id = request_helper("cat").json()["art_id"]

    #같은 사용자가 탭 2개로 접속한 상황
    with ws_client.websocket_connect(f"/ws/projects/{art_id}") as first:
        first.send_text(get_token())
        assert first.receive_text() == "참가자 1명"

        with ws_client.websocket_connect(f"/ws/projects/{art_id}") as second:
            second.send_text(get_token())
            assert first.receive_text() == "참가자 2명"
            assert second.receive_text() == "참가자 2명"

            #한 명이 보내면 둘 다 받음
            second.send_text("hi")
            assert first.receive_text() == "hi"
            assert second.receive_text() == "hi"

        #나가면 남은 사람에게 알림
        assert first.receive_text() == "참가자 1명"

def test_join_room_rejected(ws_client):
    art_id = request_helper("cat").json()["art_id"]

    #가짜 토큰, 참여자가 아님, 없는 그림
    cases = [(art_id, "abc"),
             (art_id, get_token("stranger")),
             (art_id + 100, get_token())]

    for target, token in cases:
        with ws_client.websocket_connect(f"/ws/projects/{target}") as ws:
            ws.send_text(token)
            #서버가 연결을 닫으면 받는 쪽에서 예외 발생
            with pytest.raises(WebSocketDisconnect) as closed:
                ws.receive_text()
            assert closed.value.code == 1008
