# 03 — Cadastros: categorias, produtos (com dados fiscais) e adicionais

**Objetivo:** CRUD completo com validação fiscal básica, para alimentar a venda e a NFC-e.
**Depende de:** 02 · **Fase:** 2.

## Arquivos
`src/db/repos/produtos.py`, `src/domain/validacao_fiscal.py`, `src/domain/erros.py`, `tests/test_produtos.py`, `tests/test_validacao_fiscal.py`. Tela de cadastro: ver plano 11 (`CadastrosPage.qml`, nova).

## Passos
1. **Repositório.**
   - Categorias: `criar`, `editar`, `reordenar(ids_em_ordem)`, `listar`, `excluir` (bloqueia se houver produtos — use `ativo=0` nos produtos antes).
   - Produtos: `criar`, `editar`, `desativar` (nunca `DELETE` se já vendido — `itens_pedido` referencia), `buscar(texto, categoria_id, limite)`, `por_codigo_barras`.
   - Adicionais: `criar/editar/desativar`, `listar_por_categoria(categoria_id)` (inclui os sem categoria = valem para todas).
2. **Busca rápida.** `buscar` usa `LIKE` com `COLLATE NOCASE` em `nome`, `codigo_interno` e `codigo_barras`; limite 50. Normalizar acentos: guardar `nome_busca` (minúsculo sem acento) numa migração 003 se a busca por "pao" não achar "pão" for requisito. Com poucos milhares de produtos, não precisa de FTS.
3. **Validação fiscal** (`validacao_fiscal.py`, funções puras):
   - `validar_ncm(s)`: 8 dígitos numéricos.
   - `validar_cfop(s)`: 4 dígitos; para NFC-e interna, CFOP iniciando em `5`.
   - `validar_csosn_cst(s, crt)`: CRT 1/2 → CSOSN de 3 dígitos (`102`, `500`, `900`…); CRT 3 → CST de 2 dígitos. Rejeitar combinação inconsistente.
   - `validar_gtin(s)`: `SEM GTIN` ou 8/12/13/14 dígitos com dígito verificador (módulo 10).
   - `validar_cest` quando exigido pelo NCM (lista de NCMs com CEST obrigatório fica em dado externo atualizável, não hardcoded).
4. **Preço.** Campo de entrada aceita `19,90` (`dinheiro.parse_brl`); persiste centavos. Rejeitar preço ≤ 0 para produto vendável (adicional pode ser 0).
5. **Importação em lote (opcional, fase 2.5).** CSV `codigo;nome;categoria;preco;ncm;cfop;csosn;...` com pré-visualização de erros por linha antes de gravar. Útil para o cardápio inicial.
6. **Produto padrão fiscal.** Em `parametros`, guardar defaults (NCM/CFOP/CSOSN/origem) herdados ao criar produto novo — reduz erro de cadastro.

## Critérios de aceite
- Não é possível salvar produto com NCM/CFOP/CSOSN inválidos; mensagem clara por campo.
- Produto já vendido só pode ser desativado, não removido.
- Busca por nome parcial, código interno e código de barras retorna em < 50 ms com 5.000 produtos (teste de desempenho simples).

## Testes
Tabela de casos válidos/ inválidos para cada validador; teste de repositório (criar → buscar → desativar); teste de que `buscar` ignora inativos.

## Riscos
- Dado fiscal errado gera rejeição na SEFAZ: o contador deve revisar NCM/CSOSN/CFOP do cardápio inteiro antes da homologação (plano 15).
