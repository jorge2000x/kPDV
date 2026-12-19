-- 018_kot_estacoes.sql — KOT numerado por estação/dia, roteamento por
-- produto e registro de envio do item (M3/K-1..K-3).

-- Produto pode ter estação própria; sem estação vale o setor da categoria
-- e, em último caso, a estação padrão do terminal (parâmetro estacao_padrao).
ALTER TABLE produtos ADD COLUMN estacao TEXT;

-- KOTs sequenciais por estação e dia (nº impresso no cabeçalho, F-048).
CREATE TABLE IF NOT EXISTS kots (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    pedido_id INTEGER NOT NULL REFERENCES pedidos(id),
    estacao TEXT NOT NULL,
    numero INTEGER NOT NULL,
    reimpressoes INTEGER NOT NULL DEFAULT 0,
    criado_em TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);
CREATE UNIQUE INDEX IF NOT EXISTS ux_kot_estacao_dia_numero
    ON kots(estacao, numero, date(criado_em));

-- Envio registrado por item (K-3): quando, para qual estação, em qual KOT.
ALTER TABLE itens_pedido ADD COLUMN kot_id INTEGER REFERENCES kots(id);
ALTER TABLE itens_pedido ADD COLUMN enviado_em TEXT;
ALTER TABLE itens_pedido ADD COLUMN estacao_envio TEXT;

-- Fallback de impressão usado pelo job (K-2).
ALTER TABLE fila_impressao ADD COLUMN usou_fallback INTEGER NOT NULL DEFAULT 0;

INSERT OR IGNORE INTO parametros (chave, valor) VALUES
    ('kot_por_item', '0'),
    ('estacao_padrao', 'cozinha');
