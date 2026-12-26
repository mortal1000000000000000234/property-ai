from pathlib import Path

from sqlalchemy import URL, create_engine

ROOT = Path(__file__).resolve().parents[1]


def password(owner=False):
    path = ROOT / (".env.db" if owner else ".env.reader")
    if not path.exists():
        raise RuntimeError("请先运行 setup-platform.cmd 初始化模拟数据库")
    key, _, value = path.read_text(encoding="ascii").strip().partition("=")
    if key != "PARK_DB_PASSWORD" or not value:
        raise RuntimeError(f"{path.name} 格式有误")
    return value


def engine_for(*, owner=False):
    user = "park_owner" if owner else "park_reader"
    url = URL.create(
        "postgresql+psycopg",
        username=user,
        password=password(owner),
        host="127.0.0.1",
        port=55432,
        database="park_demo",
    )
    return create_engine(
        url,
        pool_pre_ping=True,
        hide_parameters=True,
        connect_args={"connect_timeout": 4, "options": "-c statement_timeout=15000"},
    )
