-- Esquema inicial do kPDV 2. Vira kpdv/infra/db/migracoes/001_inicial.sql (tarefa T0.4).
-- Dinheiro: *_centavos INTEGER. Quantidade: *_mil INTEGER (1000 = 1 un ou 1 kg). Datas: ISO 8601 UTC.
CREATE TABLE config (chave TEXT PRIMARY KEY, valor TEXT NOT NULL);

CREATE TABLE categoria (
  id INTEGER PRIMARY KEY, nome TEXT NOT NULL UNIQUE,
  ordem INTEGER NOT NULL DEFAULT 0, ativo INTEGER NOT NULL DEFAULT 1 CHECK (ativo IN (0,1)));

CREATE TABLE produto (
  id INTEGER PRIMARY KEY, categoria_id INTEGER NOT NULL REFERENCES categoria(id),
  codigo TEXT UNIQUE, ean TEXT, nome TEXT NOT NULL,
  tipo TEXT NOT NULL DEFAULT 'simples' CHECK (tipo IN ('simples','combo')),
  unidade TEXT NOT NULL DEFAULT 'UN' CHECK (unidade IN ('UN','KG')),
  preco_centavos INTEGER NOT NULL CHECK (preco_centavos >= 0),
  imprime_cozinha INTEGER NOT NULL DEFAULT 1 CHECK (imprime_cozinha IN (0,1)),
  ncm TEXT, cest TEXT, cfop TEXT, origem TEXT, csosn TEXT, cst_ibscbs TEXT, classtrib TEXT,
  ativo INTEGER NOT NULL DEFAULT 1 CHECK (ativo IN (0,1)));

CREATE TABLE grupo_opcao (
  id INTEGER PRIMARY KEY, nome TEXT NOT NULL,
  minimo INTEGER NOT NULL DEFAULT 0 CHECK (minimo >= 0),
  maximo INTEGER NOT NULL DEFAULT 1 CHECK (maximo >= 1),
  permite_quantidade INTEGER NOT NULL DEFAULT 0 CHECK (permite_quantidade IN (0,1)),
  define_preco INTEGER NOT NULL DEFAULT 0 CHECK (define_preco IN (0,1)),
  ativo INTEGER NOT NULL DEFAULT 1 CHECK (ativo IN (0,1)),
  CHECK (minimo <= maximo), CHECK (define_preco = 0 OR (minimo = 1 AND maximo = 1)));

CREATE TABLE opcao (
  id INTEGER PRIMARY KEY, grupo_id INTEGER NOT NULL REFERENCES grupo_opcao(id),
  nome TEXT NOT NULL, preco_centavos INTEGER NOT NULL DEFAULT 0 CHECK (preco_centavos >= 0),
  produto_id INTEGER REFERENCES produto(id),  -- componente de combo
  ordem INTEGER NOT NULL DEFAULT 0, ativo INTEGER NOT NULL DEFAULT 1 CHECK (ativo IN (0,1)));

CREATE TABLE produto_grupo (
  produto_id INTEGER NOT NULL REFERENCES produto(id),
  grupo_id INTEGER NOT NULL REFERENCES grupo_opcao(id),
  ordem INTEGER NOT NULL DEFAULT 0, PRIMARY KEY (produto_id, grupo_id));

CREATE TABLE mesa (
  id INTEGER PRIMARY KEY, numero INTEGER NOT NULL UNIQUE, nome TEXT, area TEXT,
  ativo INTEGER NOT NULL DEFAULT 1 CHECK (ativo IN (0,1)));

CREATE TABLE pedido (
  id INTEGER PRIMARY KEY, tipo TEXT NOT NULL CHECK (tipo IN ('balcao','mesa')),
  mesa_id INTEGER REFERENCES mesa(id),
  status TEXT NOT NULL DEFAULT 'aberto' CHECK (status IN ('aberto','concluido','cancelado')),
  documento TEXT, desconto_centavos INTEGER NOT NULL DEFAULT 0 CHECK (desconto_centavos >= 0),
  taxa_bps INTEGER NOT NULL DEFAULT 0 CHECK (taxa_bps >= 0),  -- 1000 = 10%
  pre_conta_em TEXT, aberto_em TEXT NOT NULL, concluido_em TEXT,
  cancelado_em TEXT, motivo_cancelamento TEXT,
  CHECK ((tipo = 'mesa') = (mesa_id IS NOT NULL)));
-- uma comanda aberta por mesa
CREATE UNIQUE INDEX ux_pedido_mesa_aberta ON pedido(mesa_id) WHERE status = 'aberto' AND mesa_id IS NOT NULL;

CREATE TABLE pedido_item (
  id INTEGER PRIMARY KEY, pedido_id INTEGER NOT NULL REFERENCES pedido(id),
  produto_id INTEGER NOT NULL REFERENCES produto(id),
  nome TEXT NOT NULL, unidade TEXT NOT NULL,
  preco_unit_centavos INTEGER NOT NULL CHECK (preco_unit_centavos >= 0),  -- já com opções
  qtd_mil INTEGER NOT NULL CHECK (qtd_mil > 0),
  desconto_centavos INTEGER NOT NULL DEFAULT 0 CHECK (desconto_centavos >= 0),
  observacao TEXT, enviado_em TEXT, cancelado_em TEXT, motivo_cancelamento TEXT);

CREATE TABLE pedido_item_opcao (
  id INTEGER PRIMARY KEY, item_id INTEGER NOT NULL REFERENCES pedido_item(id),
  opcao_id INTEGER NOT NULL REFERENCES opcao(id), grupo_nome TEXT NOT NULL, nome TEXT NOT NULL,
  preco_centavos INTEGER NOT NULL DEFAULT 0, quantidade INTEGER NOT NULL DEFAULT 1 CHECK (quantidade >= 1),
  produto_id INTEGER REFERENCES produto(id));

CREATE TABLE forma_pagamento (
  id INTEGER PRIMARY KEY, nome TEXT NOT NULL UNIQUE, tpag TEXT NOT NULL,
  permite_troco INTEGER NOT NULL DEFAULT 0 CHECK (permite_troco IN (0,1)),
  ativo INTEGER NOT NULL DEFAULT 1 CHECK (ativo IN (0,1)));

CREATE TABLE pagamento (
  id INTEGER PRIMARY KEY, pedido_id INTEGER NOT NULL REFERENCES pedido(id),
  forma_id INTEGER NOT NULL REFERENCES forma_pagamento(id),
  valor_centavos INTEGER NOT NULL CHECK (valor_centavos > 0),        -- abatido da conta
  recebido_centavos INTEGER NOT NULL CHECK (recebido_centavos >= valor_centavos),
  criado_em TEXT NOT NULL);

CREATE TABLE numeracao (
  modelo INTEGER NOT NULL, serie INTEGER NOT NULL, ambiente INTEGER NOT NULL CHECK (ambiente IN (1,2)),
  proximo INTEGER NOT NULL CHECK (proximo >= 1), PRIMARY KEY (modelo, serie, ambiente));

CREATE TABLE nota (
  id INTEGER PRIMARY KEY, pedido_id INTEGER NOT NULL REFERENCES pedido(id),
  modelo INTEGER NOT NULL DEFAULT 65, serie INTEGER NOT NULL, numero INTEGER NOT NULL,
  ambiente INTEGER NOT NULL CHECK (ambiente IN (1,2)),
  status TEXT NOT NULL CHECK (status IN ('pendente','contingencia','autorizada','rejeitada','cancelada','inutilizada')),
  chave TEXT, protocolo TEXT, codigo_sefaz TEXT, motivo_sefaz TEXT, xml TEXT,
  emitida_em TEXT NOT NULL, autorizada_em TEXT,
  UNIQUE (modelo, serie, numero, ambiente));
CREATE UNIQUE INDEX ux_nota_viva ON nota(pedido_id) WHERE status NOT IN ('cancelada','inutilizada');

CREATE TABLE nota_evento (
  id INTEGER PRIMARY KEY, nota_id INTEGER NOT NULL REFERENCES nota(id), tipo TEXT NOT NULL,
  codigo_sefaz TEXT, motivo_sefaz TEXT, xml TEXT, criado_em TEXT NOT NULL);

CREATE TABLE inutilizacao (
  id INTEGER PRIMARY KEY, modelo INTEGER NOT NULL, serie INTEGER NOT NULL, ambiente INTEGER NOT NULL,
  numero_inicial INTEGER NOT NULL, numero_final INTEGER NOT NULL CHECK (numero_final >= numero_inicial),
  justificativa TEXT NOT NULL CHECK (length(justificativa) >= 15),
  protocolo TEXT, xml TEXT, criado_em TEXT NOT NULL);

CREATE TABLE impressora (
  id INTEGER PRIMARY KEY, nome TEXT NOT NULL, dispositivo TEXT NOT NULL,
  vendor_id TEXT, product_id TEXT, colunas INTEGER NOT NULL DEFAULT 48,
  ativo INTEGER NOT NULL DEFAULT 1 CHECK (ativo IN (0,1)));

CREATE TABLE fila_impressao (
  id INTEGER PRIMARY KEY, tipo TEXT NOT NULL CHECK (tipo IN ('danfe','pre_conta','cozinha','cancelamento','teste')),
  pedido_id INTEGER REFERENCES pedido(id), conteudo BLOB NOT NULL,
  status TEXT NOT NULL DEFAULT 'pendente' CHECK (status IN ('pendente','impresso','erro')),
  tentativas INTEGER NOT NULL DEFAULT 0, erro TEXT, criado_em TEXT NOT NULL);
