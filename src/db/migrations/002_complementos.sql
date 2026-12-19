-- 002_complementos.sql — lacunas do schema inicial identificadas ao detalhar os sub-planos
-- (adicionais por item, dados de cancelamento da NFC-e, cancelamento de item, parâmetros).

-- Adicionais escolhidos em cada item (o schema inicial tinha `adicionais`, mas sem vínculo ao item).
-- nome/preço são copiados no momento da venda: mudar o cadastro depois não altera pedidos antigos.
CREATE TABLE IF NOT EXISTS itens_pedido_adicionais (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    item_id INTEGER NOT NULL REFERENCES itens_pedido(id) ON DELETE CASCADE,
    adicional_id INTEGER REFERENCES adicionais(id),
    nome TEXT NOT NULL,
    preco_centavos INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS idx_itens_adic_item ON itens_pedido_adicionais(item_id);

-- Item cancelado após ir para a cozinha (mantém histórico em vez de apagar a linha).
ALTER TABLE itens_pedido ADD COLUMN cancelado_em TEXT;
ALTER TABLE itens_pedido ADD COLUMN motivo_cancelamento TEXT;

-- Eventos fiscais da nota.
ALTER TABLE notas_fiscais ADD COLUMN cancelada_em TEXT;
ALTER TABLE notas_fiscais ADD COLUMN justificativa_cancelamento TEXT;
ALTER TABLE notas_fiscais ADD COLUMN protocolo_cancelamento TEXT;
ALTER TABLE notas_fiscais ADD COLUMN caminho_xml_cancelamento TEXT;
ALTER TABLE notas_fiscais ADD COLUMN tentativas_envio INTEGER NOT NULL DEFAULT 0;
ALTER TABLE notas_fiscais ADD COLUMN ultima_tentativa_em TEXT;

-- Faixas de numeração inutilizadas.
CREATE TABLE IF NOT EXISTS inutilizacoes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    serie INTEGER NOT NULL,
    numero_inicial INTEGER NOT NULL,
    numero_final INTEGER NOT NULL,
    ambiente INTEGER NOT NULL,
    justificativa TEXT NOT NULL,
    protocolo TEXT,
    caminho_xml TEXT,
    criada_em TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

-- Parâmetros ajustáveis sem recompilar (regras que variam por UF/estabelecimento).
CREATE TABLE IF NOT EXISTS parametros (
    chave TEXT PRIMARY KEY,
    valor TEXT NOT NULL
);
INSERT OR IGNORE INTO parametros (chave, valor) VALUES
    ('taxa_servico_percentual', '10'),
    ('janela_cancelamento_nfce_min', '30'),
    ('limite_cpf_obrigatorio_centavos', '50000'),
    ('intervalo_reenvio_contingencia_s', '300'),
    ('prazo_transmissao_contingencia_h', '24'),
    ('retencao_xml_anos', '5');
