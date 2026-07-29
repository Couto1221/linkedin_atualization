"""Validação offline estrutural e semântica do projeto PBIP gerado."""

from __future__ import annotations

import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).parents[1]
PBIP = ROOT / "MovimentacoesLinkedIn.pbip"
REPORT = ROOT / "MovimentacoesLinkedIn.Report"
SEM = ROOT / "MovimentacoesLinkedIn.SemanticModel"

VISUAIS_VALIDOS = {"textbox", "slicer", "cardVisual", "tableEx", "barChart", "lineChart"}


def carregar_json(path: Path, erros: list[str]):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:
        erros.append(f"JSON inválido em {path.relative_to(ROOT)}: {exc}")
        return {}


def objetos_modelo():
    tabelas: dict[str, dict[str, set[str]]] = {}
    for path in (SEM / "definition" / "tables").glob("*.tmdl"):
        texto = path.read_text(encoding="utf-8")
        match = re.search(r"^table\s+(?:'([^']+)'|([^\s]+))", texto, re.MULTILINE)
        if not match:
            continue
        tabela = match.group(1) or match.group(2)
        colunas = set(re.findall(r"^\tcolumn\s+(?:'([^']+)'|([^\s]+))", texto, re.MULTILINE))
        medidas = set(re.findall(r"^\tmeasure\s+(?:'([^']+)'|([^\s]+))", texto, re.MULTILINE))
        tabelas[tabela] = {
            "colunas": {a or b for a, b in colunas},
            "medidas": {a or b for a, b in medidas},
        }
    return tabelas


def validar() -> list[str]:
    erros: list[str] = []
    obrigatorios = [
        PBIP, REPORT / "definition.pbir", REPORT / "definition" / "version.json", REPORT / "definition" / "report.json",
        REPORT / "definition" / "pages" / "pages.json", SEM / "definition.pbism", SEM / "definition" / "database.tmdl",
        SEM / "definition" / "model.tmdl", SEM / "definition" / "expressions.tmdl", SEM / "definition" / "relationships.tmdl",
    ]
    for path in obrigatorios:
        if not path.exists():
            erros.append(f"Arquivo obrigatório ausente: {path.relative_to(ROOT)}")

    pbip = carregar_json(PBIP, erros)
    if pbip.get("artifacts", [{}])[0].get("report", {}).get("path") != REPORT.name:
        erros.append("O PBIP não referencia a pasta de relatório correta")
    binding = carregar_json(REPORT / "definition.pbir", erros)
    if binding.get("datasetReference", {}).get("byPath", {}).get("path") != "../MovimentacoesLinkedIn.SemanticModel":
        erros.append("definition.pbir não referencia o modelo semântico local")

    theme = REPORT / "StaticResources" / "RegisteredResources" / "TemaMovimentacoesLinkedIn.json"
    if not theme.exists():
        erros.append("Tema registrado ausente")
    else:
        carregar_json(theme, erros)

    pages_meta = carregar_json(REPORT / "definition" / "pages" / "pages.json", erros)
    page_order = pages_meta.get("pageOrder", [])
    if pages_meta.get("activePageName") not in page_order:
        erros.append("activePageName não existe no pageOrder")
    folders = {path.name for path in (REPORT / "definition" / "pages").iterdir() if path.is_dir()}
    if set(page_order) != folders:
        erros.append(f"PageOrder e pastas divergem: ordem={page_order}; pastas={sorted(folders)}")

    modelo = objetos_modelo()
    nomes_visuais = set()
    textos_ingleses = re.compile(r"\b(Month|Current|Previous|Movement|Profile|Company|Role|Quality|History)\b", re.IGNORECASE)
    for page_id in page_order:
        page_dir = REPORT / "definition" / "pages" / page_id
        page = carregar_json(page_dir / "page.json", erros)
        if page.get("name") != page_id:
            erros.append(f"Nome da página não coincide com a pasta: {page_id}")
        for visual_path in (page_dir / "visuals").glob("*/visual.json"):
            visual = carregar_json(visual_path, erros)
            name = visual.get("name")
            if not re.fullmatch(r"[0-9a-f]{20}", str(name)):
                erros.append(f"ID visual inválido em {visual_path.relative_to(ROOT)}: {name}")
            if name in nomes_visuais:
                erros.append(f"ID visual duplicado: {name}")
            nomes_visuais.add(name)
            pos = visual.get("position", {})
            if pos.get("x", 0) < 0 or pos.get("y", 0) < 0 or pos.get("x", 0) + pos.get("width", 0) > 1280 or pos.get("y", 0) + pos.get("height", 0) > 720:
                erros.append(f"Visual fora dos limites: {visual_path.relative_to(ROOT)}")
            tipo = visual.get("visual", {}).get("visualType")
            if tipo not in VISUAIS_VALIDOS:
                erros.append(f"Tipo visual inesperado {tipo!r} em {visual_path.relative_to(ROOT)}")
            query_state = visual.get("visual", {}).get("query", {}).get("queryState", {})
            for role in query_state.values():
                for proj in role.get("projections", []):
                    field = proj.get("field", {})
                    for kind in ("Column", "Measure"):
                        if kind not in field:
                            continue
                        ref = field[kind]
                        table = ref.get("Expression", {}).get("SourceRef", {}).get("Entity")
                        prop = ref.get("Property")
                        if table not in modelo:
                            erros.append(f"Tabela inexistente {table!r} em {visual_path.relative_to(ROOT)}")
                        elif prop not in modelo[table]["colunas" if kind == "Column" else "medidas"]:
                            erros.append(f"{kind} inexistente {table}.{prop} em {visual_path.relative_to(ROOT)}")
            textos_visiveis = []
            if tipo == "textbox":
                for bloco in visual.get("visual", {}).get("objects", {}).get("general", []):
                    for paragrafo in bloco.get("properties", {}).get("paragraphs", []):
                        textos_visiveis.extend(run.get("value", "") for run in paragrafo.get("textRuns", []))
            for objeto in visual.get("visual", {}).get("visualContainerObjects", {}).get("title", []):
                valor = objeto.get("properties", {}).get("text", {}).get("expr", {}).get("Literal", {}).get("Value", "")
                textos_visiveis.append(str(valor).strip("'"))
            for objeto in visual.get("visual", {}).get("objects", {}).get("header", []):
                valor = objeto.get("properties", {}).get("text", {}).get("expr", {}).get("Literal", {}).get("Value", "")
                textos_visiveis.append(str(valor).strip("'"))
            if textos_ingleses.search(" ".join(textos_visiveis)):
                erros.append(f"Possível texto visível em inglês em {visual_path.relative_to(ROOT)}")

    model_text = (SEM / "definition" / "model.tmdl").read_text(encoding="utf-8")
    if "culture: pt-BR" not in model_text or "sourceQueryCulture: pt-BR" not in model_text:
        erros.append("O modelo não está configurado integralmente em pt-BR")
    if "discourageImplicitMeasures" not in model_text:
        erros.append("Medidas implícitas não foram desestimuladas")

    medidas_text = (SEM / "definition" / "tables" / "Medidas.tmdl").read_text(encoding="utf-8")
    comparacoes_booleanas_instaveis = (
        "FatoEvento[É movimentação] = TRUE()",
        "FatoEvento[É correção] = TRUE()",
        "FatoEvento[É ambiguidade] = TRUE()",
        "FatoVinculoSnapshot[É atual] = TRUE()",
    )
    for comparacao in comparacoes_booleanas_instaveis:
        if comparacao in medidas_text:
            erros.append(f"Comparação booleana instável em tabela Python vazia: {comparacao}")

    for path in (SEM / "definition").rglob("*.tmdl"):
        for numero, linha in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
            if linha.startswith(" "):
                erros.append(f"Indentação com espaços em {path.relative_to(ROOT)}:{numero}")
                break

    return erros


if __name__ == "__main__":
    falhas = validar()
    print(json.dumps({"projeto": str(PBIP), "erros": falhas, "total_erros": len(falhas)}, ensure_ascii=False, indent=2))
    sys.exit(1 if falhas else 0)
