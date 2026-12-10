
from sqlalchemy import (
    Column,
    Integer,
    String,
    Text,
    DateTime,
    Date,
    Boolean,
    ForeignKey,
    JSON,
    Index,
    func
)

from sqlalchemy.orm import relationship

from app.database.connection import Base


# ==========================================
# 1. USER MODEL
# ==========================================

class User(Base):

    __tablename__ = "users"

    id = Column(
        Integer,
        primary_key=True,
        index=True
    )

    full_name = Column(
        String(150),
        nullable=False
    )

    email = Column(
        String(255),
        unique=True,
        index=True,
        nullable=False
    )

    password_hash = Column(
        String(255),
        nullable=False
    )

    is_active = Column(
        Boolean,
        default=True,
        nullable=False
    )

    created_at = Column(
        DateTime,
        server_default=func.now()
    )

    updated_at = Column(
        DateTime,
        server_default=func.now(),
        onupdate=func.now()
    )

    documents = relationship(
        "Document",
        back_populates="user",
        cascade="all, delete-orphan"
    )

    reports = relationship(
        "Report",
        back_populates="user",
        cascade="all, delete-orphan"
    )


# ==========================================
# 2. DOCUMENT MODEL
# ==========================================

class Document(Base):

    __tablename__ = "documents"

    id = Column(
        Integer,
        primary_key=True,
        index=True
    )

    document_id = Column(
        String(100),
        unique=True,
        index=True,
        nullable=False
    )

    user_id = Column(
        Integer,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )

    filename = Column(
        String(255),
        nullable=False
    )

    original_filename = Column(
        String(255)
    )

    file_path = Column(
        String(500)
    )

    file_hash = Column(
        String(64),
        index=True
    )

    file_type = Column(
        String(20)
    )

    total_pages = Column(
        Integer,
        default=0
    )

    total_chunks = Column(
        Integer,
        default=0
    )

    status = Column(
        String(50),
        default="uploaded"
    )

    uploaded_at = Column(
        DateTime,
        server_default=func.now()
    )

    user = relationship(
        "User",
        back_populates="documents"
    )

    chat_sessions = relationship(
        "ChatSession",
        back_populates="document",
        cascade="all, delete-orphan"
    )

    analysis_results = relationship(
        "AnalysisResult",
        back_populates="document",
        cascade="all, delete-orphan"
    )

    expiry_reminders = relationship(
        "ExpiryReminder",
        back_populates="document",
        cascade="all, delete-orphan"
    )

    document_insights = relationship(
        "DocumentInsight",
        back_populates="document",
        uselist=False,
        cascade="all, delete-orphan"
    )

    reports = relationship(
        "Report",
        back_populates="document"
    )

    __table_args__ = (
        Index(
            "idx_document_filename",
            "filename"
        ),
        Index(
            "idx_document_user_filename",
            "user_id",
            "filename"
        ),
    )


# ==========================================
# 3. CHAT SESSION MODEL
# ==========================================

class ChatSession(Base):

    __tablename__ = "chat_sessions"

    id = Column(
        Integer,
        primary_key=True,
        index=True
    )

    session_id = Column(
        String(100),
        unique=True,
        index=True,
        nullable=False
    )

    document_id = Column(
        Integer,
        ForeignKey("documents.id", ondelete="CASCADE"),
        nullable=True
    )

    title = Column(
        String(255),
        default="New Chat"
    )

    created_at = Column(
        DateTime,
        server_default=func.now()
    )

    updated_at = Column(
        DateTime,
        server_default=func.now(),
        onupdate=func.now()
    )

    document = relationship(
        "Document",
        back_populates="chat_sessions"
    )

    messages = relationship(
        "ChatMessage",
        back_populates="chat_session",
        cascade="all, delete-orphan"
    )


# ==========================================
# 4. CHAT MESSAGE MODEL
# ==========================================

class ChatMessage(Base):

    __tablename__ = "chat_messages"

    id = Column(
        Integer,
        primary_key=True,
        index=True
    )

    session_id = Column(
        Integer,
        ForeignKey("chat_sessions.id", ondelete="CASCADE"),
        nullable=False
    )

    role = Column(
        String(30),
        nullable=False
    )

    content = Column(
        Text,
        nullable=False
    )

    sources = Column(
        JSON,
        nullable=True
    )

    created_at = Column(
        DateTime,
        server_default=func.now()
    )

    chat_session = relationship(
        "ChatSession",
        back_populates="messages"
    )

    __table_args__ = (
        Index(
            "idx_chat_message_role",
            "role"
        ),
    )


# ==========================================
# 5. ANALYSIS RESULT MODEL
# ==========================================

class AnalysisResult(Base):

    __tablename__ = "analysis_results"

    id = Column(
        Integer,
        primary_key=True,
        index=True
    )

    document_id = Column(
        Integer,
        ForeignKey("documents.id", ondelete="CASCADE"),
        nullable=False
    )

    analysis_type = Column(
        String(100),
        nullable=False
    )

    risk_level = Column(
        String(50)
    )

    result = Column(
        JSON,
        nullable=True
    )

    summary = Column(
        Text,
        nullable=True
    )

    created_at = Column(
        DateTime,
        server_default=func.now()
    )

    document = relationship(
        "Document",
        back_populates="analysis_results"
    )

    __table_args__ = (
        Index(
            "idx_analysis_risk_level",
            "risk_level"
        ),
    )


# ==========================================
# 6. EXPIRY REMINDER MODEL
# ==========================================

class ExpiryReminder(Base):

    __tablename__ = "expiry_reminders"

    id = Column(
        Integer,
        primary_key=True,
        index=True
    )

    document_id = Column(
        Integer,
        ForeignKey("documents.id", ondelete="CASCADE"),
        nullable=False
    )

    title = Column(
        String(255),
        nullable=False
    )

    expiry_date = Column(
        Date,
        nullable=False
    )

    reminder_date = Column(
        Date,
        nullable=True
    )

    is_completed = Column(
        Boolean,
        default=False
    )

    created_at = Column(
        DateTime,
        server_default=func.now()
    )

    document = relationship(
        "Document",
        back_populates="expiry_reminders"
    )

    __table_args__ = (
        Index(
            "idx_expiry_date",
            "expiry_date"
        ),
    )


# ==========================================
# 7. DOCUMENT INSIGHTS MODEL
# ==========================================

class DocumentInsight(Base):

    __tablename__ = "document_insights"

    id = Column(
        Integer,
        primary_key=True,
        index=True
    )

    document_id = Column(
        Integer,
        ForeignKey("documents.id", ondelete="CASCADE"),
        unique=True,
        index=True,
        nullable=False
    )

    insights = Column(
        JSON,
        nullable=False
    )

    total_pages = Column(
        Integer,
        default=0
    )

    total_chunks_processed = Column(
        Integer,
        default=0
    )

    total_batches = Column(
        Integer,
        default=0
    )

    extraction_status = Column(
        String(50),
        default="completed"
    )

    created_at = Column(
        DateTime,
        server_default=func.now()
    )

    updated_at = Column(
        DateTime,
        server_default=func.now(),
        onupdate=func.now()
    )

    document = relationship(
        "Document",
        back_populates="document_insights"
    )


# ==========================================
# 8. REPORT MODEL
# ==========================================

class Report(Base):

    __tablename__ = "reports"

    id = Column(
        Integer,
        primary_key=True,
        index=True
    )

    user_id = Column(
        Integer,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )

    document_id = Column(
        Integer,
        ForeignKey("documents.id", ondelete="SET NULL"),
        nullable=True,
        index=True
    )

    report_type = Column(
        String(100),
        nullable=False
    )

    title = Column(
        String(255),
        nullable=False
    )

    file_path = Column(
        String(500),
        nullable=True
    )

    report_data = Column(
        JSON,
        nullable=True
    )

    created_at = Column(
        DateTime,
        server_default=func.now()
    )

    user = relationship(
        "User",
        back_populates="reports"
    )

    document = relationship(
        "Document",
        back_populates="reports"
    )

    __table_args__ = (
        Index(
            "idx_report_user_created",
            "user_id",
            "created_at"
        ),
    )


print("Legal AI database models loaded successfully!")
