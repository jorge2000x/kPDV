-- 001_initial.sql — schema inicial do kPDV (conforme docs/PLANO_GERAL.md, seção 5)
-- Valores monetários: sempre INTEGER em centavos.

CREATE TABLE IF NOT EXISTS config_emitente (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    razao_social TEXT NOT NULL,
    nome_fantasia TEXT NOT NULL,
    cnpj TEXT NOT NULL,
    inscricao_estadual TEXT NOT NULL,
    crt INTEGER NOT NULL,                    -- 1=Simples, 2=Simples exc., 3=Regime Normal
    uf TEXT NOT NULL DEFAULT 'PB',
    codigo_municipio_ibge TEXT NOT NULL,     -- Ex.: João Pessoa = 2507507
    logradouro TEXT NOT NULL,
    numero TEXT NOT NULL,
    bairro TEXT NOT NULL,
    cep TEXT NOT NULL,
    ambiente INTEGER NOT NULL DEFAULT 2,     -- 1=Produção, 2=Homologação
    serie_nfce INTEGER NOT NULL DEFAULT 1,
    proximo_numero_nfce INTEGER NOT NULL DEFAULT 1,
    csc_id TEXT,
    csc_token TEXT,
    caminho_certificado_a1 TEXT,
    senha_certificado_a1 TEXT,               -- Preferir keyring; aqui, no máximo uma referência
    impressora_caixa_tipo TEXT DEFAULT 'tcp',-- 'usb' | 'tcp' | 'serial'
    impressora_caixa_destino TEXT,           -- Ex.: '192.168.1.50:9100' ou '/dev/usb/lp0'
    impressora_cozinha_tipo TEXT DEFAULT 'tcp',
    impressora_cozinha_destino TEXT
);

CREATE TABLE IF NOT EXISTS usuarios (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nome TEXT NOT NULL,
    login TEXT NOT NULL UNIQUE,
    senha_hash TEXT NOT NULL,
    papel TEXT NOT NULL CHECK (papel IN ('admin', 'caixa', 'garcom')),
    ativo INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE IF NOT EXISTS categorias (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nome TEXT NOT NULL,
    ordem INTEGER NOT NULL DEFAULT 0,
    setor_impressao TEXT NOT NULL DEFAULT 'cozinha' -- 'cozinha' | 'bar' | 'nenhum'
);

CREATE TABLE IF NOT EXISTS produtos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    categoria_id INTEGER NOT NULL REFERENCES categorias(id),
    codigo_interno TEXT UNIQUE,
    codigo_barras TEXT,                      -- GTIN/EAN ou 'SEM GTIN'
    nome TEXT NOT NULL,
    unidade TEXT NOT NULL DEFAULT 'UN',
    preco_centavos INTEGER NOT NULL,         -- Sempre inteiro em centavos
    ativo INTEGER NOT NULL DEFAULT 1,
    -- Campos fiscais NFC-e
    ncm TEXT NOT NULL,
    cest TEXT,
    cfop TEXT NOT NULL DEFAULT '5102',
    origem INTEGER NOT NULL DEFAULT 0,
    csosn_ou_cst TEXT NOT NULL,              -- Ex.: '102' (Simples) ou '00' (Normal)
    aliquota_icms REAL NOT NULL DEFAULT 0,
    aliquota_pis REAL NOT NULL DEFAULT 0,
    aliquota_cofins REAL NOT NULL DEFAULT 0,
    -- Reforma Tributária (NT 2025.002 - IBS/CBS)
    cst_ibs_cbs TEXT,
    c_class_trib TEXT,
    aliquota_ibs REAL DEFAULT 0,
    aliquota_cbs REAL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS adicionais (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    categoria_id INTEGER REFERENCES categorias(id),
    nome TEXT NOT NULL,
    preco_centavos INTEGER NOT NULL DEFAULT 0,
    ativo INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE IF NOT EXISTS mesas (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    numero INTEGER NOT NULL UNIQUE,
    identificacao TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'livre' CHECK (status IN ('livre', 'ocupada', 'fechamento'))
);

CREATE TABLE IF NOT EXISTS caixa_turnos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    usuario_abertura_id INTEGER NOT NULL REFERENCES usuarios(id),
    usuario_fechamento_id INTEGER REFERENCES usuarios(id),
    aberto_em TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    fechado_em TEXT,
    valor_inicial_centavos INTEGER NOT NULL DEFAULT 0,
    valor_fechamento_informado_centavos INTEGER,
    status TEXT NOT NULL DEFAULT 'aberto' CHECK (status IN ('aberto', 'fechado'))
);

CREATE TABLE IF NOT EXISTS caixa_movimentos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    turno_id INTEGER NOT NULL REFERENCES caixa_turnos(id),
    tipo TEXT NOT NULL CHECK (tipo IN ('suprimento', 'sangria')),
    valor_centavos INTEGER NOT NULL,
    motivo TEXT,
    criado_em TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE TABLE IF NOT EXISTS pedidos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    mesa_id INTEGER REFERENCES mesas(id),
    turno_id INTEGER REFERENCES caixa_turnos(id),
    tipo TEXT NOT NULL CHECK (tipo IN ('salao', 'balcao', 'delivery')),
    status TEXT NOT NULL DEFAULT 'aberto' CHECK (status IN ('aberto', 'fechado', 'cancelado')),
    cliente_cpf_cnpj TEXT,
    subtotal_centavos INTEGER NOT NULL DEFAULT 0,
    desconto_centavos INTEGER NOT NULL DEFAULT 0,
    acrescimo_centavos INTEGER NOT NULL DEFAULT 0, -- Ex.: taxa de serviço 10%
    total_centavos INTEGER NOT NULL DEFAULT 0,
    criado_em TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    fechado_em TEXT
);

CREATE TABLE IF NOT EXISTS itens_pedido (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    pedido_id INTEGER NOT NULL REFERENCES pedidos(id) ON DELETE CASCADE,
    produto_id INTEGER NOT NULL REFERENCES produtos(id),
    quantidade REAL NOT NULL,
    preco_unitario_centavos INTEGER NOT NULL,
    desconto_centavos INTEGER NOT NULL DEFAULT 0,
    observacao TEXT,
    impresso_cozinha INTEGER NOT NULL DEFAULT 0,
    criado_em TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE TABLE IF NOT EXISTS pagamentos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    pedido_id INTEGER NOT NULL REFERENCES pedidos(id) ON DELETE CASCADE,
    forma TEXT NOT NULL,                     -- 'dinheiro', 'credito', 'debito', 'pix', 'vr'
    codigo_tpag TEXT NOT NULL,               -- Tabela SEFAZ: 01, 03, 04, 17, 10...
    valor_centavos INTEGER NOT NULL,
    troco_centavos INTEGER NOT NULL DEFAULT 0,
    bandeira TEXT,
    codigo_autorizacao TEXT,                 -- Para cartões/TEF
    criado_em TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE TABLE IF NOT EXISTS notas_fiscais (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    pedido_id INTEGER NOT NULL REFERENCES pedidos(id),
    modelo INTEGER NOT NULL DEFAULT 65,      -- 65 = NFC-e
    serie INTEGER NOT NULL,
    numero INTEGER NOT NULL,
    ambiente INTEGER NOT NULL,               -- 1=Prod, 2=Homolog
    tipo_emissao INTEGER NOT NULL DEFAULT 1, -- 1=Normal, 9=Contingência off-line
    chave_acesso TEXT UNIQUE,
    protocolo TEXT,
    status TEXT NOT NULL CHECK (status IN (
        'pendente', 'autorizada', 'contingencia', 'rejeitada', 'cancelada', 'inutilizada'
    )),
    codigo_status_sefaz TEXT,
    motivo_sefaz TEXT,
    url_qrcode TEXT,
    caminho_xml TEXT,
    emitida_em TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    UNIQUE (serie, numero, ambiente, modelo)
);

CREATE TABLE IF NOT EXISTS fila_impressao (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    destino TEXT NOT NULL,                   -- 'caixa' | 'cozinha' | 'bar'
    conteudo_escpos BLOB NOT NULL,
    tentativas INTEGER NOT NULL DEFAULT 0,
    status TEXT NOT NULL DEFAULT 'pendente' CHECK (status IN ('pendente', 'impresso', 'erro')),
    ultimo_erro TEXT,
    criado_em TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

-- Índices para as consultas quentes do caixa
CREATE INDEX IF NOT EXISTS idx_produtos_categoria ON produtos(categoria_id, ativo);
CREATE INDEX IF NOT EXISTS idx_produtos_nome ON produtos(nome);
CREATE INDEX IF NOT EXISTS idx_produtos_barras ON produtos(codigo_barras);
CREATE INDEX IF NOT EXISTS idx_pedidos_mesa_status ON pedidos(mesa_id, status);
CREATE INDEX IF NOT EXISTS idx_pedidos_turno ON pedidos(turno_id);
CREATE INDEX IF NOT EXISTS idx_itens_pedido_pedido ON itens_pedido(pedido_id);
CREATE INDEX IF NOT EXISTS idx_pagamentos_pedido ON pagamentos(pedido_id);
CREATE INDEX IF NOT EXISTS idx_notas_status ON notas_fiscais(status);
CREATE INDEX IF NOT EXISTS idx_notas_pedido ON notas_fiscais(pedido_id);
CREATE INDEX IF NOT EXISTS idx_fila_status ON fila_impressao(status, destino);
