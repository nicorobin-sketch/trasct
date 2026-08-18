import datetime
from sqlalchemy import Column, Integer, String, Text, DateTime, ForeignKey
from sqlalchemy.orm import relationship
from .database import Base


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(200), nullable=False)
    email = Column(String(200), unique=True, nullable=False, index=True)
    password_hash = Column(String(300), nullable=False)
    is_admin = Column(Integer, default=0)  # 1 = admin (pode gerenciar usuarios)
    created_at = Column(DateTime, default=datetime.datetime.utcnow)

    hearings = relationship("Hearing", back_populates="created_by_user")


class Hearing(Base):
    __tablename__ = "hearings"

    id = Column(Integer, primary_key=True, index=True)
    title = Column(String(300), nullable=False)
    reference = Column(String(300), nullable=True)  # numero do processo / cliente (opcional)
    hearing_date = Column(String(20), nullable=True)  # data da audiencia, texto livre AAAA-MM-DD
    original_filename = Column(String(500), nullable=True)
    status = Column(String(30), default="processando")  # processando | concluida | erro
    error_message = Column(Text, nullable=True)
    transcript = Column(Text, nullable=True)
    duration_seconds = Column(Integer, nullable=True)
    created_by = Column(Integer, ForeignKey("users.id"), nullable=True)
    created_at = Column(DateTime, default=datetime.datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.datetime.utcnow, onupdate=datetime.datetime.utcnow)

    created_by_user = relationship("User", back_populates="hearings")
