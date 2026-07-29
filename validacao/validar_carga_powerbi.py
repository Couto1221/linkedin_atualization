"""Valida as tabelas exatamente como serão entregues pelo script Python ao Power BI."""

from __future__ import annotations

from pathlib import Path
import argparse
import json
import sys

from movimentos import gerar_tabelas_powerbi


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("pasta", nargs="?", default=str(Path(__file__).parents[1] / "dados" / "snapshots"))
    parser.add_argument("--esperar-eventos", action="store_true")
    args = parser.parse_args()

    tabelas = gerar_tabelas_powerbi(Path(args.pasta))
    erros = []
    esperadas = {
        "DimSnapshot", "SeletorComparativo", "DimPerfil", "DimEmpresa", "DimTipoOcorrencia", "DimStatusPerfil",
        "FatoPerfilSnapshot", "FatoVinculoSnapshot", "FatoStatusPerfil", "FatoEvento", "FatoQualidadeDados",
    }
    if set(tabelas) != esperadas:
        erros.append(f"Tabelas divergentes: {sorted(set(tabelas) ^ esperadas)}")
    for nome, tabela in tabelas.items():
        if len(tabela.columns) != len(set(tabela.columns)):
            erros.append(f"{nome}: colunas duplicadas")
        if tabela.columns.empty:
            erros.append(f"{nome}: sem esquema de colunas")
    if args.esperar_eventos and tabelas["FatoEvento"].empty:
        erros.append("A fixture deveria produzir eventos")
    if not args.esperar_eventos and len(tabelas["DimSnapshot"]) == 1 and not tabelas["FatoEvento"].empty:
        erros.append("O baseline com um snapshot não pode produzir eventos")

    print(json.dumps({
        "tabelas": {nome: {"linhas": len(tabela), "colunas": list(tabela.columns)} for nome, tabela in tabelas.items()},
        "erros": erros,
    }, ensure_ascii=False, indent=2, default=str))
    return 1 if erros else 0


if __name__ == "__main__":
    sys.exit(main())
