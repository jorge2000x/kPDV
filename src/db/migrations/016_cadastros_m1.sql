-- 016_cadastros_m1.sql — grade de preço, foto, grupos de modificadores,
-- impressora do bar (fallback) e catálogo granular de permissões (M1).

-- Produto: foto local (WebP redimensionado) e grade de preço por tamanho
-- (JSON {"P": centavos, "M": centavos, "G": centavos}).
ALTER TABLE produtos ADD COLUMN foto_path TEXT;
ALTER TABLE produtos ADD COLUMN preco_grade_json TEXT;
CREATE INDEX IF NOT EXISTS idx_produtos_nome ON produtos(nome COLLATE NOCASE);

-- Grupos de modificadores (F-039): min/max/free por grupo, N:N com produto.
CREATE TABLE IF NOT EXISTS grupos_modificadores (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nome TEXT NOT NULL UNIQUE,
    min_select INTEGER NOT NULL DEFAULT 0,
    max_select INTEGER NOT NULL DEFAULT 1,
    free_qty INTEGER NOT NULL DEFAULT 0,
    ativo INTEGER NOT NULL DEFAULT 1,
    criado_em TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE TABLE IF NOT EXISTS produto_grupos_modificadores (
    produto_id INTEGER NOT NULL REFERENCES produtos(id) ON DELETE CASCADE,
    grupo_id INTEGER NOT NULL REFERENCES grupos_modificadores(id) ON DELETE CASCADE,
    ordem INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (produto_id, grupo_id)
);

ALTER TABLE adicionais ADD COLUMN grupo_id INTEGER REFERENCES grupos_modificadores(id);
CREATE INDEX IF NOT EXISTS idx_adicionais_grupo ON adicionais(grupo_id);

-- Estação bar com impressora própria (fallback para a cozinha quando vazia).
ALTER TABLE config_emitente ADD COLUMN impressora_bar_tipo TEXT NOT NULL DEFAULT 'tcp';
ALTER TABLE config_emitente ADD COLUMN impressora_bar_destino TEXT;

-- Catálogo granular de permissões (spec M1/C-2), espelhando a matriz de
-- domínio em seguranca.PERMISSOES (a tela de matriz lê/escreve estas tabelas).
INSERT OR IGNORE INTO permissions (chave, descricao) VALUES
    ('sale.discount.item', 'Desconto em item/pedido dentro do limite'),
    ('sale.discount.over_limit', 'Desconto acima do limite (exige supervisor)'),
    ('sale.cancel', 'Cancelar pedido/venda'),
    ('item.cancel.after_kot', 'Cancelar item após envio à cozinha'),
    ('shift.open', 'Abrir turno de caixa'),
    ('shift.close', 'Fechar turno de caixa'),
    ('shift.sangria', 'Sangria/suprimento de caixa'),
    ('fiscal.cancel', 'Cancelar NFC-e'),
    ('admin.menu', 'Acessar retaguarda/cadastros'),
    ('admin.users', 'Gerenciar usuários e matriz de permissões'),
    ('admin.printers', 'Configurar impressoras e estações'),
    ('admin.config', 'Configuração fiscal e do terminal');

INSERT OR IGNORE INTO role_permissions (role_id, permission_id)
SELECT r.id, p.id FROM roles r, permissions p
WHERE r.nome = 'admin' AND p.chave IN (
    'sale.discount.item', 'sale.discount.over_limit', 'sale.cancel',
    'item.cancel.after_kot', 'shift.open', 'shift.close', 'shift.sangria',
    'fiscal.cancel', 'admin.menu', 'admin.users', 'admin.printers', 'admin.config'
);

INSERT OR IGNORE INTO role_permissions (role_id, permission_id)
SELECT r.id, p.id FROM roles r, permissions p
WHERE r.nome = 'caixa' AND p.chave IN (
    'sale.discount.item', 'sale.discount.over_limit', 'sale.cancel',
    'item.cancel.after_kot', 'shift.open', 'shift.close', 'shift.sangria',
    'fiscal.cancel'
);

INSERT OR IGNORE INTO role_permissions (role_id, permission_id)
SELECT r.id, p.id FROM roles r, permissions p
WHERE r.nome = 'garcom' AND p.chave IN ('sale.discount.item');

INSERT OR IGNORE INTO role_permissions (role_id, permission_id)
SELECT r.id, p.id FROM roles r, permissions p
WHERE r.nome = 'gerente' AND p.chave IN (
    'sale.discount.item', 'sale.discount.over_limit', 'sale.cancel',
    'item.cancel.after_kot', 'shift.open', 'shift.close',
    'fiscal.cancel', 'admin.menu'
);
