"""Interface de linha de comando em português brasileiro."""

from __future__ import annotations

import argparse
import json
import sys

from . import __version__
from .actions import channel_listing, read_target, run_action
from .providers import ReachError


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="agent-reach-br",
        description="Busca e leitura pública da web para agentes, em português brasileiro.",
    )
    commands = parser.add_subparsers(dest="comando", required=True)
    commands.add_parser("canais", help="Listar canais e ações disponíveis")

    search = commands.add_parser("buscar", help="Buscar conteúdo público")
    search.add_argument("consulta")
    search.add_argument("--canal", default="web")
    search.add_argument("--limite", type=int, default=5)

    read = commands.add_parser("ler", help="Ler uma URL pública")
    read.add_argument("alvo")

    action = commands.add_parser("acao", help="Executar uma ação específica de canal")
    action.add_argument("canal")
    action.add_argument("nome")
    action.add_argument("--parametros", default="{}")

    commands.add_parser("versao", help="Mostrar a versão")
    return parser


def _emit(payload: dict, exit_code: int = 0) -> int:
    print(json.dumps(payload, ensure_ascii=False))
    return exit_code


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        if args.comando == "canais":
            return _emit(channel_listing())
        if args.comando == "versao":
            return _emit({"ok": True, "versao": __version__})
        if args.comando == "ler":
            return _emit(read_target(args.alvo))
        if args.comando == "buscar":
            return _emit(
                run_action(
                    args.canal,
                    "buscar",
                    {"consulta": args.consulta, "limite": args.limite},
                )
            )
        if args.comando == "acao":
            try:
                params = json.loads(args.parametros)
            except json.JSONDecodeError:
                raise ReachError(
                    "ENTRADA_INVALIDA",
                    "`--parametros` precisa conter um objeto JSON válido.",
                ) from None
            if not isinstance(params, dict):
                raise ReachError(
                    "ENTRADA_INVALIDA", "`--parametros` precisa ser um objeto JSON."
                )
            return _emit(run_action(args.canal, args.nome, params))
    except ReachError as error:
        detail = {"codigo": error.code, "mensagem": str(error)}
        if error.hint:
            detail["dica"] = error.hint
        return _emit({"ok": False, "erro": detail}, 1)
    except ValueError as error:
        return _emit(
            {
                "ok": False,
                "erro": {"codigo": "ENTRADA_INVALIDA", "mensagem": str(error)},
            },
            1,
        )
    return 2


if __name__ == "__main__":
    sys.exit(main())
