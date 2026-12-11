from config.settings import DATABASE_URL
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

#engine 생성(커넥션 풀)
engine = create_engine(DATABASE_URL)

#sessionmaker를 사용해 세션 팩토리 생성
SessionLocal = sessionmaker(bind=engine)

def get_db():
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()
        
