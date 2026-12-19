-- 010_estoque_compras.sql — insumos, ficha técnica, movimentação e compras por XML

CREATE TABLE IF NOT EXISTS insumos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nome TEXT NOT NULL,
    unidade TEXT NOT NULL DEFAULT 'UN',       -- 'UN', 'KG', 'G', 'L', 'ML'
    estoque_atual REAL NOT NULL DEFAULT 0,
    estoque_minimo REAL NOT NULL DEFAULT 0,
    custo_medio_centavos INTEGER NOT NULL DEFAULT 0, -- custo por unidade
    ativo INTEGER NOT NULL DEFAULT 1
);

-- Receita do produto: quais insumos e em qual quantidade são baixados por unidade vendida
CREATE TABLE IF NOT EXISTS ficha_tecnica_itens (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    produto_id INTEGER NOT NULL REFERENCES produtos(id) ON DELETE CASCADE,
    insumo_id INTEGER NOT NULL REFERENCES insumos(id),
    quantidade REAL NOT NULL,                 -- Ex.: 0.150 para 150g de carne
    fator_perda_pct REAL NOT NULL DEFAULT 0,  -- Ex.: 10 para 10% de cocção/apara
    UNIQUE (produto_id, insumo_id)
);

-- Permite baixar insumo também quando um adicional é vendido (ex.: bacon extra)
CREATE TABLE IF NOT EXISTS adicional_insumos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    adicional_id INTEGER NOT NULL REFERENCES adicionais(id) ON DELETE CASCADE,
    insumo_id INTEGER NOT NULL REFERENCES insumos(id),
    quantidade REAL NOT NULL,
    UNIQUE (adicional_id, insumo_id)
);

-- Produto simples de revenda (ex.: lata de refrigerante) pode apontar direto para um insumo
ALTER TABLE produtos ADD COLUMN controla_estoque INTEGER NOT NULL DEFAULT 0;
ALTER TABLE produtos ADD COLUMN custo_centavos INTEGER NOT NULL DEFAULT 0;

CREATE TABLE IF NOT EXISTS estoque_movimentos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    insumo_id INTEGER NOT NULL REFERENCES insumos(id),
    tipo TEXT NOT NULL CHECK (tipo IN ('entrada_compra', 'saida_venda', 'estorno_cancelamento', 'ajuste', 'perda')),
    quantidade REAL NOT NULL,                 -- sempre positiva; o sinal depende do tipo
    custo_unitario_centavos INTEGER,
    referencia_tipo TEXT,                     -- 'pedido', 'compra', 'inventario'
    referencia_id INTEGER,
    usuario_id INTEGER REFERENCES usuarios(id),
    motivo TEXT,
    criado_em TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE TABLE IF NOT EXISTS fornecedores (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    cnpj TEXT NOT NULL UNIQUE,
    razao_social TEXT NOT NULL,
    nome_fantasia TEXT,
    telefone TEXT,
    email TEXT
);

CREATE TABLE IF NOT EXISTS compras_xml (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    fornecedor_id INTEGER REFERENCES fornecedores(id),
    chave_nfe TEXT NOT NULL UNIQUE,
    numero_nfe TEXT,
    serie TEXT,
    emitida_em TEXT,
    valor_total_centavos INTEGER NOT NULL,
    caminho_xml TEXT,
    importada_em TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    usuario_id INTEGER NOT NULL REFERENCES usuarios(id)
);

CREATE TABLE IF NOT EXISTS compras_mapeamento_produtos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    fornecedor_cnpj TEXT NOT NULL,
    codigo_produto_fornecedor TEXT NOT NULL,
    insumo_id INTEGER NOT NULL REFERENCES insumos(id),
    fator_conversao REAL NOT NULL DEFAULT 1,  -- Ex.: 1 caixa = 12 unidades
    UNIQUE (fornecedor_cnpj, codigo_produto_fornecedor)
);

CREATE INDEX IF NOT EXISTS idx_mov_insumo ON estoque_movimentos(insumo_id, criado_em);
CREATE INDEX IF NOT EXISTS idx_ficha_produto ON ficha_tecnica_itens(produto_id);
