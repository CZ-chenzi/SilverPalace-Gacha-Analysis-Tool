"""支持在项目目录运行 ``python -m silverledger``。"""

from __future__ import annotations

import sys
from pathlib import Path

# 直接以脚本方式加载上一级 app.py 的 main；不执行其 __main__ 块。
_root = Path(__file__).resolve().parent.parent
if str(_root) not in sys.path:
    sys.path.insert(0, str(_root))
from app import main  # noqa: E402

if __name__ == "__main__":
    raise SystemExit(main())
