# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

이 파일은 웬만하면 100줄을 넘기지 않게 짧게 유지합니다.

## 현재 상태

1·2단계 완료, 다음은 3단계(PostgreSQL + SQLAlchemy). 린트/테스트 설정은 아직 없습니다.

실행: `source my_venv/bin/activate` → `cd backend` → `uvicorn main:app --reload`. 반드시 `backend/`에서 실행합니다. 문서는 `http://127.0.0.1:8000/docs`.

## 구조

- 최상위 `frontend/`, `backend/`, `requirements.txt`. 가상환경 `my_venv/`는 커밋하지 않습니다.
- `backend/`: `api`, `schemas`, `db`, `workers`, `config`, `analysis/{stock,news,integrate}`, `web_crawling/{news,stock}`. 모든 Python 폴더에 `__init__.py`.
  - 요청 흐름은 `api → schemas → analysis → db`, 각 층은 바로 아래 층만 압니다(순환 import 금지).
  - `analysis`, `web_crawling`은 `api`와 `workers`가 함께 쓰므로 `workers` 밖에 둡니다.
  - `config`는 `db`, `web_crawling`, `workers`, `api`가 읽고, `analysis`는 순수 계산이라 읽지 않습니다.
- 현재 코드: `main.py`(진입점) → `api/api.py`(`app`, `GET /`, 라우터 등록), `api/stocks.py`(`APIRouter`, `GET /stocks/{ticker}`, 임시 `DB` 딕셔너리, 없으면 404 + `detail`), `schemas/stock.py`(`StockResponse`).
- Git: 브랜치 `main`, 원격 `origin` = `https://github.com/oh-min-suk/stock_web`. 커밋은 사용자가 직접 합니다.
- 환경변수: 비밀은 `backend/.env`(gitignore됨), 변수 이름만 적은 `.env.example`은 올립니다. 루트로 합칠지는 8단계에서 논의합니다.

## 진행 기록

- 2단계에서 이해 확인: REST, 상태 코드(4xx/5xx), 경로·쿼리 매개변수, 타입 검증(422), `raise`/`return`, `response_model`, `sys.path`, `HTTPException`의 `detail`, `APIRouter`. 공통 에러 형태는 지금 불필요해 건너뛰었습니다.

### 다음 세션

- `git status` 확인(`requirements.txt` 커밋 여부 포함) 후 3단계를 개념 설명부터 시작합니다.
- 3단계에서 `backend/.env`, `.env.example`을 만들고 `git check-ignore -v .env.example`이 출력 없음인지 확인합니다.
- 임시 `DB` 딕셔너리는 `db`/`analysis` 층으로 나눕니다.
- `api/api.py`에 안 쓰는 `HTTPException` import가 남아 있습니다.

## 프로젝트 개요

주식 추세 분석 및 뉴스 정보 제공 사이트. 계획 기능:
- 주식 검색(회사명 <-> 티커 자동 전환)
- ADX, +DI, -DI 기반 추세 분석
- 뉴스 크롤링, TF-IDF 기반 중복 뉴스 수 계산
- 뉴스 독자 수·반응·시점 기반 이슈 정도 계산
- 뉴스 시점 전후 주가 추세 변화 분석

## 계획된 기술 스택

- Frontend: TypeScript 5.0, Next.js 14, Tailwind CSS
- Backend: Python, FastAPI, SQLAlchemy, Alembic, Pydantic
- 분석: EWMA / GARCH / ADX, TF-IDF / BERT 임베딩·클러스터링
- 비동기 작업: Redis + Celery
- DB/Infra: PostgreSQL, Docker / Docker Compose, AWS(EC2, RDS, S3, CloudWatch), Nginx + HTTPS

## 작업 방식 (readme.md 지침, 반드시 준수)

개발자는 컴퓨터공학과 2학년이고 웹 개발 경험 없이 연습용으로 만들고 있습니다.
- 사용자가 요청하지 않은 코드는 임의로 작성하지 않습니다.
- 새로운 기술이나 개념을 쓰기 전에 개념과 사용 이유를 먼저 설명합니다.
- 문제가 생기면 정답 대신 원인을 추론할 힌트를 먼저 줍니다.
- 구현은 작은 단계로 나눠 진행합니다.
- 각 단계가 끝나면 이해를 확인한 뒤 넘어갑니다. 확인 질문은 한 번에 **한 가지**만 합니다.

## 개발 로드맵 (순서대로, 요청받은 범위만)

1. 개발 환경·프로젝트 구조 구축 ✅
2. FastAPI 및 REST API ✅
3. PostgreSQL + SQLAlchemy (테이블 설계, CRUD, Alembic 마이그레이션)
4. 주가 데이터(OHLCV) 수집·저장 파이프라인과 조회 API
5. 뉴스 수집·저장 파이프라인(정제, 기업별 매핑, 중복 처리)
6. 금융·뉴스 분석 모듈 통합(기존 분석 코드 모듈화, 뉴스 전후 주가 반응 분석)
7. 종합 분석 API와 Redis/Celery 백그라운드 작업
8. Docker 및 AWS 배포
