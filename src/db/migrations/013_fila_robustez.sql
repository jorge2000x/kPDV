-- 013_fila_robustez.sql — reserva de job, backoff e recuperação

-- Recria a tabela fila_impressao com CHECK atualizado para incluir 'enviando'
CREATE TABLE IF NOT EXISTS fila_impressao_new (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    destino TEXT NOT NULL,
    conteudo_escpos BLOB NOT NULL,
    tentativas INTEGER NOT NULL DEFAULT 0,
    status TEXT NOT NULL DEFAULT 'pendente' CHECK (status IN ('pendente', 'enviando', 'impresso', 'erro')),
    ultimo_erro TEXT,
    criado_em TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    reservado_em TEXT,
    proxima_tentativa_em TEXT
);

-- Copia dados da tabela antiga (se existir)
INSERT INTO fila_impressao_new (id, destino, conteudo_escpos, tentativas, status, ultimo_erro, criado_em)
SELECT id, destino, conteudo_escpos, tentativas, status, ultimo_erro, criado_em
FROM fila_impressao;

-- Remove tabela antiga e renomeia
DROP TABLE fila_impressao;
ALTER TABLE fila_impressao_new RENAME TO fila_impressao;

-- Índice para consulta de jobs prontos para tentativa
CREATE INDEX IF NOT EXISTS idx_fila_prontos
ON fila_impressao(destino, status, proxima_tentativa_em);
