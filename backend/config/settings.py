from pathlib import Path
from dotenv import load_dotenv
import os

#backend/.env 파일 로드
backend_env = Path(__file__).resolve().parent.parent/".env"
loaded_env = load_dotenv(backend_env)

#로드 이후에 다음과 같이 활용 가능
APP_ENV = os.getenv("APP_ENV")
JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY")
TEST_DATABASE_URL = os.getenv("TEST_DATABASE_URL")
TEST_REDIS_URL = os.getenv("TEST_REDIS_URL")

if(APP_ENV == "dev"):
    DATABASE_URL = os.getenv("DATABASE_URL")
    REDIS_URL = os.getenv("REDIS_URL")
elif(APP_ENV == "test"):
    DATABASE_URL = TEST_DATABASE_URL
    REDIS_URL = TEST_REDIS_URL
else:
    raise ValueError("APP_ENV는 dev 또는 test만 가능")

