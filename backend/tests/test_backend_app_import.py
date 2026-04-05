from importlib import import_module
from pathlib import Path
import sys


ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def test_backend_app_imports_and_exposes_app():
    sys.modules.pop("backend.app.api.main", None)
    sys.modules.pop("backend.app.models.trip_models", None)
    module = import_module("backend.app.api.main")
    assert module.app is not None
