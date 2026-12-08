import os
import tempfile
from pathlib import Path

# El módulo app.main crea una app por defecto al importarse: que use un
# directorio temporal y nunca toque la base de datos real del proyecto.
_SANDBOX = Path(tempfile.mkdtemp(prefix="camp-tests-"))
os.environ.setdefault("CAMP_DATA_DIR", str(_SANDBOX / "data"))
os.environ.setdefault("CAMP_UPLOAD_DIR", str(_SANDBOX / "uploads"))
os.environ.setdefault("CAMP_OFFLINE_NEWS", "1")

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.config import Settings  # noqa: E402
from app.main import create_app  # noqa: E402


def _settings(tmp_path: Path, seed: bool) -> Settings:
    return Settings(
        data_dir=tmp_path / "data",
        upload_dir=tmp_path / "uploads",
        seed=seed,
        offline_news=True,
        max_upload_bytes=64 * 1024,
        database_url=None,
    )


@pytest.fixture
def client(tmp_path):
    app = create_app(_settings(tmp_path, seed=False))
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def seeded_client(tmp_path):
    app = create_app(_settings(tmp_path, seed=True))
    with TestClient(app) as test_client:
        yield test_client


# PNG 1x1 válido
PNG_1PX = bytes.fromhex(
    "89504e470d0a1a0a0000000d4948445200000001000000010806000000"
    "1f15c4890000000d49444154789c6360f8cfc0f01f0005000201a7e0a1"
    "7a0000000049454e44ae426082"
)
