from pathlib import Path
from dotenv import load_dotenv
import os

#backend/.env 파일 로드
backend_env = Path(__file__).resolve().parent.parent/".env"
loaded_env = load_dotenv(backend_env)

#로드 이후에 다음과 같이 활용 가능
DATABASE_URL = os.getenv("DATABASE_URL")
TEST_DATABASE_URL = os.getenv("TEST_DATABASE_URL")
JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY")
REDIS_URL = os.getenv("REDIS_URL")
TEST_REDIS_URL = os.getenv("TEST_REDIS_URL")