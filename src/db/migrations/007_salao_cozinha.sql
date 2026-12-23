-- 007_salao_cozinha.sql — comandas, divisão de conta, histórico de mesas e setores
-- Fase 1: Salão e Cozinha de Combate

-- Permite múltiplas comandas/subcontas por mesa (ou comanda nominal sem mesa)
ALTER TABLE pedidos ADD COLUMN comanda_codigo TEXT;
ALTER TABLE pedidos ADD COLUMN pessoas_qtd INTEGER NOT NULL DEFAULT 1;
ALTER TABLE pedidos ADD COLUMN observacao_geral TEXT;

-- Histórico de transferts e junções de mesa para auditoria
CREATE TABLE IF NOT EXISTS pedidos_transferencias (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    pedido_origem_id INTEGER NOT NULL REFERENCES pedidos(id),
    pedido_destino_id INTEGER REFERENCES pedidos(id),
    mesa_origem_id INTEGER REFERENCES mesas(id),
    mesa_destino_id INTEGER REFERENCES mesas(id),
    tipo TEXT NOT NULL CHECK (tipo IN ('transferir_mesa', 'juntar_mesas', 'separar_item')),
    usuario_id INTEGER NOT NULL REFERENCES usuarios(id),
    motivo TEXT,
    criado_em TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

-- Registro de pagamentos parciais (permite dividir conta por pessoa ou item)
CREATE TABLE IF NOT EXISTS conta_divisoes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    pedido_id INTEGER NOT NULL REFERENCES pedidos(id) ON DELETE CASCADE,
    numero_parcela INTEGER NOT NULL,
    descricao TEXT,
    valor_centavos INTEGER NOT NULL,
    status TEXT NOT NULL DEFAULT 'pendente' CHECK (status IN ('pendente', 'pago')),
    pagamento_id INTEGER REFERENCES pagamentos(id),
    criado_em TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

-- Controle de quem enviou e quem cancelou cada item
ALTER TABLE itens_pedido ADD COLUMN usuario_lancamento_id INTEGER REFERENCES usuarios(id);
ALTER TABLE itens_pedido ADD COLUMN usuario_cancelamento_id INTEGER REFERENCES usuarios(id);
ALTER TABLE itens_pedido ADD COLUMN setor_impressao TEXT DEFAULT 'cozinha';
ALTER TABLE itens_pedido ADD COLUMN enviado_cozinha_em TEXT;

CREATE INDEX IF NOT EXISTS idx_pedidos_comanda ON pedidos(comanda_codigo, status);
CREATE INDEX IF NOT EXISTS idx_divisoes_pedido ON conta_divisoes(pedido_id, status);
CREATE INDEX IF NOT EXISTS idx_transf_origem ON pedidos_transferencias(pedido_origem_id);
