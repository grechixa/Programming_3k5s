"""Генерация сообщений, аннотаций и gRPC-заглушек из всех контрактов."""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def generate(source: Path, output: Path) -> None:
    subprocess.run(
        [sys.executable, "-m", "grpc_tools.protoc", "-I", str(source),
         f"--python_out={output}", f"--pyi_out={output}",
         f"--grpc_python_out={output}",
         *map(str, sorted(source.rglob("*.proto")))],
        check=True,
    )


if __name__ == "__main__":
    generate(ROOT / "protos", ROOT)
    for service in ("recommendations", "marketplace"):
        generate(ROOT / "microservices/protos", ROOT / "microservices" / service)
    generate(ROOT / "compatibility", ROOT / "compatibility")
    print("Все контракты скомпилированы")
