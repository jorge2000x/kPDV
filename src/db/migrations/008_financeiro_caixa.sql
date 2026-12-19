-- 008_financeiro_caixa.sql — conferência por forma de pagamento, despesas e caixa cego
-- Fase 2: Caixa Cego, Leitura X/Z, Relatórios e Restauração

-- Conferência por forma de pagamento no fechamento do turno
CREATE TABLE IF NOT EXISTS caixa_fechamento_formas (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    turno_id INTEGER NOT NULL REFERENCES caixa_turnos(id) ON DELETE CASCADE,
    forma TEXT NOT NULL,                      -- 'dinheiro', 'credito', 'debito', 'pix', 'vr', 'va'
    esperado_centavos INTEGER NOT NULL,
    informado_centavos INTEGER NOT NULL,
    diferenca_centavos INTEGER NOT NULL,      -- informado - esperado
    UNIQUE (turno_id, forma)
);

-- Registro de despesas do caixa
CREATE TABLE IF NOT EXISTS despesas_caixa (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    turno_id INTEGER REFERENCES caixa_turnos(id),
    categoria TEXT NOT NULL,                  -- 'fornecedor', 'gas', 'frete', 'limpeza', 'outros'
    descricao TEXT NOT NULL,
    valor_centavos INTEGER NOT NULL,
    pago_em TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    usuario_id INTEGER NOT NULL REFERENCES usuarios(id),
    observacao TEXT
);

-- Parámetros para caixa cego e alertas
INSERT OR IGNORE INTO parametros (chave, valor) VALUES
    ('caixa_cego_ativo', '1'),
    ('alerta_diferenca_caixa_centavos', '500'); -- R$ 5,00

CREATE INDEX IF NOT EXISTS idx_despesas_pago ON despesas_caixa(pago_em);
CREATE INDEX IF NOT EXISTS idx_fechamento_formas_turno ON caixa_fechamento_formas(turno_id);
