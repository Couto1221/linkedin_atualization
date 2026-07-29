# Movimentações LinkedIn — Power BI

Projeto Power BI em formato PBIP para acompanhar alterações de empresa, cargo e vínculos profissionais entre snapshots mensais de perfis do LinkedIn.

## Arquivo principal

Abra no Power BI Desktop:

```text
MovimentacoesLinkedIn.pbip
```

O projeto usa:

- modelo semântico em TMDL;
- relatório em PBIR;
- cultura e interface em pt-BR;
- Python para validar os arquivos, reconciliar vínculos simultâneos e materializar as tabelas consumidas pelo Power Query.

## Estrutura mensal dos dados

Cada extração deve ser salva em uma pasta imutável com a data do snapshot:

```text
dados/
└── snapshots/
    ├── 2026-07-28/
    │   └── linkedin_perfis_cliente.xlsx
    ├── 2026-08-31/
    │   └── linkedin_perfis_cliente.xlsx
    └── 2026-09-30/
        └── linkedin_perfis_cliente.xlsx
```

Regras:

1. Use o formato de pasta `AAAA-MM-DD`.
2. Mantenha o nome `linkedin_perfis_cliente.xlsx`.
3. Mantenha as planilhas `Resumo Atual` e `Historico Completo` e as colunas existentes.
4. Não altere nem substitua snapshots anteriores.
5. Cada pasta datada deve conter exatamente um workbook válido.
6. Se precisar refazer uma extração, use outra data de snapshot.

O relatório compara cada snapshot somente com o snapshot imediatamente anterior disponível. Lacunas mensais são aceitas.

## O que é classificado

### Movimentações profissionais

- Início de vínculo
- Término de vínculo
- Alteração de cargo
- Mudança de empresa
- Mudança de empresa e cargo
- Reabertura de vínculo

### Status de monitoramento

- Perfil comparável
- Novo perfil
- Perfil ausente
- Snapshot inicial

Perfis novos e ausentes não geram automaticamente inícios ou términos para todo o histórico.

### Correções e incertezas

- correção do nome ou ID da empresa;
- correção de datas, tipo ou outros dados do vínculo;
- vínculo incluído ou removido do histórico;
- duplicata exata;
- correspondência ambígua.

Quando a associação entre vínculos não é segura, o projeto gera `Correspondência ambígua` e não inventa uma movimentação.

## Primeira abertura no Power BI Desktop

### Pré-requisitos

- Power BI Desktop 64 bits atualizado;
- Python 64 bits instalado;
- pacotes Python:

```powershell
python -m pip install -r validacao\requirements.txt
```

No Power BI Desktop, habilite em **Arquivo > Opções e configurações > Opções > Recursos de visualização**:

- opção para salvar como Power BI Project (`.pbip`);
- armazenamento do modelo semântico em TMDL;
- formato aprimorado de relatório PBIR.

Depois:

1. Abra `MovimentacoesLinkedIn.pbip`.
2. Em **Arquivo > Opções e configurações > Opções > Scripts Python**, selecione **Outro** e informe exatamente `C:\Program Files\Python314` (a pasta que contém `python.exe`, não o arquivo `python.exe`).
3. Confirme que o Power BI mostra esse diretório como a instalação ativa do Python. Se o Desktop estava aberto durante a configuração ou instalação dos pacotes, feche-o completamente e abra novamente.
4. Se solicitado, confirme o parâmetro `pPastaSnapshots`.
4. Autorize a execução do script Python e configure a privacidade da fonte local.
5. Selecione **Atualizar**.
6. Salve o projeto, feche e abra novamente.

O baseline contém somente um snapshot, portanto o resultado esperado é:

- 90 perfis;
- 715 vínculos;
- 144 vínculos atuais;
- 90 linhas com status `Snapshot inicial`;
- zero movimentações.

As movimentações aparecerão quando um segundo snapshot for adicionado.

## Rotina mensal

1. Crie `dados/snapshots/AAAA-MM-DD/`.
2. Copie o novo `linkedin_perfis_cliente.xlsx` para essa pasta.
3. Rode a validação antes do Power BI:

```powershell
python validacao\validar_snapshots.py
```

4. Abra o PBIP e selecione **Atualizar**.
5. Revise primeiro a página **Qualidade dos dados**.
6. Revise casos com confiança `Ambígua` antes de divulgar resultados.
7. Salve o projeto.

## Validação automatizada

### Baseline de produção

```powershell
python validacao\validar_snapshots.py
```

### Regras de movimentação

```powershell
python validacao\testar_regras_eventos.py
```

### Estrutura PBIP/PBIR/TMDL

```powershell
python validacao\validar_pbip.py
```

### Schemas JSON oficiais da Microsoft

```powershell
python validacao\validar_schemas_json.py
```

### Carga entregue ao Power BI

```powershell
python validacao\validar_carga_powerbi.py
```

### Fixtures sintéticas

```powershell
python validacao\gerar_snapshots_teste.py
python validacao\validar_snapshots.py validacao\fixtures\snapshots --sem-baseline
```

Para conferir visualmente todos os cenários no Desktop, altere temporariamente `pPastaSnapshots` para:

```text
<raiz do projeto>\validacao\fixtures\snapshots
```

Atualize, confira os eventos e depois restaure a pasta de produção.

## Observação importante sobre o PBIP

Os arquivos PBIP/TMDL/PBIR foram gerados e validados estruturalmente sem uma instalação local do Power BI Desktop. A validação final do parser TMDL, das consultas Python/M, dos papéis dos visuais e da renderização só pode ser feita ao abrir e salvar o projeto em uma versão atual do Desktop.
