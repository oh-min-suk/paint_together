# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

이 파일은 웬만하면 200줄을 넘기지 않게 짧게 유지합니다.

## 프로젝트 개요

PAINT TOGETHER: 여러 사용자가 번호가 매겨진 픽셀아트를 함께 색칠하는 웹사이트. 상세는 `readme.md`.
- 업로드한 이미지를 색 번호가 표시된 픽셀아트로 변환
- 하나의 픽셀아트를 공유해 실시간으로 함께 칠하고 채팅
- 작업 저장·이어하기, 완성작을 배경화면 규격(스마트폰/PC)으로 다운로드

주식 분석 사이트에서 주제를 바꿨습니다(2026-12). 기존 개발 환경과 API 작업물은 최대한 활용합니다.

## 기술 스택

- Frontend: TypeScript 5.0, Next.js 14, Tailwind CSS
- Backend: Python, FastAPI, SQLAlchemy, Alembic, Pydantic, WebSocket
- DB/Infra: PostgreSQL, Docker / Docker Compose, AWS EC2, Nginx + HTTPS
- Redis·Celery는 새 계획에 없습니다. 이미지 저장소 방식은 아직 미정입니다.

## 현재 상태

3단계(PostgreSQL + SQLAlchemy) 완료, PR #3 병합(`6aca247`, 2026-12-05). 작품 메타데이터(`ARTS`) CRUD(`POST` 201, `GET`, `PATCH`, `DELETE` 204)와 테스트 9개, Model 5개, 마이그레이션(head `ae4d03b638ae`)이 있습니다. 다음은 4단계(이미지 변환)입니다. `readme.md` 3단계 체크리스트는 아직 갱신 전입니다. `frontend/`는 비어 있고, 린트 설정은 아직 없습니다. 테스트는 `backend/`에서 `python -m pytest`로 실행합니다.

실행: `source .venv/bin/activate` → `cd backend` → `uvicorn main:app --reload`. 반드시 `backend/`에서 실행합니다. 문서는 `http://127.0.0.1:8000/docs`.

DB: Homebrew `postgresql@17`, 데이터베이스 `paint_together`(테이블 5개), 테스트용 `paint_together_test`(`.env`의 `TEST_DATABASE_URL`). `alembic` 명령은 `backend/`에서 실행하며, DB 주소는 `migrations/env.py`가 `.env`에서 읽어 덮어씁니다. 배터리 때문에 `brew services start` 대신 필요할 때만 `run` / `stop`을 씁니다.

## 구조

- 최상위 `frontend/`, `backend/`, `requirements.txt`. 가상환경 `.venv/`는 커밋하지 않습니다.
- `backend/`의 모든 Python 폴더에 `__init__.py`.
  - 현재: `api`, `schemas`, `db`(`session.py`: `engine`, `SessionLocal`, `get_db`; `models.py`), `config`(`settings.py`: `.env`에서 `DATABASE_URL`, `TEST_DATABASE_URL` 로드), `tests`(`test_projects.py`: 테스트 9개, 테스트용 engine·세션 팩토리·`get_test_db`·`dependency_overrides` 등록, fixture `set_test_db`가 테스트마다 `create_all`/`drop_all`). 주식용 폴더(`analysis`, `web_crawling`, `workers`)는 삭제 완료.
  - 제안(미확정): 이미지 변환 코드는 `image/`를 새로 만들어 둡니다.
- 요청 흐름은 `api → schemas → 처리 로직 → db`, 각 층은 바로 아래 층만 압니다(순환 import 금지). 이미지 처리는 순수 계산으로 두고 `config`를 읽지 않습니다.
- 현재 코드: `main.py`(진입점) → `api/api.py`(`app`, `GET /`, 라우터 등록), `api/projects.py`(`POST /projects` 201, `GET`·`PATCH`·`DELETE /projects/{art_id}` 없으면 404), `schemas/project.py`(`ProjectCreate`, 응답 공용 `ArtResponse`, 수정 요청 `ArtPatch`).
- Git: 현재 `main`(4단계용 `feature/*` 브랜치는 아직 없음), 원격 `origin` = `https://github.com/oh-min-suk/paint_together`. 커밋·PR·병합은 사용자가 직접 합니다.
- 환경변수: 비밀은 `backend/.env`(gitignore됨), 변수 이름만 적은 `.env.example`은 올립니다. 루트로 합칠지는 12단계에서 논의합니다.

## ERD (확정, `PALETTE`는 삭제)

| 테이블 | 컬럼 |
|---|---|
| `PARTICIPANTS` | `USER_ID` VARCHAR PK, `HASH_PW` VARCHAR NOT NULL, `NICKNAME` VARCHAR NULL |
| `PARTICIPANTS_ART` | `(USER_ID, ART_ID)` 복합 PK, 각각 FK |
| `ARTS` | `ART_ID` INT PK, `TITLE` VARCHAR(50) NOT NULL, `COMPLETE` BOOL NOT NULL 기본 FALSE, `LAST_EDIT` DATETIME NULL, `WIDTH`·`HEIGHT` INT NOT NULL |
| `ART_CONTENT` | `(ART_ID, X, Y)` 복합 PK, `ART_ID` FK, `COLOR_NUM` INT NOT NULL FK→`COLOR`, `CUR_COLOR_CODE` INT NULL |
| `COLOR` | `COLOR_NUM` INT PK, `COLOR_CODE` INT NOT NULL UNIQUE |

- 테이블 이름은 DB에서도 대문자, 컬럼 이름은 소문자로 선언합니다. `ART`는 `ARTS`로 바꿨습니다.
- `PARTICIPANTS_ART`의 두 FK는 `ON DELETE CASCADE`입니다.
- `COLOR`는 모든 그림이 공유하는 전역 색상표입니다(처음에 채워 두는 데이터라는 전제). 변환 시 가장 가까운 색으로 맞춥니다.
- `CUR_COLOR_CODE`는 실제 색 값(NULL=미색칠). 커스텀 색은 접속 중에만 쓰고 DB에 저장하지 않습니다.
- 그림에서 쓰는 색 목록은 `ART_CONTENT`의 `COLOR_NUM`을 중복 제거해 `COLOR`와 조인합니다.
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

- 5단계: 탈퇴·나가기로 참여자가 0명이 된 그림은 애플리케이션 로직에서 같은 트랜잭션으로 삭제합니다. (`ART_CONTENT.art_id` FK의 `ON DELETE CASCADE`는 적용 완료.)

- `POST /projects` DB 저장과 응답(`ArtResponse`, `art_id` 포함) 완료, 테스트 수정(2026-12-05). 이해 확인: `Depends`에 함수 자체를 넘기는 이유, `try`/`finally`로 Session 닫기, `down_revision`, DB가 채우는 컬럼, 응답 변경 시 테스트가 실패하는 이유.

- 테스트 DB 분리(2026-12-05): `get_db`를 테스트에서만 교체, `create_all`로 테이블 생성. 이해 확인: 테스트용 engine이 필요한 이유, 등록 코드를 `api.py`에 두면 실제 서버도 테스트 DB를 쓰는 점, import되지 않는 파일은 실행되지 않음, `drop_all`로 정리.

- 조회 API 완료(2026-12-05): 커밋 `get 구현`(`6a484fd`). 이해 확인: fixture 기본 scope, `drop_all`은 테이블 자체를 삭제, 실패 경로를 테스트해야 하는 이유, `create_all`을 쓰는 테스트는 마이그레이션 오류를 못 잡는 점.
- `size_x`/`size_y`를 모델·DB·응답 모두 `width`/`height`로 통일(2026-12-05). 배포 후라면 마이그레이션을 지우지 않고 추가해야 한다고 설명했습니다.

- 수정 API 작성(2026-12-05): `title`·`complete`만 변경하는 `PATCH`. `last_edit`은 작품(색칠)을 수정한 시각이라 여기서는 갱신하지 않기로 결정. 이해 확인: PUT/PATCH 선택, `exclude_unset` 없이 저장하면 `title`이 `None`이 되는 문제. 요청 스키마와 `response_model`의 역할 구분은 어려워해 답을 알려줬습니다.

- 수정 API 테스트 완료(2026-12-05): 전체 7개 통과. 수정 후 재조회한 결과를 기대값 dict 전체와 비교합니다. 이해 확인: 응답만 보지 않고 다시 조회하는 이유(commit 누락).

- 삭제 API와 테스트 완료(2026-12-05): 전체 9개 통과. 이해 확인: 204 선택 이유, 삭제 예약 객체가 `get`으로 반환되는 이유(identity map은 알려 줌), 작품 2개로 테스트하는 이유. 조건 없는 `except`는 원인을 가리므로 제거했습니다.

### 4단계에서 다룰 개념 (2026-12-05 소개, 이해 확인 전)

1. 파일 업로드: `multipart/form-data`, `UploadFile` (`python-multipart` 필요)
2. 업로드 검증: 크기·형식 제한, 확장자·`Content-Type`을 믿지 않고 내용 확인
3. 이미지 표현과 Pillow: 픽셀, RGB/RGBA, 투명도, EXIF 회전
4. 크기 조정: 비율, 리샘플링 방식, `width`/`height` 8~128
5. 대표 색 추출(색 양자화)과 전역 `COLOR` 중 가장 가까운 색 매칭
6. `COLOR` 초기 데이터, `ART_CONTENT` 다량 저장과 트랜잭션
7. 번호 표시 이미지 생성, 순수 계산 모듈 분리와 테스트

미결정: 원본 이미지 저장 여부·방식, 전역 색상표 구성, 번호 표시를 서버·프론트 중 어디서 그릴지.

### 다음 세션

- 시작: `git status`로 브랜치·미커밋 변경 확인, PostgreSQL 켜기.
- 할 일: 4단계용 브랜치 생성(`CLAUDE.md` 미커밋 변경 포함), `readme.md` 3단계 체크리스트 갱신 → 업로드 API부터 시작.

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
