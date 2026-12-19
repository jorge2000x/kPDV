-- 015_correcoes_auditoria.sql — correções de auditoria (não editar migrações aplicadas)
-- PIN rápido pessoal por usuário (login por PIN deixa de ser compartilhado).
ALTER TABLE usuarios ADD COLUMN pin_hash TEXT;

-- Motivo do cancelamento do pedido (antes era recebido e descartado) e
-- endereço do delivery (a migração 011 não criou a coluna).
ALTER TABLE pedidos ADD COLUMN motivo_cancelamento TEXT;
ALTER TABLE pedidos ADD COLUMN endereco_entrega TEXT;

-- Campos simples de cliente previstos na 011 (o CREATE TABLE dela era no-op
-- porque a 009 já havia criado `clientes` com outro schema).
ALTER TABLE clientes ADD COLUMN endereco TEXT;
ALTER TABLE clientes ADD COLUMN referencia TEXT;
