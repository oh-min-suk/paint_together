# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## 현재 상태

아직 초기 단계입니다. 소스 코드, 빌드/린트/테스트 설정이 없고 [readme.md](readme.md)와 빈 [test.py](test.py)만 있습니다. 빌드·테스트 명령은 코드가 생기면 추가하세요.

## 진행 기록 (1단계: 개발 환경 구축)

1단계를 4개의 작은 단계로 나눠 진행 중입니다.

1. 가상환경 활성화 확인 + `requirements.txt` — 완료. 가상환경은 `my_venv/`(venv, pip)이고 활성화는 `source my_venv/bin/activate`입니다. 설치된 패키지가 없어서 `requirements.txt`는 첫 패키지(FastAPI 등)를 설치할 때 `pip freeze`로 만들기로 했습니다.
2. Git/GitHub — 완료.
   - `git init`, 프로젝트 루트에 `.gitignore` 작성(toptal 템플릿 + `my_venv` 직접 추가). `.git/` 안에 잘못 만든 것은 루트로 옮겨 해결했습니다.
   - `my_venv/`를 커밋하면 안 되는 이유(용량, 경로 종속으로 이식 불가, 대신 `requirements.txt` 공유)를 사용자가 이해했습니다.
   - 첫 커밋(`a8f60ad`), 브랜치를 `master`에서 `main`으로 변경, GitHub 저장소(`https://github.com/oh-min-suk/stock_web`)를 `origin`으로 연결해 push 완료. 처음 push 실패는 원격 주소 오류였습니다.
   - 기본 흐름(`git add` → `git commit` → `git push`)을 사용자가 설명할 수 있습니다.
3. 디렉터리 구조 설계 — 아직 시작하지 않음.
4. 환경변수 관리(`.env`, 이미 `.gitignore`에 포함) — 아직 시작하지 않음.

다음 세션은 3단계(디렉터리 구조 설계)부터 이어가세요. 구조를 바로 제시하지 말고 개념을 먼저 설명한 뒤 사용자가 먼저 생각해 보게 합니다.

## 프로젝트 개요

주식 추세 분석 및 뉴스 정보 제공 사이트입니다. 계획된 기능은 다음과 같습니다.
- 주식 검색 (회사명 <-> 티커 자동 전환)
- ADX, +DI, -DI 기반 추세 분석
- 뉴스 크롤링
- TF-IDF 기반 중복 뉴스 수 계산
- 뉴스 독자 수·반응·시점 기반 이슈 정도 계산
- 뉴스 시점 전후 주가 추세 변화 분석

## 계획된 기술 스택

- Frontend: TypeScript 5.0, Next.js 14, Tailwind CSS
- Backend: Python, FastAPI, SQLAlchemy, Alembic (마이그레이션), Pydantic
- 분석: EWMA / GARCH / ADX, TF-IDF / BERT 임베딩·클러스터링
- 비동기 작업: Redis + Celery
- DB/Infra: PostgreSQL, Docker / Docker Compose, AWS (EC2, RDS, S3, CloudWatch), Nginx + HTTPS

## 작업 방식 (readme.md 지침, 반드시 준수)

개발자는 컴퓨터공학과 2학년이고 웹 개발 경험이 없는 상태에서 연습용으로 만들고 있습니다. 그래서 다음을 지켜야 합니다.
- 사용자가 요청하지 않은 코드는 임의로 작성하지 않습니다.
- 새로운 기술이나 개념을 쓰기 전에 개념과 사용 이유를 먼저 설명합니다.
- 문제가 생기면 정답을 바로 알려주지 말고, 원인을 추론할 수 있는 힌트를 먼저 줍니다.
- 구현은 작은 단계로 나눠 진행합니다.
- 각 단계가 끝나면 사용자가 이해했는지 확인한 뒤 다음 단계로 넘어갑니다.

## 개발 로드맵 (readme.md의 "개발 단계", 순서대로 진행)

1. 개발 환경·프로젝트 구조 구축 (Python 가상환경, Git/GitHub, 디렉터리 구조, 환경변수 관리)
2. FastAPI 및 REST API (라우터, Pydantic 검증, 예외 처리, API 문서)
3. PostgreSQL + SQLAlchemy (테이블 설계, CRUD, Alembic 마이그레이션)
4. 주가 데이터(OHLCV) 수집·저장 파이프라인과 조회 API
5. 뉴스 수집·저장 파이프라인 (정제, 기업별 매핑, 중복 처리)
6. 금융·뉴스 분석 모듈 통합 (기존 분석 코드를 모듈화, 뉴스 이벤트 전후 주가 반응 분석)
7. 종합 분석 API와 Redis/Celery 백그라운드 작업
8. Docker 및 AWS 배포

각 단계에서 요청받은 범위만 구현하고, 다음 단계로 넘어가기 전에 이해 여부를 확인합니다.
