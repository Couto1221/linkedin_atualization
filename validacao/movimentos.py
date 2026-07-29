"""Regras determinísticas de leitura e comparação dos snapshots do LinkedIn."""

from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path
import hashlib
import re
import unicodedata
from typing import Any, Iterable

import openpyxl

ARQUIVO_PADRAO = "linkedin_perfis_cliente.xlsx"
COLUNAS_RESUMO = (
    "Nome",
    "Headline",
    "Localizacao",
    "Conexoes",
    "URL LinkedIn",
    "Empresa Atual",
    "Cargo Atual",
    "Desde",
    "Empresa Anterior",
    "Cargo Anterior",
    "Saiu em",
    "Qtd Experiencias",
)
COLUNAS_HISTORICO = (
    "Nome",
    "Empresa",
    "Company ID",
    "Cargo",
    "Inicio",
    "Fim",
    "Duracao",
    "Tipo",
)

MESES_EN = {
    "jan": 1,
    "feb": 2,
    "mar": 3,
    "apr": 4,
    "may": 5,
    "jun": 6,
    "jul": 7,
    "aug": 8,
    "sep": 9,
    "oct": 10,
    "nov": 11,
    "dec": 12,
}
MESES_PT = {
    1: "jan",
    2: "fev",
    3: "mar",
    4: "abr",
    5: "mai",
    6: "jun",
    7: "jul",
    8: "ago",
    9: "set",
    10: "out",
    11: "nov",
    12: "dez",
}
TIPOS_PT = {
    "FULL-TIME": "Tempo integral",
    "PART-TIME": "Meio período",
    "INTERNSHIP": "Estágio",
    "CONTRACT": "Contrato",
    "PERMANENT FULL-TIME": "Tempo integral permanente",
    "SELF-EMPLOYED": "Autônomo",
    "FREELANCE": "Freelance",
    "INDIRECT CONTRACT": "Contrato indireto",
}


def limpar_texto(valor: Any) -> str:
    if valor is None:
        return ""
    texto = str(valor).replace("\xa0", " ").replace("\r", " ").replace("\n", " ")
    return re.sub(r"\s+", " ", texto).strip()


def normalizar_texto(valor: Any) -> str:
    texto = limpar_texto(valor)
    texto = unicodedata.normalize("NFKC", texto).upper()
    texto = re.sub(r"[‐‑‒–—―]", "-", texto)
    texto = re.sub(r"\s*([/&|,+;:])\s*", r"\1", texto)
    return re.sub(r"\s+", " ", texto).strip()


def normalizar_url_linkedin(valor: Any) -> str:
    url = limpar_texto(valor)
    if not url:
        return ""
    url = re.sub(r"[?#].*$", "", url).rstrip("/")
    url = re.sub(r"^http://", "https://", url, flags=re.IGNORECASE)
    url = re.sub(r"^https://(?:[a-z]{2}\.)?linkedin\.com", "https://www.linkedin.com", url, flags=re.IGNORECASE)
    return url.lower()


def traduzir_tipo(valor: Any) -> str:
    normalizado = normalizar_texto(valor)
    return TIPOS_PT.get(normalizado, limpar_texto(valor) or "Não informado")


@dataclass(frozen=True)
class DataLinkedIn:
    bruto: str
    token: str
    data_minima: date | None
    data_maxima: date | None
    data_representativa: date | None
    precisao: str
    estado: str
    rotulo: str
    valida: bool


def interpretar_data_linkedin(valor: Any) -> DataLinkedIn:
    bruto = limpar_texto(valor)
    if not bruto:
        return DataLinkedIn(bruto, "", None, None, None, "Não informada", "Ausente", "Não informada", True)
    if normalizar_texto(bruto) == "PRESENT":
        return DataLinkedIn(bruto, "ATUAL", None, None, None, "Atual", "Atual", "Atual", True)
    anual = re.fullmatch(r"(19|20)\d{2}", bruto)
    if anual:
        ano = int(bruto)
        return DataLinkedIn(bruto, bruto, date(ano, 1, 1), date(ano, 12, 31), date(ano, 1, 1), "Ano", "Encerrada", bruto, True)
    mensal = re.fullmatch(r"([A-Za-z]{3})\s+((?:19|20)\d{2})", bruto)
    if mensal and mensal.group(1).lower() in MESES_EN:
        mes = MESES_EN[mensal.group(1).lower()]
        ano = int(mensal.group(2))
        primeiro = date(ano, mes, 1)
        if mes == 12:
            proximo = date(ano + 1, 1, 1)
        else:
            proximo = date(ano, mes + 1, 1)
        ultimo = date.fromordinal(proximo.toordinal() - 1)
        token = f"{ano:04d}-{mes:02d}"
        return DataLinkedIn(bruto, token, primeiro, ultimo, primeiro, "Mês", "Encerrada", f"{MESES_PT[mes]}/{ano}", True)
    return DataLinkedIn(bruto, f"INVALIDA|{normalizar_texto(bruto)}", None, None, None, "Inválida", "Inválida", bruto, False)


def chave_empresa(company_id: Any, empresa: Any) -> str:
    identificador = limpar_texto(company_id)
    if identificador:
        return f"ID|{identificador}"
    return f"NOME|{normalizar_texto(empresa)}"


def sha256(caminho: Path) -> str:
    digest = hashlib.sha256()
    with caminho.open("rb") as arquivo:
        for bloco in iter(lambda: arquivo.read(1024 * 1024), b""):
            digest.update(bloco)
    return digest.hexdigest().upper()


def _linhas_planilha(planilha: openpyxl.worksheet.worksheet.Worksheet) -> list[dict[str, Any]]:
    linhas = planilha.iter_rows(values_only=True)
    cabecalho = tuple(limpar_texto(valor) for valor in next(linhas))
    saida = []
    for numero, valores in enumerate(linhas, start=2):
        registro = dict(zip(cabecalho, valores, strict=False))
        registro["_linha_origem"] = numero
        saida.append(registro)
    return saida


def _validar_colunas(nome_planilha: str, encontradas: Iterable[str], esperadas: Iterable[str]) -> None:
    ausentes = [coluna for coluna in esperadas if coluna not in encontradas]
    if ausentes:
        raise ValueError(f"A planilha {nome_planilha!r} não contém as colunas obrigatórias: {', '.join(ausentes)}")


@dataclass
class Snapshot:
    data_snapshot: date
    caminho: Path
    hash_sha256: str
    perfis: list[dict[str, Any]]
    vinculos: list[dict[str, Any]]
    problemas: list[dict[str, Any]] = field(default_factory=list)


def carregar_snapshot(caminho: Path, data_snapshot: date) -> Snapshot:
    workbook = openpyxl.load_workbook(caminho, read_only=True, data_only=True)
    if "Resumo Atual" not in workbook.sheetnames or "Historico Completo" not in workbook.sheetnames:
        raise ValueError(f"{caminho}: as planilhas 'Resumo Atual' e 'Historico Completo' são obrigatórias")
    resumo = _linhas_planilha(workbook["Resumo Atual"])
    historico = _linhas_planilha(workbook["Historico Completo"])
    _validar_colunas("Resumo Atual", resumo[0].keys() if resumo else (), COLUNAS_RESUMO)
    _validar_colunas("Historico Completo", historico[0].keys() if historico else (), COLUNAS_HISTORICO)

    problemas: list[dict[str, Any]] = []
    perfis_por_nome: dict[str, list[dict[str, Any]]] = defaultdict(list)
    perfis: list[dict[str, Any]] = []
    for linha in resumo:
        perfil = {
            "data_snapshot": data_snapshot,
            "chave_perfil": normalizar_url_linkedin(linha.get("URL LinkedIn")),
            "url_linkedin": limpar_texto(linha.get("URL LinkedIn")),
            "nome": limpar_texto(linha.get("Nome")),
            "nome_normalizado": normalizar_texto(linha.get("Nome")),
            "headline": limpar_texto(linha.get("Headline")),
            "localizacao": limpar_texto(linha.get("Localizacao")),
            "conexoes": linha.get("Conexoes"),
            "qtd_experiencias": linha.get("Qtd Experiencias"),
            "linha_origem": linha["_linha_origem"],
        }
        perfis.append(perfil)
        perfis_por_nome[perfil["nome_normalizado"]].append(perfil)
        if not perfil["chave_perfil"]:
            problemas.append(_problema(data_snapshot, perfil, None, "URL ausente", "Erro", "O perfil não possui URL do LinkedIn."))

    for nome, grupo in perfis_por_nome.items():
        if len(grupo) > 1:
            for perfil in grupo:
                problemas.append(_problema(data_snapshot, perfil, None, "Nome ambíguo", "Erro", f"Há {len(grupo)} perfis com o nome normalizado {nome}."))

    vinculos: list[dict[str, Any]] = []
    for linha in historico:
        candidatos = perfis_por_nome.get(normalizar_texto(linha.get("Nome")), [])
        perfil = candidatos[0] if len(candidatos) == 1 else None
        inicio = interpretar_data_linkedin(linha.get("Inicio"))
        fim = interpretar_data_linkedin(linha.get("Fim"))
        empresa = limpar_texto(linha.get("Empresa"))
        cargo = limpar_texto(linha.get("Cargo"))
        vinculo = {
            "data_snapshot": data_snapshot,
            "chave_perfil": perfil["chave_perfil"] if perfil else "",
            "nome": limpar_texto(linha.get("Nome")),
            "nome_normalizado": normalizar_texto(linha.get("Nome")),
            "empresa": empresa,
            "empresa_normalizada": normalizar_texto(empresa),
            "company_id": limpar_texto(linha.get("Company ID")),
            "chave_empresa": chave_empresa(linha.get("Company ID"), empresa),
            "cargo": cargo,
            "cargo_normalizado": normalizar_texto(cargo),
            "inicio_bruto": inicio.bruto,
            "inicio_token": inicio.token,
            "inicio_data": inicio.data_representativa,
            "inicio_precisao": inicio.precisao,
            "inicio_rotulo": inicio.rotulo,
            "fim_bruto": fim.bruto,
            "fim_token": fim.token,
            "fim_data": fim.data_representativa,
            "fim_precisao": fim.precisao,
            "fim_rotulo": fim.rotulo,
            "is_atual": fim.estado == "Atual",
            "duracao": limpar_texto(linha.get("Duracao")),
            "tipo_bruto": limpar_texto(linha.get("Tipo")),
            "tipo": traduzir_tipo(linha.get("Tipo")),
            "tipo_normalizado": normalizar_texto(linha.get("Tipo")),
            "linha_origem": linha["_linha_origem"],
        }
        vinculo["assinatura_exata"] = "|".join(
            str(vinculo[campo])
            for campo in (
                "chave_perfil",
                "chave_empresa",
                "empresa_normalizada",
                "cargo_normalizado",
                "inicio_token",
                "fim_token",
                "tipo_normalizado",
            )
        )
        vinculos.append(vinculo)

        if not perfil:
            problemas.append(_problema(data_snapshot, None, vinculo, "Nome sem correspondência", "Erro", "O vínculo não pôde ser associado de forma única ao resumo."))
        if not vinculo["company_id"]:
            problemas.append(_problema(data_snapshot, perfil, vinculo, "Company ID ausente", "Atenção", "A empresa será comparada pelo nome normalizado."))
        if inicio.precisao == "Não informada":
            problemas.append(_problema(data_snapshot, perfil, vinculo, "Início ausente", "Atenção", "A data de início não foi informada."))
        if fim.precisao == "Não informada":
            problemas.append(_problema(data_snapshot, perfil, vinculo, "Fim ausente", "Atenção", "A data de fim não foi informada."))
        if not inicio.valida or not fim.valida:
            problemas.append(_problema(data_snapshot, perfil, vinculo, "Data inválida", "Erro", "Uma data do vínculo não pôde ser interpretada."))
        if not vinculo["tipo_bruto"]:
            problemas.append(_problema(data_snapshot, perfil, vinculo, "Tipo não informado", "Informativo", "O tipo de vínculo não foi informado."))

    contagem_assinaturas = Counter(vinculo["assinatura_exata"] for vinculo in vinculos)
    ordem_assinatura: Counter[str] = Counter()
    for vinculo in vinculos:
        assinatura = vinculo["assinatura_exata"]
        ordem_assinatura[assinatura] += 1
        vinculo["ordem_duplicata"] = ordem_assinatura[assinatura]
        vinculo["is_duplicata_exata"] = contagem_assinaturas[assinatura] > 1
        vinculo["elegivel_matching"] = vinculo["ordem_duplicata"] == 1 and bool(vinculo["chave_perfil"])
        if vinculo["ordem_duplicata"] > 1:
            problemas.append(_problema(data_snapshot, None, vinculo, "Duplicata exata", "Atenção", "A linha excedente foi preservada, mas excluída do matching."))

    return Snapshot(data_snapshot, caminho, sha256(caminho), perfis, vinculos, problemas)


def descobrir_snapshots(pasta: Path) -> list[tuple[date, Path]]:
    if not pasta.exists():
        raise FileNotFoundError(f"A pasta de snapshots não existe: {pasta}")
    encontrados: list[tuple[date, Path]] = []
    for diretorio in sorted(pasta.iterdir()):
        if not diretorio.is_dir():
            continue
        try:
            data_snapshot = datetime.strptime(diretorio.name, "%Y-%m-%d").date()
        except ValueError:
            continue
        arquivos = [arquivo for arquivo in diretorio.glob("*.xlsx") if not arquivo.name.startswith("~$")]
        validos = [arquivo for arquivo in arquivos if arquivo.name == ARQUIVO_PADRAO]
        if len(validos) != 1:
            raise ValueError(f"{diretorio}: esperado exatamente um arquivo {ARQUIVO_PADRAO!r}; encontrados {len(validos)}")
        encontrados.append((data_snapshot, validos[0]))
    if not encontrados:
        raise ValueError(f"Nenhum snapshot válido foi encontrado em {pasta}")
    datas = [item[0] for item in encontrados]
    if len(datas) != len(set(datas)):
        raise ValueError("Foram encontradas datas de snapshot duplicadas")
    return encontrados


def carregar_snapshots(pasta: Path) -> list[Snapshot]:
    return [carregar_snapshot(caminho, data_snapshot) for data_snapshot, caminho in descobrir_snapshots(pasta)]


def _problema(data_snapshot: date, perfil: dict[str, Any] | None, vinculo: dict[str, Any] | None, codigo: str, severidade: str, descricao: str) -> dict[str, Any]:
    return {
        "data_snapshot": data_snapshot,
        "chave_perfil": (perfil or {}).get("chave_perfil") or (vinculo or {}).get("chave_perfil", ""),
        "nome": (perfil or {}).get("nome") or (vinculo or {}).get("nome", ""),
        "empresa": (vinculo or {}).get("empresa", ""),
        "linha_origem": (vinculo or {}).get("linha_origem") or (perfil or {}).get("linha_origem"),
        "codigo": codigo,
        "severidade": severidade,
        "descricao": descricao,
    }


def _mesma_empresa(anterior: dict[str, Any], atual: dict[str, Any]) -> bool:
    id_anterior = anterior["company_id"]
    id_atual = atual["company_id"]
    if id_anterior and id_atual:
        return id_anterior == id_atual
    return anterior["empresa_normalizada"] == atual["empresa_normalizada"]


def pontuar_correspondencia(anterior: dict[str, Any], atual: dict[str, Any]) -> int | None:
    if anterior["company_id"] and atual["company_id"] and anterior["company_id"] != atual["company_id"]:
        return None
    pontos = 0
    if _mesma_empresa(anterior, atual):
        pontos += 35
    if anterior["cargo_normalizado"] == atual["cargo_normalizado"]:
        pontos += 25
    if anterior["inicio_token"] == atual["inicio_token"] and anterior["inicio_token"]:
        pontos += 20
    if anterior["fim_token"] == atual["fim_token"]:
        pontos += 10
    if anterior["tipo_normalizado"] == atual["tipo_normalizado"]:
        pontos += 5
    if _periodos_compativeis(anterior, atual):
        pontos += 5
    return pontos


def _periodos_compativeis(anterior: dict[str, Any], atual: dict[str, Any]) -> bool:
    inicio_a = interpretar_data_linkedin(anterior["inicio_bruto"])
    fim_a = interpretar_data_linkedin(anterior["fim_bruto"])
    inicio_b = interpretar_data_linkedin(atual["inicio_bruto"])
    fim_b = interpretar_data_linkedin(atual["fim_bruto"])
    if inicio_a.data_minima and fim_b.data_maxima and inicio_a.data_minima > fim_b.data_maxima:
        return False
    if inicio_b.data_minima and fim_a.data_maxima and inicio_b.data_minima > fim_a.data_maxima:
        return False
    return True


def _melhor_correspondencia(anteriores: list[dict[str, Any]], atuais: list[dict[str, Any]], limite: int = 70, margem: int = 15) -> tuple[list[tuple[int, int, int]], set[int], set[int]]:
    candidatos: dict[tuple[int, int], int] = {}
    for i, anterior in enumerate(anteriores):
        for j, atual in enumerate(atuais):
            pontos = pontuar_correspondencia(anterior, atual)
            if pontos is not None:
                candidatos[(i, j)] = pontos

    melhores_a: dict[int, tuple[int, int, int]] = {}
    melhores_b: dict[int, tuple[int, int, int]] = {}
    ambiguos_a: set[int] = set()
    ambiguos_b: set[int] = set()

    for i in range(len(anteriores)):
        ranking = sorted(((pontos, j) for (ia, j), pontos in candidatos.items() if ia == i), reverse=True)
        if ranking and ranking[0][0] >= limite:
            if len(ranking) == 1 or ranking[0][0] - ranking[1][0] >= margem:
                melhores_a[i] = (i, ranking[0][1], ranking[0][0])
            else:
                ambiguos_a.add(i)
    for j in range(len(atuais)):
        ranking = sorted(((pontos, i) for (i, jb), pontos in candidatos.items() if jb == j), reverse=True)
        if ranking and ranking[0][0] >= limite:
            if len(ranking) == 1 or ranking[0][0] - ranking[1][0] >= margem:
                melhores_b[j] = (ranking[0][1], j, ranking[0][0])
            else:
                ambiguos_b.add(j)

    correspondencias = []
    for i, item in melhores_a.items():
        j = item[1]
        if melhores_b.get(j, (None,))[0] == i:
            correspondencias.append(item)
    return correspondencias, ambiguos_a, ambiguos_b


def _chave_evento(data_atual: date, chave_perfil: str, tipo: str, indice: int) -> str:
    base = f"{data_atual.isoformat()}|{chave_perfil}|{tipo}|{indice}"
    return hashlib.sha1(base.encode("utf-8"), usedforsecurity=False).hexdigest()


def _evento(data_anterior: date, data_atual: date, perfil: dict[str, Any], tipo: str, grupo: str, narrativa: str, anterior: dict[str, Any] | None = None, atual: dict[str, Any] | None = None, confianca: str = "Alta", precisao: str = "Mês") -> dict[str, Any]:
    return {
        "data_snapshot_anterior": data_anterior,
        "data_snapshot_atual": data_atual,
        "chave_perfil": perfil["chave_perfil"],
        "nome": perfil["nome"],
        "tipo_ocorrencia": tipo,
        "grupo_ocorrencia": grupo,
        "narrativa": narrativa,
        "empresa_anterior": (anterior or {}).get("empresa", ""),
        "empresa_atual": (atual or {}).get("empresa", ""),
        "cargo_anterior": (anterior or {}).get("cargo", ""),
        "cargo_atual": (atual or {}).get("cargo", ""),
        "inicio_anterior": (anterior or {}).get("inicio_rotulo", ""),
        "inicio_atual": (atual or {}).get("inicio_rotulo", ""),
        "fim_anterior": (anterior or {}).get("fim_rotulo", ""),
        "fim_atual": (atual or {}).get("fim_rotulo", ""),
        "confianca": confianca,
        "precisao_temporal": precisao,
        "is_movimentacao": grupo == "Movimentação profissional",
        "is_correcao": grupo == "Correção de dados",
        "is_ambiguidade": grupo == "Indeterminação",
    }


def _eventos_par_correspondido(data_anterior: date, data_atual: date, perfil: dict[str, Any], anterior: dict[str, Any], atual: dict[str, Any]) -> list[dict[str, Any]]:
    eventos: list[dict[str, Any]] = []
    mesmo_cargo = anterior["cargo_normalizado"] == atual["cargo_normalizado"]
    mesma_empresa = _mesma_empresa(anterior, atual)

    if anterior["is_atual"] and not atual["is_atual"] and atual["fim_token"]:
        eventos.append(_evento(data_anterior, data_atual, perfil, "Término de vínculo", "Movimentação profissional", f"{perfil['nome']} encerrou o vínculo como {atual['cargo']} na {atual['empresa']} em {atual['fim_rotulo']}.", anterior, atual, precisao=atual["fim_precisao"]))
    elif not anterior["is_atual"] and atual["is_atual"]:
        eventos.append(_evento(data_anterior, data_atual, perfil, "Reabertura de vínculo", "Movimentação profissional", f"O vínculo de {perfil['nome']} como {atual['cargo']} na {atual['empresa']} voltou a constar como atual.", anterior, atual))

    if not mesma_empresa and not mesmo_cargo:
        eventos.append(_evento(data_anterior, data_atual, perfil, "Mudança de empresa e cargo", "Movimentação profissional", f"{perfil['nome']} mudou da {anterior['empresa']} para a {atual['empresa']}; o cargo passou de {anterior['cargo']} para {atual['cargo']}.", anterior, atual))
    elif not mesma_empresa:
        eventos.append(_evento(data_anterior, data_atual, perfil, "Mudança de empresa", "Movimentação profissional", f"{perfil['nome']} mudou da {anterior['empresa']} para a {atual['empresa']}, mantendo o cargo de {atual['cargo']}.", anterior, atual))
    elif not mesmo_cargo:
        eventos.append(_evento(data_anterior, data_atual, perfil, "Alteração de cargo", "Movimentação profissional", f"{perfil['nome']} passou de {anterior['cargo']} para {atual['cargo']} na {atual['empresa']}.", anterior, atual))

    correcoes = []
    if anterior["company_id"] and atual["company_id"] and anterior["company_id"] == atual["company_id"] and anterior["empresa"] != atual["empresa"]:
        correcoes.append(("Correção do nome da empresa", f"O nome da empresa foi corrigido de “{anterior['empresa']}” para “{atual['empresa']}”, mantendo o mesmo ID da empresa."))
    if anterior["company_id"] != atual["company_id"] and anterior["empresa_normalizada"] == atual["empresa_normalizada"]:
        correcoes.append(("Correção do identificador da empresa", f"O identificador da empresa {atual['empresa']} foi atualizado sem indicar movimentação profissional."))
    campos = []
    for campo, rotulo in (("inicio_token", "início"), ("fim_token", "fim"), ("tipo_normalizado", "tipo")):
        if anterior[campo] != atual[campo]:
            if campo == "fim_token" and (anterior["is_atual"] != atual["is_atual"]):
                continue
            campos.append(rotulo)
    if campos:
        correcoes.append(("Correção de dados do vínculo", f"Foram corrigidos os campos {', '.join(campos)} do vínculo de {perfil['nome']} como {atual['cargo']} na {atual['empresa']}."))
    for tipo, narrativa in correcoes:
        eventos.append(_evento(data_anterior, data_atual, perfil, tipo, "Correção de dados", narrativa, anterior, atual, confianca="Exata"))
    return eventos


def comparar_snapshots(anterior: Snapshot, atual: Snapshot) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    perfis_ant = {perfil["chave_perfil"]: perfil for perfil in anterior.perfis if perfil["chave_perfil"]}
    perfis_atuais = {perfil["chave_perfil"]: perfil for perfil in atual.perfis if perfil["chave_perfil"]}
    chaves = sorted(set(perfis_ant) | set(perfis_atuais))
    status = []
    eventos: list[dict[str, Any]] = []

    vinculos_ant: dict[str, list[dict[str, Any]]] = defaultdict(list)
    vinculos_atuais: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for vinculo in anterior.vinculos:
        if vinculo["elegivel_matching"]:
            vinculos_ant[vinculo["chave_perfil"]].append(vinculo)
    for vinculo in atual.vinculos:
        if vinculo["elegivel_matching"]:
            vinculos_atuais[vinculo["chave_perfil"]].append(vinculo)

    for chave in chaves:
        perfil_ant = perfis_ant.get(chave)
        perfil_atual = perfis_atuais.get(chave)
        if perfil_ant and perfil_atual:
            nome_status = "Perfil comparável"
        elif perfil_atual:
            nome_status = "Novo perfil"
        else:
            nome_status = "Perfil ausente"
        perfil = perfil_atual or perfil_ant
        status.append({
            "data_snapshot_anterior": anterior.data_snapshot,
            "data_snapshot_atual": atual.data_snapshot,
            "chave_perfil": chave,
            "nome": perfil["nome"],
            "status_perfil": nome_status,
        })
        if nome_status != "Perfil comparável":
            continue

        antigos = vinculos_ant.get(chave, [])
        novos = vinculos_atuais.get(chave, [])
        pares, ambiguos_ant, ambiguos_atuais = _melhor_correspondencia(antigos, novos)
        usados_ant = {i for i, _, _ in pares}
        usados_atuais = {j for _, j, _ in pares}

        if ambiguos_ant or ambiguos_atuais:
            eventos.append(_evento(anterior.data_snapshot, atual.data_snapshot, perfil, "Correspondência ambígua", "Indeterminação", f"Não foi possível determinar com segurança a correspondência entre {len(ambiguos_ant) or len(antigos)} vínculo(s) anterior(es) e {len(ambiguos_atuais) or len(novos)} vínculo(s) atual(is) de {perfil['nome']}; nenhuma movimentação foi inferida para o conjunto.", confianca="Ambígua", precisao="Período incerto"))

        for i, j, _ in pares:
            eventos.extend(_eventos_par_correspondido(anterior.data_snapshot, atual.data_snapshot, perfil, antigos[i], novos[j]))

        for j, vinculo in enumerate(novos):
            if j in usados_atuais or j in ambiguos_atuais:
                continue
            inicio = interpretar_data_linkedin(vinculo["inicio_bruto"])
            if inicio.data_minima and inicio.data_minima > anterior.data_snapshot:
                eventos.append(_evento(anterior.data_snapshot, atual.data_snapshot, perfil, "Início de vínculo", "Movimentação profissional", f"{perfil['nome']} iniciou um vínculo como {vinculo['cargo']} na {vinculo['empresa']} em {vinculo['inicio_rotulo']}.", atual=vinculo, precisao=vinculo["inicio_precisao"]))
            else:
                eventos.append(_evento(anterior.data_snapshot, atual.data_snapshot, perfil, "Vínculo incluído no histórico", "Correção de dados", f"O vínculo de {perfil['nome']} como {vinculo['cargo']} na {vinculo['empresa']} foi incluído no histórico; a data informada indica que ele já existia antes deste comparativo.", atual=vinculo, precisao="Período incerto"))
        for i, vinculo in enumerate(antigos):
            if i in usados_ant or i in ambiguos_ant:
                continue
            eventos.append(_evento(anterior.data_snapshot, atual.data_snapshot, perfil, "Vínculo removido do histórico", "Correção de dados", f"O vínculo de {perfil['nome']} como {vinculo['cargo']} na {vinculo['empresa']} deixou de constar no histórico; não foi inferido um término profissional.", anterior=vinculo, precisao="Período incerto"))

    for indice, evento in enumerate(eventos, start=1):
        evento["chave_evento"] = _chave_evento(atual.data_snapshot, evento["chave_perfil"], evento["tipo_ocorrencia"], indice)
    return status, eventos


def gerar_resultados(snapshots: list[Snapshot]) -> dict[str, list[dict[str, Any]]]:
    status: list[dict[str, Any]] = []
    eventos: list[dict[str, Any]] = []
    if snapshots:
        inicial = snapshots[0]
        for perfil in inicial.perfis:
            status.append({
                "data_snapshot_anterior": None,
                "data_snapshot_atual": inicial.data_snapshot,
                "chave_perfil": perfil["chave_perfil"],
                "nome": perfil["nome"],
                "status_perfil": "Snapshot inicial",
            })
    for anterior, atual in zip(snapshots, snapshots[1:]):
        status_par, eventos_par = comparar_snapshots(anterior, atual)
        status.extend(status_par)
        eventos.extend(eventos_par)
    return {
        "status": status,
        "eventos": eventos,
        "problemas": [problema for snapshot in snapshots for problema in snapshot.problemas],
    }


def chave_snapshot(data_snapshot: date | None) -> int | None:
    return int(data_snapshot.strftime("%Y%m%d")) if data_snapshot else None


def gerar_tabelas_powerbi(pasta: Path) -> dict[str, "pandas.DataFrame"]:
    """Materializa todas as tabelas do modelo em DataFrames para Python.Execute."""
    import pandas

    snapshots = carregar_snapshots(pasta)
    resultados = gerar_resultados(snapshots)
    ultimo = snapshots[-1].data_snapshot
    anterior_por_data = {atual.data_snapshot: anterior.data_snapshot for anterior, atual in zip(snapshots, snapshots[1:])}

    linhas_snapshot = []
    for ordem, snapshot in enumerate(snapshots, start=1):
        anterior = anterior_por_data.get(snapshot.data_snapshot)
        linhas_snapshot.append({
            "Chave Snapshot": chave_snapshot(snapshot.data_snapshot),
            "Data Snapshot": snapshot.data_snapshot,
            "Mês/Ano": f"{MESES_PT[snapshot.data_snapshot.month]}/{snapshot.data_snapshot.year}",
            "Ano": snapshot.data_snapshot.year,
            "Ordem": ordem,
            "Chave Snapshot Anterior": chave_snapshot(anterior),
            "Data Snapshot Anterior": anterior,
            "Rótulo Comparativo": f"{MESES_PT[anterior.month]}/{anterior.year} → {MESES_PT[snapshot.data_snapshot.month]}/{snapshot.data_snapshot.year}" if anterior else "Snapshot inicial — sem comparação",
            "É Snapshot Inicial": anterior is None,
            "É Mais Recente": snapshot.data_snapshot == ultimo,
            "Caminho Arquivo": str(snapshot.caminho),
            "Hash SHA256": snapshot.hash_sha256,
        })

    linhas_seletor = [{"Chave Seleção": -1, "Comparativo": "Comparativo mais recente", "Ordem": 0, "Chave Snapshot Atual": chave_snapshot(ultimo)}]
    for linha in linhas_snapshot:
        if not linha["É Snapshot Inicial"]:
            linhas_seletor.append({
                "Chave Seleção": linha["Chave Snapshot"],
                "Comparativo": linha["Rótulo Comparativo"],
                "Ordem": linha["Ordem"],
                "Chave Snapshot Atual": linha["Chave Snapshot"],
            })

    linhas_perfil_snapshot = []
    linhas_vinculo_snapshot = []
    linhas_qualidade = []
    for snapshot in snapshots:
        chave_snap = chave_snapshot(snapshot.data_snapshot)
        for perfil in snapshot.perfis:
            linhas_perfil_snapshot.append({
                "Chave Snapshot": chave_snap,
                "Data Snapshot": snapshot.data_snapshot,
                "Chave Perfil": perfil["chave_perfil"],
                "Nome": perfil["nome"],
                "URL LinkedIn": perfil["url_linkedin"],
                "Headline": perfil["headline"],
                "Localização": perfil["localizacao"],
                "Conexões": perfil["conexoes"],
                "Quantidade de experiências": perfil["qtd_experiencias"],
                "Linha de origem": perfil["linha_origem"],
            })
        for vinculo in snapshot.vinculos:
            linhas_vinculo_snapshot.append({
                "Chave Vínculo Snapshot": f"{chave_snap}|{vinculo['linha_origem']}",
                "Chave Snapshot": chave_snap,
                "Data Snapshot": snapshot.data_snapshot,
                "Chave Perfil": vinculo["chave_perfil"],
                "Nome": vinculo["nome"],
                "Chave Empresa": vinculo["chave_empresa"],
                "Company ID": vinculo["company_id"],
                "Empresa": vinculo["empresa"],
                "Empresa normalizada": vinculo["empresa_normalizada"],
                "Cargo": vinculo["cargo"],
                "Cargo normalizado": vinculo["cargo_normalizado"],
                "Início bruto": vinculo["inicio_bruto"],
                "Início": vinculo["inicio_data"],
                "Início precisão": vinculo["inicio_precisao"],
                "Início rótulo": vinculo["inicio_rotulo"],
                "Fim bruto": vinculo["fim_bruto"],
                "Fim": vinculo["fim_data"],
                "Fim precisão": vinculo["fim_precisao"],
                "Fim rótulo": vinculo["fim_rotulo"],
                "É atual": vinculo["is_atual"],
                "Duração": vinculo["duracao"],
                "Tipo bruto": vinculo["tipo_bruto"],
                "Tipo": vinculo["tipo"],
                "É duplicata exata": vinculo["is_duplicata_exata"],
                "Ordem da duplicata": vinculo["ordem_duplicata"],
                "Linha de origem": vinculo["linha_origem"],
            })
        for problema in snapshot.problemas:
            linhas_qualidade.append({
                "Chave Snapshot": chave_snap,
                "Data Snapshot": snapshot.data_snapshot,
                "Chave Perfil": problema["chave_perfil"],
                "Nome": problema["nome"],
                "Empresa": problema["empresa"],
                "Código do problema": problema["codigo"],
                "Severidade": problema["severidade"],
                "Descrição": problema["descricao"],
                "Planilha": "Historico Completo" if problema["empresa"] else "Resumo Atual",
                "Linha de origem": problema["linha_origem"],
            })

    perfis_mais_recentes: dict[str, dict[str, Any]] = {}
    for linha in linhas_perfil_snapshot:
        if linha["Chave Perfil"]:
            perfis_mais_recentes[linha["Chave Perfil"]] = linha
    linhas_dim_perfil = [
        {chave: linha[chave] for chave in ("Chave Perfil", "Nome", "URL LinkedIn", "Headline", "Localização", "Conexões")}
        for linha in perfis_mais_recentes.values()
    ]

    empresas: dict[str, dict[str, Any]] = {}
    for linha in linhas_vinculo_snapshot:
        empresa = empresas.setdefault(linha["Chave Empresa"], {
            "Chave Empresa": linha["Chave Empresa"],
            "Company ID": linha["Company ID"],
            "Empresa": linha["Empresa"],
            "Possui Company ID": bool(linha["Company ID"]),
            "Primeira aparição": linha["Data Snapshot"],
            "Última aparição": linha["Data Snapshot"],
        })
        if linha["Data Snapshot"] >= empresa["Última aparição"]:
            empresa["Empresa"] = linha["Empresa"]
            empresa["Company ID"] = linha["Company ID"] or empresa["Company ID"]
            empresa["Possui Company ID"] = bool(empresa["Company ID"])
            empresa["Última aparição"] = linha["Data Snapshot"]
        empresa["Primeira aparição"] = min(empresa["Primeira aparição"], linha["Data Snapshot"])

    tipos_ocorrencia = [
        ("Início de vínculo", "Movimentação profissional", 1, "#2A78D6"),
        ("Término de vínculo", "Movimentação profissional", 2, "#EB6834"),
        ("Mudança de empresa", "Movimentação profissional", 3, "#1BAF7A"),
        ("Alteração de cargo", "Movimentação profissional", 4, "#EDA100"),
        ("Mudança de empresa e cargo", "Movimentação profissional", 5, "#E87BA4"),
        ("Reabertura de vínculo", "Movimentação profissional", 6, "#008300"),
        ("Correção do nome da empresa", "Correção de dados", 20, "#EDA100"),
        ("Correção do identificador da empresa", "Correção de dados", 21, "#EDA100"),
        ("Correção de dados do vínculo", "Correção de dados", 22, "#EDA100"),
        ("Correção de duplicidade", "Correção de dados", 23, "#EDA100"),
        ("Vínculo incluído no histórico", "Correção de dados", 24, "#EDA100"),
        ("Vínculo removido do histórico", "Correção de dados", 25, "#EDA100"),
        ("Correspondência ambígua", "Indeterminação", 30, "#D03B3B"),
    ]
    linhas_dim_tipo = [{
        "Tipo de ocorrência": nome,
        "Grupo da ocorrência": grupo,
        "Ordem": ordem,
        "É movimentação": grupo == "Movimentação profissional",
        "É correção": grupo == "Correção de dados",
        "É ambiguidade": grupo == "Indeterminação",
        "Cor": cor,
    } for nome, grupo, ordem, cor in tipos_ocorrencia]

    linhas_status = []
    for item in resultados["status"]:
        linhas_status.append({
            "Chave Snapshot Anterior": chave_snapshot(item["data_snapshot_anterior"]),
            "Chave Snapshot Atual": chave_snapshot(item["data_snapshot_atual"]),
            "Data Snapshot Atual": item["data_snapshot_atual"],
            "Chave Perfil": item["chave_perfil"],
            "Nome": item["nome"],
            "Status do perfil": item["status_perfil"],
        })

    linhas_eventos = []
    for evento in resultados["eventos"]:
        linhas_eventos.append({
            "Chave Evento": evento["chave_evento"],
            "Chave Snapshot Anterior": chave_snapshot(evento["data_snapshot_anterior"]),
            "Chave Snapshot Atual": chave_snapshot(evento["data_snapshot_atual"]),
            "Data Snapshot Atual": evento["data_snapshot_atual"],
            "Chave Perfil": evento["chave_perfil"],
            "Nome": evento["nome"],
            "Tipo de ocorrência": evento["tipo_ocorrencia"],
            "Grupo da ocorrência": evento["grupo_ocorrencia"],
            "Narrativa": evento["narrativa"],
            "Empresa anterior": evento["empresa_anterior"],
            "Empresa atual": evento["empresa_atual"],
            "Cargo anterior": evento["cargo_anterior"],
            "Cargo atual": evento["cargo_atual"],
            "Início anterior": evento["inicio_anterior"],
            "Início atual": evento["inicio_atual"],
            "Fim anterior": evento["fim_anterior"],
            "Fim atual": evento["fim_atual"],
            "Confiança": evento["confianca"],
            "Precisão temporal": evento["precisao_temporal"],
            "É movimentação": evento["is_movimentacao"],
            "É correção": evento["is_correcao"],
            "É ambiguidade": evento["is_ambiguidade"],
        })

    status_dim = [
        {"Status do perfil": "Perfil comparável", "Ordem": 1},
        {"Status do perfil": "Novo perfil", "Ordem": 2},
        {"Status do perfil": "Perfil ausente", "Ordem": 3},
        {"Status do perfil": "Snapshot inicial", "Ordem": 4},
    ]

    schemas = {
        "DimSnapshot": ["Chave Snapshot", "Data Snapshot", "Mês/Ano", "Ano", "Ordem", "Chave Snapshot Anterior", "Data Snapshot Anterior", "Rótulo Comparativo", "É Snapshot Inicial", "É Mais Recente", "Caminho Arquivo", "Hash SHA256"],
        "SeletorComparativo": ["Chave Seleção", "Comparativo", "Ordem", "Chave Snapshot Atual"],
        "DimPerfil": ["Chave Perfil", "Nome", "URL LinkedIn", "Headline", "Localização", "Conexões"],
        "DimEmpresa": ["Chave Empresa", "Company ID", "Empresa", "Possui Company ID", "Primeira aparição", "Última aparição"],
        "DimTipoOcorrencia": ["Tipo de ocorrência", "Grupo da ocorrência", "Ordem", "É movimentação", "É correção", "É ambiguidade", "Cor"],
        "DimStatusPerfil": ["Status do perfil", "Ordem"],
        "FatoPerfilSnapshot": ["Chave Snapshot", "Data Snapshot", "Chave Perfil", "Nome", "URL LinkedIn", "Headline", "Localização", "Conexões", "Quantidade de experiências", "Linha de origem"],
        "FatoVinculoSnapshot": ["Chave Vínculo Snapshot", "Chave Snapshot", "Data Snapshot", "Chave Perfil", "Nome", "Chave Empresa", "Company ID", "Empresa", "Empresa normalizada", "Cargo", "Cargo normalizado", "Início bruto", "Início", "Início precisão", "Início rótulo", "Fim bruto", "Fim", "Fim precisão", "Fim rótulo", "É atual", "Duração", "Tipo bruto", "Tipo", "É duplicata exata", "Ordem da duplicata", "Linha de origem"],
        "FatoStatusPerfil": ["Chave Snapshot Anterior", "Chave Snapshot Atual", "Data Snapshot Atual", "Chave Perfil", "Nome", "Status do perfil"],
        "FatoEvento": ["Chave Evento", "Chave Snapshot Anterior", "Chave Snapshot Atual", "Data Snapshot Atual", "Chave Perfil", "Nome", "Tipo de ocorrência", "Grupo da ocorrência", "Narrativa", "Empresa anterior", "Empresa atual", "Cargo anterior", "Cargo atual", "Início anterior", "Início atual", "Fim anterior", "Fim atual", "Confiança", "Precisão temporal", "É movimentação", "É correção", "É ambiguidade"],
        "FatoQualidadeDados": ["Chave Snapshot", "Data Snapshot", "Chave Perfil", "Nome", "Empresa", "Código do problema", "Severidade", "Descrição", "Planilha", "Linha de origem"],
    }
    dados = {
        "DimSnapshot": linhas_snapshot,
        "SeletorComparativo": linhas_seletor,
        "DimPerfil": linhas_dim_perfil,
        "DimEmpresa": list(empresas.values()),
        "DimTipoOcorrencia": linhas_dim_tipo,
        "DimStatusPerfil": status_dim,
        "FatoPerfilSnapshot": linhas_perfil_snapshot,
        "FatoVinculoSnapshot": linhas_vinculo_snapshot,
        "FatoStatusPerfil": linhas_status,
        "FatoEvento": linhas_eventos,
        "FatoQualidadeDados": linhas_qualidade,
    }
    tabelas = {}
    for nome, colunas in schemas.items():
        tabelas[nome] = pandas.DataFrame(dados[nome], columns=colunas)
    return tabelas
