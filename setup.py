"""
setup.py
--------
Cria automaticamente um ambiente virtual local (.venv) usando Python 3
e instala todas as dependencias listadas em requirements.txt.

Uso:
    py setup.py
    python setup.py
"""

from __future__ import print_function

import os
import subprocess
import sys


def localizar_requirements():
    script_dir = os.path.dirname(os.path.abspath(__file__))
    cwd = os.getcwd()
    candidatos = [
        os.path.join(cwd, "requirements.txt"),
        os.path.join(cwd, "..", "requirements.txt"),
        os.path.join(script_dir, "requirements.txt"),
        os.path.join(script_dir, "..", "requirements.txt"),
    ]
    for caminho in candidatos:
        if os.path.isfile(caminho):
            return os.path.abspath(caminho)
    return None


def main():
    print("=" * 62)
    print("  Configuracao do Ambiente Virtual (.venv) - trabMetodos")
    print("=" * 62)

    req_file = localizar_requirements()
    if req_file:
        base_dir = os.path.dirname(req_file)
        print("[OK] requirements.txt encontrado em: {}".format(req_file))
    else:
        base_dir = os.getcwd()
        req_file = os.path.join(base_dir, "requirements.txt")
        print("[AVISO] requirements.txt nao encontrado. Criando padrao em: {}".format(req_file))
        with open(req_file, "w", encoding="utf-8") as f:
            f.write(
                "# Dependencias externas para pos-processamento e geracao de graficos\n"
                "matplotlib>=3.5.0\n"
                "numpy>=1.21.0\n"
            )

    venv_dir = os.path.join(base_dir, ".venv")
    if os.name == "nt":
        venv_python = os.path.join(venv_dir, "Scripts", "python.exe")
        activate_ps = os.path.join(venv_dir, "Scripts", "Activate.ps1")
        activate_cmd = os.path.join(venv_dir, "Scripts", "activate.bat")
    else:
        venv_python = os.path.join(venv_dir, "bin", "python")
        activate_ps = os.path.join(venv_dir, "bin", "activate")
        activate_cmd = activate_ps

    if not os.path.isfile(venv_python):
        print("[1/3] Criando ambiente virtual em: {} ...".format(venv_dir))
        subprocess.check_call([sys.executable, "-m", "venv", venv_dir])
        print("[OK] Ambiente virtual criado.")
    else:
        print("[1/3] Ambiente virtual ja existe em: {}".format(venv_dir))

    print("[2/3] Atualizando pip dentro do .venv ...")
    subprocess.check_call([venv_python, "-m", "pip", "install", "--upgrade", "pip"])

    print("[3/3] Instalando dependencias de {} ...".format(req_file))
    subprocess.check_call([venv_python, "-m", "pip", "install", "-r", req_file])

    print("\n" + "=" * 62)
    print("  Setup concluido com sucesso!")
    print("=" * 62)
    if os.name == "nt":
        print("Para ativar no PowerShell:")
        print('  & "{}"'.format(activate_ps))
        print("Para ativar no CMD:")
        print('  "{}"'.format(activate_cmd))
    else:
        print("Para ativar o ambiente:")
        print('  source "{}"'.format(activate_ps))
    print("\nOu execute diretamente sem precisar ativar:")
    print('  "{}" imprime.py'.format(venv_python))
    print("=" * 62)


if __name__ == "__main__":
    main()