from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column
from sqlalchemy import ForeignKey, String, true, false
from typing import Optional
from datetime import datetime

#하나를 두고, 모든 테이블이 상속받게 해야 메타데이터 모을 수 있음
class Base(DeclarativeBase):
    pass

class Color(Base):
    __tablename__ = 'COLOR'

    color_num: Mapped[int] = mapped_column(primary_key = True)
    color_code: Mapped[int] = mapped_column(nullable = False, unique = True)

class Arts(Base):
    __tablename__ = 'ARTS'
    
    art_id: Mapped[int] = mapped_column(primary_key = True)
    title: Mapped[str] = mapped_column(String(50), nullable = False, server_default = "no title")
    complete: Mapped[bool] = mapped_column(nullable = False, server_default = false())
    last_edit: Mapped[Optional[datetime]] = mapped_column(nullable = True)
    size_x: Mapped[int] = mapped_column(nullable = False)
    size_y: Mapped[int] = mapped_column(nullable = False)
    
class Participants(Base):
    __tablename__ = 'PARTICIPANTS'
    
    user_id: Mapped[str] = mapped_column(primary_key = True)
    hash_pw: Mapped[str] = mapped_column(nullable = False)
    nickname: Mapped[Optional[str]] = mapped_column(nullable = True) 
    
class ParticipantsArt(Base):
    __tablename__ = "PARTICIPANTS_ART"
    
    user_id: Mapped[str] = mapped_column(ForeignKey("PARTICIPANTS.user_id", ondelete="CASCADE"),primary_key = True)
    art_id: Mapped[int] = mapped_column(ForeignKey("ARTS.art_id", ondelete="CASCADE"), primary_key = True)
    
class ArtContent(Base):
    __tablename__ = "ART_CONTENT"
    
    art_id: Mapped[int] = mapped_column(ForeignKey("ARTS.art_id", ondelete="CASCADE"), primary_key = True)
    x: Mapped[int] = mapped_column(primary_key = True)
    y: Mapped[int] = mapped_column(primary_key = True)
    color_num: Mapped[int] = mapped_column(ForeignKey("COLOR.color_num"), nullable = False)
    cur_color_code: Mapped[Optional[int]] = mapped_column(nullable = True)