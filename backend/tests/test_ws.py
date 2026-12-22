from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect
from api.api import app
from tests.test_projects import client, set_test_db, request_helper, auth_header, SessionLocal_test
import pytest
import base64
import asyncio
import time
from api.ws import ConnectionManager
import api.ws
from db.color_seed import seed_colors

#입장하면 가장 먼저 오는 canvas를 bytes로 꺼냄
def receive_canvas(ws):
    message = ws.receive_json()
    assert message["type"] == "canvas"
    return base64.b64decode(message["content"])

def get_token(user_id:str = "tester"):
    return auth_header(user_id)["Authorization"].removeprefix("Bearer ")

#with로 열어야 모든 연결이 실제 서버처럼 이벤트 루프 하나를 공유함
@pytest.fixture
def ws_client():
    with TestClient(app) as shared:
        yield shared

#저장할 때 직접 만드는 세션은 dependency_overrides가 안 먹히므로 교체 (개발 DB 보호)
@pytest.fixture(autouse = True)
def set_ws_session(monkeypatch):
    monkeypatch.setattr("api.ws.SessionLocal", SessionLocal_test)

#테스트 DB의 COLOR는 비어 있으므로 api.ws가 쓰는 이름도 교체
@pytest.fixture(autouse = True)
def set_ws_colors(monkeypatch):
    monkeypatch.setattr("api.ws.get_base_color", lambda session: seed_colors)

def test_join_room_and_broadcast(ws_client):
    art_id = request_helper("cat").json()["art_id"]

    #같은 사용자가 탭 2개로 접속한 상황
    with ws_client.websocket_connect(f"/ws/projects/{art_id}") as first:
        first.send_text(get_token())
        assert receive_canvas(first) == bytes(1200)
        assert first.receive_json() == {"type": "count", "content": 1}

        with ws_client.websocket_connect(f"/ws/projects/{art_id}") as second:
            second.send_text(get_token())
            assert receive_canvas(second) == bytes(1200)
            assert first.receive_json() == {"type": "count", "content": 2}
            assert second.receive_json() == {"type": "count", "content": 2}

            #한 명이 보내면 둘 다 받음
            paint = {"type": "paint", "content": {"x": 3, "y": 2, "color": 5}}
            second.send_json(paint)
            assert first.receive_json() == paint
            assert second.receive_json() == paint

        #나가면 남은 사람에게 알림
        assert first.receive_json() == {"type": "count", "content": 1}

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

def test_paint_validation(ws_client):
    #400x300 영역 -> 40x30칸
    art_id = request_helper("cat").json()["art_id"]
    content = {"x": 3, "y": 2, "color": 5}
    paint = {"type": "paint", "content": content}
    error = {"type": "error", "content": "invalid message"}

    def paint_with(**change):
        return {"type": "paint", "content": {**content, **change}}

    wrong_messages = [paint_with(x = 40), paint_with(y = 30), paint_with(x = -1),
                      paint_with(color = 99), {**paint, "type": "count"},
                      {"type": "paint"}, {"type": "paint", "content": {"x": 3}},
                      {"type": "paint", **content}, [1, 2]]

    with ws_client.websocket_connect(f"/ws/projects/{art_id}") as ws:
        ws.send_text(get_token())
        receive_canvas(ws)
        ws.receive_json()

        for wrong in wrong_messages:
            ws.send_json(wrong)
            assert ws.receive_json() == error

        #JSON이 아닌 문자열
        ws.send_text("abc")
        assert ws.receive_json() == error

        #에러 뒤에도 연결이 유지되고, 지우기(0)와 마지막 칸은 허용
        for valid in [paint_with(color = 0), paint_with(x = 39, y = 29)]:
            ws.send_json(valid)
            assert ws.receive_json() == valid

        #모르는 필드는 바깥과 안쪽 모두 전달되지 않음
        ws.send_json({**paint_with(extra = 1), "hack": 1})
        assert ws.receive_json() == paint

def test_canvas_kept_and_saved(ws_client):
    art_id = request_helper("cat").json()["art_id"]
    url = f"/ws/projects/{art_id}"
    #40x30칸에서 (3, 2)만 5번 색
    expected = bytearray(1200)
    expected[2*40 + 3] = 5

    with ws_client.websocket_connect(url) as first:
        first.send_text(get_token())
        receive_canvas(first)
        first.receive_json()
        first.send_json({"type": "paint", "content": {"x": 3, "y": 2, "color": 5}})
        first.receive_json()

        #나중에 들어온 사람은 칠해진 상태를 받음
        with ws_client.websocket_connect(url) as second:
            second.send_text(get_token())
            assert receive_canvas(second) == expected

    #모두 나가면 DB에 저장
    saved = client.get(f"/projects/{art_id}/content", headers = auth_header()).json()["painted"]
    assert base64.b64decode(saved) == expected

    #다시 들어와도 유지
    with ws_client.websocket_connect(url) as again:
        again.send_text(get_token())
        assert receive_canvas(again) == expected

#실제 연결 대신 쓰는 가짜 접속자: 받은 메시지를 모으고, 보낼 때 할 일(on_send)을 지정할 수 있음
class FakeMember:
    def __init__(self, on_send = None, on_close = None):
        self.received = []
        self.on_send = on_send
        self.on_close = on_close
        self.close_code = None

    async def send_json(self, message):
        if self.on_send is not None:
            await self.on_send()
        self.received.append(message)

    async def close(self, code = 1000):
        if self.on_close is not None:
            await self.on_close()
        self.close_code = code

def test_broadcast_skips_broken_member():
    manager = ConnectionManager()
    first, last = FakeMember(), FakeMember()

    #보내는 순간 끊긴 연결, 이미 닫힌 연결
    async def disconnected():
        raise WebSocketDisconnect(code = 1006)
    async def closed():
        raise RuntimeError("closed")

    members = [first, FakeMember(disconnected), FakeMember(closed), last]
    manager.rooms[1] = {member: "tester" for member in members}
    asyncio.run(manager.broadcast(1, {"type": "count", "content": 4}))

    #실패한 사람이 있어도 나머지는 모두 받음
    assert first.received == [{"type": "count", "content": 4}]
    assert last.received == [{"type": "count", "content": 4}]

def test_broadcast_while_someone_joins():
    manager = ConnectionManager()
    newcomer = FakeMember()

    #보내는 도중 새 사람이 방에 들어옴
    async def join():
        manager.rooms[1][newcomer] = "tester"

    member = FakeMember(join)
    manager.rooms[1] = {member: "tester"}
    asyncio.run(manager.broadcast(1, {"type": "count", "content": 1}))

    assert len(member.received) == 1
    assert set(manager.rooms[1]) == {member, newcomer}

def test_last_two_leave_together(monkeypatch):
    manager = ConnectionManager()
    saved = []

    async def fake_save(art_id):
        saved.append(bytes(manager.canvases[art_id]))
    monkeypatch.setattr(manager, "save", fake_save)

    #A가 나가며 B에게 알림을 보내는 도중, B도 나감
    async def leave_b():
        await manager.disconnect(1, b)

    a, b = FakeMember(), FakeMember(leave_b)
    manager.rooms[1] = {a: "tester", b: "tester"}
    manager.canvases[1] = bytearray(b"\x05")
    asyncio.run(manager.disconnect(1, a))

    #에러 없이 한 번만 저장되고 방과 보관본은 정리됨
    assert saved == [b"\x05"]
    assert manager.rooms == {} and manager.canvases == {}

def test_last_participant_leaves_while_connected(ws_client):
    art_id = request_helper("cat").json()["art_id"]

    with ws_client.websocket_connect(f"/ws/projects/{art_id}") as ws:
        ws.send_text(get_token())
        receive_canvas(ws)
        ws.receive_json()
        ws.send_json({"type": "paint", "content": {"x": 3, "y": 2, "color": 5}})
        ws.receive_json()

        #접속한 채로 참여 그만두기 -> 마지막 참여자라 그림이 삭제됨
        left = client.delete(f"/projects/{art_id}/participants/me", headers = auth_header())
        assert left.status_code == 204

        #서버가 연결을 닫음
        with pytest.raises(WebSocketDisconnect) as closed:
            ws.receive_json()
        assert closed.value.code == 1008

    #연결이 끝나 방이 비어도 서버 에러 없이 정리됨
    assert art_id not in api.ws.manager.rooms
    assert art_id not in api.ws.manager.canvases

def test_kick_closes_all_connections_of_user():
    manager = ConnectionManager()
    tab1, tab2, other = FakeMember(), FakeMember(), FakeMember()
    manager.rooms[1] = {tab1: "A", tab2: "A", other: "B"}
    asyncio.run(manager.kick(1, "A"))

    #A의 탭은 모두 닫히고 다른 사람은 그대로
    assert tab1.close_code == 1008 and tab2.close_code == 1008
    assert other.close_code is None

def test_kick_without_room_or_with_broken_connection():
    manager = ConnectionManager()
    #접속자가 없는 그림은 에러 없이 끝남
    asyncio.run(manager.kick(99, "A"))

    #이미 닫힌 연결이 섞여 있어도 나머지는 닫힘
    async def disconnected():
        raise WebSocketDisconnect(code = 1006)
    async def closed():
        raise RuntimeError("closed")
    last = FakeMember()
    manager.rooms[1] = {FakeMember(on_close = disconnected): "A",
                        FakeMember(on_close = closed): "A", last: "A"}
    asyncio.run(manager.kick(1, "A"))
    assert last.close_code == 1008

def test_kick_while_someone_joins():
    manager = ConnectionManager()
    newcomer = FakeMember()

    #닫는 도중 새 사람이 방에 들어옴
    async def join():
        manager.rooms[1][newcomer] = "B"

    target = FakeMember(on_close = join)
    manager.rooms[1] = {target: "A"}
    asyncio.run(manager.kick(1, "A"))

    assert target.close_code == 1008
    assert newcomer.close_code is None

def test_member_leaves_while_connected(ws_client):
    art_id = request_helper("cat").json()["art_id"]
    #friend를 초대해 참여시킴
    invite = client.post(f"/projects/{art_id}/invite", headers = auth_header()).json()["invite_token"]
    joined = client.post("/projects/join", json = {"invite_token": invite}, headers = auth_header("friend"))
    assert joined.status_code == 200
    url = f"/ws/projects/{art_id}"

    with ws_client.websocket_connect(url) as owner:
        owner.send_text(get_token())
        receive_canvas(owner)
        owner.receive_json()

        with ws_client.websocket_connect(url) as friend:
            friend.send_text(get_token("friend"))
            receive_canvas(friend)
            friend.receive_json()
            owner.receive_json()

            #friend가 접속한 채로 참여 그만두기 -> friend만 닫힘
            left = client.delete(f"/projects/{art_id}/participants/me", headers = auth_header("friend"))
            assert left.status_code == 204
            with pytest.raises(WebSocketDisconnect) as closed:
                friend.receive_json()
            assert closed.value.code == 1008

        #남은 사람에게 인원 알림, 그림은 남아 있음
        assert owner.receive_json() == {"type": "count", "content": 1}
        assert client.get(f"/projects/{art_id}", headers = auth_header()).status_code == 200

def test_paint_during_save_stays_changed(monkeypatch):
    manager = ConnectionManager()
    manager.canvases[1] = bytearray(4)
    manager.changed.add(1)
    saved = []

    #DB에 저장하는 동안 다른 사람이 칠함
    async def fake_run(func, art_id, data):
        saved.append(data)
        await manager.paint(1, 0, 0, 2, 5)
    monkeypatch.setattr("api.ws.run_in_threadpool", fake_run)
    asyncio.run(manager.save(1))

    #저장한 것은 칠하기 전 상태이므로, 다음 저장 대상에 남아 있어야 함
    assert saved == [bytes(4)]
    assert 1 in manager.changed

def test_rejoin_during_last_save(monkeypatch):
    manager = ConnectionManager()
    leaving, newcomer = FakeMember(), FakeMember()
    manager.rooms[1] = {leaving: "A"}
    manager.canvases[1] = bytearray(b"\x05")

    #마지막 사람이 나가며 저장하는 동안 새 사람이 들어옴
    async def fake_run(func, art_id, data):
        manager.rooms[1][newcomer] = "B"
    monkeypatch.setattr("api.ws.run_in_threadpool", fake_run)
    asyncio.run(manager.disconnect(1, leaving))

    #방과 보관본이 그대로 남음
    assert set(manager.rooms[1]) == {newcomer}
    assert manager.canvases[1] == bytearray(b"\x05")

#주기 저장을 짧게: ws_client보다 먼저 적용돼야 서버 시작 때부터 짧은 주기로 돎
@pytest.fixture
def fast_save(monkeypatch):
    monkeypatch.setattr("api.ws.SAVE_INTERVAL", 0.1)

def test_saved_periodically_while_connected(fast_save, ws_client):
    art_id = request_helper("cat").json()["art_id"]
    expected = bytearray(1200)
    expected[2*40 + 3] = 5

    with ws_client.websocket_connect(f"/ws/projects/{art_id}") as ws:
        ws.send_text(get_token())
        receive_canvas(ws)
        ws.receive_json()
        ws.send_json({"type": "paint", "content": {"x": 3, "y": 2, "color": 5}})
        ws.receive_json()

        #방을 나가지 않아도 주기 저장으로 DB에 반영됨
        time.sleep(0.5)
        content = client.get(f"/projects/{art_id}/content", headers = auth_header()).json()
        assert base64.b64decode(content["painted"]) == expected
        meta = client.get(f"/projects/{art_id}", headers = auth_header()).json()
        assert meta["last_edit"] is not None

@pytest.fixture
def fast_sync(monkeypatch):
    monkeypatch.setattr("api.ws.SYNC_INTERVAL", 0.1)

def test_canvas_resent_periodically(fast_sync, ws_client):
    art_id = request_helper("cat").json()["art_id"]
    expected = bytearray(1200)
    expected[2*40 + 3] = 5

    with ws_client.websocket_connect(f"/ws/projects/{art_id}") as ws:
        ws.send_text(get_token())
        receive_canvas(ws)
        ws.send_json({"type": "paint", "content": {"x": 3, "y": 2, "color": 5}})

        #count·paint 사이에 주기 canvas가 끼어들 수 있으므로, 칠한 칸이 담긴 canvas가 올 때까지 읽음
        for _ in range(20):
            message = ws.receive_json()
            if message["type"] == "canvas" and base64.b64decode(message["content"]) == expected:
                break
        else:
            pytest.fail("주기 canvas가 오지 않음")

def test_sync_when_room_disappears():
    manager = ConnectionManager()

    #첫 방에 보내는 동안 두 번째 방이 비어 정리됨
    async def remove_second_room():
        manager.rooms.pop(2, None)
        manager.canvases.pop(2, None)

    first = FakeMember(remove_second_room)
    manager.rooms[1] = {first: "A"}
    manager.rooms[2] = {FakeMember(): "B"}
    manager.canvases[1] = bytearray(1)
    manager.canvases[2] = bytearray(1)

    #에러 없이 끝나야 함
    asyncio.run(manager.sync_all())
    assert first.received[0]["type"] == "canvas"

def test_sync_when_own_room_disappears():
    manager = ConnectionManager()

    #같은 방의 첫 사람에게 보내는 동안 그 방이 정리됨
    async def remove_room():
        manager.rooms.pop(1, None)
        manager.canvases.pop(1, None)

    manager.rooms[1] = {FakeMember(remove_room): "A", FakeMember(): "B"}
    manager.canvases[1] = bytearray(1)

    #에러 없이 끝나야 함
    asyncio.run(manager.sync_all())
