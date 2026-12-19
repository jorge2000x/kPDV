-- Migração 007: Módulo de Delivery
-- Adiciona campos de delivery aos pedidos e cria tabela de clientes.

ALTER TABLE pedidos ADD COLUMN taxa_entrega_centavos INTEGER DEFAULT 0;
ALTER TABLE pedidos ADD COLUMN entregador TEXT;
ALTER TABLE pedidos ADD COLUMN status_entrega TEXT DEFAULT 'preparo';
-- status_entrega: 'preparo', 'saiu', 'entregue'

CREATE TABLE IF NOT EXISTS clientes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nome TEXT NOT NULL,
    telefone TEXT,
    endereco TEXT,
    referencia TEXT,
    criado_em TEXT DEFAULT (datetime('now', 'localtime'))
);

CREATE INDEX IF NOT EXISTS idx_clientes_telefone ON clientes(telefone);
