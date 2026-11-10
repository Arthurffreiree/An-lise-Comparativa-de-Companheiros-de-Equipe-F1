"""Credenciais locais e autenticação delegada ao gerenciador nativo do FastF1."""

import argparse
import logging
import os
from collections.abc import Sequence
from pathlib import Path

from fastf1.exceptions import F1AuthError
from fastf1.internals.f1account import get_token

from f1_analysis.config.settings import Settings
from f1_analysis.utils.logging import configure_logging

logger = logging.getLogger(__name__)
AUTH_VARIABLES = ("F1_USERNAME", "F1_PASSWORD")


def configure_authentication(settings: Settings) -> None:
    """Carregue apenas as duas variáveis, sem login, expansão de shell ou logs.

    Formato local simples: KEY=value ou KEY="value" (também aceita aspas simples).
    Linhas vazias/comentários são ignorados. Não interpreta escapes, variáveis
    aninhadas ou comentários no fim do valor; '#' e '=' podem fazer parte da senha.
    Variáveis existentes no processo têm precedência. Importar não lê o arquivo.
    """
    path = settings.project_root / ".env.local"
    if not path.is_file():
        return
    values = {}
    for number, line in enumerate(path.read_text(encoding="utf-8-sig").splitlines(), 1):
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        key, separator, value = line.partition("=")
        key = key.strip()
        if key not in AUTH_VARIABLES:
            continue
        if not separator or key in values:
            raise ValueError(f"Configuração de autenticação inválida em .env.local, linha {number}")
        value = value.strip()
        if value.startswith(('"', "'")):
            if len(value) < 2 or value[-1] != value[0]:
                raise ValueError(f"Aspas não fechadas em .env.local, linha {number}")
            value = value[1:-1]
        values[key] = value
    for key, value in values.items():
        if value:
            os.environ.setdefault(key, value)


def authenticate(settings: Settings | None = None, *, force_renew: bool = False) -> None:
    """Garanta token válido sem retornar credenciais; reutilize-o até precisar renovar.

    A integração com f1account foi conferida no FastF1 3.9.2 e fica isolada aqui.
    O próprio FastF1 armazena o token na pasta do usuário. Nenhuma cópia dele é
    escrita nos dados, manifesto ou notebook do projeto.
    """
    configure_authentication(settings or Settings())
    try:
        get_token(force_renew=force_renew)
    except F1AuthError:
        raise F1AuthError(
            "Não foi possível autenticar na F1. Confira as credenciais locais, a assinatura "
            "F1 TV e eventuais exigências adicionais de login da conta."
        ) from None


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Autenticação F1 TV usando ambiente ou .env.local")
    parser.add_argument("--project-root", type=Path)
    parser.add_argument("--force", action="store_true", help="Renovar mesmo com token válido")
    args = parser.parse_args(argv)
    settings = Settings(args.project_root) if args.project_root else Settings()
    configure_logging(settings)
    try:
        authenticate(settings, force_renew=args.force)
    except (F1AuthError, OSError, ValueError) as exc:
        logger.error("%s", exc)
        return 1
    print("Sign-in successful.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
