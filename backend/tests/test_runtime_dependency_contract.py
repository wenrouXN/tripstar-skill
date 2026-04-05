from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]


def test_runtime_image_installs_dependency_needed_for_tripstar_import():
    requirements = (ROOT / "requirements.txt").read_text(encoding="utf-8")

    assert "huggingface-hub" in requirements


def test_runtime_image_no_longer_installs_uv_for_amap_mcp_launch():
    dockerfile = (ROOT / "Dockerfile").read_text(encoding="utf-8")

    assert "RUN pip install --no-cache-dir uv\n" not in dockerfile
