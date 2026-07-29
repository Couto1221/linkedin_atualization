"""Valida os JSONs do projeto diretamente contra os schemas oficiais Microsoft."""

from __future__ import annotations

import json
from pathlib import Path
import sys
import urllib.request

from jsonschema import Draft202012Validator, validators

ROOT = Path(__file__).parents[1]
CACHE = Path(__file__).parent / ".schema-cache"


def carregar_schema(url: str):
    CACHE.mkdir(exist_ok=True)
    nome = url.replace("https://", "").replace("/", "_")
    path = CACHE / nome
    if not path.exists():
        with urllib.request.urlopen(url, timeout=30) as resposta:
            path.write_bytes(resposta.read())
    return json.loads(path.read_text(encoding="utf-8"))


def main() -> int:
    erros = []
    arquivos = [ROOT / "MovimentacoesLinkedIn.pbip"]
    arquivos += list((ROOT / "MovimentacoesLinkedIn.Report").rglob("*.json"))
    arquivos += [ROOT / "MovimentacoesLinkedIn.Report" / "definition.pbir", ROOT / "MovimentacoesLinkedIn.SemanticModel" / "definition.pbism"]
    arquivos += [ROOT / "MovimentacoesLinkedIn.Report" / ".platform", ROOT / "MovimentacoesLinkedIn.SemanticModel" / ".platform"]
    validados = 0
    for path in arquivos:
        data = json.loads(path.read_text(encoding="utf-8"))
        url = data.get("$schema")
        if not url:
            continue
        try:
            schema = carregar_schema(url)
            classe = validators.validator_for(schema)
            classe.check_schema(schema)
            validator = classe(schema)
            for erro in sorted(validator.iter_errors(data), key=lambda e: list(e.absolute_path)):
                local = "/".join(str(p) for p in erro.absolute_path)
                erros.append(f"{path.relative_to(ROOT)} [{local}]: {erro.message}")
            validados += 1
        except Exception as exc:
            erros.append(f"{path.relative_to(ROOT)}: não foi possível validar contra {url}: {exc}")
    print(json.dumps({"arquivos_validados": validados, "total_erros": len(erros), "erros": erros}, ensure_ascii=False, indent=2))
    return 1 if erros else 0


if __name__ == "__main__":
    sys.exit(main())
