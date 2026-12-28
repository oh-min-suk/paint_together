# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

이 파일은 웬만하면 200줄을 넘기지 않게 짧게 유지합니다.

## 프로젝트 개요

PAINT TOGETHER: 여러 사용자가 번호가 매겨진 픽셀아트를 함께 색칠하는 웹사이트. 상세는 `readme.md`.
- 업로드한 이미지를 색 번호가 표시된 픽셀아트로 변환
- 하나의 픽셀아트를 공유해 실시간으로 함께 칠하고 채팅, 서로 밀치는 방해 기능 "툭"
- 작업 저장·이어하기, 완성작을 배경화면 규격(스마트폰/PC)으로 다운로드

주식 분석 사이트에서 주제를 바꿨습니다(2026-12). 기존 개발 환경과 API 작업물은 최대한 활용합니다.

## 기술 스택

- Frontend: TypeScript 5.0, Next.js 14, Tailwind CSS
- Backend: Python, FastAPI, SQLAlchemy, Alembic, Pydantic, WebSocket
- DB/Infra: PostgreSQL, Redis(협업 중인 최신 그림), Docker / Docker Compose, AWS EC2, Nginx + HTTPS. Celery는 쓰지 않음.
- 완성 PNG·원본 이미지는 저장하지 않음(PNG는 요청마다 생성).

## 현재 상태

7단계와 툭 기능까지 완료·병합(PR #8 `503009f`, 2026-12-25). 현재 브랜치 `feature/test`에서 8단계 완료, PR 전(아래 "8단계" 절), 다음은 9단계 프론트엔드. 테스트는 `test_projects.py`·`test_users.py`·`test_ws.py`·`test_download.py`(PostgreSQL·Redis 필요)와 `test_images.py`·`test_took.py`(DB 불필요), 전체 126개 통과(2026-12-29, 약 19초)이며 `backend/`에서 `python -m pytest`로 실행합니다. WebSocket 테스트는 메시지를 기다리다 멈출 수 있으니 Claude는 `timeout 120`처럼 시간 제한을 걸고 **한 번만** 돌립니다. `frontend/`는 비어 있고, 린트 설정은 아직 없습니다.

실행: `source .venv/bin/activate` → `cd backend` → `uvicorn main:app --reload`. 반드시 `backend/`에서 실행합니다. `APP_ENV`(`.env`에 `dev`, 명령 앞에 `APP_ENV=test`를 붙이면 우선)가 `test`면 `settings.py`가 `DATABASE_URL`·`REDIS_URL`을 `TEST_` 값으로 바꿈(alembic도 따라감), `dev`·`test` 외에는 `ValueError`. 문서는 `http://127.0.0.1:8000/docs`.

Redis: Homebrew `redis`, 개발용 0번·테스트용 1번(`.env`의 `REDIS_URL`·`TEST_REDIS_URL`), `db/redis_client.py`의 `redis_client`(비동기). DB: Homebrew `postgresql@17`, `paint_together`(테이블 5개)·테스트용 `paint_together_test`(`TEST_DATABASE_URL`). `alembic`은 `backend/`에서 실행(DB 주소는 `migrations/env.py`가 `.env`에서 읽음). 둘 다 배터리 때문에 사용자가 필요할 때만 `brew services run` / `stop`(Claude는 켜지 않고 꺼져 있으면 알림, 확인은 `pg_isready`·`redis-cli ping`).

## 구조

- 최상위 `frontend/`, `backend/`, `requirements.txt`(`redis==8.2.1`, `pytest-cov==7.1.0` 포함). `.venv/`는 커밋하지 않음. `backend/`의 모든 Python 폴더에 `__init__.py`.
- 요청 흐름은 `api → schemas → 처리 로직 → db`, 각 층은 바로 아래 층만 앎(순환 import 금지). `image/`와 `api/took.py`는 순수 계산(HTTP·DB·`config`를 모름).
- `api/`: `api.py`(`app`, `lifespan`에서 `save_loop`·`sync_loop` 시작·종료), `auth.py`(`get_current_user`, `get_participant_art` 401→404→403, `get_user_by_token`, `make_access_token`·`make_invite_token`, `AUTH_TTL`·`INVITE_TTL`), `users.py`(가입·로그인·`/users/me`), `upload.py`(`check_file`: 10MB·5000px 초과·압축 폭탄 413, 이미지 아님·PNG/JPEG 외 422), `previews.py`(`POST /image` 12장 base64), `projects.py`(그림 CRUD·초대·참여·나가기·다운로드), `ws.py`(`ConnectionManager`, `/ws/projects/{art_id}`), `took.py`(`line_cells`, `find_target`, `TookCoolTimeError`).
- `image/`: `pixel.py`, `quantize_color.py`(`restore_color` 등), `convert.py`, `exception.py`, `render.py`. `db/`: `session.py`(`engine`, `SessionLocal`, `get_db`), `models.py`, `color_util.py`(`get_base_color`), `color_seed.py`(88색, 1=검정·2=흰색, `python -m db.color_seed`), `redis_client.py`. `schemas/`: `project.py`, `user.py`, `ws.py`. `config/settings.py`: `.env`에서 DB·Redis·JWT·`APP_ENV` 설정 로드. `scripts/multi_user.py`: 8-3 다중 사용자 스크립트, `scripts/benchmark.py`: 8-5 성능 측정(둘 다 pytest 밖).
- Git: GitHub Flow(`feature/*` → PR → `main`), 원격 `origin` = `https://github.com/oh-min-suk/paint_together`. 브랜치 생성·커밋·PR·병합은 사용자가 직접 합니다. 비밀은 `backend/.env`(gitignore), 변수 이름만 적은 `.env.example`은 올림(루트로 합칠지는 12단계).

## ERD (확정)

| 테이블 | 컬럼 |
|---|---|
| `PARTICIPANTS` | `USER_ID` VARCHAR PK, `HASH_PW` VARCHAR NOT NULL, `NICKNAME` VARCHAR NULL |
| `PARTICIPANTS_ART` | `(USER_ID, ART_ID)` 복합 PK, 각각 FK `ON DELETE CASCADE` |
| `ARTS` | `ART_ID` INT PK, `TITLE` VARCHAR(50) NOT NULL, `COMPLETE` BOOL NOT NULL 기본 FALSE, `LAST_EDIT` DATETIME NULL, `WIDTH`·`HEIGHT` INT NOT NULL |
| `ART_CONTENT` | `ART_ID` INT PK·FK(`ON DELETE CASCADE`), `ANSWER` BYTEA NOT NULL, `PAINTED` BYTEA NOT NULL |
| `COLOR` | `COLOR_NUM` INT PK(1~255, 검증은 서버), `COLOR_CODE` INT NOT NULL UNIQUE(`0xRRGGBB`) |

- 테이블 이름은 대문자, 컬럼 이름은 소문자. `COLOR`는 모든 그림이 공유하는 전역 색상표(시드 데이터, 배포 후에는 번호를 뒤에 추가만 함).
- `ART_CONTENT`는 그림당 1행. `ANSWER`(정답 색 번호)·`PAINTED`(칠한 색 번호, 0=미색칠)는 칸당 1바이트, 길이 `width×height`, `(x, y)`의 위치는 `y×width+x`. `PAINTED`는 생성 시 서버가 0 바이트열로 만듦. `width`·`height`는 픽셀이 아니라 격자 칸 수(`shape`는 `(height, width)`).
- 조회 API는 전체 색상표를 주고, 그림에 쓰인 색·번호 표시는 프론트가 처리. 커스텀 색 없음.

## 완료한 단계 요약 (1~7단계 + 툭)

- **1~3단계**: 가상환경·Git·FastAPI·REST·Pydantic 검증·상태 코드, PostgreSQL·SQLAlchemy 모델 5개·Alembic. 테스트 DB는 `get_db`를 `dependency_overrides`로 교체하고 테스트마다 `create_all`/`drop_all`(`test_projects.py`의 `set_test_db`, `auth_header()`, `request_helper()`).
- **4단계 이미지 변환**: 원본+영역 좌표 → **미리보기**(window 3 × 윤곽 4 = 12장, 저장 안 함) → **확정** 때 서버가 다시 변환해 저장(클라이언트 격자는 믿지 않음). EXIF 회전·투명은 흰색 → 자르기 → window median → 윤곽 칸 검정(블러 σ=3 + Canny) → Lab 최근접 팔레트. `WINDOW_LEVELS`(10·15·20)·`EDGE_LEVELS` 0~3 확정, 영역 상한 1600px. `ImageAreaError`·`LevelError` 422, `PaletteError` 500.
- **5단계 프로젝트 관리**: JWT 로그인(1시간, refresh 없음). `POST /projects`(로그인 필수, `ARTS`·`ART_CONTENT`·`PARTICIPANTS_ART` 한 번에 commit), `GET /projects`(내 그림, `art_id` 내림차순), `GET`·`PATCH /projects/{art_id}`(`title`·`complete`만), `/content`(크기·전체 팔레트·`answer`·`painted` base64), `/invite`(서명한 초대 토큰 24시간) → `POST /projects/join`(잘못된 토큰 400, 이미 참여자여도 200), `DELETE /projects/{art_id}/participants/me`(204, 0명이면 그림 삭제, `async def` + DB는 `remove_link`를 스레드로 → 성공 후 `manager.kick`).
- **6단계 실시간 협업**(`api/ws.py`): 토큰은 연결 후 첫 메시지, 실패 시 1008. 메시지는 `{"type", "content"}`. 받는 것: `paint`(`x`·`y`·`color`, 0=지우기), `chat`(1~200자, 공백만이면 거부, 그대로 전달), `move`, `select`, `took`. 보내는 것: `paint`·`move`·`chat`(서버가 `user_id`를 붙임, 보낸 사람은 토큰으로 확인한 값), `canvas`(base64), `positions`, `count`, `leave`, `took`, `error`(`invalid message`·`server_error`·`cooltime is not yet`). 입장 순서: 본인에게 `canvas` → `positions`, 방 전체에 본인 `move` → `count`. 메모리 상태 `rooms`(`{art_id: {연결: user_id}}`)·`positions`·`selected`·`last_took`는 방과 함께 만들고, 사용자의 **마지막 연결**이 나갈 때 그 사람 것을, 방이 비면 방 전체를 지움.
- **Redis**: `canvas:{art_id}`(`set(nx=True)`로 없을 때만 생성, `setrange`로 칸 수정, 값은 `color.to_bytes(1)`), `changed`(바뀐 그림 set). `save_loop`(5초, `save_all`)·`sync_loop`(300초, `sync_all`로 모두에게 `canvas`)는 실패해도 그 주기만 건너뜀(백그라운드 작업은 예외가 나면 조용히 죽음). `join_room`은 `connect`부터 반복문 전체를 `try`로, `disconnect`는 `finally` 한 곳에서, 그 밖의 예외는 1011. `disconnect`: 빈 방이면 저장 → 성공 시에만 키 삭제, 실패 시 `changed`에 다시 넣음, `finally`에서 방 정리.
- **7단계 다운로드**: `GET /projects/{art_id}/download?size=phone|pc`(`async def`), Redis `canvas` 우선(`RedisError`면 DB) → 0인 칸이 있으면 409 → `image/render.py`의 `make_result`(`to_grid` → `fit_screen`: 화면을 덮는 최소 정수 배율 `get_scale` → 가운데 crop → PNG `bytes`)를 스레드로 → `Response(image/png)` + `Content-Disposition: attachment; filename="art_{id}_{size}.png"`. 규격 1080×2340, 1920×1080(`SCREEN_SIZES`).
- **툭**(PR #8): `select`(색 번호, 0=지우개, `MOVE_ONLY = -1`=선택 전, 응답 없음, 두 번째 탭은 기존 값 유지, `verify_color`는 `-1`을 받지 않음). `took`(각도 라디안, 오른쪽 0, `(cos, sin)`, y는 아래로, `allow_inf_nan=False`) → 대기시간(`TOOK_COOLTIME = 3`초, `time.monotonic()`, 빗나가도 적용, 성공 뒤에만 기록) → `line_cells`(브레젠험, 시작 칸 포함, 그림 밖 첫 칸에서 멈춤)로 총알 경로(`TOOK_RANGE = 5`) → `find_target`(경로 순서 = 가까운 순, 같은 칸은 먼저 입장한 사람) → B를 같은 각도로 `TOOK_DISTANCE = 4` 밀며 B의 선택 색으로 칠함(`paint_cells`: Redis 파이프라인 트랜잭션으로 전부 아니면 전무) → B가 그 사이 나갔으면 옮기지 않음(유령 방지) → 방 전체에 `took`(`shooter_id`·`target_id`·`angle`·`bullet`(항상, 빗나가면 총알 끝)·`path`(빗나가면 `None`)·`color`(안 칠하면 `None`)).

## 테스트 규칙 (`tests/`)

- WebSocket은 `with TestClient(app)`(fixture `ws_client`)로 루프 하나를 공유. `set_ws_redis`(autouse)가 `api.ws`·`api.api`의 `redis_client`를 테스트용 1번으로 바꾸고 전후에 비움(동기 클라이언트로 값 확인, 비동기 클라이언트는 한 `asyncio.run` 안에서만). `set_ws_session`이 `api.ws.SessionLocal`을 교체, 팔레트는 `get_base_color`를 monkeypatch(테스트 DB의 `COLOR`가 비어 있음).
- TestClient는 `with ws:`를 나갈 때 서버 작업을 취소하므로 정리 결과는 `wait_until`로 기다린 뒤 나가고, 남은 사람의 알림을 확인하려면 나가는 쪽이 `with` 안에서 `close()`. 서버가 먼저 닫은 연결은 `ws.close()`를 불러야 서버가 앎. 입장 알림은 `skip_entry`(3개)·`skip_joined`(2개), 응답 없는 메시지는 `sync(ws)`(뒤이어 보낸 채팅이 돌아오면 처리 완료).
- 가짜 객체: `FakeMember`(끼어들기 재현), `BrokenRedis`·`DeadRedis`·`PipelineDownRedis`(Redis 실패 재현). 방 상태를 손으로 만드는 테스트는 새 상태(`positions`·`selected`·`last_took`·`locks`)를 넣을 때 함께 고쳐야 함(`sync_all`은 `locks`가 없으면 `KeyError`로 방을 조용히 건너뛰어 "아무 일 없음" 테스트가 헛통과함, 정상이면 받았어야 할 사람도 함께 확인).
- monkeypatch에는 가짜 클래스가 아니라 **인스턴스**(`BrokenRedis()`)를 넘김. `api.*`가 import한 이름만 가짜로 바뀌므로 진짜 함수는 원래 모듈(`db.color_util`)에서 직접 import하면 됨. 동기 테스트에서 `async` 메서드는 `asyncio.run(...)`.
- 다운로드 테스트(`test_download.py`)는 `test_ws.py`의 fixture를 재사용하고 `api.projects.redis_client`도 교체.

## 8단계 백엔드 테스트·안정성 (완료, `feature/test`, PR 전)

- **8단계 테스트는 사용자가 직접 작성**(2026-12-25 결정, Claude는 확인·안내). 단, 사용자가 "너가 짜줘"라고 하면 Claude가 작성(2026-12-26 `crop_image` 경계값·`convert.py` 테스트). 새 기능 없이 빈 곳 채우기.
- 순서: 8-1 커버리지 측정(완료) → 8-2 의미 있는 빈 곳 테스트(100%가 목표 아님) → 8-3 다중 사용자 스크립트(수십 연결이 동시에 칠한 뒤 모두의 그림 = 서버 그림인지) → 8-4 예외 처리 개선 → 8-5 성능은 측정 후 필요한 곳만(미리보기 12장, 다운로드 폰 규격, `get_base_color` 캐시, 초당 칠하기 처리량).
- 8-1(2026-12-26 재측정 92%, 명령 `--cov=api --cov=image --cov=db --cov=schemas --cov-branch --cov-report=term-missing`). **8-2 완료(2026-12-26, 94%, `ws.py`·`projects.py`·`convert.py`·`color_util.py` 100%)**: 잘못된 `type` 초대 토큰 → 400·참여 안 됨(`test_invite_with_invalid_type_token`, 109줄은 방어용으로 남김, 로그인 토큰은 `type`이 없어 111줄 `KeyError`로 감), `crop_image` 경계값 20·21·1600·1601, `convert_to_pixel`의 `PaletteError`·`LevelError`, 토큰 전에 끊기(`test_disconnect_before_verification`, 확인하는 건 예외가 새어 나가지 않음), `save_all`의 `smembers` 실패(`BlindRedis`), `sync_all`에서 앞 두 사람 실패(`WebSocketDisconnect`·`RuntimeError`)해도 마지막 사람은 진짜 `canvas` 받음, 진짜 `get_base_color`(`test_projects.py`, `insert_colors`, 3색·빈 테이블·88색 = `seed_colors`). 남은 빈 곳은 의도한 것: `auth.py` 43·45->49(`make_token`, 8-4에서 둘로 나눠 해결), `color_seed.py`·`get_db`·`pixel.py` `main()`(둠), `euclidean`(지울지 결정). 
- **8-3 완료(2026-12-28)** `backend/scripts/multi_user.py`(사용자 작성, Claude는 요청받은 부분만): 서버와 스크립트 **둘 다** `APP_ENV=test`(서버를 빼먹으면 서버는 개발 DB에 써서 `art_id`가 1이 아니고 참여자 0명으로 나옴), 터미널 A uvicorn, B `python -m scripts.multi_user`(`--users` 20·`--paints` 50·`--area` 5·`--url`), 실행 중 pytest 금지. 구조: `async def main()` + 맨 아래 `asyncio.run` 한 번, HTTP는 `httpx.Client` + `check`, 단계마다 `lap(이름, 시작)`으로 시간 출력. ①준비(drop/create·시드·`flushdb`·가입·그림·초대, `verify_metadata`가 크기 반환) ②`connect_user`(토큰 문자열 → `canvas`까지 다른 메시지 버림 → `bytearray` 사본), `verify_first_canvas`(Redis 길이 = `width×height`, 사본 = Redis) ③사람마다 `gather(send_paints, receive)`, 끝 표시 `"done"` 채팅(서버가 한 연결의 메시지를 순서대로 처리하므로 S의 `done`은 S의 `paint` 뒤에 도착, `done`을 `--users`개 받으면 멈춤), 끊기면 `main`이 `ConnectionClosed`를 잡아 `SystemExit` ④Redis와 칸별 비교(다른 칸 좌표 출력, Claude 작성) ⑤`gather`로 동시에 닫기 → `wait_until(art_id)`로 서버가 저장 후 `canvas` 키를 지울 때까지 기다림(실패 시 `SystemExit`) → `drop_all`·`flushdb`(pytest의 `create_all`은 남은 행을 안 지우므로 필수). **결과**: 가입·로그인 1.67초(Argon2가 일부러 느림), 접속 0.10초, 칠하기 1000번 0.37초, 처음·최종 그림 모두 20/20 일치. 예상한 충돌(저장과 `broadcast` 사이 끼어들기)은 **안 나타났지만** 순서를 보장하는 코드는 없음(Redis 응답·이벤트 루프가 대체로 먼저 온 순서라 우연히 맞았을 가능성), 8-4 Lock 결정 때 근거로 씀. 발견: 받기를 멈춘 뒤 한 명씩 `close()`하면 `leave`·`count`가 쌓여(websockets 기본 16개 넘으면 읽기 중단) 닫는 응답을 못 읽고 10초 타임아웃 → 동시에 닫아 해결(서버 문제 아님).
- **8-4 Lock 완료(2026-12-28)**: 방마다 `manager.locks[art_id]`(`asyncio.Lock`, 방과 함께 생성·정리). 잠그는 곳: `join_room`의 `paint`(저장~`broadcast`, 검증은 밖)·`took`(`manager.took`~`broadcast`), `connect`의 `send_canvas`(방에 먼저 넣은 뒤라 칠하기는 `canvas`에 포함되거나 `canvas` 뒤에 도착), `sync_all`의 사람별 `send_canvas`. `send_positions`는 밖(`move`는 잠그지 않아 막을 수 없고, 위치는 표시용이라 다음 `move`로 바로잡힘, 사용자 결정). 8-3 재실행 20/20, 칠하기 0.37→0.58초. 테스트 121개 통과, `ws.py` 100%.
- **8-4 `exp` 필수 완료(2026-12-28)**: `auth.py`·`projects.py`의 `jwt.decode`에 `options={"require": ["exp"]}`(`MissingRequiredClaimError`는 `InvalidTokenError` 자식이라 기존 `except`가 그대로 401·400·1008). 테스트(Claude 작성): `test_me_token_without_exp`, `test_invite_without_exp`, `test_join_room_rejected`에 4번째 경우 추가. 고치기 전 코드 복사본에서 3개 모두 실패하는 것 확인.
- **8-4 `make_token` 나누기 완료(2026-12-29)**: `make_access_token(identity)`·`make_invite_token(art_id:int)`(만료는 각자 `AUTH_TTL`·`INVITE_TTL`, `ttl` 인자 없음), 로그인도 `make_access_token`을 씀(만드는 코드가 두 벌이면 어긋남, 문자열 `_type`이 없어 모르는 종류 `UnboundLocalError`도 사라짐). `auth.py`·`users.py` 100%. 작성 중 `INVITE_TTL = 3`이 중복 정의돼 24시간이 3시간으로 바뀌었는데 테스트는 못 잡음(만료 시간을 확인하는 테스트 없음, 기존 테스트는 `INVITE_TTL`을 가져다 써서 따라감).
- pytest는 동시에 두 개 돌리면 안 됨(같은 테스트 DB를 서로 `drop_all`해 `ProgrammingError`, 2026-12-29 사용자와 Claude가 동시에 돌려 발생).
- **8-4 입장 단계 완료(2026-12-29)**: `join_room` 토큰 확인 단계의 예상 못 한 예외는 1011로 닫고 `return`(없으면 빈 `user_id`로 `connect`가 다른 에러를 내 원래 원인이 묻힘), `session.close()`는 `run_in_threadpool`. 테스트(Claude 작성) `test_join_room_unexpected_error`(`api.ws.check_access`를 `RuntimeError`로 교체 → 1011·방에 안 들어감, 고치기 전 코드에서 실패 확인). 124개 통과, `ws.py` 100%. **8-4 완료.** 하지 않기로 한 것(사용자 결정): 업로드 최소 크기, 만료 시간 테스트(만든다면 기대값은 `INVITE_TTL`이 아니라 숫자 24로), `euclidean`·`pixel.py`의 `apply_edge` 이름·`filter_ratio`·`THRESHOLD`(나중에 품질 튜닝 때 씀, `PIXEL_LIMIT`만 삭제). `took` 미적중 분기의 `color`는 이미 없어짐.
- **8-5 성능 완료(2026-12-29)** `backend/scripts/benchmark.py`(사용자 작성, `python -m scripts.benchmark`, 개발 DB를 읽기만 함, 사진 경로는 파일 안에 고정·저장소에 안 올림): `perf_counter`로 5번 재서 최대·중앙값·최소. 다운로드 그림은 칸마다 팔레트 번호를 무작위로(`make_painted`, Claude 작성, 단색이면 PNG 압축이 쉬워 시간이 짧게 나옴). **1차 측정**(1600×1600, 중앙값): `make_preview` 5.91초 + PNG 12장 0.20초(기준 3초 초과), 다운로드 0.02초(기준 1초)·`get_base_color` 0.6ms(첫 호출만 연결 포함 20ms) → 둘 다 손대지 않음(캐시 안 함). cProfile: `generate_pixel` 58%(12번 불리지만 필요한 건 3번), `filter_edge` 30%, 원인은 같은 계산 반복 + 칸마다 numpy를 부르는 `while` 반복문(칸 43,449개 × 12 = 52만 번 `np.mean`). **1단계 완료**: `convert.py`에 `add_edge_n_quantize`(윤곽 + 양자화 + 팔레트·레벨 검사)를 빼고, `make_preview`는 전처리·자르기 1번, window마다 median 1번 → 3.15초(+PNG 0.20). 테스트(Claude 작성) `test_preview_matches_convert`(12조합이 `convert_to_pixel`과 픽셀 단위로 같음, 410×305로 덜 찬 칸 포함), `test_apply_edge_does_not_modify_input`(윤곽 단계가 높을수록 앞 단계 윤곽을 포함해 원본 오염이 비교 테스트로는 안 드러남, 일부러 망가뜨려 확인). 126개 통과.
- **8-5 2단계 완료(벡터화, 사용자 작성)**: `filter_edge`는 `np.pad`로 오른쪽·아래에 `NaN`을 붙여 window 배수로 → `reshape(칸 행, window, 칸 열, window)` → `np.nanmean(axis=(1,3)) > ratio` → `uint8`×255. `generate_pixel`은 `float32`로 바꿔 같은 방식으로 나누되, `np.nanmedian`은 `NaN`이 없어도 `np.median`보다 약 4배 느려서(같은 배열 0.51초 vs 0.13초) 나누어떨어지면 `np.median`, 아니면 본체(`[0:-1, :, 0:-1]`)는 `np.median`, 아래 줄(`[-1:, :, 0:-1]`)·오른쪽 줄(`[:, :, -1:]`)만 `nanmedian`(`-1:` 범위로 잘라 축을 유지, 숫자 하나로 고르면 축이 사라져 축 번호가 당겨짐). 확인: 커밋된 예전 `pixel.py`와 무작위 이미지 15조합(나누어떨어지지 않는 크기 포함)이 칸 단위로 같음(스크래치에서, 기존 비교 테스트는 양쪽 다 새 함수라 이걸 못 봄), 126개 통과. `benchmark.py`에 나누어떨어지지 않는 1597×1597 영역 추가(Claude, 1600은 10·20으로 나누어떨어져 운 좋은 경우만 잼). **결과**(중앙값): `make_preview` 1600은 5.91→3.15→1.35초, 1597은 1.39초(PNG 포함 약 1.6초, 기준 3초). 1597의 `generate_pixel` 합계 예전 0.90초 → `nanmedian`만 1.45초 → 나눈 뒤 0.46초.
- cProfile 읽는 법(사용자에게 설명함): `cumtime`으로 비싼 우리 함수, `tottime` 위쪽 numpy 내부 함수는 `ncalls`가 비정상으로 많은지 봄, 프로파일러는 전체를 느리게 하니 비율로 판단하고 실제 속도는 benchmark로.

## 나중에 할 일

- 12단계(배포 때 Redis 설정과 함께): 비정상 종료 시 남는 `canvas:{art_id}` 고아 키. A안 TTL(접속 중인 방은 주기적으로 갱신해야 함), B안 시작 때 방 없는 키 삭제(정리 순간 입장 경쟁 있음). 사용자는 B 선호.
- 느린 클라이언트(8-4 Lock 이후): `broadcast`가 Lock 안에 있어, 읽지 않는(신호 약함·잠든 탭) 연결에 `send`가 막히면 방 전체 칠하기가 멈춤. 후보: 보내기 타임아웃 + 넘으면 그 연결을 닫기(취소된 `send`는 프레임이 반쯤 나가 연결이 깨질 수 있어 닫아야 함, 타임아웃만큼은 방이 기다림), 또는 사람마다 보내기 큐(Lock 안에서는 큐에 넣기만).
- 배포 후: 픽셀아트 제작을 로컬 AI 모델 + OpenCV 방식으로 실험, PixelOE 검토, 팔레트 선정 알고리즘(균일 색 + 샘플 이미지 Lab k-means, 목표 64색, 평균 ΔE·무채색 비율 등으로 현재 88색과 비교, 오프라인 스크립트).

## 사용자에 대해

- 컴퓨터공학과 2학년, 웹 개발 경험 없이 연습용으로 개발. SQLD 보유라 DB 기초 설명은 짧게.
- 기능 코드는 사용자가 쓰고 Claude는 확인·테스트 작성(8단계 테스트는 사용자). 설명 순서는 **흐름(시점별로 누가 무엇을 들고 있나) → 이번 범위 → 명세**.
- 이해한 개념(다시 설명하지 않음): REST·상태 코드·Pydantic·`Depends`·트랜잭션, `async`/`await`(기다리는 동안 양보, `await` 없이 부르면 실행 안 됨, `def` API·의존성은 FastAPI가 스레드로 실행, `async def` 안의 일반 함수는 `run_in_threadpool`), 확인과 정리 사이의 `await` 끼어들기, `try`/`except`/`finally`(`except` 안의 예외는 옆 `except`가 못 잡음, `CancelledError`는 `Exception`이 아님, `finally` 안 `return`은 예외를 삼킴), 바이트·base64(JSON에 넣을 때만), `time.monotonic()` vs `datetime`, 브레젠험, Redis 파이프라인(명령은 등록만, `execute`에서 전송), 커버리지(실행 여부만 보고 검증은 안 봄), 경계값 테스트, pytest FAILED(본문 예외·assert)와 ERROR(fixture 실패), 클래스와 인스턴스(`self`는 인스턴스에서 부를 때만 채워짐), `lambda`에는 식만(`raise` 불가), WebSocket에서 잡지 않은 예외는 uvicorn이 로그만 남기고 끊음(그래서 `join_room`이 직접 1011·정리), FastAPI 매개변수 출처(단순 타입=쿼리 `params=`, Pydantic 모델=JSON 본문 `json=`, `Form()`/`File()`=`data=`/`files=`), `asyncio.run`은 루프를 만들어 `main()`이 끝날 때까지 한 번만(안에서 다시 부르면 안 됨, 비동기로 쉬기는 `await asyncio.sleep`), `lambda` 안에는 `await` 불가, 함수 안에서 전역 변수에 대입하려면 `global`, `gather` 안의 `gather` 결과 모양, WebSocket `close()`는 상대의 닫는 응답을 기다림, numpy `reshape`는 순서를 그대로 두고 다시 읽기만 함(맨 뒤 축이 가장 빨리 바뀜, 그래서 칸 나누기는 `(칸 행, window, 칸 열, window)`와 `axis=(1,3)`), 숫자 하나로 인덱싱하면 그 축이 사라짐.

## 작업 방식 (readme.md 지침, 반드시 준수)

개발자는 컴퓨터공학과 2학년이고 웹 개발 경험 없이 연습용으로 만들고 있습니다.
- 사용자가 요청하지 않은 코드는 임의로 작성하지 않습니다.
- 한 번 다룬 코드·명령어는 보여주지 않고 말로만 시킵니다.
- 이름 변경 같은 환경 설정은 사용자가 직접 합니다. 방법을 안내하고, 대신 할 때는 먼저 묻습니다.
- 새로운 기술이나 개념을 쓰기 전에 개념과 사용 이유를 먼저 설명합니다.
- 문제가 생기면 정답 대신 원인을 추론할 힌트를 먼저 줍니다(오타·문법은 바로 알려 줌).
- 구현은 작은 단계로 나눠 진행합니다.
- 각 단계가 끝나면 이해를 확인한 뒤 넘어갑니다. 확인 질문은 한 번에 **한 가지**만 합니다.

## 개발 로드맵 (순서대로, 요청받은 범위만)

백엔드 먼저. 항목별 체크리스트는 `readme.md`의 "개발 단계"가 기준입니다.

- 백엔드: 1 환경·구조 → 2 FastAPI·REST → 3 PostgreSQL·SQLAlchemy → 4 이미지 변환 → 5 프로젝트 관리 → 6 실시간 협업 → 7 저장·다운로드 → 8 백엔드 테스트
- 프론트엔드: 9 Next.js 환경·연동 → 10 UI
- 마무리: 11 통합 테스트 → 12 Docker·AWS 배포
