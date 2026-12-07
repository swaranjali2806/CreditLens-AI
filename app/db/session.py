import os

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.db.models import Base

# Dev default: local SQLite file. For MySQL set DATABASE_URL in your environment, e.g.
# mysql+pymysql://USER:PASSWORD@localhost:3306/creditlens
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///creditlens_dev.db")

engine = create_engine(DATABASE_URL, future=True)
SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)


def init_db():
    Base.metadata.create_all(engine)
