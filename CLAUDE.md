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

3단계(PostgreSQL + SQLAlchemy) 진행 중. `frontend/`는 비어 있고, 린트/테스트 설정은 아직 없습니다.

실행: `source my_venv/bin/activate` → `cd backend` → `uvicorn main:app --reload`. 반드시 `backend/`에서 실행합니다. 문서는 `http://127.0.0.1:8000/docs`.

DB: Homebrew `postgresql@17`, 데이터베이스 `paint_together`(아직 테이블 없음). 배터리 때문에 `brew services start` 대신 필요할 때만 `run` / `stop`을 씁니다.

## 구조

- 최상위 `frontend/`, `backend/`, `requirements.txt`. 가상환경 `my_venv/`는 커밋하지 않습니다.
- `backend/`의 모든 Python 폴더에 `__init__.py`.
  - 그대로 사용: `api`, `schemas`, `db`, `config`.
  - 주식용이라 정리 대상(아직 변경 안 함): `analysis/{stock,news,integrate}`, `web_crawling/{news,stock}`, `workers`.
  - 제안(미확정): 이미지 변환 코드는 `analysis` 자리에 `image/`를 만들어 둡니다.
- 요청 흐름은 `api → schemas → 처리 로직 → db`, 각 층은 바로 아래 층만 압니다(순환 import 금지). 이미지 처리는 순수 계산으로 두고 `config`를 읽지 않습니다.
- 현재 코드: `main.py`(진입점) → `api/api.py`(`app`, `GET /`, 라우터 등록), `api/stocks.py`(`APIRouter`, `GET /stocks/{ticker}`, 임시 `DB` 딕셔너리, 없으면 404 + `detail`), `schemas/stock.py`(`StockResponse`).
  - `stocks.py`·`stock.py`는 연습 코드입니다. 3단계 CRUD에서 같은 패턴으로 픽셀아트 프로젝트 API로 바꿉니다.
- Git: 브랜치 `main`, 원격 `origin` = `https://github.com/oh-min-suk/stock_web`(`PAINT_TOGETHER`로 이름 변경 예정, 바꾼 뒤 `git remote set-url` 필요). 커밋은 사용자가 직접 합니다.
- 환경변수: 비밀은 `backend/.env`(gitignore됨), 변수 이름만 적은 `.env.example`은 올립니다. 루트로 합칠지는 10단계에서 논의합니다.

## 진행 기록

- 2단계에서 이해 확인: REST, 상태 코드(4xx/5xx), 경로·쿼리 매개변수, 타입 검증(422), `raise`/`return`, `response_model`, `sys.path`, `HTTPException`의 `detail`, `APIRouter`. 공통 에러 형태는 지금 불필요해 건너뛰었습니다.
- 3단계 완료분: DB 개념(복합키 이해 확인), PostgreSQL 설치, DB 생성, `backend/.env`·`.env.example`(`DATABASE_URL`)과 gitignore 확인, `api.py`의 안 쓰는 import 제거.
- 사용자는 SQLD 보유라 DB 기초 설명은 짧게 합니다.

### 새 readme에서 추가되어 남은 항목

- 1단계: 브랜치 전략, Next.js 개발 환경
- 2단계: Next.js ↔ FastAPI 통신 연동
- 제안(미확정): 3단계를 먼저 마치고, 4단계 전에 위 항목을 처리합니다.

### 다음 세션

- SQLAlchemy 개념(Engine, Session, Model)은 설명했습니다. 남은 확인 질문: "`.env`를 읽는 코드를 `db`가 아니라 `config`에 두는 이유는?"
- 그다음 venv에서 `pip install sqlalchemy "psycopg[binary]" python-dotenv` → `pip freeze > requirements.txt` (아직 미설치).
- 이후 순서: `config`에서 `.env` 읽기 → `db`에서 Engine·Session → 사용자·프로젝트·픽셀 테이블 설계와 Model → CRUD로 임시 `DB` 딕셔너리 교체 → Alembic.
- 시작할 때 `git status`로 `readme.md`, `CLAUDE.md`, `api.py`, `.env.example` 커밋 여부를 확인합니다.

## 작업 방식 (readme.md 지침, 반드시 준수)

개발자는 컴퓨터공학과 2학년이고 웹 개발 경험 없이 연습용으로 만들고 있습니다.
- 사용자가 요청하지 않은 코드는 임의로 작성하지 않습니다.
- 새로운 기술이나 개념을 쓰기 전에 개념과 사용 이유를 먼저 설명합니다.
- 문제가 생기면 정답 대신 원인을 추론할 힌트를 먼저 줍니다.
- 구현은 작은 단계로 나눠 진행합니다.
- 각 단계가 끝나면 이해를 확인한 뒤 넘어갑니다. 확인 질문은 한 번에 **한 가지**만 합니다.

## 개발 로드맵 (순서대로, 요청받은 범위만)

1. 개발 환경·프로젝트 구조 구축 (추가 항목 남음)
2. FastAPI 및 REST API (추가 항목 남음)
3. PostgreSQL + SQLAlchemy (사용자·프로젝트·픽셀아트 모델, CRUD, 관계·무결성, Alembic)
4. 이미지 업로드·픽셀아트 변환 (검증, 전처리, 대표 색 추출, 번호·팔레트 생성)
5. 픽셀아트 프로젝트 관리 (생성·조회·참여·공유·삭제, 픽셀 상태, 진행 저장·이어하기)
6. Frontend·픽셀아트 UI (업로드, 확대·축소, 팔레트, 색칠, 진행률)
7. 실시간 협업 (WebSocket, 세션·입퇴장, 색칠 동기화, 충돌 처리, 채팅)
8. 작품 저장·다운로드 (자동 저장, 복원, 렌더링, 배경화면 규격, PNG)
9. 테스트·안정성 개선 (API·변환·동기화·동시 접속·복원 테스트, 성능)
10. Docker·AWS 배포 (Compose, EC2, 이미지 저장소, Nginx + HTTPS, WebSocket 설정, 로그·모니터링)
