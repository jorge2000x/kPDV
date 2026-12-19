-- 017_venda_salao_m2.sql — máquina de estados do pedido/item, comandas
-- múltiplas, acréscimos (couvert/rolha) e layout editável de mesas (M2).
-- O status grosseiro (aberto/fechado/cancelado, CHECK da 001) é mantido;
-- o estado fino da especificação vive em pedidos.estado (order_state.py).

ALTER TABLE pedidos ADD COLUMN estado TEXT NOT NULL DEFAULT 'aberto';
ALTER TABLE pedidos ADD COLUMN ticket TEXT;
ALTER TABLE pedidos ADD COLUMN garcom_id INTEGER REFERENCES usuarios(id);
ALTER TABLE pedidos ADD COLUMN couvert_centavos INTEGER NOT NULL DEFAULT 0;
ALTER TABLE pedidos ADD COLUMN rolha_centavos INTEGER NOT NULL DEFAULT 0;
CREATE INDEX IF NOT EXISTS idx_pedidos_mesa_status ON pedidos(mesa_id, status, estado);

-- Múltiplas comandas por mesa (F-018): derruba a unicidade de 1 pedido aberto/mesa da 003.
DROP INDEX IF EXISTS ux_pedido_aberto_mesa;

-- Sub-ciclo do item: pronto/servido pela cozinha/salão (KDS marca pronto).
ALTER TABLE itens_pedido ADD COLUMN pronto_em TEXT;
ALTER TABLE itens_pedido ADD COLUMN servido_em TEXT;

-- Mapa de mesas editável: posição/tamanho/setor persistidos (V-3).
ALTER TABLE mesas ADD COLUMN x REAL NOT NULL DEFAULT 0;
ALTER TABLE mesas ADD COLUMN y REAL NOT NULL DEFAULT 0;
ALTER TABLE mesas ADD COLUMN w REAL NOT NULL DEFAULT 0;
ALTER TABLE mesas ADD COLUMN h REAL NOT NULL DEFAULT 0;
ALTER TABLE mesas ADD COLUMN area TEXT NOT NULL DEFAULT 'Salão';
