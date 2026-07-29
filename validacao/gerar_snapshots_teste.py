"""Gera dois XLSX pequenos para validar o relatório no Power BI Desktop."""

from __future__ import annotations

from pathlib import Path
import shutil

import openpyxl

RESUMO = [
    "Nome", "Headline", "Localizacao", "Conexoes", "URL LinkedIn", "Empresa Atual", "Cargo Atual", "Desde",
    "Empresa Anterior", "Cargo Anterior", "Saiu em", "Qtd Experiencias",
]
HISTORICO = ["Nome", "Empresa", "Company ID", "Cargo", "Inicio", "Fim", "Duracao", "Tipo"]


def gravar(caminho: Path, perfis, vinculos):
    caminho.parent.mkdir(parents=True, exist_ok=True)
    workbook = openpyxl.Workbook()
    resumo = workbook.active
    resumo.title = "Resumo Atual"
    resumo.append(RESUMO)
    for item in perfis:
        resumo.append([
            item["nome"], item.get("headline", item["cargo"]), "São Paulo, São Paulo, Brazil", 500, item["url"],
            item["empresa"], item["cargo"], item.get("inicio", "Jan 2024"), "", "", "", item.get("qtd", 1),
        ])
    historico = workbook.create_sheet("Historico Completo")
    historico.append(HISTORICO)
    for item in vinculos:
        historico.append([
            item["nome"], item["empresa"], item.get("company_id"), item["cargo"], item.get("inicio", "Jan 2024"),
            item.get("fim", "Present"), item.get("duracao", "2 yrs"), item.get("tipo", "Full-time"),
        ])
    workbook.save(caminho)


def main():
    raiz = Path(__file__).parent / "fixtures" / "snapshots"
    if raiz.exists():
        shutil.rmtree(raiz)
    url_maria = "https://www.linkedin.com/in/maria-teste"
    url_jose = "https://www.linkedin.com/in/jose-teste"
    url_ana = "https://www.linkedin.com/in/ana-teste"
    url_carla = "https://www.linkedin.com/in/carla-teste"

    perfis_jun = [
        {"nome": "Maria Teste", "url": url_maria, "empresa": "Empresa X Ltda.", "cargo": "Gerente", "qtd": 2},
        {"nome": "José Teste", "url": url_jose, "empresa": "Empresa Z", "cargo": "Analista"},
        {"nome": "Carla Teste", "url": url_carla, "empresa": "Empresa C", "cargo": "Diretora"},
    ]
    vinculos_jun = [
        {"nome": "Maria Teste", "empresa": "Empresa X Ltda.", "company_id": "100", "cargo": "Gerente", "inicio": "Jan 2024", "fim": "Present"},
        {"nome": "Maria Teste", "empresa": "Conselho A", "company_id": "101", "cargo": "Conselheira", "inicio": "Jan 2020", "fim": "Present", "tipo": "Part-time"},
        {"nome": "José Teste", "empresa": "Empresa Z", "company_id": "200", "cargo": "Analista", "inicio": "Jan 2025", "fim": "Present"},
        {"nome": "Carla Teste", "empresa": "Empresa C", "company_id": "300", "cargo": "Diretora", "inicio": "Jan 2023", "fim": "Present"},
    ]

    perfis_jul = [
        {"nome": "Maria Teste", "url": url_maria, "empresa": "Empresa X", "cargo": "Diretora", "qtd": 3},
        {"nome": "José Teste", "url": url_jose, "empresa": "Empresa Z", "cargo": "Analista"},
        {"nome": "Ana Teste", "url": url_ana, "empresa": "Empresa Nova", "cargo": "CEO"},
    ]
    vinculos_jul = [
        {"nome": "Maria Teste", "empresa": "Empresa X", "company_id": "100", "cargo": "Diretora", "inicio": "Jan 2024", "fim": "Present"},
        {"nome": "Maria Teste", "empresa": "Conselho A", "company_id": "101", "cargo": "Conselheira", "inicio": "Jan 2020", "fim": "Present", "tipo": "Part-time"},
        {"nome": "Maria Teste", "empresa": "Empresa Y", "company_id": "102", "cargo": "Conselheira", "inicio": "Jul 2026", "fim": "Present", "tipo": "Part-time"},
        {"nome": "José Teste", "empresa": "Empresa Z", "company_id": "200", "cargo": "Analista", "inicio": "Jan 2025", "fim": "Jul 2026"},
        {"nome": "Ana Teste", "empresa": "Empresa Nova", "company_id": "400", "cargo": "CEO", "inicio": "Jul 2026", "fim": "Present"},
    ]

    gravar(raiz / "2026-06-30" / "linkedin_perfis_cliente.xlsx", perfis_jun, vinculos_jun)
    gravar(raiz / "2026-07-31" / "linkedin_perfis_cliente.xlsx", perfis_jul, vinculos_jul)
    print(raiz)


if __name__ == "__main__":
    main()
