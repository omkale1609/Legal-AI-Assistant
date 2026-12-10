
from sqlalchemy import create_engine
from sqlalchemy.orm import declarative_base, sessionmaker

from app.config import DATABASE_URL


# ==========================================
# DATABASE ENGINE
# ==========================================

engine = create_engine(
    DATABASE_URL,
    pool_pre_ping=True,
    pool_recycle=3600,
    echo=False
)


# ==========================================
# DATABASE SESSION
# ==========================================

SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine
)


# ==========================================
# DECLARATIVE BASE
# ==========================================

Base = declarative_base()


# ==========================================
# DATABASE DEPENDENCY
# ==========================================

def get_db():
    db = SessionLocal()

    try:
        yield db

    finally:
        db.close()


# ==========================================
# CREATE DATABASE TABLES
# ==========================================

def create_tables():
    # Import models so SQLAlchemy registers all tables.
    from app.database import models  # noqa: F401

    Base.metadata.create_all(bind=engine)

    print("Database tables created successfully!")


# ==========================================
# CHECK DATABASE CONNECTION
# ==========================================

def check_database_connection():

    try:
        with engine.connect() as connection:
            connection.exec_driver_sql("SELECT 1")

        print("MySQL database connection successful!")
        return True

    except Exception as error:
        print("MySQL database connection failed!")
        print(f"Error: {error}")

        return False
