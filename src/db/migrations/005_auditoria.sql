-- 005_auditoria.sql — tabela de auditoria para ações sensíveis (plano 12)
CREATE TABLE IF NOT EXISTS auditoria (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    usuario_id INTEGER REFERENCES usuarios(id),
    acao TEXT NOT NULL,
    detalhe TEXT,
    criado_em TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);
CREATE INDEX IF NOT EXISTS idx_auditoria_usuario ON auditoria(usuario_id, criado_em);
CREATE INDEX IF NOT EXISTS idx_auditoria_acao ON auditoria(acao, criado_em);
