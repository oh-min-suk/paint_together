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
- DB/Infra: PostgreSQL, Docker / Docker Compose, AWS EC2, Nginx + HTTPS
- Redis는 6단계에서 최신 그림 보관용으로 씁니다(2026-12-09 결정). Celery는 계획에 없습니다. 완성 PNG는 저장하지 않고 요청할 때마다 만듭니다(2026-12-24). 원본 이미지는 저장하지 않습니다(2026-12-25 결정).

## 현재 상태

7단계까지 완료·병합(PR #7 `4198abd`, 2026-12-25). 현재 브랜치 `feature/attack`에서 툭 기능 진행 중(아래 "툭" 절), 끝나면 8단계 이어서. 테스트는 `test_projects.py`·`test_users.py`·`test_ws.py`·`test_download.py`(PostgreSQL·Redis 필요)와 `test_images.py`(DB 불필요), 전체 93개 통과(2026-12-25, 약 16초)이며 `backend/`에서 `python -m pytest`로 실행합니다. WebSocket 테스트는 메시지를 기다리다 멈출 수 있으니 Claude는 `timeout 90`처럼 시간 제한을 걸고 돌립니다. `frontend/`는 비어 있고, 린트 설정은 아직 없습니다.

실행: `source .venv/bin/activate` → `cd backend` → `uvicorn main:app --reload`. 반드시 `backend/`에서 실행합니다. 문서는 `http://127.0.0.1:8000/docs`.

Redis: Homebrew `redis`, 개발용 0번·테스트용 1번(`.env`의 `REDIS_URL`·`TEST_REDIS_URL`), `db/redis_client.py`의 `redis_client`(비동기). 배터리 때문에 `brew services run redis` / `stop`을 씁니다.

DB: Homebrew `postgresql@17`, 데이터베이스 `paint_together`(테이블 5개), 테스트용 `paint_together_test`(`.env`의 `TEST_DATABASE_URL`). `alembic` 명령은 `backend/`에서 실행하며, DB 주소는 `migrations/env.py`가 `.env`에서 읽어 덮어씁니다. 배터리 때문에 `brew services start` 대신 필요할 때만 `run` / `stop`을 씁니다.

## 구조

- 최상위 `frontend/`, `backend/`, `requirements.txt`. 가상환경 `.venv/`는 커밋하지 않습니다.
- `backend/`의 모든 Python 폴더에 `__init__.py`.
  - 현재: `api`, `schemas`, `db`(`session.py`: `engine`, `SessionLocal`, `get_db`; `models.py`), `config`(`settings.py`: `.env`에서 `DATABASE_URL`, `TEST_DATABASE_URL` 로드), `tests`(`test_images.py`: `make_image`, 성공·실패 테스트; `test_projects.py`: 테스트 9개, 테스트용 engine·세션 팩토리·`get_test_db`·`dependency_overrides` 등록, fixture `set_test_db`가 테스트마다 `create_all`/`drop_all`). 주식용 폴더(`analysis`, `web_crawling`, `workers`)는 삭제 완료.
  - 확정(2026-12-06): 이미지 변환 코드는 `image/`에 둡니다(순수 계산, `config`·`db` 모르게). 폴더와 `__init__.py`는 사용자가 직접 만듭니다.
- 요청 흐름은 `api → schemas → 처리 로직 → db`, 각 층은 바로 아래 층만 압니다(순환 import 금지). 이미지 처리는 순수 계산으로 두고 `config`를 읽지 않습니다.
- 현재 코드: `main.py`(진입점) → `api/api.py`(`app`, `GET /`, 라우터 등록), `api/upload.py`(`check_file`: 10MB·5000×5000 초과와 압축 폭탄 413, 이미지 아님·PNG/JPEG 외 422), `api/previews.py`(`POST /image`: 파일+좌표 4개, 12장 미리보기를 base64로 응답), `api/projects.py`(`POST /projects` 201: 파일+form(`title`, 좌표 4개, `window_level`, `edge_level`) → 변환 → `ARTS`·`ART_CONTENT` 한 트랜잭션 저장, `GET`·`PATCH`·`DELETE /projects/{art_id}` 없으면 404), `image/`(`pixel.py`, `quantize_color.py`, `convert.py`, `exception.py`, `render.py`), `db/`(`color_util.py`, `color_seed.py`), `schemas/project.py`(`ProjectCreate`: form 모델, 좌표 0~5000, `ArtResponse`, `ArtPatch`).
- Git: 7단계 병합 후 `main`(다음 작업 브랜치는 8단계 시작 때 사용자가 만듦), 원격 `origin` = `https://github.com/oh-min-suk/paint_together`. 커밋·PR·병합은 사용자가 직접 합니다.
- 환경변수: 비밀은 `backend/.env`(gitignore됨), 변수 이름만 적은 `.env.example`은 올립니다. 루트로 합칠지는 12단계에서 논의합니다.

## ERD (확정, `PALETTE`는 삭제)

| 테이블 | 컬럼 |
|---|---|
| `PARTICIPANTS` | `USER_ID` VARCHAR PK, `HASH_PW` VARCHAR NOT NULL, `NICKNAME` VARCHAR NULL |
| `PARTICIPANTS_ART` | `(USER_ID, ART_ID)` 복합 PK, 각각 FK |
| `ARTS` | `ART_ID` INT PK, `TITLE` VARCHAR(50) NOT NULL, `COMPLETE` BOOL NOT NULL 기본 FALSE, `LAST_EDIT` DATETIME NULL, `WIDTH`·`HEIGHT` INT NOT NULL |
| `ART_CONTENT` | `ART_ID` INT PK·FK(`ON DELETE CASCADE`), `ANSWER` BYTEA NOT NULL, `PAINTED` BYTEA NOT NULL |
| `COLOR` | `COLOR_NUM` INT PK, `COLOR_CODE` INT NOT NULL UNIQUE |

- 테이블 이름은 DB에서도 대문자, 컬럼 이름은 소문자로 선언합니다. `ART`는 `ARTS`로 바꿨습니다.
- `PARTICIPANTS_ART`의 두 FK는 `ON DELETE CASCADE`입니다.
- `COLOR`는 모든 그림이 공유하는 전역 색상표입니다(처음에 채워 두는 데이터라는 전제). 변환 시 가장 가까운 색으로 맞춥니다.
- `ART_CONTENT`는 그림당 1행입니다(2026-12-09 확정, 모델·마이그레이션 반영 완료. `PAINTED`는 그림 생성 시 서버가 `width×height`개의 0 바이트열로 만들어 `ANSWER`와 함께 저장하며 DB 기본값은 없음). `ANSWER`는 칸별 정답 색 번호, `PAINTED`는 칸별 칠한 색 번호(0=미색칠)이며 칸당 1바이트, 길이 `width×height`, `(x, y)`의 위치는 `y×width+x`입니다.
- `COLOR_NUM`은 1~255만 씁니다. DB의 FK 검사가 없으므로 번호 검증은 서버가 합니다(필요해질 때 해결).
- 내용 조회 API는 전체 색상표를 내려주고, 그림에 쓰인 색은 프론트가 `ANSWER`의 중복을 제거해 구합니다. 커스텀 색(팔레트에 없는 색으로 칠하기)은 넣지 않습니다(2026-12-11 결정).
- 6단계: 최신 그림은 Redis에 두고(칸 위치의 바이트만 수정), 다른 사용자에게 바로 전달하며, 바뀐 그림만 약 5초(상수)마다 DB에 저장합니다. 서버는 당분간 1대입니다. 구현 순서는 **먼저 FastAPI 메모리로 동작 → 재시작하면 저장 전 칸이 사라지는 것 확인 → Redis로 교체**입니다.
- 채팅은 저장하지 않고 실시간 전달만 합니다.

## 진행 기록

- 1·2단계 백엔드 항목 완료(2026-12-04). 3단계는 DB 생성과 `config/settings.py`까지 했습니다.
- 이해 확인 완료: REST, 상태 코드(4xx/5xx), 경로·쿼리 매개변수, 타입 검증(422), `raise`/`return`, `response_model`, `sys.path`, `HTTPException`의 `detail`, `APIRouter`, DB 복합키.
- 이해 확인 완료(2026-12-04): 가상환경의 절대 경로, `.env`를 `config`에서 읽는 이유, 상대 경로는 실행 위치 기준, 브랜치의 역할, 데코레이터의 `status_code`와 함수 매개변수의 차이, 테스트가 실수를 잡는 방식.
- 브랜치 전략: GitHub Flow(`feature/*` → PR → `main`). PR #1(요청 검증), #2(테스트 환경) 병합 완료.
- 공통 에러 형태는 지금 불필요해 건너뛰었습니다. 사용자는 SQLD 보유라 DB 기초 설명은 짧게 합니다.

- `db/session.py` 작성·연결 확인 완료, 커밋 `session 생성`(2026-12-04). 이해 확인: Session 공유 시 rollback 문제, 칸당 1행 방식의 장점.
- ERD 확정(2026-12-04). 아래 "ERD" 절 참고.

- `db/models.py`: `Base`, `Color`, `Arts`, `Participants`, `ParticipantsArt`, `ArtContent` 작성 완료(Model 5개). Alembic 적용 완료. 이해 확인: `Base` 공유, `server_default`, 복합 PK, FK 제약, DB 주소를 `.env`에 두는 이유, `alembic_version`의 역할.

### 나중에 할 일

- 5단계: 탈퇴·나가기로 참여자가 0명이 된 그림은 애플리케이션 로직에서 같은 트랜잭션으로 삭제합니다. (`ART_CONTENT.art_id` FK의 `ON DELETE CASCADE`는 새 구조에서도 유지합니다.)
- 서비스 배포(12단계)까지 마친 뒤: 픽셀아트 제작 방식을 `업로드 이미지 → 로컬 AI 모델이 생성한 픽셀아트 이미지 → OpenCV로 픽셀 형태를 맞춘(nearest neighbor 등) 이미지`로 바꿔 테스트합니다. 지금은 작업하지 않습니다.
- 서비스 배포(12단계)까지 마친 뒤: 픽셀아트 변환에 PixelOE를 사용할지 검토합니다. 지금은 작업하지 않습니다.
- 서비스 배포(12단계)까지 마친 뒤: 팔레트 선정 알고리즘(2026-12-10 방식 확정, 아래 "팔레트 선정 계획" 참고). 지금은 작업하지 않습니다. 서버와 분리된 오프라인 스크립트로 하며 색을 늘릴 때는 새 번호를 뒤에 추가만 하고 줄이거나 재정렬하지 않습니다(배포 후. `ANSWER`의 번호가 깨짐). 배포 전인 지금은 `COLOR`를 비우고 다시 시드해도 됩니다.

- `POST /projects` DB 저장과 응답(`ArtResponse`, `art_id` 포함) 완료, 테스트 수정(2026-12-05). 이해 확인: `Depends`에 함수 자체를 넘기는 이유, `try`/`finally`로 Session 닫기, `down_revision`, DB가 채우는 컬럼, 응답 변경 시 테스트가 실패하는 이유.

- 테스트 DB 분리(2026-12-05): `get_db`를 테스트에서만 교체, `create_all`로 테이블 생성. 이해 확인: 테스트용 engine이 필요한 이유, 등록 코드를 `api.py`에 두면 실제 서버도 테스트 DB를 쓰는 점, import되지 않는 파일은 실행되지 않음, `drop_all`로 정리.

- 조회 API 완료(2026-12-05): 커밋 `get 구현`(`6a484fd`). 이해 확인: fixture 기본 scope, `drop_all`은 테이블 자체를 삭제, 실패 경로를 테스트해야 하는 이유, `create_all`을 쓰는 테스트는 마이그레이션 오류를 못 잡는 점.
- `size_x`/`size_y`를 모델·DB·응답 모두 `width`/`height`로 통일(2026-12-05). 배포 후라면 마이그레이션을 지우지 않고 추가해야 한다고 설명했습니다.

- 수정 API 작성(2026-12-05): `title`·`complete`만 변경하는 `PATCH`. `last_edit`은 작품(색칠)을 수정한 시각이라 여기서는 갱신하지 않기로 결정. 이해 확인: PUT/PATCH 선택, `exclude_unset` 없이 저장하면 `title`이 `None`이 되는 문제. 요청 스키마와 `response_model`의 역할 구분은 어려워해 답을 알려줬습니다.

- 수정 API 테스트 완료(2026-12-05): 전체 7개 통과. 수정 후 재조회한 결과를 기대값 dict 전체와 비교합니다. 이해 확인: 응답만 보지 않고 다시 조회하는 이유(commit 누락).

- 삭제 API와 테스트 완료(2026-12-05): 전체 9개 통과. 이해 확인: 204 선택 이유, 삭제 예약 객체가 `get`으로 반환되는 이유(identity map은 알려 줌), 작품 2개로 테스트하는 이유. 조건 없는 `except`는 원인을 가리므로 제거했습니다.

### 4단계 결정 사항 (유효한 것만)

- 흐름: 프론트가 원본 위에서 영역 선택(비율 자유) → **미리보기**(자르지 않음): 이미지+좌표 4개 → 서버가 window 3 × 윤곽 4 = 12장을 **한 번에** 응답(2026-12-10), 아무것도 저장 안 함 → **확정**: 프론트가 보관한 원본+같은 좌표+단계 번호 2개+제목 → 서버가 다시 변환해 저장(클라이언트 격자는 믿지 않음).
- 변환: EXIF 회전·투명은 흰색 → 영역 자르기 → window median(numpy) → 윤곽 칸 검정(원본에서 블러 σ=3 + Canny, R·G·B·흑백) → Lab 최근접 팔레트 매칭.
- `WINDOW_LEVELS` 0~2(10·15·20), `EDGE_LEVELS` 0~3 최종 확정, 튜닝하지 않음. 영역 상한 1600px, 업로드 상한 5000px·10MB. 업로드 최소 50px 검증은 미구현(422로 확정).
- 오류: `ImageAreaError`·`LevelError`는 422, `PaletteError`(서버 설정 문제)는 500. `image/`는 HTTP·DB를 모릅니다.
- `COLOR_CODE`는 정수 `0xRRGGBB`, 88색 시드(`python -m db.color_seed`, 1=검정, 2=흰색). 개발 DB 88행 확인(2026-12-10).
- 원본 이미지는 저장하지 않음(2026-12-25). 번호 표시는 **프론트에서 그림**(2026-12-11 확정, 서버는 `answer` 번호 배열만 내려줌).
- 이해 확인 완료: 내용 기반 업로드 검증, 이미지 배열 모양과 `size` 순서, 행 우선 위치(`y×width+x`), `uint8` 언더플로, 브로드캐스팅, 위치≠색 번호, 검정이 없으면 다른 색으로 바뀜, 서버 설정 오류는 500.

### 5단계 프로젝트 관리 (2026-12-12 저장)

설명 순서는 흐름 → 이번 범위 → 명세입니다.

- 순서(2026-12-11 결정): ① 그림 내용 조회 API(완료) → ② 가입·로그인(JWT, 만료 1시간·refresh token 없음, 완료) → ③ 참여·공유와 이어하기(진행 중, ③-1~③-3 완료). 가입·로그인은 `readme.md` 로드맵에 항목이 없지만 5단계에 포함합니다.
- ① `GET /projects/{art_id}/content`: `width`·`height`, `palette`(전체 색상표), `answer`·`painted`(base64), 없으면 404. 응답 모델 `ArtGet`. 권한 검사는 ③에서 `get_current_user`로 추가합니다.
- `ARTS.width`·`height`는 픽셀이 아니라 **격자 칸 수**(`shape`는 `(height, width)`). 미리보기·칠하는 화면·완성작 모두 영역 크기로 자르지 않음. 배경화면 비율 조정은 7단계.
- 이해 확인 완료: 예외가 FastAPI까지 올라가 응답이 되는 흐름, 두 커밋의 문제, `painted` 초기값, 칸당 1바이트와 위치 계산, `monkeypatch`는 사용하는 쪽 이름을 바꿈, 0 바이트의 base64, JSON 객체 키는 문자열, `answer` 번호는 `palette`의 부분집합.
- 추가 기능(2026-12-12): 참여자 캐릭터를 화면에 표시. 6단계 WebSocket 이동 이벤트와 10단계 화면으로 처리하며, 캐릭터는 매번 바꿀 수 있어 DB에 저장하지 않음.
- ② 이해 확인: 롤백 없이 commit 뒤 에러가 나면 데이터가 남음, 서명으로 위조를 알아챔, `Depends`의 용도(함수 실행 전 준비·결과 전달), 헤더는 클라이언트가 붙임.
- ③ 세부 순서(2026-12-12 제안, 내일 "설명부터 이어서" 요청): ③-1 `POST /projects`에 `get_current_user`를 붙여 만든 사람을 `PARTICIPANTS_ART`에 같은 트랜잭션으로 저장(기존 그림 생성 테스트는 토큰을 보내도록 수정 필요) → ③-2 참여(공유 방법은 미정: 초대 코드·링크 등, 시작할 때 선택지 설명) → ③-3 내 그림 목록으로 이어하기 → ③-4 참여자만 조회·수정·삭제, 나가기, 참여자 0명이면 그림 삭제. 설명은 흐름 → 이번 범위 → 명세 순서.
- ③-1 완료(2026-12-13): `POST /projects`는 로그인 필수이며 `ARTS`·`ART_CONTENT`·`PARTICIPANTS_ART`를 한 번에 commit. 테스트는 `test_projects.py`의 `auth_header()`로 가입·로그인. 다음은 ③-2(2026-12-13 결정: DB 변경 없는 **서명한 초대 토큰**. 발급 → 참여 순서로 구현).
- ③-2 완료(2026-12-13): `POST /projects/{art_id}/invite`(참여자만, 아니면 403) → `invite_token`(`art_id`, `type: "invite"`, 24시간), `POST /projects/join`(본문 `invite_token`, 잘못된 토큰 400, 없는 그림 404, 이미 참여자여도 200) → `ArtResponse`. 이해 확인: 누구인지는 토큰에서 꺼냄, 참여 시 `type`·그림 존재 확인, DB 최적화기가 `WHERE`로 먼저 거른 뒤 join.
- ③-4 권한 검사 완료: `api/auth.py`의 `get_participant_art`(401 → 404 → 403, `Arts` 반환)를 `GET`·`PATCH`·`DELETE /projects/{art_id}`, `/content`, `/invite`에 적용. 참여 그만두기 완료(2026-12-13): `DELETE /projects/{art_id}`는 없애고 `DELETE /projects/{art_id}/participants/me`(204)만 둠. 참여자 0명이면 같은 트랜잭션으로 그림 삭제. 화면을 닫는 것은 DB를 바꾸지 않음. 초대 토큰은 전달되면 만료 전까지 막을 수 없음(감수하기로 함).
- ③-3 완료(2026-12-13): `GET /projects` → `{"projects": [ArtResponse]}`, 내가 참여한 그림만 `art_id` 내림차순(join 한 번). 이어하기는 `/content` 재사용. 다음은 ③-4(권한 검사·나가기·참여자 0명 삭제).
- 코드 위치: `api/auth.py`(`get_current_user`, `bearer`, `AUTH_TTL`, `INVITE_TTL`, `ALG`, `make_token`), `api/users.py`(가입·로그인·`/users/me`), `schemas/user.py`, `tests/test_users.py`(`test_projects.py`의 `client`·세션 재사용).
- 정리 항목: `apply_edge`의 매개변수 이름(`original_img`가 격자)과 안 쓰는 `filter_ratio`·상수.

### 6단계 실시간 협업 (2026-12-13~24 완료, PR #6 병합)

- 순서: ① 연결 연습(완료) → ② 그림별 접속자 관리(완료, `api/ws.py`의 `ConnectionManager`, `/ws/projects/{art_id}`) → ③ 연결 시 로그인·참여자 확인(완료) → ④ 칠하기 전달(메모리, 전송 중 끊김 에러 처리 포함) → ⑤ DB 주기 저장 → 재시작 손실 확인 → Redis → ⑥ 채팅·캐릭터 이동.
- ③ 완료: 토큰은 연결 후 첫 메시지로 받음, 실패 시 `1008` 종료, `check_access`를 `run_in_threadpool`로 실행, 입장 시 세션 닫기(안 닫으면 연결 풀 고갈). `api/auth.py`의 `get_user_by_token` 분리. `tests/test_ws.py`는 `with TestClient(app)`로 루프 하나를 공유해야 함(안 그러면 멈춤).
- 메시지는 `{"type", "content"}`로 통일(2026-12-19). 받는 것: `paint`(`x`·`y`·`color`, 0=지우기), `chat`(문자열 1~200자, 공백만이면 거부, 가공 없이 그대로 전달), `move`(`x`·`y`). 보내는 것: `paint`·`move`·`chat`은 서버가 `content` 안에 `user_id`를 붙임(클라이언트가 보낸 이름은 무시), `canvas`(base64), `positions`(`{user_id: {x, y}}`), `count`, `leave`(`user_id`), `error`. 모델은 `schemas/ws.py`(`PaintMessage`, `ChatMessage`, `MoveMessage`).
- 4-1~4-3 완료(커밋 `b650b8c`): 검증(범위·색 번호, 실패 시 `error` 전송 후 연결 유지), `canvases`(`art_id`→`bytearray`)에 보관, 입장 시 `canvas` 먼저 전송 후 `count`, 방이 비면 `save_canvas`로 DB 저장 후 보관본 삭제. 테스트는 `api.ws.SessionLocal`을 테스트용으로 교체(직접 만드는 세션은 `dependency_overrides`가 안 먹힘).
- 4-4a 완료(커밋 `19ac742`, 47개 통과): `broadcast`는 방의 복사본을 돌고 `WebSocketDisconnect`·`RuntimeError`(이미 닫힌 연결의 `WebSocketDisconnected`)를 건너뜀, `disconnect`는 "비었는지 확인 → 정리하고 return" 후에만 인원 알림(확인과 정리 사이에 `await` 없음). 테스트는 `FakeMember`로 끊긴 연결·도중 입장·동시 퇴장을 재현.
- 4-4b 완료(커밋 `07eb103`~`d4c0e65`): `save_canvas`는 그림이 이미 삭제됐으면 건너뜀. `rooms`는 `{art_id: {연결: user_id}}`. `kick(art_id, user_id)`는 그 사용자의 연결을 모두 복사본으로 돌며 `1008`로 `close`만 하고, 정리는 끊긴 쪽 `join_room`의 `disconnect`가 함. `leave_art`는 `async def`, DB 작업(commit 포함)은 `remove_link`로 분리해 `run_in_threadpool` → commit 성공 후 `kick`(`api/projects.py`가 `api.ws.manager` import).
- ⑤ 5-1(`31a5d0d`): `changed`(바뀐 그림 `set`), `paint`가 추가. `save(art_id)`는 `changed`에서 **먼저** 빼고 → `bytes` 복사 → `run_in_threadpool(save_canvas, ...)`(모듈 함수, `painted`·`last_edit` 갱신). `disconnect`는 빈 방을 지우지 않은 채 저장하고, 저장 뒤에도 비어 있을 때만 방·보관본 삭제.
- 5-2(`e240fd2`): `SAVE_INTERVAL = 5`, `save_all`(복사본, 실패 시 `print` 후 `changed`에 다시 넣음), `save_loop`. `api/api.py`의 `lifespan`에서 `create_task`로 시작, 종료 시 `cancel` → `await`(`CancelledError` 잡음) → `finally`에서 `save_all`.
- 5-3(`2197a8f`): `SYNC_INTERVAL = 300`, `sync_all`은 모든 방·접속자 복사본을 돌며 `send_canvas`(보내기 직전에 새로 복사해야 옛 canvas로 덮지 않음). 방이 없으면 `continue`, 보내는 도중 사라지면(`KeyError`) `break`, 끊긴 연결은 건너뜀. `lifespan`에서 시작·취소.
- 5-4 실험 완료: Ctrl+C(`SIGINT`)는 `lifespan` 종료와 `disconnect` 저장이 돌아 남고, `kill -9`(`SIGKILL`)는 마지막 저장 이후 칠하기가 사라짐을 확인 → Redis 필요성.
- 테스트(`tests/test_ws.py`): `FakeMember`(`send_json`·`close`, `on_send`·`on_close` 훅)로 끼어들기 재현, `fast_save`·`fast_sync` fixture는 `ws_client`보다 먼저 받아야 함. 테스트 쪽 `ws.send_json`은 TestClient의 블로킹 함수라 `await` 없음.
- 나중에 할 일(2026-12-23 결정): 같은 칸을 거의 동시에 칠하면 두 `broadcast`가 `await` 사이에 섞여 사람마다 받는 순서가 달라질 수 있음(서버 보관본은 나중 처리된 쪽). 5분 주기 `canvas`가 바로잡음. 방마다 `asyncio.Lock`으로 칠하기 반영·전송을 하나씩 처리해 해결 예정.
- Redis 교체(2026-12-24): R-1 설치·연결 확인(`redis==8.2.1`), R-2 보관본을 Redis로(`canvas:{art_id}` 키, `set(nx=True)`로 없을 때만 생성, `setrange`로 칸 1바이트 수정 — 값은 `color.to_bytes(1)`이어야 하며 정수를 그냥 넘기면 글자 `"5"`가 저장됨, 없는 키에 `setrange`하면 0으로 채운 가짜 값이 생김, `get`이 `None`이면 방이 정리된 것), R-3 `changed`를 Redis `set`(키 `changed`, `sadd`·`srem`·`smembers`, 값은 `bytes`라 `int` 변환)으로. `rooms`(연결 객체)는 메모리에 둠.
- R-3 완료(64개 통과): `save_all`은 `smembers` 실패 시 그 주기를 건너뛰고, 저장 실패(Redis·DB 모두) 시 `print` 후 `changed`에 다시 넣되 그것마저 실패해도 `pass`. `sync_all`도 `RedisError`를 잡음. 원칙: 백그라운드 루프(`save_loop`·`sync_loop`)는 예외가 밖으로 나가면 조용히 죽으므로 Redis·DB 실패는 그 주기만 건너뛰고 다음에 재시도. `redis.exceptions.ConnectionError`는 내장 `ConnectionError`와 다른 클래스(부모 `RedisError`).
- 테스트 규칙(Redis): `set_ws_redis` fixture(autouse)가 `api.ws`·`api.api`의 `redis_client`를 테스트용 1번으로 교체하고 전후에 비움. 동기 클라이언트로 값을 넣고 확인, 비동기 클라이언트는 한 `asyncio.run` 안에서만 사용. TestClient는 `with ws:`를 나갈 때 서버 작업을 취소하므로 정리 결과를 확인하려면 `wait_until`로 기다린 뒤 나가야 하고, 서버가 먼저 닫은 연결은 `ws.close()`를 불러야 서버가 끊김을 앎. `BrokenRedis` 가짜로 Redis 실패 재현.
- 나중에 할 일(2026-12-24, 배포 12단계 때 Redis 설정과 함께): 서버가 비정상 종료되면 `disconnect`가 안 돌아 `canvas:{art_id}` 고아 키가 Redis에 남음(내용은 DB와 같아 틀리지는 않음). 해결안 A: TTL — 칠할 때만 갱신하면 **접속만 하고 있는 방의 키가 만료**돼 `setrange`가 가짜 키를 만드는 문제가 생기므로, 접속자가 있는 방은 `sync_all` 등에서 주기적으로 갱신해야 함. 해결안 B: 시작 때 `save_all` 뒤 방이 없는 그림의 키 삭제 — 정리하는 순간 입장하면 `connect`의 `set`과 `send_canvas`의 `get` 사이에서 키가 사라지는 경쟁이 있음. 사용자는 B를 선호, 둘의 경쟁 상황을 따져 보고 결정.
- ⑥ 채팅·캐릭터 완료(2026-12-24, 커밋 `5815307`·`8450de9`): `join_room`은 딕셔너리인지 확인 → `type`으로 분기(`paint`·`chat`·`move`, 그 밖은 `ValueError`). 채팅은 저장하지 않음. 캐릭터는 사용자당 하나이고 **칠한 칸이나 `move`로 위치가 바뀜**(이동은 Redis·`changed`에 안 들어감). 이동 방식은 특수 색 번호 대신 `type: "move"`로 결정. `positions`(`{art_id: {user_id: {x, y}}}`, 메모리)는 `rooms`와 함께 만들고 지움. 입장 순서: 본인에게 `canvas` → `positions`, 방 전체에 본인 위치 `move`(이미 있으면 그 위치 유지, 처음이면 (0, 0)) → `count`. 사용자의 **마지막 연결**이 나갈 때만 위치를 지우고 `leave`를 보냄. 범위 검사는 `verify_location(x, y, width, height)`를 칠하기·이동이 같이 씀.
- 테스트 규칙(⑥): 입장 알림은 `skip_entry`(입장한 사람이 받는 3개)·`skip_joined`(이미 있던 사람이 받는 2개)로 넘김. 누가 나간 뒤 남은 사람의 알림을 확인하려면 나가는 쪽이 `with` 안에서 `close()`하고 알림을 받은 뒤 블록을 나가야 함(아니면 서버 작업이 취소돼 영원히 기다림).
- 이해 확인: 지역 변수는 접속마다 따로, 칠한 상태는 `manager`에서 공유, `await`는 기다리는 동안 양보, Pydantic은 모르는 필드를 버림, `bytes`는 수정 불가·`bytearray`는 가능, `async def`는 `await` 없이 부르면 실행되지 않음(`never awaited` 경고는 버그), `copy()`는 상자만 복사하고 연결 객체는 같음, 확인과 정리 사이에 `await`가 있으면 다른 함수가 끼어듦, `kick` 후 정리는 끊긴 쪽 `disconnect`가 함, `async def`는 백그라운드가 아니라 이벤트 루프에서 돎(일반 DB 함수는 스레드로), 스레드에는 고정된 복사본만 넘김, 백그라운드 작업은 예외가 나면 조용히 죽음, 강제 종료 시 최대 5초치 손실, Redis는 서버와 별도 프로세스라 FastAPI가 죽어도 남음(서버를 켜는 일은 lifespan이 아니라 사용자), `rooms`를 Redis에 못 두는 이유(연결 객체), 보낸 사람은 서명된 토큰으로 확인한 서버 값을 씀(입장 때 한 번만 확인).

### 7단계 저장·다운로드 (2026-12-24~25 구현 완료)

- 흐름: `GET /projects/{art_id}/download?size=...` → 참여자 확인 → 최신 그림(Redis 우선, 없으면 DB `painted`) → 완성 확인 → 색 번호를 `COLOR`로 RGB 변환 → 정수배 nearest 확대 → 배경화면 크기로 자르기 → PNG를 메모리(`BytesIO`)에서 만들어 응답(`Content-Disposition`). 계산은 `image/`, 권한·Redis·DB·응답은 `api/`.
- 결정(2026-12-24): 규격은 스마트폰 1080×2340, PC 1920×1080(상수로 두고 추가 가능). 비율이 안 맞으면 **가운데 기준으로 잘라냄**(화면을 가로·세로 모두 덮는 가장 작은 정수 배율 → 넘치는 부분 자름, 여백 없음). **모든 칸이 칠해져야(0이 없어야) 완성**, 미완성이면 다운로드 거절(409 권장, 나중에 결제 확인도 같은 자리에). 정답과 같은지는 보지 않음. `ARTS.complete`는 믿지 않고 실제 그림으로 판단. PNG는 저장하지 않음.
- 7-0 완료: 재접속 복원은 이미 됨(프론트는 칠한 상태를 `/content`가 아니라 입장 `canvas` 기준으로). 7단계 전 보완 완료(2026-12-24, 78개 통과): 유령 연결 방지. a `join_room`은 `connect`부터 반복문 전체를 `try`로 감싸고 `disconnect`는 `finally` 한 곳에만, b 그 밖의 예외는 `1011`로 닫기, c 칠하기 `RedisError`는 `{"type":"error","content":"server_error"}` 전송 후 유지(Redis 반영 성공 뒤에 캐릭터 이동), d `disconnect`(Claude 작성): 빈 방이면 `try`에서 저장 → 성공 시에만 `canvas` 키 삭제, `except Exception`은 `print` 후 `changed`에 다시 넣기(그것도 실패하면 `pass`, 키는 남겨 `save_loop`가 다시 읽음), `finally`에서 방·위치 정리, `return`은 `finally` 밖. 테스트 `DeadRedis`(`BrokenRedis` + `set`·`setrange`·`delete` 실패). 이해 확인: `except` 안에서 난 예외는 옆 `except`가 못 잡음, `CancelledError`는 `Exception`이 아님, `finally` 안의 `return`은 진행 중인 예외를 삼킴, 저장 실패 시 키를 남기는 이유.
- 7-1·7-2(`image/render.py`): `SCREEN_SIZES`(`(가로, 세로)`), `to_grid`(`np.frombuffer` → `(height, width)`, 길이 불일치 `ValueError`, 결과는 읽기 전용), `get_scale`(가로·세로 각각 `math.ceil` 후 `max`, `min`이면 화면을 못 채우고 `crop`이 검정으로 채움), `fit_screen`(기존 `restore_color`·`restore_size` 재사용 → 가운데 `crop`), `make_result`(격자 → 맞추기 → `BytesIO`에 PNG → `bytes`).
- 7-3 `GET /projects/{art_id}/download?size=phone|pc`(`api/projects.py`): `async def`, `get_participant_art`(401·404·403), `size`는 `Literal`(그 밖은 422), Redis `canvas` 우선(`RedisError`만 잡고 DB로), 없으면 DB `painted`를 스레드로 읽음(키가 없으면 `disconnect`가 저장 후 지운 것이라 DB가 최신), `0 in result`면 409, 색상표·그리기·PNG 압축은 `run_in_threadpool`(이벤트 루프를 막지 않게), `Response(media_type="image/png")` + `Content-Disposition: attachment; filename="art_{art_id}_{size}.png"`(파일 이름은 영어·숫자만). 테스트 `tests/test_download.py`(Claude 작성, `test_ws.py`의 Redis·세션 fixture 재사용, `api.projects.redis_client` 교체).
- 이해 확인: 응답은 파일 하나라 multipart·base64가 아니라 `bytes` 그대로(base64는 JSON에 넣을 때만), `Image` 객체는 보낼 수 없고 PNG로 `save`해야 함, `await`하는 쪽이 있으면 에러가 위로 올라감(조용히 죽는 것은 `create_task` 작업), WebSocket 에러 처리는 FastAPI가 모르는 `rooms` 등 우리 상태 정리와 연결 유지 때문.

### 툭(방해 기능) 추가 (2026-12-25 설계 확정, T-1·T-2 완료, T-3 작성 중, 브랜치 `feature/attack`)

- 동작(총알 방식): A가 **각도**를 보냄(마우스로 캐릭터 주위 궤도선을 돌리다 멈춘 각도) → 서버가 A 위치에서 그 방향으로 최대 `L`칸까지 **즉시 판정**(날아가는 모습은 프론트 애니메이션) → 경로 칸 위의 캐릭터(A 제외) 중 **A와 가장 가까운 한 명**이 B(정확히 같은 칸이라 거리가 같으면 **먼저 입장한 사람**, `positions` 순서) → B를 **총알 방향**으로 `D`칸 밀고, B가 **지나간 칸 전부**를 B의 **선택 색**으로 칠함. 가장자리에서 멈춤, 다른 캐릭터는 통과. A는 휘청 애니메이션만. 아무도 안 맞으면 총알만 사라지지만 방 전체에 알리고 **대기시간은 적용**.
- 상수 `L`·`D`·대기시간(치는 사람마다)은 조정 가능하게 둠. 클라이언트는 대상·좌표를 보내지 않고 위치는 서버 `positions` 사용(속임 방지).
- 색: 색을 바꿀 때 `select`(색 번호, 0=지우개)로 서버에 알리고 메모리(`selected`)에 보관, 방에는 안 알림. **선택 전이면 밀기만**, **지우개면 지나간 칸을 지움**. 칠한 칸은 Redis·`changed`에 반영, Redis 성공 뒤에 위치 이동·친 시각 기록. 대기시간은 `time.monotonic()`으로 `last_poke`에 기록. `selected`·`last_poke`는 `positions`와 같은 수명(마지막 연결이 나갈 때 삭제).
- 경로 계산: 총알·밀림 모두 "시작점·각도·길이 → 지나가는 칸"이라 순수 함수 하나로(선 그리기 알고리즘, 새 파일에 두고 숫자만으로 테스트). 실패 이유는 `error`의 `content`로 구분(예: `cooldown`). 동시에 두 명이 같은 B를 치는 경우는 8-4의 방마다 `asyncio.Lock`으로 해결.
- 각도: **라디안**, 오른쪽이 0, 방향 `(cos θ, sin θ)`(y가 아래로 커지는 격자 = 화면 좌표, 프론트 `Math.atan2` 값 그대로), `NaN`·무한대는 Pydantic에서 거절. 경로 칸은 선 그리기로 구하고(총알 최대 `L`칸, 밀림 `D`칸, 같은 함수), 원 판정(거리 계산 방식)은 쓰지 않기로 함. 재사용 대기시간 = 던진 뒤 일정 시간 다시 못 던짐(연타 방지).
- 순서: T-1 `select` → T-2 경로 순수 함수 → T-3 `poke` 처리 → T-4 예외 상황.
- T-1 완료(2026-12-25, 93개 통과): `MOVE_ONLY = -1`(사용자 결정: 이동만 하는 상태 = 선택 전, 키 없음 대신 값으로 표시). `selected`는 `connect`에서 방과 함께 만들고, 처음 입장이면 `MOVE_ONLY`, 이미 있으면 기존 값 유지(두 번째 탭). `select(art_id, user_id, color)`는 일반 `def`(기다릴 일 없음). `join_room`의 `select` 분기: `SelectMessage` 검증 → `MOVE_ONLY`가 아니면 `verify_color` → 저장, 응답 없음. `verify_color`(0 또는 팔레트 색)는 칠하기와 공용이며 `-1`은 받지 않음(칠하기에 `-1`이 오면 `to_bytes`가 `OverflowError` → 1011로 끊김). 테스트: `sync(ws)`(뒤이어 보낸 채팅이 돌아오면 앞의 메시지도 처리됨), 방 상태를 손으로 만드는 테스트에도 `manager.selected[1]` 추가(새 상태를 넣으면 함께 고쳐야 함, T-3의 `last_poke`도).
- T-2 완료(2026-12-25): 파일 이름은 `api/took.py`(사용자 결정, 메시지 `type`도 `"took"`). `line_cells`(브레젠험, 시작 칸 포함, 그림 밖 첫 칸에서 멈춤), 판정은 `err - dy > 0`·`err - dx < 0`(명세의 `>=`·`<=`와 동점일 때만 다름, 둘 다 올바른 선이라 유지). 테스트 `tests/test_took.py`(Claude 작성, 6개). 이해 확인: x·y 이동 판정은 같은 걸음이라 이동 전 같은 `e2`로.
- **T-3 작성 중**(2026-12-25 리뷰 후 수정 대기): `find_target(path, positions, shooter_id)`(경로 순서 = 가까운 순, 같은 칸은 `positions` 입력 순서 = 먼저 입장)은 완료. `TookMessage`(`content: float = Field(allow_inf_nan=False)`), `TookCoolTimeError(Exception)`(took.py), `TOOK_RANGE = 5`·`TOOK_DISTANCE = 4`·`TOOK_COOLTIME = 3`(초), `last_took`(세 자리에서 생성·삭제, 입장 때 값 없음), `async def took(...)` → 메시지(`shooter_id`·`target_id`·`angle`·`bullet`·`path`·`color`, 사용자 이름 결정), 에러 `cooltime is not yet`. **남은 수정**: `import Exception` 삭제, `Literal["took"]`, 쉼표 누락, `cool_time`/`cooltime` 오타, 미적중 `color` 미정의(→`None`), `* 60` 제거(초 단위), `run_in_threadpool`은 `await` 없음 + 짧은 계산이라 불필요, `move`는 `async` 아님·옮길 사람은 `target`, `join_room`에서 `took`에 `await`, 적중 시 `bullet`은 B의 칸, `MOVE_ONLY` 상수 사용·안 칠하면 `color: None`, 위치는 `["x"]`·`["y"]`로, 반환 타입 `dict`, 미적중 `path`는 `None` 또는 `[]`(사용자 선택). 고친 뒤 Claude가 `find_target`·WebSocket 테스트 추가. 이해 확인: 경과 시간은 `time.monotonic()`(시계 변경에 안전, 저장·표시할 시각은 `datetime`).

### 8단계 백엔드 테스트·안정성 (2026-12-25 계획, 8-1 진행 중)

- 새 기능 없이 빈 곳 채우기(이미 89개). **8단계 테스트는 사용자가 직접 작성**(2026-12-25 결정, Claude는 확인·안내).
- 순서: 8-1 커버리지 측정(`pytest-cov`, 설치·실행·결과 읽는 법부터 설명) → 8-2 의미 있는 빈 곳만 테스트 추가(100%가 목표 아님, 후보: `POST /image`, 윤곽 단계, `PaletteError`, 경계값) → 8-3 다중 사용자 스크립트(수십 연결이 동시에 칠한 뒤 모두의 그림 = 서버 그림인지, 전송 순서 문제 확인) → 8-4 예외 처리 개선(방마다 `asyncio.Lock`으로 칠하기 순서 보장 = 6단계 미체크 항목, 업로드 최소 50px 422, `apply_edge` 매개변수 이름·안 쓰는 `filter_ratio`·상수 정리, `join_room`의 `session.close()`가 이벤트 루프에서 실행됨 → 스레드로 또는 `check_access` 안에서 닫기) → 8-5 성능은 측정 후 필요한 곳만(미리보기 12장, 다운로드 폰 규격, `get_base_color` 캐시, 초당 칠하기 처리량). Redis 고아 키는 12단계.
- 8-1 결과(2026-12-25, `pytest-cov==7.1.0`, `--cov=api --cov=image --cov=db --cov=schemas --cov-branch --cov-report=term-missing`): 전체 91%. 테스트할 곳: `projects.py` 109(로그인 토큰으로 참여 → 400, **다음에 사용자가 첫 테스트로 작성**), `pixel.py` 51(영역 20px 이하·1600px 초과), `convert.py` `PaletteError`·`LevelError`, `ws.py` 토큰 전에 끊김·`sync_all` 중 끊긴 연결·`save_all`의 `smembers` 실패, 진짜 `get_base_color`(항상 monkeypatch됨). 설계 문제: 로그인이 `make_token`을 안 쓰고 `jwt.encode`를 따로 불러 `"auth"` 분기가 죽은 코드, 모르는 `_type`이면 `payload` 없음(사용자가 결정). 둬도 됨: `pixel.py` `main()`, `color_seed.py`, `get_db`, 안 쓰는 `euclidean`(지울지 결정).
- 이해 확인(2026-12-25): `def` API와 `def` 의존성은 FastAPI가 자동으로 스레드풀에서 실행하므로, `run_in_threadpool`은 `async def` 안에서 일반 함수를 부를 때만 필요(현재 모두 처리됨). `async def`는 `await`가 필요할 때만 씀.

### 팔레트 선정 계획 (2026-12-10 결정, 배포 후로 미룸)

- 배경: 손으로 고른 64색은 입력 이미지의 탁한 색조(chroma 10~20)가 비어 무채색으로 뭉침(무채색 칸 41%, 원본 17%). Lab 거리(`distance(metric="lab")`, `quantize_img` 기본)로 바꾸고 탁한 색 24개(65~88)를 더하면 19%·평균 ΔE 12.8→8.5로 개선됐으나, 색이 늘어도 바지 선 같은 국소 대비는 합쳐질 수 있음(대비는 `apply_edge`가 담당, `img_test.py`는 아직 호출 안 함). 단일 이미지 측정이라 일반화 확인 필요.
- 방식: ① 균일 색(RGB 격자와 Lab 격자 둘 다 만들어 비교, Lab은 sRGB 범위 밖 걸러냄) + ② 샘플 이미지의 `generate_pixel` 격자 칸에서 Lab k-means(이미지당 같은 수의 칸, KNN 아님) + ③ 합치기(새 색이 기존 색과 ΔE 기준 미만이면 버림, 균일 색으로 표현이 안 되는 칸만 k-means하는 안도 가능).
- 현재 시드는 손으로 고른 **88색으로 확정(2026-12-10, 1~64 기존 + 65~88 탁한 색 추가)**. 배포 후 이 계획의 목표 총 색 개수는 64(균일 약 24 + 데이터 약 40은 실험 변수, 검정·흰색은 1·2번 고정)이며, 88색과의 비교도 기준선에 포함. 평가는 학습에 쓰지 않은 이미지로 평균 ΔE, 무채색 칸 비율, chroma 유지, 한 그림에서 쓰인 서로 다른 색 수를 기준선(손 64색·88색)과 비교.
- 순서: ① 균일 팔레트 생성기(RGB·Lab) → ② 평가 스크립트 → ③ 샘플 이미지 수집(사용자, 사진·일러스트 섞어 10장 이상, 저장소에 올리지 않음) → ④ k-means와 합치기·비교 → ⑤ 가장 좋은 팔레트로 시드 교체(`COLOR` 비우고 `color_seed.py` 재실행) (2026-12-10: 지금은 현재 색상셋으로 4단계 나머지를 먼저 진행하고 이 계획은 배포 후에 함).

## 작업 방식 (readme.md 지침, 반드시 준수)

개발자는 컴퓨터공학과 2학년이고 웹 개발 경험 없이 연습용으로 만들고 있습니다.
- 사용자가 요청하지 않은 코드는 임의로 작성하지 않습니다.
- 한 번 다룬 코드·명령어는 보여주지 않고 말로만 시킵니다.
- 이름 변경 같은 환경 설정은 사용자가 직접 합니다. 방법을 안내하고, 대신 할 때는 먼저 묻습니다.
- 새로운 기술이나 개념을 쓰기 전에 개념과 사용 이유를 먼저 설명합니다.
- 문제가 생기면 정답 대신 원인을 추론할 힌트를 먼저 줍니다.
- 구현은 작은 단계로 나눠 진행합니다.
- 각 단계가 끝나면 이해를 확인한 뒤 넘어갑니다. 확인 질문은 한 번에 **한 가지**만 합니다.

## 개발 로드맵 (순서대로, 요청받은 범위만)

백엔드 먼저. 항목별 체크리스트는 `readme.md`의 "개발 단계"가 기준입니다.

- 백엔드: 1 환경·구조 → 2 FastAPI·REST → 3 PostgreSQL·SQLAlchemy → 4 이미지 변환 → 5 프로젝트 관리 → 6 실시간 협업 → 7 저장·다운로드 → 8 백엔드 테스트
- 프론트엔드: 9 Next.js 환경·연동 → 10 UI
- 마무리: 11 통합 테스트 → 12 Docker·AWS 배포
