"""Run SkyView against a built-in fake weather API (no internet needed) — handy for demos/testing."""
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from config import settings as S

S.DATA_DIR = Path(tempfile.mkdtemp(prefix="skyview_demo_"))
S.DB_PATH = S.DATA_DIR / "skyview.db"

from tests import mock_api  # noqa: E402

mock_api.install()

import main  # noqa: E402

if __name__ == "__main__":
    main.main()
