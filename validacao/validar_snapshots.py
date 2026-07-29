"""Valida a estrutura e os indicadores básicos dos snapshots de produção."""

from __future__ import annotations

from collections import Counter
from pathlib import Path
import argparse
import json
import sys

from movimentos import carregar_snapshots, gerar_resultados

BASELINE_ESPERADO = {
    "perfis": 90,
    "vinculos": 715,
    "vinculos_atuais": 144,
    "company_id_ausente": 86,
    "tipo_nao_informado": 427,
    "inicio_ausente": 11,
    "fim_ausente": 11,
    "duplicatas_excedentes": 4,
}


def contagens(snapshot):
    return {
        "perfis": len(snapshot.perfis),
        "vinculos": len(snapshot.vinculos),
        "vinculos_atuais": sum(v["is_atual"] for v in snapshot.vinculos),
        "company_id_ausente": sum(not v["company_id"] for v in snapshot.vinculos),
        "tipo_nao_informado": sum(not v["tipo_bruto"] for v in snapshot.vinculos),
        "inicio_ausente": sum(v["inicio_precisao"] == "Não informada" for v in snapshot.vinculos),
        "fim_ausente": sum(v["fim_precisao"] == "Não informada" for v in snapshot.vinculos),
        "duplicatas_excedentes": sum(v["ordem_duplicata"] > 1 for v in snapshot.vinculos),
        "urls_unicas": len({p["chave_perfil"] for p in snapshot.perfis if p["chave_perfil"]}),
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("pasta", nargs="?", default=str(Path(__file__).parents[1] / "dados" / "snapshots"))
    parser.add_argument("--sem-baseline", action="store_true")
    args = parser.parse_args()

    snapshots = carregar_snapshots(Path(args.pasta))
    resultados = gerar_resultados(snapshots)
    resumo = []
    erros = []
    for indice, snapshot in enumerate(snapshots):
        atual = contagens(snapshot)
        resumo.append({
            "data": snapshot.data_snapshot.isoformat(),
            "arquivo": str(snapshot.caminho),
            "sha256": snapshot.hash_sha256,
            **atual,
            "problemas_por_tipo": Counter(p["codigo"] for p in snapshot.problemas),
        })
        if atual["urls_unicas"] != atual["perfis"]:
            erros.append(f"{snapshot.data_snapshot}: as URLs não são únicas e completas")
        if indice == 0 and not args.sem_baseline:
            for chave, esperado in BASELINE_ESPERADO.items():
                if atual[chave] != esperado:
                    erros.append(f"Baseline {chave}: esperado {esperado}, obtido {atual[chave]}")

    if len(snapshots) == 1:
        if len(resultados["status"]) != 90:
            erros.append("O snapshot inicial deveria gerar 90 status")
        if resultados["eventos"]:
            erros.append("O snapshot inicial não pode gerar eventos")
        if any(item["status_perfil"] != "Snapshot inicial" for item in resultados["status"]):
            erros.append("Todos os status do baseline devem ser 'Snapshot inicial'")

    print(json.dumps({
        "snapshots": resumo,
        "total_status": len(resultados["status"]),
        "total_eventos": len(resultados["eventos"]),
        "erros": erros,
    }, ensure_ascii=False, indent=2, default=str))
    return 1 if erros else 0


if __name__ == "__main__":
    sys.exit(main())
