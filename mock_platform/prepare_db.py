"""一次性生成本地凭据，可重复运行。已有文件绝不覆盖。"""

from pathlib import Path
from secrets import token_hex

ROOT = Path(__file__).resolve().parents[1]


def prepare():
    for filename in [".env.db", ".env.reader"]:
        path = ROOT / filename
        if not path.exists():
            with path.open("x", encoding="ascii") as f:
                f.write(f"PARK_DB_PASSWORD={token_hex(24)}\n")


if __name__ == "__main__":
    prepare()
