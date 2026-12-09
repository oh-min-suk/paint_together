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
- Redis는 6단계에서 최신 그림 보관용으로 씁니다(2026-12-09 결정). Celery는 계획에 없습니다. 원본·완성 PNG 저장소 방식은 아직 미정입니다.

## 현재 상태

3단계 완료(PR #3 병합 `6aca247`). 4단계(이미지 변환) 진행 중: 업로드 API·검증, 전처리·자르기·픽셀 변환·윤곽까지 완료, 다음은 팔레트 매칭입니다. 테스트는 `test_projects.py` 9개(PostgreSQL 필요)와 `test_images.py` 2개(DB 불필요)이며 `backend/`에서 `python -m pytest`로 실행합니다. `frontend/`는 비어 있고, 린트 설정은 아직 없습니다.

실행: `source .venv/bin/activate` → `cd backend` → `uvicorn main:app --reload`. 반드시 `backend/`에서 실행합니다. 문서는 `http://127.0.0.1:8000/docs`.

DB: Homebrew `postgresql@17`, 데이터베이스 `paint_together`(테이블 5개), 테스트용 `paint_together_test`(`.env`의 `TEST_DATABASE_URL`). `alembic` 명령은 `backend/`에서 실행하며, DB 주소는 `migrations/env.py`가 `.env`에서 읽어 덮어씁니다. 배터리 때문에 `brew services start` 대신 필요할 때만 `run` / `stop`을 씁니다.

## 구조

- 최상위 `frontend/`, `backend/`, `requirements.txt`. 가상환경 `.venv/`는 커밋하지 않습니다.
- `backend/`의 모든 Python 폴더에 `__init__.py`.
  - 현재: `api`, `schemas`, `db`(`session.py`: `engine`, `SessionLocal`, `get_db`; `models.py`), `config`(`settings.py`: `.env`에서 `DATABASE_URL`, `TEST_DATABASE_URL` 로드), `tests`(`test_images.py`: `make_image`, 성공·실패 테스트; `test_projects.py`: 테스트 9개, 테스트용 engine·세션 팩토리·`get_test_db`·`dependency_overrides` 등록, fixture `set_test_db`가 테스트마다 `create_all`/`drop_all`). 주식용 폴더(`analysis`, `web_crawling`, `workers`)는 삭제 완료.
  - 확정(2026-12-06): 이미지 변환 코드는 `image/`에 둡니다(순수 계산, `config`·`db` 모르게). 폴더와 `__init__.py`는 사용자가 직접 만듭니다.
- 요청 흐름은 `api → schemas → 처리 로직 → db`, 각 층은 바로 아래 층만 압니다(순환 import 금지). 이미지 처리는 순수 계산으로 두고 `config`를 읽지 않습니다.
- 현재 코드: `main.py`(진입점) → `api/api.py`(`app`, `GET /`, 라우터 등록), `api/projects.py`(`POST /projects` 201, `GET`·`PATCH`·`DELETE /projects/{art_id}` 없으면 404), `api/image.py`(`POST /image`: 10MB·5000×5000 초과와 압축 폭탄 413, 이미지 아님·PNG/JPEG 외 422, 파일 1개만, 응답 `filename`·`content_type`(실제 판별 형식)·`size`, 응답 스키마 없음), `schemas/project.py`(`ProjectCreate`, `ArtResponse`, `ArtPatch`).
- Git: 작업 브랜치 `feature/image`(마지막 커밋 `c5ae75c`(2026-12-08), `main`에 미병합), 원격 `origin` = `https://github.com/oh-min-suk/paint_together`. 커밋·PR·병합은 사용자가 직접 합니다.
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
- 팔레트는 `ANSWER`의 중복을 제거해 구합니다. 커스텀 색은 `COLOR` 중 팔레트에 없는 색이며 똑같이 `PAINTED`에 저장합니다.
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

### 4단계에서 다룰 개념

1~3 일부 완료: 업로드(`UploadFile`), 내용 기반 검증, Pillow `Image.open`(헤더만 읽음).
남음: 투명도·EXIF 회전, 영역 선택 후 자르기, 고정 window median 줄이기, 색 양자화와 `COLOR` 최근접 색 매칭, `COLOR` 초기 데이터와 `ART_CONTENT` 다량 저장(트랜잭션), 번호 이미지 생성.
미결정: 원본 이미지 저장 여부·방식, 전역 색상표 구성, 번호 표시를 서버·프론트 중 어디서 그릴지, 변환 코드 폴더(`image/` 제안).

- 4-1~4-4 진행(2026-12-06). 이해 확인: 이름만 믿으면 안 되는 이유, `Content-Type`은 브라우저가 확장자로 정함, 422 선택 이유, 값싼 용량 검사를 먼저 하는 이유, `except`의 이름은 예외가 날 때 평가됨. `bytes`와 파일 객체의 차이, "이미지를 연다"의 의미는 설명해 줬습니다.
- 사용자 결정: 정확히 크기 제한값인 경우의 테스트와 `detail` 메시지 확인은 생략합니다(두 422 메시지는 서로 다름).

### 다음 세션

- 시작: `git status`로 브랜치·미커밋 변경(`CLAUDE.md`) 확인. 전체 테스트가 필요하면 PostgreSQL 켜기.
- 진행(2026-12-06): `image/pixel.py`에 `image_preprocessing`(EXIF 회전·흰 배경 합성·RGB)과 `crop_image`(영역 검증·자르기, `WINDOW_SIZE`=20 임시값·`PIXEL_LIMIT`=200), `image/exception.py`에 `ImageAreaError(ValueError)` 작성, 임시 이미지로 동작 확인 완료. 이해 확인: 전처리 함수가 입력 이미지를 바꾸지 않는 이유, 층별 검증 분담(형태는 schemas, 값 범위는 image), 오류 클래스 정의. 남음: `api`에서 `ImageAreaError`를 422로 변환·좌표를 form 필드로 받기(api 연결 단계), median 줄이기, Canny, 팔레트 매칭.
- 진행(2026-12-06): `generate_pixel`(블록 반복 + `np.median`, 끝 칸은 슬라이싱이 자동 처리, 결과 `(y, x, 3)` `uint8`)과 `detect_edge`(OpenCV 흑백 변환 + Canny, 복사본에 윤곽 칸을 검정으로) 완료·동작 확인. numpy·opencv-python은 `requirements.txt`에 추가됨. 임시 `main()`(`python -m image.pixel`, `backend/`에서 실행)으로 실제 이미지를 확인했으며 `backend/`의 `test_img.png`·`test2.png`는 커밋 전에 지울 것. 이해 확인: 이미지 배열 모양과 `img.size` 순서 차이, 행 우선 순회, 흑백 변환에 가중 평균을 쓰는 이유, 입력 배열을 바꾸지 않는 복사, `__name__`은 알려 줌. 임계값 100/200은 윤곽이 너무 많아 사용자가 조정할 예정(높은 값을 올리면 줄고, 낮은 값을 내리면 늘어남).
- 결정(2026-12-06): 윤곽 자동 결과가 어색한 경우가 많아, 미리보기에서 **윤곽 강도를 단계(0~4 예정, 0=윤곽 없음)로 이미지 전체에 하나** 고르게 함(칸마다 고치는 기능 없음, 확정 후 변경 없음). 단계→임계값 쌍 표는 `pixel.py` 상수로 두고, 요청에는 단계 번호만 받으며 범위 밖이면 `image/`의 오류 클래스로 422. 미리보기 응답은 윤곽 없는 격자와 단계별 윤곽 결과를 한 번에 담는 안을 권했으나 미확정. DB는 변경 없음(윤곽 칸은 `COLOR_NUM`=검정 번호로 저장). 확정 요청은 이미지+영역+단계 번호를 다시 받아 서버가 변환을 다시 함(방법 X, 서버 계산값을 믿기 위해). `detect_edge`는 임계값 두 개를 매개변수로 받도록 수정 완료(기본값은 `THRESHOLD1`·`THRESHOLD2`).
- 결정(2026-12-06): 격자 세밀도(window)도 사용자가 고름. `WINDOW_SIZE` 상수는 삭제하고 `pixel.py`의 `WINDOW_LEVELS`(단계 0~3 → 10·15·20·25, 클수록 거침)만 남겼으며 `crop_image(img, area, window_size)`·`generate_pixel(img, window_size)`가 매개변수로 받음. `EDGE_LEVELS`는 0~4(0=`None`=윤곽 없음)이며 표 값은 임시이고 사용자가 실제 이미지로 조정함. 임시 `main()`이 모든 조합을 저장해 확인함(동작 완료). 단계 번호 범위 검증(오류 클래스)과 `restore_size`(칸 확대 PNG, 확인용)는 미정리. 이해 확인: 한 변수에 다른 타입을 덮어쓰면 반복 둘째 바퀴에서 깨지는 이유는 답을 알려 줌.
- 2026-12-06 휴식 전 정리: 윤곽 강도·window 단계를 사용자가 고르게 하는 것은 `api` 연결 단계에서 구현(요청에 단계 번호를 받아 표로 변환). 지금은 `pixel.py`에 표와 매개변수까지만 있음. 팔레트 매칭 개념(가장 가까운 색, 유클리드 거리, 매칭 함수는 색 목록을 인자로 받아 `image/`가 DB를 모르게 함)은 설명 완료, `COLOR` 색 개수는 2026-12-09에 64색 시드로 결정(32색에서 변경, 손으로 고른 색). 미커밋 변경: `pixel.py`, `CLAUDE.md`(커밋은 사용자가 직접).
- 다음에 이어서: 단계 번호 검증, 팔레트 매칭(`COLOR` 전역 색상표 구성은 사람이 고른 색 위주로, 검정·흰색 고정 번호 포함), `api` 연결. `readme.md` 4단계의 전처리·크기 조정 항목은 median까지 끝났으니 체크.
- 할 일: 변환 파이프라인 구현(아래 결정 참고). 입력 최소 50px 검증은 나중으로 미룸(상태 코드는 422로 확정). window 값은 구현 후 결과를 보고 사용자가 결정(변수 한 곳에 두고, 영역 상한 = window×200).
- 결정(2026-12-06): 변환 흐름 = 사용자가 원본 위에서 영역 선택(비율·최대 크기 고정, 프론트 미리보기) → 이미지+영역 좌표를 서버에 전송 → 서버가 좌표 재검증(범위·비율·최대 크기) → EXIF 회전·투명 처리(영역 자르기보다 먼저) → 영역 자르기 → 고정 window median 줄이기(numpy) → 줄인 이미지에 Canny(OpenCV 또는 scikit-image, requirements 추가) → 팔레트 최근접 매칭 → 영역만 `ART_CONTENT`에 저장. 서버는 중간 결과를 저장하지 않음.
- 이전 결정 폐기: "긴 변 200칸 + 작은 이미지 확대"는 window 고정으로 대체됨(격자 크기 = 영역 크기 ÷ window). 격자 상한은 200칸 유지 예정이며 영역 최대 크기는 가로·세로 각각 window×200(격자 최대 200×200). 비율은 사용자 자유이고 스마트폰·PC 비율은 프론트가 추천하는 프리셋일 뿐이라 서버는 비율을 검증하지 않음(범위·크기 상한·최소 크기만). 비율이 배경화면 규격과 다를 때의 처리는 7단계에서 결정. 영역 크기는 사용자 지정대로 유지하고, window의 배수가 아니면 격자 칸 수는 올림이며 끝 칸은 남은 픽셀만으로 median을 구함(`reshape` 한 번으로는 못 나눔).
- 결정(2026-12-06): 영역 검증 실패는 `image/`에서 직접 정의한 오류 클래스(`ValueError` 상속)를 던지고, `api`가 그 클래스만 잡아 422로 변환합니다(`image/`는 HTTP를 모름, 다른 `ValueError`는 500으로 드러나게 함). window 값이 정해지면 입력 최소 50px도 재검토.
- 업로드 이미지는 가로·세로 모두 최소 50픽셀(미만이면 거부, 검증 코드는 사용자가 `image.py`에 직접 추가 예정). 윤곽 칸은 검정 고정색, 투명 픽셀은 흰색(반투명은 흰 배경 위에 합성). `COLOR` 초기 데이터에 검정·흰색을 고정 번호로 반드시 포함.
- (칸당 1행 유지 결정은 2026-12-09에 폐기, "ERD" 절 참고.) 원본·완성 PNG의 외부 저장소는 7단계에서 재검토. 출력 해상도(1080×1920 등)는 격자를 키워 그리며 격자 크기와 별개.
- 결정(2026-12-08, 위의 윤곽·window·영역 상한 내용보다 우선): 윤곽은 **원본에서** 찾고(블러 σ=3 + Canny, R·G·B·흑백 각각) `filter_edge`로 칸별 비율을 본 뒤 `add_edge`로 검정 칠. `EDGE_LEVELS` 0~3(`None`, (100,200), (70,150), (70,90)), `WINDOW_LEVELS` 0~2(10·15·20)로 최종 확정, 더 변경·튜닝하지 않음. 영역 상한은 window와 무관하게 1600px. `apply_edge`(격자, 원본 배열, window, 임계값)로 합치기 로직 이동·동작 확인 완료. 남음: 팔레트 매칭, `apply_edge`의 매개변수 이름(`original_img`가 격자)과 안 쓰는 `filter_ratio`, 안 쓰는 상수 정리, 격자 최대 160칸과 schema 8~128 불일치.
- 2026-12-09: `ArtContent` 모델 수정과 마이그레이션(`a50ea8564222`) 완료, upgrade/downgrade 왕복 확인, 테스트 11개 통과. 이해 확인: `Mapped[]`에는 파이썬 타입(`bytes`)을 쓰고 `LargeBinary`는 SQLAlchemy 타입인 점, 컬럼 삭제 시 PK가 함께 사라져 다시 만들어야 하는 점, `drop_constraint`의 `type_`은 `'primary'`. `COLOR_CODE`는 정수 `0xRRGGBB`로 확정(G는 `(code>>8)&0xFF`), `COLOR` 64색 시드(1=검정, 2=흰색 고정) 결정. 시드는 마이그레이션이 아닌 중복 삽입 방지 시드 스크립트로 `db/`에 둠(테스트 DB는 `create_all`이라 마이그레이션 데이터가 없음). 시드 스크립트 `db/color_seed.py`(`python -m db.color_seed`, `backend/`에서 실행) 작성·실행 완료: 개발 DB `COLOR` 64행, 재실행해도 중복 없음(2026-12-09). 이해 확인: `finally`는 `try`에 들어간 뒤에만 실행되므로 자원은 획득 직후에 `try`를 시작함, 제약은 중복을 건너뛰지 않고 오류를 던짐. 다음 시작: 팔레트 매칭(`image/`, 색 목록을 인자로 받음) → `api` 연결.
- 2026-12-09 휴식 전 정리: **다음 세션은 아래 설명부터 다시 해 줄 것.** 팔레트 매칭 = 격자 `(y,x,3)` `uint8`의 칸마다 가장 가까운 팔레트 색의 번호를 담은 `(y,x)` 배열 생성(`ANSWER`의 재료). 색 목록은 인자로 받음(`api`가 `{번호: 정수 코드}`를 번호 배열·RGB 배열로 풀어 전달). 새 개념 numpy 브로드캐스팅(격자 `(H,W,1,3)` − 팔레트 `(64,3)` → `(H,W,64,3)` → 제곱합 → `argmin` → 위치로 번호 조회). `uint8` 뺄셈 오버플로 주의(더 큰 정수형으로 변환 후 계산). 지금은 RGB 유클리드 거리, 거리 계산은 작은 함수로 분리(나중에 Lab 교체). 구현 순서: ① 정수 코드→RGB 배열 변환 함수(`>>`·`& 0xFF`) ② 매칭 함수 ③ 임시 `main()`으로 실제 이미지 확인. 확인 질문 대기: `uint8` 5에서 10을 빼면 얼마이고 거리 계산에서 왜 문제인가. 미커밋 변경: `CLAUDE.md`, `db/models.py`, 마이그레이션 `a50ea8564222`, `db/color_seed.py`(커밋은 사용자가 직접).


### 팔레트 선정 계획 (2026-12-10 결정, 배포 후로 미룸)

- 배경: 손으로 고른 64색은 입력 이미지의 탁한 색조(chroma 10~20)가 비어 무채색으로 뭉침(무채색 칸 41%, 원본 17%). Lab 거리(`distance(metric="lab")`, `quantize_img` 기본)로 바꾸고 탁한 색 24개(65~88)를 더하면 19%·평균 ΔE 12.8→8.5로 개선됐으나, 색이 늘어도 바지 선 같은 국소 대비는 합쳐질 수 있음(대비는 `apply_edge`가 담당, `img_test.py`는 아직 호출 안 함). 단일 이미지 측정이라 일반화 확인 필요.
- 방식: ① 균일 색(RGB 격자와 Lab 격자 둘 다 만들어 비교, Lab은 sRGB 범위 밖 걸러냄) + ② 샘플 이미지의 `generate_pixel` 격자 칸에서 Lab k-means(이미지당 같은 수의 칸, KNN 아님) + ③ 합치기(새 색이 기존 색과 ΔE 기준 미만이면 버림, 균일 색으로 표현이 안 되는 칸만 k-means하는 안도 가능).
- 현재 시드는 손으로 고른 **88색으로 확정(2026-12-10, 1~64 기존 + 65~88 탁한 색 추가)**. 배포 후 이 계획의 목표 총 색 개수는 64(균일 약 24 + 데이터 약 40은 실험 변수, 검정·흰색은 1·2번 고정)이며, 88색과의 비교도 기준선에 포함. 평가는 학습에 쓰지 않은 이미지로 평균 ΔE, 무채색 칸 비율, chroma 유지, 한 그림에서 쓰인 서로 다른 색 수를 기준선(손 64색·88색)과 비교.
- 순서: ① 균일 팔레트 생성기(RGB·Lab) → ② 평가 스크립트 → ③ 샘플 이미지 수집(사용자, 사진·일러스트 섞어 10장 이상, 저장소에 올리지 않음) → ④ k-means와 합치기·비교 → ⑤ 가장 좋은 팔레트로 시드 교체(`COLOR` 비우고 `color_seed.py` 재실행) (2026-12-10: 지금은 현재 색상셋으로 4단계 나머지를 먼저 진행하고 이 계획은 배포 후에 함).
- 현재 작업본(미커밋): `image/quantize_color.py`(`get_rgb`, `distance`, `quantize_img`, `restore_color`), `image/img_test.py`(`make_uniform_palette`, 임시 확인용), `color_seed.py` 65~88 추가 시도, `test_images.py` 팔레트 매칭 테스트. `img_test.py`·`test*.png`는 커밋 전에 지울 것.

- 2026-12-10 휴식 전 정리: 팔레트 매칭 완료(`image/quantize_color.py`: `get_rgb`, `distance`(euclidean·lab), `quantize_img`(기본 lab, 번호 `uint8` 반환), `restore_color`), `test_images.py` 8개 통과(`test_projects.py`는 PostgreSQL 필요). 이해 확인: `uint8` 언더플로(5-10=251, 거리 계산이 틀어짐, 계산 전 `int32` 변환), 브로드캐스팅 축 맞추기, 위치≠색 번호(`color_num[위치]`로 조회), Lab은 `float32`·0~1 입력과 `(H,W,3)` 모양 필요, 변환한 배열을 버리고 원본을 쓰면 색이 틀어짐. 색상셋 **88색 확정**(코드 `color_seed.py`에 있음, **개발 DB `COLOR`에 24개 추가 실행·`count`=88 확인은 사용자 몫이며 미확인**). 다음 시작: ① 윤곽 합치기(A안 권장: 매칭 전에 윤곽 칸 RGB를 검정으로 칠함, 검정이 팔레트 1번에 있는지 파이프라인에서 검사). **확인 질문 대기: 팔레트에 검정이 없으면 윤곽 칸은 어떻게 되나** ② 변환 파이프라인 함수(`(번호 배열, width, height)` 반환) ③ `api` 연결(form 필드, 오류 422 변환, `COLOR`를 DB에서 읽어 전달, `ARTS`·`ART_CONTENT` 한 트랜잭션 저장) ④ 정리(`img_test.py`·`test*.png` 삭제, `apply_edge` 매개변수 이름·안 쓰는 `filter_ratio`, 격자 최대 크기와 schema 불일치).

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
