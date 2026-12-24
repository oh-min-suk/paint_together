from PIL import Image
from io import BytesIO
import pytest
import api.ws
from tests.test_projects import set_test_db, request_helper, auth_header, SessionLocal_test
from tests.test_ws import set_ws_session, set_ws_redis, ws_client, BrokenRedis
from db.models import ArtContent

#다운로드 API가 쓰는 Redis도 테스트용(1번)으로 교체 (set_ws_redis가 먼저 교체한 클라이언트를 같이 씀)
@pytest.fixture(autouse = True)
def set_download_redis(monkeypatch, set_ws_redis):
    monkeypatch.setattr("api.projects.redis_client", api.ws.redis_client)

#40x30칸 그림을 만들고 DB의 painted를 color 번호로 채움 (None이면 그대로 0)
def make_art(color = None):
    art = request_helper("cat").json()
    if color is not None:
        with SessionLocal_test() as session:
            content = session.get(ArtContent, art["art_id"])
            content.painted = bytes([color]) * (art["width"] * art["height"])
            session.commit()
    return art

def download(client, art_id, size = "phone", headers = None):
    if headers is None:
        headers = auth_header()
    return client.get(f"/projects/{art_id}/download", params = {"size": size}, headers = headers)

def test_download_completed_art(ws_client):
    art = make_art(color = 1)
    for size, screen in {"phone": (1080, 2340), "pc": (1920, 1080)}.items():
        res = download(ws_client, art["art_id"], size)
        assert res.status_code == 200
        assert res.headers["content-type"] == "image/png"
        assert res.headers["content-disposition"] == f'attachment; filename="art_{art["art_id"]}_{size}.png"'
        img = Image.open(BytesIO(res.content))
        assert img.format == "PNG"
        assert img.size == screen
        #1번 = 검정
        assert img.getpixel((0, 0)) == (0, 0, 0)

def test_download_incomplete_art(ws_client):
    #한 칸이라도 0이면 거절
    art = make_art()
    assert download(ws_client, art["art_id"]).status_code == 409

    with SessionLocal_test() as session:
        content = session.get(ArtContent, art["art_id"])
        content.painted = bytes([1]) * (len(content.painted) - 1) + bytes(1)
        session.commit()
    assert download(ws_client, art["art_id"]).status_code == 409

def test_download_prefers_redis(ws_client, set_ws_redis):
    #DB는 아직 안 칠했지만(5초 저장 전) Redis 최신본은 다 칠한 상태 -> Redis 기준으로 완성
    art = make_art()
    set_ws_redis.set(f"canvas:{art['art_id']}", bytes([2]) * (art["width"] * art["height"]))
    res = download(ws_client, art["art_id"])
    assert res.status_code == 200
    #2번 = 흰색 (DB가 아니라 Redis 값으로 그림)
    assert Image.open(BytesIO(res.content)).getpixel((0, 0)) == (255, 255, 255)

def test_download_redis_down_uses_db(ws_client, monkeypatch):
    #Redis가 실패해도 DB 값으로 다운로드
    art = make_art(color = 1)
    monkeypatch.setattr("api.projects.redis_client", BrokenRedis())
    assert download(ws_client, art["art_id"]).status_code == 200

def test_download_invalid_size(ws_client):
    art = make_art(color = 1)
    assert download(ws_client, art["art_id"], size = "tablet").status_code == 422

def test_download_permission(ws_client):
    art = make_art(color = 1)
    #로그인 안 함 -> 401, 없는 그림 -> 404, 참여자 아님 -> 403
    assert download(ws_client, art["art_id"], headers = {}).status_code == 401
    assert download(ws_client, 999).status_code == 404
    assert download(ws_client, art["art_id"], headers = auth_header("friend")).status_code == 403
