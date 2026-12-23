-- 012_autorizacao_data.sql — data/hora de autorização SEFAZ

ALTER TABLE notas_fiscais ADD COLUMN autorizada_em TEXT;
