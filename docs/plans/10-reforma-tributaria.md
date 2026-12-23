# 10 — Reforma Tributária (IBS/CBS)

**Objetivo:** carregar os campos de IBS/CBS no cadastro e no XML conforme a NT aplicável ao regime da empresa, sem bloquear a operação enquanto o contador não definir os valores.
**Depende de:** 03, 08 · **Fase:** 5.

## Arquivos
`src/domain/ibs_cbs.py`, ajustes em `domain/fiscal_payload.py`, `domain/validacao_fiscal.py`, telas de cadastro (plano 11), `tests/test_ibs_cbs.py`.

## Passos
1. **Dado já previsto no schema:** `produtos.cst_ibs_cbs`, `c_class_trib`, `aliquota_ibs`, `aliquota_cbs`.
2. **Parâmetro de vigência:** `parametros` ganha `ibs_cbs_obrigatorio` (`0/1`) — liga conforme o regime e o cronograma confirmado pelo contador (o plano geral cita 2026 para regime regular e 2027 para Simples/MEI; **valide a NT vigente e a data**, pois o cronograma e o layout mudam por Nota Técnica).
3. **Validação:** se `ibs_cbs_obrigatorio=1`, bloquear a emissão (com mensagem clara antes de transmitir) quando algum item não tiver `cst_ibs_cbs` e `c_class_trib`; se `0`, omitir o grupo do XML.
4. **Payload:** `ibs_cbs.montar_grupo(item)` devolve o grupo do item (CST, cClassTrib, bases e alíquotas) e os totais (`vIBS`, `vCBS`) somados com a mesma regra de arredondamento dos demais tributos; o motor traduz para o layout vigente (ACBrLib já acompanha as NTs — conferir a versão da lib).
5. **Cadastro:** campos IBS/CBS ocultos/desabilitados enquanto `ibs_cbs_obrigatorio=0`; ao ligar, assistente "completar produtos pendentes" lista os itens sem classificação.
6. **Atualização:** tabela de `cClassTrib` e CSTs como dado externo (`src/data/ibs_cbs_tabelas.json`) para atualizar sem mexer em código.

## Critérios de aceite
- Com a flag desligada, o XML é idêntico ao anterior (teste de regressão).
- Com a flag ligada e produto incompleto, a emissão é bloqueada **antes** da rede, com o nome do produto.
- XML com IBS/CBS passa na validação de schema do motor em homologação.

## Riscos
- É a área que mais muda; isole em um módulo e trate o layout como dependente da versão do motor.
- Não inventar alíquotas: valores vêm do contador/NT; o sistema só transporta e valida presença/formato.
