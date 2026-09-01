from datetime import datetime
import uuid
from sqlalchemy import Column, String, Boolean, DateTime, ForeignKey, Text, JSON
from sqlalchemy.orm import declarative_base, relationship
from sqlalchemy.dialects.postgresql import UUID

Base = declarative_base()

class User(Base):
    __tablename__ = "users"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    email = Column(String, unique=True, index=True, nullable=False)
    hashed_password = Column(String, nullable=False)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    
    documents = relationship("Document", back_populates="owner")
    chats = relationship("ChatHistory", back_populates="user")

class Document(Base):
    __tablename__ = "documents"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    filename = Column(String, nullable=False)
    modality = Column(String(20), nullable=True, default="pdf") # e.g. 'pdf', 'audio', 'video'
    status = Column(String, default="uploaded") # e.g. uploaded, processing, ready, partial, failed
    error_details = Column(Text, nullable=True) # JSON array of failure reasons
    suggested_queries = Column(Text, nullable=True) # JSON list of 3 document-specific questions
    share_token = Column(String, unique=True, index=True, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    
    owner = relationship("User", back_populates="documents")
    processing_logs = relationship(
        "ProcessingStatus",
        back_populates="document",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    chats = relationship(
        "ChatHistory",
        back_populates="document",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )

class ChatHistory(Base):
    __tablename__ = "chat_history"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    document_id = Column(UUID(as_uuid=True), ForeignKey("documents.id", ondelete="CASCADE"), nullable=False)
    session_key = Column(String, index=True, nullable=True) # e.g. 'multi:doc1_id+doc2_id' for comparison sessions
    share_token = Column(String, index=True, nullable=True)
    message = Column(Text, nullable=False)
    role = Column(String, nullable=False) # 'user' or 'ai'
    created_at = Column(DateTime, default=datetime.utcnow)
    
    user = relationship("User", back_populates="chats")
    document = relationship("Document", back_populates="chats")

class ProcessingStatus(Base):
    __tablename__ = "processing_status"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    document_id = Column(UUID(as_uuid=True), ForeignKey("documents.id", ondelete="CASCADE"), nullable=False)
    step = Column(String, nullable=False) # e.g., 'pdf_extraction'
    status = Column(String, nullable=False) # e.g., 'complete', 'failed', 'in_progress'
    details = Column(Text, nullable=True)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    document = relationship("Document", back_populates="processing_logs")


class SharedSnapshot(Base):
    __tablename__ = "shared_snapshots"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    share_token = Column(String, unique=True, index=True, nullable=False)
    owner_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    original_session_id = Column(String, nullable=False)
    snapshot_payload = Column(JSON, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    
    owner = relationship("User")


