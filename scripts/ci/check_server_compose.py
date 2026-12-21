"""Check the server Compose model without starting services or printing secrets."""
import json
import os
from pathlib import Path
import secrets
import subprocess

ROOT = Path(__file__).resolve().parents[2]


def check():
    args = ["docker", "compose", "--env-file", os.devnull,
            "-f", "docker-compose.yml", "-f", "docker-compose.server.yml",
            "config", "--format", "json"]
    env = dict(os.environ, DB_PASSWORD=secrets.token_hex(24),
               SECRET_KEY=secrets.token_hex(48), FRONTEND_URL="https://shop.example.com")
    result = subprocess.run(args, cwd=ROOT, env=env, capture_output=True, check=True)
    services = json.loads(result.stdout)["services"]
    for name, service in services.items():
        assert service.get("network_mode") != "host", name
        assert not service.get("privileged"), name
        assert "docker.sock" not in str(service.get("volumes", [])), name
        if name != "frontend":
            assert not service.get("ports"), name
    port, = services["frontend"]["ports"]
    assert (port["host_ip"], str(port["published"]), port["target"]) == (
        "127.0.0.1", "18432", 8080
    )
    for name in ("backend", "migrate"):
        assert services[name]["environment"]["ENVIRONMENT"] == "production"
    assert services["backend"]["environment"]["ALLOWED_ORIGINS"] == env["FRONTEND_URL"]
    for key in ("DB_PASSWORD", "SECRET_KEY", "FRONTEND_URL"):
        missing = dict(env, **{key: ""})
        assert subprocess.run(args, cwd=ROOT, env=missing, capture_output=True).returncode != 0
    print("Server bindings, production settings and missing configuration checks passed.")


if __name__ == "__main__":
    check()
