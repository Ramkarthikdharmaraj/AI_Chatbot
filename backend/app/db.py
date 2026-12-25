from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker


class Base(DeclarativeBase):
    pass


def make_session_factory(url: str):
    connect_args = {"connect_timeout": 5} if url.startswith("postgresql+psycopg://") else {}
    engine = create_engine(url, pool_pre_ping=True, pool_recycle=1800, connect_args=connect_args)
    return engine, sessionmaker(bind=engine, expire_on_commit=False)

