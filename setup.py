from cx_Freeze import setup, Executable
import sys

base = None

# Esconde o terminal no Windows
if sys.platform == "win32":
    base = "gui"

setup(
    name="Netwatch",
    version="1.0",
    description="Monitoramento de rede",
    executables=[
        Executable("app.py", base=base)
    ]
)