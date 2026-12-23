-- 019_pagamentos_m4.sql — parcelas/contactless/status do pagamento,
-- ajuste de troco redondo, fiscal_pending (M4/P-3, P-4).

ALTER TABLE pagamentos ADD COLUMN parcelas INTEGER NOT NULL DEFAULT 1;
ALTER TABLE pagamentos ADD COLUMN contactless INTEGER NOT NULL DEFAULT 0;
ALTER TABLE pagamentos ADD COLUMN status TEXT NOT NULL DEFAULT 'confirmed'
    CHECK (status IN ('confirmed', 'cancelled'));
ALTER TABLE pagamentos ADD COLUMN ajuste_arredondamento_centavos INTEGER NOT NULL DEFAULT 0;

-- Fechamento local conclui e marca pendência fiscal para o M5 consumir (P-4).
ALTER TABLE pedidos ADD COLUMN fiscal_pending INTEGER NOT NULL DEFAULT 0;

INSERT OR IGNORE INTO parametros (chave, valor) VALUES
    ('troco_redondo_centavos', '0');
