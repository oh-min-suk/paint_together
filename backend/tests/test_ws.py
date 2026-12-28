import math
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect
from api.api import app
from tests.test_projects import client, set_test_db, request_helper, auth_header, SessionLocal_test
import pytest
import base64
import asyncio
import time
from api.ws import ConnectionManager, manager
import api.ws
import redis
import redis.asyncio
from redis.exceptions import RedisError
from config.settings import TEST_REDIS_URL, JWT_SECRET_KEY
import jwt
from db.color_seed import seed_colors

#입장하면 가장 먼저 오는 canvas를 bytes로 꺼냄
def receive_canvas(ws):
    message = ws.receive_json()
    assert message["type"] == "canvas"
    return base64.b64decode(message["content"])

#서버가 정리를 끝낼 때까지 기다림
#TestClient는 with를 빠져나갈 때 서버 쪽 작업을 취소하므로, 정리 결과를 확인하는 테스트는 나가기 전에 기다려야 함
def wait_until(condition, timeout = 3):
    deadline = time.time() + timeout
    while time.time() < deadline:
        if condition():
            return
        time.sleep(0.05)
    pytest.fail("서버 정리가 끝나지 않음")

#서버가 전달하는 칠하기 메시지: 보낸 사람(user_id)이 content 안에 붙음
def delivered(message, user_id = "tester"):
    return {"type": message["type"], "content": {**message["content"], "user_id": user_id}}

#입장한 사람이 canvas 다음에 받는 것: positions, 본인 위치 move, count
def skip_entry(ws):
    for _ in range(3):
        ws.receive_json()

#이미 있던 사람이 다른 사람의 입장 때 받는 것: 그 사람의 위치 move, count
def skip_joined(ws):
    for _ in range(2):
        ws.receive_json()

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

#테스트용 Redis(1번)로 교체. 각 테스트 전후에 비움 (개발용 0번 보호)
#반환하는 동기 클라이언트는 테스트에서 값을 미리 넣거나 확인할 때 씀 (비동기 클라이언트는 asyncio.run마다 새 루프라 공유 불가)
@pytest.fixture(autouse = True)
def set_ws_redis(monkeypatch):
    sync = redis.Redis.from_url(TEST_REDIS_URL)
    sync.flushdb()
    test_client = redis.asyncio.from_url(TEST_REDIS_URL)
    monkeypatch.setattr("api.ws.redis_client", test_client)
    monkeypatch.setattr("api.api.redis_client", test_client)
    yield sync
    sync.flushdb()
    sync.close()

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
        assert first.receive_json() == {"type": "positions", "content": {"tester": {"x": 0, "y": 0}}}
        assert first.receive_json() == {"type": "move", "content": {"user_id": "tester", "x": 0, "y": 0}}
        assert first.receive_json() == {"type": "count", "content": 1}

        with ws_client.websocket_connect(f"/ws/projects/{art_id}") as second:
            second.send_text(get_token())
            assert receive_canvas(second) == bytes(1200)
            skip_entry(second)
            skip_joined(first)

            #한 명이 보내면 둘 다 받음
            paint = {"type": "paint", "content": {"x": 3, "y": 2, "color": 5}}
            second.send_json(paint)
            assert first.receive_json() == delivered(paint)
            assert second.receive_json() == delivered(paint)

            #나가면 남은 사람에게 알림 (TestClient는 with를 나갈 때 서버 작업을 취소하므로 안에서 닫고 받음)
            second.close()
            assert first.receive_json() == {"type": "count", "content": 1}

def test_join_room_unexpected_error(ws_client, monkeypatch):
    art_id = request_helper("cat").json()["art_id"]
    token = get_token()

    #토큰 확인 단계에서 예상 못 한 예외(DB 실패 등)가 나면 1011로 닫고 방에 넣지 않음
    def broken_check(token, art_id, session):
        raise RuntimeError("db down")
    monkeypatch.setattr("api.ws.check_access", broken_check)

    with ws_client.websocket_connect(f"/ws/projects/{art_id}") as ws:
        ws.send_text(token)
        with pytest.raises(WebSocketDisconnect) as closed:
            ws.receive_text()
        assert closed.value.code == 1011
    assert art_id not in manager.rooms

def test_join_room_rejected(ws_client):
    art_id = request_helper("cat").json()["art_id"]

    #가짜 토큰, 참여자가 아님, 없는 그림, exp 없는 토큰(참여자 tester의 진짜 서명)
    cases = [(art_id, "abc"),
             (art_id, get_token("stranger")),
             (art_id + 100, get_token()),
             (art_id, jwt.encode({"sub": "tester"}, JWT_SECRET_KEY, algorithm = "HS256"))]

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
        skip_entry(ws)

        for wrong in wrong_messages:
            ws.send_json(wrong)
            assert ws.receive_json() == error

        #JSON이 아닌 문자열
        ws.send_text("abc")
        assert ws.receive_json() == error

        #에러 뒤에도 연결이 유지되고, 지우기(0)와 마지막 칸은 허용
        for valid in [paint_with(color = 0), paint_with(x = 39, y = 29)]:
            ws.send_json(valid)
            assert ws.receive_json() == delivered(valid)

        #모르는 필드는 바깥과 안쪽 모두 전달되지 않음
        ws.send_json({**paint_with(extra = 1), "hack": 1})
        assert ws.receive_json() == delivered(paint)

def test_canvas_kept_and_saved(ws_client, set_ws_redis):
    art_id = request_helper("cat").json()["art_id"]
    url = f"/ws/projects/{art_id}"
    #40x30칸에서 (3, 2)만 5번 색
    expected = bytearray(1200)
    expected[2*40 + 3] = 5

    with ws_client.websocket_connect(url) as first:
        first.send_text(get_token())
        receive_canvas(first)
        skip_entry(first)
        first.send_json({"type": "paint", "content": {"x": 3, "y": 2, "color": 5}})
        first.receive_json()

        #나중에 들어온 사람은 칠해진 상태를 받음
        with ws_client.websocket_connect(url) as second:
            second.send_text(get_token())
            assert receive_canvas(second) == expected

        #마지막 사람이 나가면 저장 후 보관본이 삭제됨. 끝날 때까지 기다린 뒤 with를 나감
        first.close()
        wait_until(lambda: set_ws_redis.get(f"canvas:{art_id}") is None)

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

def test_last_two_leave_together(monkeypatch, set_ws_redis):
    manager = ConnectionManager()
    saved = []

    async def fake_save(art_id):
        saved.append(set_ws_redis.get("canvas:1"))
    monkeypatch.setattr(manager, "save", fake_save)

    #A가 나가며 B에게 알림을 보내는 도중, B도 나감
    async def leave_b():
        await manager.disconnect(1, b)

    a, b = FakeMember(), FakeMember(leave_b)
    manager.rooms[1] = {a: "tester", b: "tester"}
    manager.positions[1] = {}
    manager.selected[1] = {}
    manager.last_took[1] = {}
    set_ws_redis.set("canvas:1", b"\x05")
    asyncio.run(manager.disconnect(1, a))

    #에러 없이 한 번만 저장되고 방과 보관본은 정리됨
    assert saved == [b"\x05"]
    assert manager.rooms == {} and set_ws_redis.get("canvas:1") is None

def test_last_participant_leaves_while_connected(ws_client, set_ws_redis):
    art_id = request_helper("cat").json()["art_id"]

    with ws_client.websocket_connect(f"/ws/projects/{art_id}") as ws:
        ws.send_text(get_token())
        receive_canvas(ws)
        skip_entry(ws)
        ws.send_json({"type": "paint", "content": {"x": 3, "y": 2, "color": 5}})
        ws.receive_json()

        #접속한 채로 참여 그만두기 -> 마지막 참여자라 그림이 삭제됨
        left = client.delete(f"/projects/{art_id}/participants/me", headers = auth_header())
        assert left.status_code == 204

        #서버가 연결을 닫음
        with pytest.raises(WebSocketDisconnect) as closed:
            ws.receive_json()
        assert closed.value.code == 1008

        #실제 서버는 연결이 닫히면 앱에 끊김을 알려 주지만 TestClient는 클라이언트가 닫아야 알려 줌
        ws.close()
        wait_until(lambda: art_id not in api.ws.manager.rooms)

    #연결이 끝나 방이 비어도 서버 에러 없이 정리됨
    assert art_id not in api.ws.manager.rooms
    assert set_ws_redis.get(f"canvas:{art_id}") is None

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
        skip_entry(owner)

        with ws_client.websocket_connect(url) as friend:
            friend.send_text(get_token("friend"))
            receive_canvas(friend)
            skip_entry(friend)
            skip_joined(owner)

            #friend가 접속한 채로 참여 그만두기 -> friend만 닫힘
            left = client.delete(f"/projects/{art_id}/participants/me", headers = auth_header("friend"))
            assert left.status_code == 204
            with pytest.raises(WebSocketDisconnect) as closed:
                friend.receive_json()
            assert closed.value.code == 1008

            #남은 사람에게 나갔다는 알림과 인원 알림, 그림은 남아 있음
            friend.close()
            assert owner.receive_json() == {"type": "leave", "content": {"user_id": "friend"}}
            assert owner.receive_json() == {"type": "count", "content": 1}
        assert client.get(f"/projects/{art_id}", headers = auth_header()).status_code == 200

def test_paint_during_save_stays_changed(monkeypatch, set_ws_redis):
    manager = ConnectionManager()
    set_ws_redis.set("canvas:1", bytes(4))
    set_ws_redis.sadd("changed", 1)
    saved = []

    #DB에 저장하는 동안 다른 사람이 칠함
    async def fake_run(func, art_id, data):
        saved.append(data)
        await manager.paint(1, 0, 0, 2, 5)
    monkeypatch.setattr("api.ws.run_in_threadpool", fake_run)
    asyncio.run(manager.save(1))

    #저장한 것은 칠하기 전 상태이므로, 다음 저장 대상에 남아 있어야 함
    assert saved == [bytes(4)]
    assert set_ws_redis.sismember("changed", 1)

def test_rejoin_during_last_save(monkeypatch, set_ws_redis):
    manager = ConnectionManager()
    leaving, newcomer = FakeMember(), FakeMember()
    manager.rooms[1] = {leaving: "A"}
    manager.positions[1] = {}
    manager.selected[1] = {}
    manager.last_took[1] = {}
    set_ws_redis.set("canvas:1", b"\x05")

    #마지막 사람이 나가며 저장하는 동안 새 사람이 들어옴
    async def fake_run(func, art_id, data):
        manager.rooms[1][newcomer] = "B"
    monkeypatch.setattr("api.ws.run_in_threadpool", fake_run)
    asyncio.run(manager.disconnect(1, leaving))

    #방과 보관본이 그대로 남음
    assert set(manager.rooms[1]) == {newcomer}
    assert set_ws_redis.get("canvas:1") == b"\x05"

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
        skip_entry(ws)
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

def test_sync_when_room_disappears(set_ws_redis):
    manager = ConnectionManager()

    #첫 방에 보내는 동안 두 번째 방이 비어 정리됨
    async def remove_second_room():
        manager.rooms.pop(2, None)
        set_ws_redis.delete("canvas:2")

    first = FakeMember(remove_second_room)
    manager.rooms[1] = {first: "A"}
    manager.rooms[2] = {FakeMember(): "B"}
    #방을 손으로 만들 때는 Lock도 함께 (없으면 sync_all이 KeyError로 방을 조용히 건너뜀)
    manager.locks[1] = asyncio.Lock()
    manager.locks[2] = asyncio.Lock()
    set_ws_redis.set("canvas:1", bytes(1))
    set_ws_redis.set("canvas:2", bytes(1))

    #에러 없이 끝나야 함
    asyncio.run(manager.sync_all())
    assert first.received[0]["type"] == "canvas"

def test_sync_when_own_room_disappears(set_ws_redis):
    manager = ConnectionManager()

    #같은 방의 첫 사람에게 보내는 동안 그 방이 정리됨
    async def remove_room():
        manager.rooms.pop(1, None)
        set_ws_redis.delete("canvas:1")

    manager.rooms[1] = {FakeMember(remove_room): "A", FakeMember(): "B"}
    manager.locks[1] = asyncio.Lock()
    set_ws_redis.set("canvas:1", bytes(1))

    #에러 없이 끝나야 함
    asyncio.run(manager.sync_all())

def test_paint_writes_one_byte(set_ws_redis):
    manager = ConnectionManager()
    redis_sync = set_ws_redis
    redis_sync.set("canvas:1", bytes(6))

    #(x=1, y=1), 가로 3칸 -> 위치 4에 색 번호 5 (글자 "5"가 아니라 숫자 5 한 바이트)
    asyncio.run(manager.paint(1, 1, 1, 3, 5))
    assert redis_sync.get("canvas:1") == b"\x00\x00\x00\x00\x05\x00"
    assert redis_sync.sismember("changed", 1)

def test_missing_canvas_is_skipped(monkeypatch, set_ws_redis):
    manager = ConnectionManager()
    member = FakeMember()
    manager.rooms[1] = {member: "A"}
    manager.locks[1] = asyncio.Lock()
    set_ws_redis.sadd("changed", 1)
    ran = []

    async def fake_run(func, art_id, data):
        ran.append(data)
    monkeypatch.setattr("api.ws.run_in_threadpool", fake_run)

    #Redis에 보관본이 없으면(방이 정리됨) 동기화·저장 모두 에러 없이 건너뜀
    #한 이벤트 루프에서 실행 (비동기 Redis 클라이언트의 연결은 만든 루프에서만 쓸 수 있음)
    async def both():
        await manager.sync_all()
        await manager.save(1)
    asyncio.run(both())
    assert member.received == []
    assert ran == []

def test_unsaved_changes_survive_restart(set_ws_redis):
    #서버가 죽기 전: 칠한 그림이 Redis에 있고 DB에 저장되지 않음 (changed에 남아 있음)
    art_id = request_helper("cat").json()["art_id"]
    painted = bytearray(1200)
    painted[2*40 + 3] = 5
    set_ws_redis.set(f"canvas:{art_id}", bytes(painted))
    set_ws_redis.sadd("changed", art_id)

    #서버를 다시 켠 상황: 메모리가 비어 있는 새 manager가 주기 저장을 한 번 실행
    restarted = ConnectionManager()
    asyncio.run(restarted.save_all())

    saved = client.get(f"/projects/{art_id}/content", headers = auth_header()).json()["painted"]
    assert base64.b64decode(saved) == painted
    assert set_ws_redis.scard("changed") == 0

def test_save_failure_keeps_changed(monkeypatch, set_ws_redis):
    manager = ConnectionManager()
    set_ws_redis.set("canvas:1", bytes(4))
    set_ws_redis.sadd("changed", 1)

    #DB 저장 실패 -> 다음 주기에 다시 시도하도록 목록에 남아야 함
    async def broken(func, art_id, data):
        raise RuntimeError("db down")
    monkeypatch.setattr("api.ws.run_in_threadpool", broken)
    asyncio.run(manager.save_all())

    assert set_ws_redis.sismember("changed", 1)

#일부 명령만 실패하는 가짜 Redis: 목록 읽기는 되는데 이후 명령은 끊긴 상황
class BrokenRedis:
    async def smembers(self, key):
        return {b"1"}

    async def get(self, key):
        raise RedisError("redis down")

    async def srem(self, key, *values):
        raise RedisError("redis down")

    async def sadd(self, key, *values):
        raise RedisError("redis down")

def test_save_all_survives_redis_failure(monkeypatch):
    monkeypatch.setattr("api.ws.redis_client", BrokenRedis())
    #저장 중 Redis가 끊겨도 save_all은 에러를 밖으로 내보내지 않음 (내보내면 save_loop가 죽음)
    asyncio.run(ConnectionManager().save_all())

def test_sync_all_survives_redis_failure(monkeypatch):
    monkeypatch.setattr("api.ws.redis_client", BrokenRedis())
    manager = ConnectionManager()
    member = FakeMember()
    manager.rooms[1] = {member: "A"}
    manager.locks[1] = asyncio.Lock()
    #동기화 중 Redis가 끊겨도 sync_all은 에러를 밖으로 내보내지 않음
    asyncio.run(manager.sync_all())
    assert member.received == []

#연결·칠하기 명령까지 실패하는 가짜 Redis
class DeadRedis(BrokenRedis):
    async def set(self, key, value, nx = False):
        raise RedisError("redis down")

    async def setrange(self, key, offset, value):
        raise RedisError("redis down")

    async def delete(self, key):
        raise RedisError("redis down")

def test_disconnect_cleans_room_when_redis_fails(monkeypatch):
    monkeypatch.setattr("api.ws.redis_client", DeadRedis())
    manager = ConnectionManager()
    member = FakeMember()
    manager.rooms[1] = {member: "A"}
    manager.positions[1] = {"A": {"x": 0, "y": 0}}
    manager.selected[1] = {"A": api.ws.MOVE_ONLY}
    manager.last_took[1] = {}

    #저장·목록 복구가 모두 실패해도 에러를 내지 않고 방·위치는 정리
    asyncio.run(manager.disconnect(1, member))
    assert 1 not in manager.rooms
    assert 1 not in manager.positions

def test_disconnect_keeps_canvas_when_db_fails(monkeypatch, set_ws_redis):
    manager = ConnectionManager()
    member = FakeMember()
    manager.rooms[1] = {member: "A"}
    manager.positions[1] = {"A": {"x": 0, "y": 0}}
    manager.selected[1] = {"A": api.ws.MOVE_ONLY}
    manager.last_took[1] = {}
    set_ws_redis.set("canvas:1", bytes([5, 0, 0, 0]))
    set_ws_redis.sadd("changed", 1)

    async def broken(func, art_id, data):
        raise RuntimeError("db down")
    monkeypatch.setattr("api.ws.run_in_threadpool", broken)
    asyncio.run(manager.disconnect(1, member))

    #방은 정리하되, 최신본은 남기고 다시 저장할 목록에 넣어 둠
    assert 1 not in manager.rooms
    assert set_ws_redis.get("canvas:1") == bytes([5, 0, 0, 0])
    assert set_ws_redis.sismember("changed", 1)

def test_connect_failure_closes_and_cleans(ws_client, monkeypatch):
    art_id = request_helper("cat").json()["art_id"]
    monkeypatch.setattr("api.ws.redis_client", DeadRedis())

    #입장 중 Redis가 실패하면 1011로 닫고 방에 유령 연결을 남기지 않음
    with ws_client.websocket_connect(f"/ws/projects/{art_id}") as ws:
        ws.send_text(get_token())
        with pytest.raises(WebSocketDisconnect) as closed:
            ws.receive_json()
        assert closed.value.code == 1011
        wait_until(lambda: art_id not in api.ws.manager.rooms)

def test_paint_redis_failure_keeps_connection(ws_client, monkeypatch):
    art_id = request_helper("cat").json()["art_id"]

    with ws_client.websocket_connect(f"/ws/projects/{art_id}") as ws:
        ws.send_text(get_token())
        receive_canvas(ws)
        skip_entry(ws)

        #입장 뒤 Redis가 꺼짐 -> 칠하기는 에러만 알리고 연결은 유지
        monkeypatch.setattr("api.ws.redis_client", DeadRedis())
        ws.send_json({"type": "paint", "content": {"x": 1, "y": 1, "color": 1}})
        assert ws.receive_json() == {"type": "error", "content": "server_error"}

        #반영되지 않았으니 캐릭터도 그대로
        assert api.ws.manager.positions[art_id]["tester"] == {"x": 0, "y": 0}
        chat = {"type": "chat", "content": "still here"}
        ws.send_json(chat)
        assert ws.receive_json() == {"type": "chat", "content": {"user_id": "tester", "text": "still here"}}
        ws.close()
        wait_until(lambda: art_id not in api.ws.manager.rooms)

#두 사용자(tester, friend)가 같은 그림에 참여한 상태를 만듦
def make_shared_art():
    art_id = request_helper("cat").json()["art_id"]
    invite = client.post(f"/projects/{art_id}/invite", headers = auth_header()).json()["invite_token"]
    joined = client.post("/projects/join", json = {"invite_token": invite}, headers = auth_header("friend"))
    assert joined.status_code == 200
    return art_id

def test_chat_delivered_with_sender(ws_client):
    art_id = make_shared_art()
    url = f"/ws/projects/{art_id}"

    with ws_client.websocket_connect(url) as owner:
        owner.send_text(get_token())
        receive_canvas(owner)
        skip_entry(owner)

        with ws_client.websocket_connect(url) as friend:
            friend.send_text(get_token("friend"))
            receive_canvas(friend)
            skip_entry(friend)
            skip_joined(owner)

            #보낸 사람 이름은 서버가 붙임: 클라이언트가 이름을 보내도 무시됨
            friend.send_json({"type": "chat", "content": "안녕", "user_id": "tester"})
            expected = {"type": "chat", "content": {"user_id": "friend", "text": "안녕"}}
            assert owner.receive_json() == expected
            #보낸 사람 본인에게도 전달됨
            assert friend.receive_json() == expected

def test_chat_text_is_sent_as_is(ws_client):
    art_id = request_helper("cat").json()["art_id"]

    with ws_client.websocket_connect(f"/ws/projects/{art_id}") as ws:
        ws.send_text(get_token())
        receive_canvas(ws)
        skip_entry(ws)

        #사용자 입력은 가공하지 않고 그대로 전달 (공백만 있는 문장만 거부)
        ws.send_json({"type": "chat", "content": "  안녕  "})
        assert ws.receive_json() == {"type": "chat", "content": {"user_id": "tester", "text": "  안녕  "}}

def test_chat_validation(ws_client):
    art_id = request_helper("cat").json()["art_id"]
    error = {"type": "error", "content": "invalid message"}

    with ws_client.websocket_connect(f"/ws/projects/{art_id}") as ws:
        ws.send_text(get_token())
        receive_canvas(ws)
        skip_entry(ws)

        #빈 문장, 공백만 있는 문장, 너무 긴 문장, 문자열이 아님, 내용 없음
        for wrong in ["", "   ", "가" * 201, 123, None]:
            ws.send_json({"type": "chat", "content": wrong})
            assert ws.receive_json() == error
        ws.send_json({"type": "chat"})
        assert ws.receive_json() == error

        #에러 뒤에도 연결이 유지되고, 200자는 허용
        ok = "가" * 200
        ws.send_json({"type": "chat", "content": ok})
        assert ws.receive_json() == {"type": "chat", "content": {"user_id": "tester", "text": ok}}

def test_chat_is_not_stored(ws_client, set_ws_redis):
    art_id = request_helper("cat").json()["art_id"]
    url = f"/ws/projects/{art_id}"

    with ws_client.websocket_connect(url) as first:
        first.send_text(get_token())
        receive_canvas(first)
        skip_entry(first)
        first.send_json({"type": "chat", "content": "비밀"})
        first.receive_json()

        #채팅은 저장 대상(changed)이 아니고, 나중에 들어온 사람은 이전 대화를 받지 않음
        assert set_ws_redis.scard("changed") == 0
        with ws_client.websocket_connect(url) as late:
            late.send_text(get_token())
            receive_canvas(late)
            assert late.receive_json()["type"] == "positions"
            assert late.receive_json()["type"] == "move"
            assert late.receive_json() == {"type": "count", "content": 2}

def test_move_delivered_with_sender(ws_client):
    art_id = make_shared_art()
    url = f"/ws/projects/{art_id}"

    with ws_client.websocket_connect(url) as owner:
        owner.send_text(get_token())
        receive_canvas(owner)
        skip_entry(owner)

        with ws_client.websocket_connect(url) as friend:
            friend.send_text(get_token("friend"))
            receive_canvas(friend)
            skip_entry(friend)
            skip_joined(owner)

            #이동만: 보낸 사람은 서버가 붙이고, 칠하기 저장 대상이 아님
            friend.send_json({"type": "move", "content": {"x": 7, "y": 4, "user_id": "tester"}})
            expected = {"type": "move", "content": {"user_id": "friend", "x": 7, "y": 4}}
            assert owner.receive_json() == expected
            assert friend.receive_json() == expected
            assert api.ws.manager.positions[art_id]["friend"] == {"x": 7, "y": 4}

def test_move_does_not_change_canvas(ws_client, set_ws_redis):
    art_id = request_helper("cat").json()["art_id"]

    with ws_client.websocket_connect(f"/ws/projects/{art_id}") as ws:
        ws.send_text(get_token())
        receive_canvas(ws)
        skip_entry(ws)
        ws.send_json({"type": "move", "content": {"x": 3, "y": 2}})
        ws.receive_json()

        assert set_ws_redis.get(f"canvas:{art_id}") == bytes(1200)
        assert set_ws_redis.scard("changed") == 0

def test_move_validation(ws_client):
    art_id = request_helper("cat").json()["art_id"]
    error = {"type": "error", "content": "invalid message"}

    with ws_client.websocket_connect(f"/ws/projects/{art_id}") as ws:
        ws.send_text(get_token())
        receive_canvas(ws)
        skip_entry(ws)

        #범위 밖(40x30칸), 값 없음, 숫자가 아님, content 없음
        wrongs = [{"type": "move", "content": {"x": 40, "y": 0}},
                  {"type": "move", "content": {"x": 0, "y": 30}},
                  {"type": "move", "content": {"x": -1, "y": 0}},
                  {"type": "move", "content": {"x": 3}},
                  {"type": "move", "content": {"x": "a", "y": 1}},
                  {"type": "move"}]
        for wrong in wrongs:
            ws.send_json(wrong)
            assert ws.receive_json() == error

        #에러 뒤에도 유지되고 마지막 칸은 허용
        ws.send_json({"type": "move", "content": {"x": 39, "y": 29}})
        assert ws.receive_json() == {"type": "move", "content": {"user_id": "tester", "x": 39, "y": 29}}

def test_paint_updates_position(ws_client):
    art_id = request_helper("cat").json()["art_id"]

    with ws_client.websocket_connect(f"/ws/projects/{art_id}") as ws:
        ws.send_text(get_token())
        receive_canvas(ws)
        skip_entry(ws)
        #입장하면 (0, 0)에서 시작
        assert api.ws.manager.positions[art_id]["tester"] == {"x": 0, "y": 0}

        ws.send_json({"type": "paint", "content": {"x": 5, "y": 6, "color": 5}})
        ws.receive_json()
        assert api.ws.manager.positions[art_id]["tester"] == {"x": 5, "y": 6}

def test_second_tab_keeps_position_and_last_tab_removes_it(ws_client):
    art_id = request_helper("cat").json()["art_id"]
    url = f"/ws/projects/{art_id}"

    with ws_client.websocket_connect(url) as tab1:
        tab1.send_text(get_token())
        receive_canvas(tab1)
        skip_entry(tab1)
        tab1.send_json({"type": "move", "content": {"x": 5, "y": 6}})
        tab1.receive_json()

        with ws_client.websocket_connect(url) as tab2:
            tab2.send_text(get_token())
            receive_canvas(tab2)
            skip_entry(tab2)
            #두 번째 탭이 들어와도 위치가 (0, 0)으로 돌아가지 않음: 기록도, 다른 화면에 알리는 값도
            assert tab1.receive_json() == {"type": "move", "content": {"user_id": "tester", "x": 5, "y": 6}}
            tab1.receive_json()
            assert api.ws.manager.positions[art_id]["tester"] == {"x": 5, "y": 6}

            #탭 하나가 나가도 다른 탭이 남아 있으면 캐릭터 위치는 유지되고 leave도 없음
            tab2.close()
            assert tab1.receive_json() == {"type": "count", "content": 1}
        assert api.ws.manager.positions[art_id]["tester"] == {"x": 5, "y": 6}
        tab1.close()
        wait_until(lambda: art_id not in api.ws.manager.rooms)

    #마지막 연결이 나가면 방과 함께 정리됨
    assert art_id not in api.ws.manager.positions

def test_positions_snapshot_and_leave(ws_client):
    art_id = make_shared_art()
    url = f"/ws/projects/{art_id}"

    with ws_client.websocket_connect(url) as owner:
        owner.send_text(get_token())
        receive_canvas(owner)
        skip_entry(owner)
        owner.send_json({"type": "move", "content": {"x": 7, "y": 4}})
        owner.receive_json()

        with ws_client.websocket_connect(url) as friend:
            friend.send_text(get_token("friend"))
            receive_canvas(friend)
            #늦게 들어온 사람은 이미 있던 사람의 현재 위치를 한 번에 받음
            assert friend.receive_json() == {"type": "positions", "content": {
                "tester": {"x": 7, "y": 4}, "friend": {"x": 0, "y": 0}}}
            assert friend.receive_json() == {"type": "move", "content": {"user_id": "friend", "x": 0, "y": 0}}
            assert friend.receive_json() == {"type": "count", "content": 2}
            #이미 있던 사람은 새로 온 사람의 위치를 받음
            assert owner.receive_json() == {"type": "move", "content": {"user_id": "friend", "x": 0, "y": 0}}
            assert owner.receive_json() == {"type": "count", "content": 2}

            #나가면 남은 사람은 leave를 받고, 서버의 위치 기록에서도 사라짐
            friend.close()
            assert owner.receive_json() == {"type": "leave", "content": {"user_id": "friend"}}
            assert owner.receive_json() == {"type": "count", "content": 1}
        assert "friend" not in api.ws.manager.positions[art_id]

#select는 응답이 없으므로, 뒤이어 보낸 채팅이 돌아오면 앞의 select도 처리된 것
def sync(ws):
    ws.send_json({"type": "chat", "content": "sync"})
    assert ws.receive_json()["type"] == "chat"

def test_select_saved_and_default_move_only(ws_client):
    art_id = request_helper("cat").json()["art_id"]

    with ws_client.websocket_connect(f"/ws/projects/{art_id}") as ws:
        ws.send_text(get_token())
        receive_canvas(ws)
        skip_entry(ws)
        #처음 들어오면 이동만 하는 상태
        assert api.ws.manager.selected[art_id]["tester"] == api.ws.MOVE_ONLY

        #색·지우개·다시 이동 모드 모두 선택 가능, 방에 알리지 않음(다음으로 받는 것이 sync 채팅)
        for color in (5, 0, api.ws.MOVE_ONLY):
            ws.send_json({"type": "select", "content": color})
            sync(ws)
            assert api.ws.manager.selected[art_id]["tester"] == color

        ws.close()
        wait_until(lambda: art_id not in api.ws.manager.rooms)

    #방이 정리되면 선택 색도 같이 정리
    assert art_id not in api.ws.manager.selected

def test_select_validation(ws_client):
    art_id = request_helper("cat").json()["art_id"]

    with ws_client.websocket_connect(f"/ws/projects/{art_id}") as ws:
        ws.send_text(get_token())
        receive_canvas(ws)
        skip_entry(ws)
        ws.send_json({"type": "select", "content": 3})
        sync(ws)

        #팔레트에 없는 번호, 이동 모드가 아닌 음수, 숫자가 아님, content 없음 -> 거절, 기존 선택 유지
        for bad in (999, -2, "red", None):
            ws.send_json({"type": "select", "content": bad})
            assert ws.receive_json() == {"type": "error", "content": "invalid message"}
        ws.send_json({"type": "select"})
        assert ws.receive_json() == {"type": "error", "content": "invalid message"}
        assert api.ws.manager.selected[art_id]["tester"] == 3

def test_paint_rejects_move_only_color(ws_client, set_ws_redis):
    art_id = request_helper("cat").json()["art_id"]

    with ws_client.websocket_connect(f"/ws/projects/{art_id}") as ws:
        ws.send_text(get_token())
        receive_canvas(ws)
        skip_entry(ws)
        #-1은 선택할 때만 쓰는 값이라 칠하기에는 거절, 연결은 유지
        ws.send_json({"type": "paint", "content": {"x": 0, "y": 0, "color": api.ws.MOVE_ONLY}})
        assert ws.receive_json() == {"type": "error", "content": "invalid message"}
        sync(ws)
        assert set_ws_redis.get(f"canvas:{art_id}")[0] == 0

def test_second_tab_keeps_selection_and_last_tab_removes_it(ws_client):
    art_id = make_shared_art()
    url = f"/ws/projects/{art_id}"

    with ws_client.websocket_connect(url) as owner:
        owner.send_text(get_token())
        receive_canvas(owner)
        skip_entry(owner)

        with ws_client.websocket_connect(url) as tab1:
            tab1.send_text(get_token("friend"))
            receive_canvas(tab1)
            skip_entry(tab1)
            skip_joined(owner)
            tab1.send_json({"type": "select", "content": 7})
            sync(tab1)
            owner.receive_json()

            with ws_client.websocket_connect(url) as tab2:
                tab2.send_text(get_token("friend"))
                receive_canvas(tab2)
                skip_entry(tab2)
                #owner가 받는 tab2의 입장 알림(friend 위치 move, count 3)
                skip_joined(owner)
                #두 번째 탭이 들어와도 선택 색이 이동 모드로 돌아가지 않음
                assert api.ws.manager.selected[art_id]["friend"] == 7

                #탭 하나만 닫으면 유지
                tab2.close()
                assert owner.receive_json() == {"type": "count", "content": 2}
            assert api.ws.manager.selected[art_id]["friend"] == 7

            #마지막 탭이 나가면 그 사람의 선택 색만 삭제
            tab1.close()
            assert owner.receive_json() == {"type": "leave", "content": {"user_id": "friend"}}
            owner.receive_json()
        assert "friend" not in api.ws.manager.selected[art_id]
        assert api.ws.manager.selected[art_id]["tester"] == api.ws.MOVE_ONLY

#툭 테스트용 방: tester(owner)는 (2, 2), friend는 (4, 2)
def place(owner, friend, owner_at = (2, 2), friend_at = (4, 2)):
    for ws, (x, y) in ((owner, owner_at), (friend, friend_at)):
        ws.send_json({"type": "move", "content": {"x": x, "y": y}})
        owner.receive_json()
        friend.receive_json()

def select_color(owner, friend, color):
    friend.send_json({"type": "select", "content": color})
    sync(friend)
    owner.receive_json()

def took_result(path, color, target = "friend", bullet = None, angle = 0.0):
    return {"type": "took", "content": {"shooter_id": "tester", "target_id": target, "angle": angle,
            "bullet": bullet, "path": path, "color": color}}

def enter_pair(owner, friend):
    owner.send_text(get_token())
    receive_canvas(owner)
    skip_entry(owner)
    friend.send_text(get_token("friend"))
    receive_canvas(friend)
    skip_entry(friend)
    skip_joined(owner)

def test_took_hit_paints_and_pushes(ws_client, set_ws_redis):
    art_id = make_shared_art()
    url = f"/ws/projects/{art_id}"

    with ws_client.websocket_connect(url) as owner, ws_client.websocket_connect(url) as friend:
        enter_pair(owner, friend)
        place(owner, friend)
        select_color(owner, friend, 5)

        #오른쪽(0)으로 던짐 -> (4, 2)의 friend가 맞고 4칸 밀리며 지나간 칸을 friend의 색(5)으로 칠함
        owner.send_json({"type": "took", "content": 0.0})
        expected = took_result([[4, 2], [5, 2], [6, 2], [7, 2], [8, 2]], 5, bullet = [4, 2])
        assert owner.receive_json() == expected
        assert friend.receive_json() == expected

        canvas = set_ws_redis.get(f"canvas:{art_id}")
        assert [canvas[2 * 40 + x] for x in range(3, 10)] == [0, 5, 5, 5, 5, 5, 0]
        assert set_ws_redis.sismember("changed", art_id)
        assert api.ws.manager.positions[art_id]["friend"] == {"x": 8, "y": 2}
        #던진 사람은 움직이지 않음
        assert api.ws.manager.positions[art_id]["tester"] == {"x": 2, "y": 2}

def test_took_move_only_and_eraser(ws_client, set_ws_redis, monkeypatch):
    monkeypatch.setattr("api.ws.TOOK_COOLTIME", 0)
    art_id = make_shared_art()
    url = f"/ws/projects/{art_id}"

    with ws_client.websocket_connect(url) as owner, ws_client.websocket_connect(url) as friend:
        enter_pair(owner, friend)
        place(owner, friend)

        #색을 고르기 전(MOVE_ONLY)이면 밀기만, color는 None
        owner.send_json({"type": "took", "content": 0.0})
        expected = took_result([[4, 2], [5, 2], [6, 2], [7, 2], [8, 2]], None, bullet = [4, 2])
        assert owner.receive_json() == expected
        friend.receive_json()
        assert set_ws_redis.get(f"canvas:{art_id}") == bytes(40 * 30)

        #미리 칠해 둔 칸을 지우개(0)로 밀리며 지움: friend는 (8, 2)에서 (12, 2)까지
        set_ws_redis.setrange(f"canvas:{art_id}", 2 * 40 + 9, bytes([7, 7]))
        select_color(owner, friend, 0)
        owner.send_json({"type": "move", "content": {"x": 6, "y": 2}})
        owner.receive_json()
        friend.receive_json()
        owner.send_json({"type": "took", "content": 0.0})
        expected = took_result([[8, 2], [9, 2], [10, 2], [11, 2], [12, 2]], 0, bullet = [8, 2])
        assert owner.receive_json() == expected
        friend.receive_json()
        assert set_ws_redis.get(f"canvas:{art_id}") == bytes(40 * 30)

def test_took_push_stops_at_edge(ws_client):
    art_id = make_shared_art()
    url = f"/ws/projects/{art_id}"

    with ws_client.websocket_connect(url) as owner, ws_client.websocket_connect(url) as friend:
        enter_pair(owner, friend)
        #그림은 가로 40칸: friend가 (38, 2)에서 오른쪽으로 밀리면 (39, 2)에서 멈춤
        place(owner, friend, owner_at = (36, 2), friend_at = (38, 2))
        owner.send_json({"type": "took", "content": 0.0})
        assert owner.receive_json() == took_result([[38, 2], [39, 2]], None, bullet = [38, 2])
        assert api.ws.manager.positions[art_id]["friend"] == {"x": 39, "y": 2}

def test_took_miss_and_cooltime(ws_client):
    art_id = make_shared_art()
    url = f"/ws/projects/{art_id}"

    with ws_client.websocket_connect(url) as owner, ws_client.websocket_connect(url) as friend:
        enter_pair(owner, friend)
        place(owner, friend)

        #왼쪽(pi)으로 던지면 아무도 없음 -> 총알은 왼쪽 벽 (0, 2)에서 멈추고 방 전체에 알림
        owner.send_json({"type": "took", "content": math.pi})
        expected = took_result(None, None, target = None, bullet = [0, 2], angle = math.pi)
        assert owner.receive_json() == expected
        assert friend.receive_json() == expected

        #빗나가도 대기시간 적용: 바로 다시 던지면 던진 사람에게만 에러
        owner.send_json({"type": "took", "content": 0.0})
        assert owner.receive_json() == {"type": "error", "content": "cooltime is not yet"}
        sync(owner)
        assert friend.receive_json()["type"] == "chat"
        assert api.ws.manager.positions[art_id]["friend"] == {"x": 4, "y": 2}

def test_took_after_cooltime(ws_client, monkeypatch):
    art_id = make_shared_art()
    url = f"/ws/projects/{art_id}"
    #시각을 직접 정해 대기시간이 지난 상황을 만듦
    now = [1000.0]
    monkeypatch.setattr("api.ws.time.monotonic", lambda: now[0])

    with ws_client.websocket_connect(url) as owner, ws_client.websocket_connect(url) as friend:
        enter_pair(owner, friend)
        place(owner, friend)
        owner.send_json({"type": "took", "content": math.pi})
        assert owner.receive_json()["type"] == "took"

        #대기시간 직전은 거절, 지나면 허용
        now[0] += api.ws.TOOK_COOLTIME - 0.1
        owner.send_json({"type": "took", "content": math.pi})
        assert owner.receive_json()["type"] == "error"
        now[0] += 0.2
        owner.send_json({"type": "took", "content": math.pi})
        assert owner.receive_json()["type"] == "took"

def test_took_validation(ws_client):
    art_id = request_helper("cat").json()["art_id"]

    with ws_client.websocket_connect(f"/ws/projects/{art_id}") as ws:
        ws.send_text(get_token())
        receive_canvas(ws)
        skip_entry(ws)
        #파이썬 JSON은 NaN·Infinity를 받아들이므로 Pydantic에서 막아야 함
        for raw in ('{"type": "took", "content": NaN}', '{"type": "took", "content": Infinity}',
                    '{"type": "took", "content": "left"}', '{"type": "took"}'):
            ws.send_text(raw)
            assert ws.receive_json() == {"type": "error", "content": "invalid message"}
        #혼자 있으면 맞을 사람이 없음
        ws.send_json({"type": "took", "content": 0.0})
        assert ws.receive_json()["content"]["target_id"] is None

#파이프라인 execute만 실패하는 Redis: 나머지 명령은 진짜 테스트용 Redis로 넘김
class FailingPipe:
    async def __aenter__(self):
        return self
    async def __aexit__(self, *args):
        return False
    def setrange(self, *args):
        pass
    def sadd(self, *args):
        pass
    async def execute(self):
        raise RedisError("redis down")

class PipelineDownRedis:
    def __init__(self, real):
        self.real = real
    def pipeline(self, transaction = True):
        return FailingPipe()
    def __getattr__(self, name):
        return getattr(self.real, name)

def test_took_pipeline_failure_changes_nothing(ws_client, set_ws_redis, monkeypatch):
    art_id = make_shared_art()
    url = f"/ws/projects/{art_id}"

    with ws_client.websocket_connect(url) as owner, ws_client.websocket_connect(url) as friend:
        enter_pair(owner, friend)
        place(owner, friend)
        select_color(owner, friend, 5)

        #칠하기가 한꺼번에 실패 -> 던진 사람에게만 server_error, 칸·위치·대기시간 모두 그대로
        real = api.ws.redis_client
        monkeypatch.setattr("api.ws.redis_client", PipelineDownRedis(real))
        owner.send_json({"type": "took", "content": 0.0})
        assert owner.receive_json() == {"type": "error", "content": "server_error"}
        assert set_ws_redis.get(f"canvas:{art_id}") == bytes(40 * 30)
        assert api.ws.manager.positions[art_id]["friend"] == {"x": 4, "y": 2}
        assert "tester" not in api.ws.manager.last_took[art_id]

        #Redis가 돌아오면 대기시간 없이 바로 다시 던질 수 있음
        monkeypatch.setattr("api.ws.redis_client", real)
        owner.send_json({"type": "took", "content": 0.0})
        assert owner.receive_json()["type"] == "took"
        assert friend.receive_json()["type"] == "took"

def test_took_target_leaves_during_paint():
    manager = ConnectionManager()
    manager.positions[1] = {"A": {"x": 2, "y": 2}, "B": {"x": 4, "y": 2}}
    manager.selected[1] = {"A": api.ws.MOVE_ONLY, "B": 5}
    manager.last_took[1] = {}

    #칠하는 동안(await 사이) B의 마지막 연결이 나가 disconnect가 위치를 지운 상황
    async def leave_while_painting(art_id, cells, width, color):
        manager.positions[1].pop("B")
    manager.paint_cells = leave_while_painting

    result = asyncio.run(manager.took(1, "A", 0.0, 40, 30))
    #나간 B의 위치를 다시 만들지 않음 (유령 캐릭터 방지), 칠한 결과는 그대로 알림
    assert "B" not in manager.positions[1]
    assert result["content"]["target_id"] == "B"
    assert result["content"]["color"] == 5

def test_disconnect_before_verification(ws_client):
    art_id = request_helper("cat").json()["art_id"]
    url = f"/ws/projects/{art_id}"
    #토큰 안 보내고 종료
    with ws_client.websocket_connect(url) as tester:
        tester.close()

class BlindRedis(BrokenRedis):
    async def smembers(self, key):
        raise RedisError

def test_save_all_smembers_fail(monkeypatch):
    manager = ConnectionManager()
    monkeypatch.setattr("api.ws.redis_client",BlindRedis())
    
    asyncio.run(manager.save_all())

def test_sync_first_fail_but_second_success(monkeypatch, set_ws_redis):
    art_id = request_helper("cat").json()["art_id"]
    set_ws_redis.set(f"canvas:{art_id}", b'0000000000')
    manager = ConnectionManager()
    
    async def disconnected1():
        raise WebSocketDisconnect(code = 1006)
    
    async def disconnected2():
        raise RuntimeError
    
    last = FakeMember()
    members = {FakeMember(disconnected1):"a", FakeMember(disconnected2):"b", last:"c"}
    manager.rooms[art_id] = members
    manager.locks[art_id] = asyncio.Lock()
    asyncio.run(manager.sync_all())

    #앞의 두 사람이 실패해도 마지막 사람은 Redis의 그림을 그대로 받음
    canvas = base64.b64encode(b'0000000000').decode('utf-8')
    assert last.received == [{"type": "canvas", "content": canvas}]
    