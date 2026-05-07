from __future__ import annotations

import sys
from pathlib import Path

_SKILL_ROOT = Path(__file__).resolve().parent.parent
# 仅从本 skill 目录内运行时注入，避免多 skill conftest path 冲突
if str(_SKILL_ROOT) not in sys.path and str(Path.cwd().resolve()).startswith(str(_SKILL_ROOT.resolve())):
    sys.path.insert(0, str(_SKILL_ROOT))
