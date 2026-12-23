-- 003_indices_e_observacao.sql — índices únicos parciais e coluna de observação no fechamento
-- Referências: docs/plans/05-pedido-mesa-pagamento.md e 06-caixa.md

-- Uma mesa tem no máximo um pedido aberto por vez.
CREATE UNIQUE INDEX IF NOT EXISTS ux_pedido_aberto_mesa
    ON pedidos(mesa_id) WHERE status = 'aberto' AND mesa_id IS NOT NULL;

-- Só um turno aberto por vez.
CREATE UNIQUE INDEX IF NOT EXISTS ux_turno_aberto
    ON caixa_turnos(status) WHERE status = 'aberto';

-- Observação obrigatória quando a diferença de fechamento é diferente de zero.
ALTER TABLE caixa_turnos ADD COLUMN observacao_fechamento TEXT;
