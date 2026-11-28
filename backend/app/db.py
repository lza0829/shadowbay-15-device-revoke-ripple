import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path

数据目录 = Path(os.environ.get("数据目录", Path(__file__).resolve().parent.parent / "data"))
预置目录 = Path(
    os.environ.get("预置目录")
    or os.environ.get("样例目录")
    or (Path(__file__).resolve().parent.parent.parent / "fixtures")
)
库路径 = 数据目录 / "影湾.db"


def 连接(超时: float = 5.0) -> sqlite3.Connection:
    数据目录.mkdir(parents=True, exist_ok=True)
    c = sqlite3.connect(库路径, timeout=超时)
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA foreign_keys = ON")
    return c


def 独占连接(超时: float = 0.5) -> sqlite3.Connection:
    """显式事务连接：isolation_level=None，由调用方 BEGIN IMMEDIATE / COMMIT。

    短 busy timeout 让吊销、补投、下发在互斥时快速失败闭，而不是排队穿透。
    """
    数据目录.mkdir(parents=True, exist_ok=True)
    c = sqlite3.connect(库路径, timeout=超时, isolation_level=None)
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA foreign_keys = ON")
    c.execute(f"PRAGMA busy_timeout = {max(1, int(超时 * 1000))}")
    return c


class 互斥失败(RuntimeError):
    """写事务抢锁超时：调用方必须按失败闭处理，不得重试穿透。"""


@contextmanager
def 写事务(超时: float = 0.5):
    """BEGIN IMMEDIATE 写事务；抢不到写锁即失败闭（不排队等待）。"""
    c = 独占连接(超时)
    try:
        try:
            c.execute("BEGIN IMMEDIATE")
        except sqlite3.OperationalError as e:
            raise 互斥失败(f"并发写互斥失败：{e}") from e
        try:
            yield c
            c.execute("COMMIT")
        except BaseException:
            try:
                c.execute("ROLLBACK")
            except sqlite3.Error:
                pass
            raise
    finally:
        c.close()
