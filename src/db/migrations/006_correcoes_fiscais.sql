-- 006_correcoes_fiscais.sql — correções de campos fiscais e persistências (auditoria)
-- Adiciona campos faltantes para o motor fiscal e preserva desconto/taxa por pedido.

ALTER TABLE config_emitente ADD COLUMN municipio TEXT NOT NULL DEFAULT '';
ALTER TABLE pedidos ADD COLUMN taxa_servico_pct REAL NOT NULL DEFAULT 0;
ALTER TABLE pedidos ADD COLUMN desconto_total_centavos INTEGER NOT NULL DEFAULT 0;
