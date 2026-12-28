import sys
from pathlib import Path

# 로그인과 보드 조작은 기능 테스트의 코드를 함께 쓴다.
sys.path.insert(0, str(Path(__file__).parents[1] / "playwright" / "tests"))
