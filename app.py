from pathlib import Path
from runpy import run_path


PROJECT_ROOT = Path(__file__).resolve().parent
SERVER_PATH = PROJECT_ROOT / "04-本地服务" / "server.py"

run_path(str(SERVER_PATH), run_name="__main__")
