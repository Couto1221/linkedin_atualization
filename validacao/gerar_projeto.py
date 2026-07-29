"""Gera o projeto PBIP/TMDL/PBIR a partir da especificação validada."""

from __future__ import annotations

import json
from pathlib import Path
import re
import shutil
import uuid

ROOT = Path(__file__).parents[1]
SEM = ROOT / "MovimentacoesLinkedIn.SemanticModel"
REPORT = ROOT / "MovimentacoesLinkedIn.Report"
TABLES = SEM / "definition" / "tables"
PAGES = REPORT / "definition" / "pages"

SCHEMA_VISUAL = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/visualContainer/2.9.0/schema.json"
SCHEMA_PAGE = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/page/2.1.0/schema.json"

TABLE_SCHEMAS = {
    "DimSnapshot": [
        ("Chave Snapshot", "int64", True), ("Data Snapshot", "dateTime", False), ("Mês/Ano", "string", False),
        ("Ano", "int64", False), ("Ordem", "int64", True), ("Chave Snapshot Anterior", "int64", True),
        ("Data Snapshot Anterior", "dateTime", False), ("Rótulo Comparativo", "string", False),
        ("É Snapshot Inicial", "boolean", False), ("É Mais Recente", "boolean", False),
        ("Caminho Arquivo", "string", True), ("Hash SHA256", "string", True),
    ],
    "SeletorComparativo": [
        ("Chave Seleção", "int64", True), ("Comparativo", "string", False), ("Ordem", "int64", True),
        ("Chave Snapshot Atual", "int64", True),
    ],
    "DimPerfil": [
        ("Chave Perfil", "string", True), ("Nome", "string", False), ("URL LinkedIn", "string", False),
        ("Headline", "string", False), ("Localização", "string", False), ("Conexões", "int64", False),
    ],
    "DimEmpresa": [
        ("Chave Empresa", "string", True), ("Company ID", "string", False), ("Empresa", "string", False),
        ("Possui Company ID", "boolean", False), ("Primeira aparição", "dateTime", False),
        ("Última aparição", "dateTime", False),
    ],
    "DimTipoOcorrencia": [
        ("Tipo de ocorrência", "string", False), ("Grupo da ocorrência", "string", False),
        ("Ordem", "int64", True), ("É movimentação", "boolean", False), ("É correção", "boolean", False),
        ("É ambiguidade", "boolean", False), ("Cor", "string", True),
    ],
    "DimStatusPerfil": [("Status do perfil", "string", False), ("Ordem", "int64", True)],
    "FatoPerfilSnapshot": [
        ("Chave Snapshot", "int64", True), ("Data Snapshot", "dateTime", False), ("Chave Perfil", "string", True),
        ("Nome", "string", False), ("URL LinkedIn", "string", False), ("Headline", "string", False),
        ("Localização", "string", False), ("Conexões", "int64", False),
        ("Quantidade de experiências", "int64", False), ("Linha de origem", "int64", True),
    ],
    "FatoVinculoSnapshot": [
        ("Chave Vínculo Snapshot", "string", True), ("Chave Snapshot", "int64", True),
        ("Data Snapshot", "dateTime", False), ("Chave Perfil", "string", True), ("Nome", "string", False),
        ("Chave Empresa", "string", True), ("Company ID", "string", False), ("Empresa", "string", False),
        ("Empresa normalizada", "string", True), ("Cargo", "string", False), ("Cargo normalizado", "string", True),
        ("Início bruto", "string", False), ("Início", "dateTime", False), ("Início precisão", "string", False),
        ("Início rótulo", "string", False), ("Fim bruto", "string", False), ("Fim", "dateTime", False),
        ("Fim precisão", "string", False), ("Fim rótulo", "string", False), ("É atual", "boolean", False),
        ("Duração", "string", False), ("Tipo bruto", "string", False), ("Tipo", "string", False),
        ("É duplicata exata", "boolean", False), ("Ordem da duplicata", "int64", True),
        ("Linha de origem", "int64", True),
    ],
    "FatoStatusPerfil": [
        ("Chave Snapshot Anterior", "int64", True), ("Chave Snapshot Atual", "int64", True),
        ("Data Snapshot Atual", "dateTime", False), ("Chave Perfil", "string", True), ("Nome", "string", False),
        ("Status do perfil", "string", False),
    ],
    "FatoEvento": [
        ("Chave Evento", "string", True), ("Chave Snapshot Anterior", "int64", True),
        ("Chave Snapshot Atual", "int64", True), ("Data Snapshot Atual", "dateTime", False),
        ("Chave Perfil", "string", True), ("Nome", "string", False), ("Tipo de ocorrência", "string", False),
        ("Grupo da ocorrência", "string", False), ("Narrativa", "string", False),
        ("Empresa anterior", "string", False), ("Empresa atual", "string", False),
        ("Cargo anterior", "string", False), ("Cargo atual", "string", False),
        ("Início anterior", "string", False), ("Início atual", "string", False),
        ("Fim anterior", "string", False), ("Fim atual", "string", False), ("Confiança", "string", False),
        ("Precisão temporal", "string", False), ("É movimentação", "boolean", False),
        ("É correção", "boolean", False), ("É ambiguidade", "boolean", False),
    ],
    "FatoQualidadeDados": [
        ("Chave Snapshot", "int64", True), ("Data Snapshot", "dateTime", False), ("Chave Perfil", "string", True),
        ("Nome", "string", False), ("Empresa", "string", False), ("Código do problema", "string", False),
        ("Severidade", "string", False), ("Descrição", "string", False), ("Planilha", "string", False),
        ("Linha de origem", "int64", True),
    ],
}


def write_text(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8", newline="\n")


def write_json(path: Path, payload: dict) -> None:
    write_text(path, json.dumps(payload, ensure_ascii=False, indent=2) + "\n")


def q(name: str) -> str:
    return f"'{name}'" if re.search(r"[^A-Za-z0-9_]", name) else name


def generate_semantic_model() -> None:
    TABLES.mkdir(parents=True, exist_ok=True)
    write_json(SEM / "definition.pbism", {
        "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/semanticModel/definitionProperties/1.0.0/schema.json",
        "version": "4.2",
        "settings": {"qnaEnabled": False},
    })
    write_json(SEM / ".platform", {
        "$schema": "https://developer.microsoft.com/json-schemas/fabric/gitIntegration/platformProperties/2.0.0/schema.json",
        "metadata": {"type": "SemanticModel", "displayName": "Movimentações LinkedIn"},
        "config": {"version": "2.0", "logicalId": str(uuid.uuid4())},
    })
    write_text(SEM / "definition" / "database.tmdl", "database MovimentacoesLinkedIn\n\tcompatibilityLevel: 1702\n\tcompatibilityMode: powerBI\n\tlanguage: 1046\n")

    refs = "\n".join(f"ref table {q(name)}" for name in [*TABLE_SCHEMAS, "Medidas"])
    model = f"""model MovimentacoesLinkedIn
\tculture: pt-BR
\tdefaultPowerBIDataSourceVersion: powerBI_V3
\tdiscourageImplicitMeasures
\tsourceQueryCulture: pt-BR
\tdataAccessOptions
\t\tlegacyRedirects
\t\treturnErrorValuesAsNull

annotation __PBI_TimeIntelligenceEnabled = 0

{refs}
"""
    write_text(SEM / "definition" / "model.tmdl", model)

    dataframe_exports = "#(lf)".join(f"{name} = tabelas['{name}']" for name in TABLE_SCHEMAS)
    expressions = f'''expression pPastaSnapshots = "{str(ROOT / "dados" / "snapshots").replace("\\", "\\\\")}" meta [IsParameterQuery=true, Type="Text", IsParameterQueryRequired=true]

expression pScriptPython = ```
\tlet
\t\tCodigo = Text.Combine({{
\t\t\t"import sys#(lf)from pathlib import Path#(lf)",
\t\t\t"pasta_snapshots = Path(r'", pPastaSnapshots, "')#(lf)",
\t\t\t"raiz_projeto = next((p for p in pasta_snapshots.parents if (p / 'validacao' / 'movimentos.py').exists()), None)#(lf)",
\t\t\t"if raiz_projeto is None: raise FileNotFoundError('Não foi possível localizar validacao/movimentos.py a partir da pasta de snapshots.')#(lf)",
\t\t\t"sys.path.insert(0, str(raiz_projeto / 'validacao'))#(lf)",
\t\t\t"from movimentos import gerar_tabelas_powerbi#(lf)",
\t\t\t"tabelas = gerar_tabelas_powerbi(pasta_snapshots)#(lf)",
\t\t\t"{dataframe_exports}"
\t\t}})
\tin
\t\tCodigo
```
'''
    write_text(SEM / "definition" / "expressions.tmdl", expressions)

    for table, columns in TABLE_SCHEMAS.items():
        lines = [f"table {q(table)}", ""]
        for name, dtype, hidden in columns:
            lines.append(f"\tcolumn {q(name)}")
            lines.append(f"\t\tdataType: {dtype}")
            if dtype == "dateTime":
                lines.append("\t\tformatString: dd/MM/yyyy")
            if hidden:
                lines.append("\t\tisHidden")
            lines.append("\t\tsummarizeBy: none")
            lines.append(f"\t\tsourceColumn: {name}")
            if table == "DimPerfil" and name == "URL LinkedIn":
                lines.append("\t\tdataCategory: WebUrl")
            if table == "DimSnapshot" and name == "Mês/Ano":
                lines.append("\t\tsortByColumn: Ordem")
            if table == "SeletorComparativo" and name == "Comparativo":
                lines.append("\t\tsortByColumn: Ordem")
            if table == "DimTipoOcorrencia" and name == "Tipo de ocorrência":
                lines.append("\t\tsortByColumn: Ordem")
            if table == "DimStatusPerfil" and name == "Status do perfil":
                lines.append("\t\tsortByColumn: Ordem")
            lines.append("")
        lines.extend([
            f"\tpartition {q(table)} = m",
            "\t\tmode: import",
            "\t\tsource =",
            "\t\t\tlet",
            "\t\t\t\tFonte = Python.Execute(pScriptPython),",
            f"\t\t\t\tTabela = Fonte{{[Name=\"{table}\"]}}[Value]",
            "\t\t\tin",
            "\t\t\t\tTabela",
            "",
        ])
        write_text(TABLES / f"{table}.tmdl", "\n".join(lines))

    measures = r'''table Medidas

	/// Chave do comparativo aplicado aos fatos.
	measure 'Chave Snapshot Selecionado' = ```
			VAR Escolha = SELECTEDVALUE(SeletorComparativo[Chave Snapshot Atual])
			RETURN COALESCE(Escolha, MAXX(FILTER(DimSnapshot, DimSnapshot[É Mais Recente]), DimSnapshot[Chave Snapshot]))
			```
		formatString: 0
		displayFolder: Seleção

	/// Título do comparativo selecionado.
	measure 'Título do Comparativo' = ```
			VAR Chave = [Chave Snapshot Selecionado]
			RETURN COALESCE(MAXX(FILTER(DimSnapshot, DimSnapshot[Chave Snapshot] = Chave), DimSnapshot[Rótulo Comparativo]), "Comparativo indisponível")
			```
		formatString: @
		displayFolder: Seleção

	/// Total de perfis presentes no snapshot selecionado.
	measure 'Total de Perfis' = ```
			VAR Chave = [Chave Snapshot Selecionado]
			RETURN CALCULATE(DISTINCTCOUNT(FatoPerfilSnapshot[Chave Perfil]), TREATAS({Chave}, FatoPerfilSnapshot[Chave Snapshot]))
			```
		formatString: #,##0
		displayFolder: Resumo

	/// Perfis presentes nos dois snapshots do comparativo.
	measure 'Perfis Comparáveis' = ```
			VAR Chave = [Chave Snapshot Selecionado]
			RETURN CALCULATE(DISTINCTCOUNT(FatoStatusPerfil[Chave Perfil]), TREATAS({Chave}, FatoStatusPerfil[Chave Snapshot Atual]), FatoStatusPerfil[Status do perfil] = "Perfil comparável")
			```
		formatString: #,##0
		displayFolder: Resumo

	/// Perfis adicionados à lista monitorada no comparativo.
	measure 'Novos Perfis' = ```
			VAR Chave = [Chave Snapshot Selecionado]
			RETURN CALCULATE(DISTINCTCOUNT(FatoStatusPerfil[Chave Perfil]), TREATAS({Chave}, FatoStatusPerfil[Chave Snapshot Atual]), FatoStatusPerfil[Status do perfil] = "Novo perfil")
			```
		formatString: #,##0
		displayFolder: Resumo

	/// Perfis que deixaram de constar no snapshot atual.
	measure 'Perfis Ausentes' = ```
			VAR Chave = [Chave Snapshot Selecionado]
			RETURN CALCULATE(DISTINCTCOUNT(FatoStatusPerfil[Chave Perfil]), TREATAS({Chave}, FatoStatusPerfil[Chave Snapshot Atual]), FatoStatusPerfil[Status do perfil] = "Perfil ausente")
			```
		formatString: #,##0
		displayFolder: Resumo

	/// Quantidade de ocorrências classificadas como movimentação profissional.
	measure 'Total de Movimentações' = ```
			VAR Chave = [Chave Snapshot Selecionado]
			RETURN COALESCE(CALCULATE(DISTINCTCOUNT(FatoEvento[Chave Evento]), TREATAS({Chave}, FatoEvento[Chave Snapshot Atual]), FatoEvento[Grupo da ocorrência] = "Movimentação profissional"), 0)
			```
		formatString: #,##0
		displayFolder: Movimentações

	/// Quantidade de perfis com ao menos uma movimentação profissional.
	measure 'Perfis com Movimentação' = ```
			VAR Chave = [Chave Snapshot Selecionado]
			RETURN COALESCE(CALCULATE(DISTINCTCOUNT(FatoEvento[Chave Perfil]), TREATAS({Chave}, FatoEvento[Chave Snapshot Atual]), FatoEvento[Grupo da ocorrência] = "Movimentação profissional"), 0)
			```
		formatString: #,##0
		displayFolder: Movimentações

	/// Percentual de perfis comparáveis com movimentação.
	measure 'Taxa de Movimentação' = DIVIDE([Perfis com Movimentação], [Perfis Comparáveis])
		formatString: 0.0%
		displayFolder: Movimentações

	/// Total de correções de dados detectadas.
	measure 'Total de Correções' = ```
			VAR Chave = [Chave Snapshot Selecionado]
			RETURN COALESCE(CALCULATE(DISTINCTCOUNT(FatoEvento[Chave Evento]), TREATAS({Chave}, FatoEvento[Chave Snapshot Atual]), FatoEvento[Grupo da ocorrência] = "Correção de dados"), 0)
			```
		formatString: #,##0
		displayFolder: Qualidade

	/// Total de correspondências de vínculo que permaneceram ambíguas.
	measure 'Correspondências Ambíguas' = ```
			VAR Chave = [Chave Snapshot Selecionado]
			RETURN COALESCE(CALCULATE(DISTINCTCOUNT(FatoEvento[Chave Evento]), TREATAS({Chave}, FatoEvento[Chave Snapshot Atual]), FatoEvento[Grupo da ocorrência] = "Indeterminação"), 0)
			```
		formatString: #,##0
		displayFolder: Qualidade

	/// Total de vínculos no snapshot selecionado.
	measure 'Total de Vínculos' = ```
			VAR Chave = [Chave Snapshot Selecionado]
			RETURN CALCULATE(COUNTROWS(FatoVinculoSnapshot), TREATAS({Chave}, FatoVinculoSnapshot[Chave Snapshot]))
			```
		formatString: #,##0
		displayFolder: Vínculos

	/// Total de vínculos marcados como atuais.
	measure 'Vínculos Atuais' = ```
			VAR Chave = [Chave Snapshot Selecionado]
			RETURN COALESCE(CALCULATE(COUNTROWS(FatoVinculoSnapshot), TREATAS({Chave}, FatoVinculoSnapshot[Chave Snapshot]), FatoVinculoSnapshot[Fim rótulo] = "Atual"), 0)
			```
		formatString: #,##0
		displayFolder: Vínculos

	/// Total de problemas de qualidade no snapshot selecionado.
	measure 'Problemas de Qualidade' = ```
			VAR Chave = [Chave Snapshot Selecionado]
			RETURN CALCULATE(COUNTROWS(FatoQualidadeDados), TREATAS({Chave}, FatoQualidadeDados[Chave Snapshot]))
			```
		formatString: #,##0
		displayFolder: Qualidade

	/// Contagem de eventos no comparativo selecionado.
	measure 'Quantidade de Eventos' = ```
			VAR Chave = [Chave Snapshot Selecionado]
			RETURN CALCULATE(DISTINCTCOUNT(FatoEvento[Chave Evento]), TREATAS({Chave}, FatoEvento[Chave Snapshot Atual]))
			```
		formatString: #,##0
		displayFolder: Movimentações

	/// Contagem de eventos respeitando o contexto histórico do eixo.
	measure 'Quantidade de Eventos Histórico' = DISTINCTCOUNT(FatoEvento[Chave Evento])
		formatString: #,##0
		displayFolder: Movimentações

	/// Quantidade de perfis por status no comparativo selecionado.
	measure 'Quantidade de Perfis por Status' = ```
			VAR Chave = [Chave Snapshot Selecionado]
			RETURN CALCULATE(DISTINCTCOUNT(FatoStatusPerfil[Chave Perfil]), TREATAS({Chave}, FatoStatusPerfil[Chave Snapshot Atual]))
			```
		formatString: #,##0
		displayFolder: Resumo

	/// Texto alternativo do resumo mensal.
	measure 'Texto Alternativo — Resumo' = ```
			"No comparativo " & [Título do Comparativo] & ", " & FORMAT([Perfis com Movimentação], "#,##0") & " perfis apresentaram " & FORMAT([Total de Movimentações], "#,##0") & " movimentações. Há " & FORMAT([Novos Perfis], "#,##0") & " novos perfis, " & FORMAT([Perfis Ausentes], "#,##0") & " perfis ausentes e " & FORMAT([Correspondências Ambíguas], "#,##0") & " correspondências ambíguas."
			```
		formatString: @
		displayFolder: Acessibilidade

	column Valor
		isHidden
		sourceColumn: [Valor]

	partition Medidas = calculated
		mode: import
		source = ROW("Valor", 1)
'''
    write_text(TABLES / "Medidas.tmdl", measures)

    relationships = '''relationship rel_perfil_snapshot
\tfromColumn: FatoPerfilSnapshot.'Chave Perfil'
\ttoColumn: DimPerfil.'Chave Perfil'

relationship rel_vinculo_perfil
\tfromColumn: FatoVinculoSnapshot.'Chave Perfil'
\ttoColumn: DimPerfil.'Chave Perfil'

relationship rel_vinculo_empresa
\tfromColumn: FatoVinculoSnapshot.'Chave Empresa'
\ttoColumn: DimEmpresa.'Chave Empresa'

relationship rel_status_perfil
\tfromColumn: FatoStatusPerfil.'Chave Perfil'
\ttoColumn: DimPerfil.'Chave Perfil'

relationship rel_status_tipo
\tfromColumn: FatoStatusPerfil.'Status do perfil'
\ttoColumn: DimStatusPerfil.'Status do perfil'

relationship rel_evento_perfil
\tfromColumn: FatoEvento.'Chave Perfil'
\ttoColumn: DimPerfil.'Chave Perfil'

relationship rel_evento_tipo
\tfromColumn: FatoEvento.'Tipo de ocorrência'
\ttoColumn: DimTipoOcorrencia.'Tipo de ocorrência'

relationship rel_qualidade_perfil
\tfromColumn: FatoQualidadeDados.'Chave Perfil'
\ttoColumn: DimPerfil.'Chave Perfil'

relationship rel_snapshot_perfil
\tfromColumn: FatoPerfilSnapshot.'Chave Snapshot'
\ttoColumn: DimSnapshot.'Chave Snapshot'

relationship rel_snapshot_vinculo
\tfromColumn: FatoVinculoSnapshot.'Chave Snapshot'
\ttoColumn: DimSnapshot.'Chave Snapshot'

relationship rel_snapshot_qualidade
\tfromColumn: FatoQualidadeDados.'Chave Snapshot'
\ttoColumn: DimSnapshot.'Chave Snapshot'

relationship rel_snapshot_status
\tfromColumn: FatoStatusPerfil.'Chave Snapshot Atual'
\ttoColumn: DimSnapshot.'Chave Snapshot'

relationship rel_snapshot_evento
\tfromColumn: FatoEvento.'Chave Snapshot Atual'
\ttoColumn: DimSnapshot.'Chave Snapshot'
'''
    write_text(SEM / "definition" / "relationships.tmdl", relationships)


def expression(kind: str, table: str, prop: str) -> dict:
    return {kind: {"Expression": {"SourceRef": {"Entity": table}}, "Property": prop}}


def projection(kind: str, table: str, prop: str, display: str | None = None) -> dict:
    item = {"field": expression(kind, table, prop), "queryRef": f"{table}.{prop}", "nativeQueryRef": display or prop}
    if display:
        item["displayName"] = display
    return item


def vco_title(text: str) -> dict:
    return {"title": [{"properties": {"show": {"expr": {"Literal": {"Value": "true"}}}, "text": {"expr": {"Literal": {"Value": repr(text)}}}}}]}


def visual(name: str, visual_type: str, x: int, y: int, w: int, h: int, roles: dict | None = None, title: str | None = None, objects: dict | None = None, tab: int = 1000) -> dict:
    payload = {
        "$schema": SCHEMA_VISUAL,
        "name": name,
        "position": {"x": x, "y": y, "z": tab, "height": h, "width": w, "tabOrder": tab},
        "visual": {"visualType": visual_type},
    }
    if roles:
        payload["visual"]["query"] = {"queryState": roles}
    if objects:
        payload["visual"]["objects"] = objects
    if title:
        payload["visual"]["visualContainerObjects"] = vco_title(title)
    return payload


def textbox(name: str, text: str, x: int, y: int, w: int, h: int, size: int = 24, tab: int = 0) -> dict:
    payload = visual(name, "textbox", x, y, w, h, tab=tab)
    payload["visual"]["objects"] = {"general": [{"properties": {"paragraphs": [{"textRuns": [{"value": text, "textStyle": {"fontSize": f"{size}pt", "fontFamily": "Segoe UI", "fontWeight": "600"}}]}]}}]}
    payload["visual"]["visualContainerObjects"] = {
        "title": [{"properties": {"show": {"expr": {"Literal": {"Value": "false"}}}}}],
        "background": [{"properties": {"show": {"expr": {"Literal": {"Value": "false"}}}}}],
        "border": [{"properties": {"show": {"expr": {"Literal": {"Value": "false"}}}}}],
    }
    return payload


def card(name: str, measures: list[str], x: int, y: int, w: int, h: int, tab: int) -> dict:
    roles = {"Data": {"projections": [projection("Measure", "Medidas", measure) for measure in measures]}}
    objects = {
        "outline": [{"properties": {"show": {"expr": {"Literal": {"Value": "false"}}}}, "selector": {"id": "default"}}],
        "value": [{"properties": {"fontSize": {"expr": {"Literal": {"Value": "24D"}}}, "bold": {"expr": {"Literal": {"Value": "true"}}}}, "selector": {"id": "default"}}],
        "label": [{"properties": {"show": {"expr": {"Literal": {"Value": "true"}}}, "fontSize": {"expr": {"Literal": {"Value": "12D"}}}}, "selector": {"id": "default"}}],
        "cardCalloutArea": [{"properties": {"show": {"expr": {"Literal": {"Value": "true"}}}, "paddingUniform": {"expr": {"Literal": {"Value": "4L"}}}, "rectangleRoundedCurve": {"expr": {"Literal": {"Value": "8L"}}}}}],
    }
    return visual(name, "cardVisual", x, y, w, h, roles, objects=objects, tab=tab)


def table_visual(name: str, columns: list[tuple[str, str] | tuple[str, str, str]], x: int, y: int, w: int, h: int, title: str, tab: int) -> dict:
    projections = []
    for item in columns:
        table, prop, *rest = item
        projections.append(projection(rest[0] if rest else "Column", table, prop))
    roles = {"Values": {"projections": projections}}
    objects = {"columnHeaders": [{"properties": {"columnAdjustment": {"expr": {"Literal": {"Value": "'growToFit'"}}}, "autoSizeColumnWidth": {"expr": {"Literal": {"Value": "true"}}}}}]}
    payload = visual(name, "tableEx", x, y, w, h, roles, title, objects, tab)
    payload["visual"].setdefault("visualContainerObjects", {})["stylePreset"] = [{"properties": {"name": {"expr": {"Literal": {"Value": "'AlternatingRowsNew'"}}}}}]
    return payload


def slicer(name: str, table: str, prop: str, x: int, y: int, w: int, h: int, title: str, tab: int) -> dict:
    roles = {"Values": {"projections": [projection("Column", table, prop)]}}
    objects = {
        "data": [{"properties": {"mode": {"expr": {"Literal": {"Value": "'Dropdown'"}}}}}],
        "header": [{"properties": {"show": {"expr": {"Literal": {"Value": "true"}}}, "text": {"expr": {"Literal": {"Value": repr(title)}}}}}],
    }
    payload = visual(name, "slicer", x, y, w, h, roles, objects=objects, tab=tab)
    payload["visual"]["visualContainerObjects"] = {"padding": [{"properties": {
        "top": {"expr": {"Literal": {"Value": "8D"}}}, "bottom": {"expr": {"Literal": {"Value": "8D"}}},
        "left": {"expr": {"Literal": {"Value": "8D"}}}, "right": {"expr": {"Literal": {"Value": "8D"}}},
    }}]}
    return payload


def bar_chart(name: str, category: tuple[str, str], measure: str, x: int, y: int, w: int, h: int, title: str, tab: int) -> dict:
    roles = {
        "Category": {"projections": [{**projection("Column", category[0], category[1]), "active": True}]},
        "Y": {"projections": [projection("Measure", "Medidas", measure)]},
    }
    payload = visual(name, "barChart", x, y, w, h, roles, title, tab=tab)
    payload["visual"]["query"]["sortDefinition"] = {"sort": [{"field": expression("Measure", "Medidas", measure), "direction": "Descending"}]}
    return payload


def line_chart(name: str, category: tuple[str, str], measure: str, x: int, y: int, w: int, h: int, title: str, tab: int) -> dict:
    roles = {
        "Category": {"projections": [{**projection("Column", category[0], category[1]), "active": True}]},
        "Y": {"projections": [projection("Measure", "Medidas", measure)]},
    }
    payload = visual(name, "lineChart", x, y, w, h, roles, title, tab=tab)
    payload["visual"]["query"]["sortDefinition"] = {"sort": [{"field": expression("Column", category[0], category[1]), "direction": "Ascending"}]}
    return payload


def generate_report() -> None:
    write_json(ROOT / "MovimentacoesLinkedIn.pbip", {
        "version": "1.0",
        "artifacts": [{"report": {"path": "MovimentacoesLinkedIn.Report"}}],
        "settings": {"enableAutoRecovery": True},
    })
    write_json(REPORT / "definition.pbir", {
        "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definitionProperties/2.0.0/schema.json",
        "version": "4.0",
        "datasetReference": {"byPath": {"path": "../MovimentacoesLinkedIn.SemanticModel"}},
    })
    write_json(REPORT / ".platform", {
        "$schema": "https://developer.microsoft.com/json-schemas/fabric/gitIntegration/platformProperties/2.0.0/schema.json",
        "metadata": {"type": "Report", "displayName": "Movimentações LinkedIn"},
        "config": {"version": "2.0", "logicalId": str(uuid.uuid4())},
    })
    write_json(REPORT / "definition" / "version.json", {
        "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/versionMetadata/1.0.0/schema.json",
        "version": "2.0.0",
    })
    write_json(REPORT / "definition" / "report.json", {
        "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/report/3.3.0/schema.json",
        "themeCollection": {"customTheme": {"name": "TemaMovimentacoesLinkedIn.json", "reportVersionAtImport": {"visual": "2.6.0", "report": "3.1.0", "page": "2.3.0"}, "type": "RegisteredResources"}},
        "resourcePackages": [{"name": "RegisteredResources", "type": "RegisteredResources", "items": [{"name": "TemaMovimentacoesLinkedIn.json", "path": "TemaMovimentacoesLinkedIn.json", "type": "CustomTheme"}]}],
        "settings": {"useStylableVisualContainerHeader": True, "exportDataMode": "AllowSummarized", "defaultDrillFilterOtherVisuals": True, "allowChangeFilterTypes": True, "useEnhancedTooltips": True},
    })

    theme = {
        "name": "Movimentações LinkedIn",
        "dataColors": ["#2A78D6", "#EB6834", "#1BAF7A", "#EDA100", "#E87BA4", "#008300", "#4A3AA7", "#E34948"],
        "background": "#F9F9F7", "foreground": "#0B0B0B", "tableAccent": "#2A78D6",
        "good": "#0CA30C", "neutral": "#898781", "bad": "#D03B3B", "maximum": "#184F95", "center": "#F0EFEC", "minimum": "#CDE2FB",
        "textClasses": {"callout": {"fontFace": "Segoe UI Semibold", "fontSize": 28, "color": "#0B0B0B"}, "title": {"fontFace": "Segoe UI Semibold", "fontSize": 13, "color": "#0B0B0B"}, "label": {"fontFace": "Segoe UI", "fontSize": 11, "color": "#52514E"}},
        "visualStyles": {
            "*": {"*": {"background": [{"show": True, "color": {"solid": {"color": "#FCFCFB"}}, "transparency": 0}], "border": [{"show": True, "color": {"solid": {"color": "#E1E0D9"}}, "radius": 8}], "title": [{"show": True, "fontFamily": "Segoe UI Semibold", "fontSize": 13, "fontColor": {"solid": {"color": "#0B0B0B"}}}]}},
            "tableEx": {"*": {"columnHeaders": [{"autoSizeColumnWidth": True, "columnAdjustment": "growToFit"}]}},
            "pivotTable": {"*": {"columnHeaders": [{"autoSizeColumnWidth": True, "columnAdjustment": "growToFit"}]}},
        },
    }
    write_json(REPORT / "StaticResources" / "RegisteredResources" / "TemaMovimentacoesLinkedIn.json", theme)

    pages = []
    page_specs = [
        ("01_resumo_mensal", "Resumo mensal"),
        ("02_movimentacoes", "Movimentações"),
        ("03_perfis_vinculos", "Perfis e vínculos"),
        ("04_historico", "Histórico"),
        ("05_qualidade_dados", "Qualidade dos dados"),
        ("06_metodologia", "Metodologia"),
        ("07_detalhe_perfil", "Detalhe do perfil"),
    ]
    for page_id, display in page_specs:
        page_dir = PAGES / page_id
        if page_dir.exists():
            shutil.rmtree(page_dir)
        (page_dir / "visuals").mkdir(parents=True)
        page_json = {"$schema": SCHEMA_PAGE, "name": page_id, "displayName": display, "displayOption": "FitToPage", "height": 720, "width": 1280}
        if page_id == "07_detalhe_perfil":
            page_json["visibility"] = "HiddenInViewMode"
        write_json(page_dir / "page.json", page_json)
        pages.append(page_id)

    page_visuals: dict[str, list[dict]] = {page: [] for page, _ in page_specs}
    page_visuals["01_resumo_mensal"] = [
        textbox("10000000000000000001", "Movimentações profissionais", 24, 16, 520, 42, 26),
        textbox("10000000000000000002", "Acompanhe alterações de empresa, cargo e vínculos entre snapshots mensais.", 24, 58, 760, 30, 11),
        slicer("10000000000000000003", "SeletorComparativo", "Comparativo", 820, 20, 430, 70, "Comparativo", 100),
        card("10000000000000000004", ["Perfis Comparáveis", "Perfis com Movimentação", "Total de Movimentações", "Novos Perfis", "Perfis Ausentes", "Correspondências Ambíguas"], 24, 106, 1226, 132, 200),
        bar_chart("10000000000000000005", ("DimTipoOcorrencia", "Tipo de ocorrência"), "Quantidade de Eventos", 24, 258, 480, 220, "Movimentações por tipo", 300),
        table_visual("10000000000000000006", [("DimStatusPerfil", "Status do perfil"), ("Medidas", "Quantidade de Perfis por Status", "Measure")], 524, 258, 300, 220, "Perfis por status", 400),
        table_visual("10000000000000000007", [("FatoEvento", "Nome"), ("FatoEvento", "Tipo de ocorrência"), ("FatoEvento", "Narrativa"), ("FatoEvento", "Confiança")], 844, 258, 406, 438, "Últimas movimentações", 500),
        table_visual("10000000000000000008", [("FatoEvento", "Nome"), ("FatoEvento", "Narrativa"), ("FatoEvento", "Empresa anterior"), ("FatoEvento", "Empresa atual")], 24, 498, 800, 198, "Movimentações detectadas", 600),
    ]
    page_visuals["02_movimentacoes"] = [
        textbox("20000000000000000001", "Movimentações", 24, 16, 500, 42, 26),
        slicer("20000000000000000002", "SeletorComparativo", "Comparativo", 820, 20, 430, 70, "Comparativo", 100),
        slicer("20000000000000000003", "DimTipoOcorrencia", "Tipo de ocorrência", 24, 82, 290, 80, "Tipo de ocorrência", 200),
        slicer("20000000000000000004", "DimPerfil", "Nome", 330, 82, 290, 80, "Pessoa", 300),
        slicer("20000000000000000005", "FatoEvento", "Empresa atual", 636, 82, 290, 80, "Empresa atual", 400),
        card("20000000000000000006", ["Total de Movimentações", "Perfis com Movimentação", "Taxa de Movimentação", "Total de Correções"], 942, 82, 308, 184, 500),
        bar_chart("20000000000000000007", ("FatoEvento", "Empresa atual"), "Quantidade de Eventos", 24, 182, 440, 210, "Empresas de destino", 600),
        bar_chart("20000000000000000008", ("FatoEvento", "Cargo atual"), "Quantidade de Eventos", 484, 182, 440, 210, "Cargos de destino", 700),
        table_visual("20000000000000000009", [("FatoEvento", "Nome"), ("FatoEvento", "Tipo de ocorrência"), ("FatoEvento", "Empresa anterior"), ("FatoEvento", "Empresa atual"), ("FatoEvento", "Cargo anterior"), ("FatoEvento", "Cargo atual"), ("FatoEvento", "Narrativa"), ("FatoEvento", "Confiança")], 24, 412, 1226, 284, "Detalhamento das ocorrências", 800),
    ]
    page_visuals["03_perfis_vinculos"] = [
        textbox("30000000000000000001", "Perfis e vínculos", 24, 16, 500, 42, 26),
        slicer("30000000000000000002", "SeletorComparativo", "Comparativo", 820, 20, 430, 70, "Comparativo", 100),
        card("30000000000000000003", ["Total de Perfis", "Novos Perfis", "Perfis Ausentes", "Total de Vínculos", "Vínculos Atuais"], 24, 104, 1226, 132, 200),
        table_visual("30000000000000000004", [("FatoStatusPerfil", "Nome"), ("FatoStatusPerfil", "Status do perfil"), ("FatoStatusPerfil", "Data Snapshot Atual")], 24, 260, 460, 436, "Status dos perfis", 300),
        table_visual("30000000000000000005", [("FatoVinculoSnapshot", "Nome"), ("FatoVinculoSnapshot", "Empresa"), ("FatoVinculoSnapshot", "Cargo"), ("FatoVinculoSnapshot", "Início rótulo"), ("FatoVinculoSnapshot", "Fim rótulo"), ("FatoVinculoSnapshot", "Tipo")], 504, 260, 746, 436, "Vínculos por perfil", 400),
    ]
    page_visuals["04_historico"] = [
        textbox("40000000000000000001", "Histórico", 24, 16, 500, 42, 26),
        line_chart("40000000000000000002", ("DimSnapshot", "Data Snapshot"), "Quantidade de Eventos Histórico", 24, 92, 760, 290, "Movimentações ao longo do tempo", 100),
        bar_chart("40000000000000000003", ("DimTipoOcorrencia", "Tipo de ocorrência"), "Quantidade de Eventos Histórico", 804, 92, 446, 290, "Eventos por tipo", 200),
        table_visual("40000000000000000004", [("FatoEvento", "Data Snapshot Atual"), ("FatoEvento", "Nome"), ("FatoEvento", "Tipo de ocorrência"), ("FatoEvento", "Narrativa")], 24, 406, 1226, 290, "Tabela histórica", 300),
    ]
    page_visuals["05_qualidade_dados"] = [
        textbox("50000000000000000001", "Qualidade dos dados", 24, 16, 500, 42, 26),
        slicer("50000000000000000002", "SeletorComparativo", "Comparativo", 820, 20, 430, 70, "Comparativo", 100),
        card("50000000000000000003", ["Problemas de Qualidade", "Total de Correções", "Correspondências Ambíguas"], 24, 104, 600, 132, 200),
        bar_chart("50000000000000000004", ("FatoQualidadeDados", "Código do problema"), "Problemas de Qualidade", 644, 104, 606, 250, "Problemas por tipo", 300),
        table_visual("50000000000000000005", [("FatoQualidadeDados", "Severidade"), ("FatoQualidadeDados", "Nome"), ("FatoQualidadeDados", "Empresa"), ("FatoQualidadeDados", "Código do problema"), ("FatoQualidadeDados", "Descrição"), ("FatoQualidadeDados", "Planilha"), ("FatoQualidadeDados", "Linha de origem")], 24, 378, 1226, 318, "Detalhamento da qualidade", 400),
    ]
    page_visuals["06_metodologia"] = [
        textbox("60000000000000000001", "Metodologia", 24, 16, 500, 42, 26),
        textbox("60000000000000000002", "Como o comparativo funciona", 24, 92, 500, 36, 18),
        textbox("60000000000000000003", "Cada pasta datada representa um snapshot imutável. O relatório compara cada snapshot somente com o imediatamente anterior. Perfis novos e ausentes são status de monitoramento, não movimentações profissionais.", 24, 134, 580, 94, 12),
        textbox("60000000000000000004", "Regras de correspondência", 644, 92, 500, 36, 18),
        textbox("60000000000000000005", "Os vínculos são comparados por empresa, cargo, início, fim e tipo. O identificador da empresa tem prioridade sobre o nome. Quando há mais de uma correspondência plausível, o caso é marcado como Correspondência ambígua e nenhuma movimentação é inferida.", 644, 134, 582, 110, 12),
        textbox("60000000000000000006", "Tipos de ocorrência", 24, 270, 500, 36, 18),
        table_visual("60000000000000000007", [("DimTipoOcorrencia", "Tipo de ocorrência"), ("DimTipoOcorrencia", "Grupo da ocorrência")], 24, 312, 580, 286, "Dicionário de ocorrências", 100),
        textbox("60000000000000000008", "Rotina mensal", 644, 270, 500, 36, 18),
        textbox("60000000000000000009", "1. Crie dados/snapshots/AAAA-MM-DD.\n2. Copie o XLSX com o mesmo nome e estrutura.\n3. Não altere snapshots anteriores.\n4. Abra o PBIP e selecione Atualizar.\n5. Revise a página Qualidade dos dados antes de divulgar resultados.", 644, 312, 582, 180, 12),
        textbox("60000000000000000010", "Limitação: o relatório detecta mudanças observadas nos snapshots; ele não confirma informações que não estejam presentes na fonte do LinkedIn.", 644, 516, 582, 82, 12),
    ]
    page_visuals["07_detalhe_perfil"] = [
        textbox("70000000000000000001", "Detalhe do perfil", 24, 16, 500, 42, 26),
        table_visual("70000000000000000002", [("DimPerfil", "Nome"), ("DimPerfil", "URL LinkedIn"), ("DimPerfil", "Headline"), ("DimPerfil", "Localização")], 24, 88, 1226, 150, "Perfil", 100),
        table_visual("70000000000000000003", [("FatoVinculoSnapshot", "Data Snapshot"), ("FatoVinculoSnapshot", "Empresa"), ("FatoVinculoSnapshot", "Cargo"), ("FatoVinculoSnapshot", "Início rótulo"), ("FatoVinculoSnapshot", "Fim rótulo"), ("FatoVinculoSnapshot", "Tipo")], 24, 260, 600, 436, "Histórico de vínculos", 200),
        table_visual("70000000000000000004", [("FatoEvento", "Data Snapshot Atual"), ("FatoEvento", "Tipo de ocorrência"), ("FatoEvento", "Narrativa"), ("FatoEvento", "Confiança")], 644, 260, 606, 210, "Ocorrências", 300),
        table_visual("70000000000000000005", [("FatoQualidadeDados", "Severidade"), ("FatoQualidadeDados", "Código do problema"), ("FatoQualidadeDados", "Descrição")], 644, 490, 606, 206, "Alertas de qualidade", 400),
    ]

    for page_id, visuals in page_visuals.items():
        for item in visuals:
            write_json(PAGES / page_id / "visuals" / item["name"] / "visual.json", item)

    write_json(PAGES / "pages.json", {
        "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/pagesMetadata/1.0.0/schema.json",
        "pageOrder": pages,
        "activePageName": pages[0],
    })


def main() -> None:
    generate_semantic_model()
    generate_report()
    print(ROOT / "MovimentacoesLinkedIn.pbip")


if __name__ == "__main__":
    main()
