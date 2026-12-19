-- 009_fiscal_avancado.sql — suporte a NF-e modelo 55 e clientes PJ/PF

CREATE TABLE IF NOT EXISTS clientes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    tipo TEXT NOT NULL CHECK (tipo IN ('PF', 'PJ')),
    cpf_cnpj TEXT NOT NULL UNIQUE,
    nome_razao_social TEXT NOT NULL,
    nome_fantasia TEXT,
    indicador_ie INTEGER NOT NULL DEFAULT 9,  -- 1=Contribuinte, 2=Isento, 9=Não contribuinte
    inscricao_estadual TEXT,
    telefone TEXT,
    email TEXT,
    cep TEXT,
    logradouro TEXT,
    numero TEXT,
    complemento TEXT,
    bairro TEXT,
    municipio TEXT,
    codigo_municipio_ibge TEXT,
    uf TEXT DEFAULT 'PB',
    criado_em TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

ALTER TABLE pedidos ADD COLUMN cliente_id INTEGER REFERENCES clientes(id);
ALTER TABLE config_emitente ADD COLUMN serie_nfe INTEGER NOT NULL DEFAULT 1;
ALTER TABLE config_emitente ADD COLUMN proximo_numero_nfe INTEGER NOT NULL DEFAULT 1;
ALTER TABLE config_emitente ADD COLUMN nfe_habilitada INTEGER NOT NULL DEFAULT 0;

CREATE INDEX IF NOT EXISTS idx_clientes_nome ON clientes(nome_razao_social);
CREATE INDEX IF NOT EXISTS idx_clientes_telefone ON clientes(telefone);

-- Controle de numeração inutilizada
CREATE TABLE IF NOT EXISTS numeros_inutilizados (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    serie INTEGER NOT NULL,
    modelo INTEGER NOT NULL DEFAULT 55,  -- 55=NF-e, 65=NFC-e
    numero_inicial INTEGER NOT NULL,
    numero_final INTEGER NOT NULL,
    justificativa TEXT NOT NULL,
    usuario_id INTEGER REFERENCES usuarios(id),
    data TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    protocolo TEXT,
    UNIQUE (serie, modelo, numero_inicial, numero_final)
);

CREATE INDEX IF NOT EXISTS idx_inutilizados_data ON numeros_inutilizados(data);
CREATE INDEX IF NOT EXISTS idx_inutilizados_serie ON numeros_inutilizados(serie, modelo);

INSERT OR IGNORE INTO parametros (chave, valor) VALUES
    ('emitir_nfce_automatico', '0'),
    ('prazo_transmissao_contingencia_h', '24');
