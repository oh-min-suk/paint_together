# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

이 파일은 웬만하면 100줄을 넘기지 않게 짧게 유지합니다.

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

3단계(PostgreSQL + SQLAlchemy) 진행 중. `frontend/`는 비어 있고, 린트 설정은 아직 없습니다. 테스트는 `backend/`에서 `python -m pytest`로 실행합니다.

실행: `source .venv/bin/activate` → `cd backend` → `uvicorn main:app --reload`. 반드시 `backend/`에서 실행합니다. 문서는 `http://127.0.0.1:8000/docs`.

DB: Homebrew `postgresql@17`, 데이터베이스 `paint_together`(아직 테이블 없음). 배터리 때문에 `brew services start` 대신 필요할 때만 `run` / `stop`을 씁니다.

## 구조

- 최상위 `frontend/`, `backend/`, `requirements.txt`. 가상환경 `.venv/`는 커밋하지 않습니다.
- `backend/`의 모든 Python 폴더에 `__init__.py`.
  - 현재: `api`, `schemas`, `db`(아직 비어 있음), `config`(`settings.py`: `.env`에서 `DATABASE_URL` 로드), `tests`(`test_projects.py`, 3개). 주식용 폴더(`analysis`, `web_crawling`, `workers`)는 삭제 완료.
  - 제안(미확정): 이미지 변환 코드는 `image/`를 새로 만들어 둡니다.
- 요청 흐름은 `api → schemas → 처리 로직 → db`, 각 층은 바로 아래 층만 압니다(순환 import 금지). 이미지 처리는 순수 계산으로 두고 `config`를 읽지 않습니다.
- 현재 코드: `main.py`(진입점) → `api/api.py`(`app`, `GET /`, 라우터 등록), `api/images.py`(`GET /stocks/{ticker}`, 임시 `DB` 딕셔너리, 없으면 404 + `detail`), `schemas/image.py`(`StockResponse`), `api/projects.py`(`POST /projects`, 201), `schemas/project.py`(`ProjectCreate`).
  - `images.py`·`image.py`는 이름만 바꾼 주식 연습 코드입니다. 3단계 CRUD에서 같은 패턴으로 픽셀아트 프로젝트 API로 바꿉니다.
- Git: 브랜치 `main`, 원격 `origin` = `https://github.com/oh-min-suk/paint_together`. 커밋·PR·병합은 사용자가 직접 합니다.
- 환경변수: 비밀은 `backend/.env`(gitignore됨), 변수 이름만 적은 `.env.example`은 올립니다. 루트로 합칠지는 12단계에서 논의합니다.

## 진행 기록

- 1·2단계 백엔드 항목 완료(2026-12-04). 3단계는 DB 생성과 `config/settings.py`까지 했습니다.
- 이해 확인 완료: REST, 상태 코드(4xx/5xx), 경로·쿼리 매개변수, 타입 검증(422), `raise`/`return`, `response_model`, `sys.path`, `HTTPException`의 `detail`, `APIRouter`, DB 복합키.
- 이해 확인 완료(2026-12-04): 가상환경의 절대 경로, `.env`를 `config`에서 읽는 이유, 상대 경로는 실행 위치 기준, 브랜치의 역할, 데코레이터의 `status_code`와 함수 매개변수의 차이, 테스트가 실수를 잡는 방식.
- 브랜치 전략: GitHub Flow(`feature/*` → PR → `main`). PR #1(요청 검증), #2(테스트 환경) 병합 완료.
- 공통 에러 형태는 지금 불필요해 건너뛰었습니다. 사용자는 SQLD 보유라 DB 기초 설명은 짧게 합니다.

### 다음 세션

- 시작: `git status`로 브랜치 확인(`feature/database`를 아직 안 만들었으면 `git switch -c feature/database`). `CLAUDE.md` 수정은 미커밋 상태입니다.
- PostgreSQL 켜기: `brew services run postgresql@17`.
- 할 일: `db/`에 Engine·Session 작성(개념은 설명함, 코드는 사용자가 작성). `psycopg[binary]`, `sqlalchemy`는 설치 완료.
- 이후 순서: 사용자·프로젝트·픽셀 테이블 설계와 Model → CRUD로 주식 연습 코드 교체 → Alembic.

## 작업 방식 (readme.md 지침, 반드시 준수)

개발자는 컴퓨터공학과 2학년이고 웹 개발 경험 없이 연습용으로 만들고 있습니다.
- 사용자가 요청하지 않은 코드는 임의로 작성하지 않습니다.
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
