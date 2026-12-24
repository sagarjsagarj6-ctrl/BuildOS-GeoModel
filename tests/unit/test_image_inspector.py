import json
import subprocess

from uabi_image_io import inspection


def test_inspector_subprocess_does_not_inherit_application_secrets(monkeypatch, tmp_path) -> None:
    monkeypatch.setenv("UABI_DEV_BEARER_TOKEN", "local-secret")
    monkeypatch.setenv("PATH", "system-path")
    observed: dict[str, object] = {}
    stdout = json.dumps(
        {
            "ok": True,
            "inspection": {
                "media_type": "image/png",
                "page_count": 1,
                "frames": [{"width": 10, "height": 10}],
            },
        }
    )

    def fake_run(command, **kwargs):
        observed["command"] = command
        observed["environment"] = kwargs["env"]
        return subprocess.CompletedProcess(command, 0, stdout=stdout, stderr="")

    monkeypatch.setattr(inspection.subprocess, "run", fake_run)

    result = inspection.inspect_file(
        tmp_path / "source.part",
        max_pages=2,
        max_pixels=1000,
        timeout_seconds=1,
    )

    assert result.page_count == 1
    environment = observed["environment"]
    assert isinstance(environment, dict)
    assert environment["PATH"] == "system-path"
    assert "UABI_DEV_BEARER_TOKEN" not in environment
    assert "PYTHONNOUSERSITE" in environment
