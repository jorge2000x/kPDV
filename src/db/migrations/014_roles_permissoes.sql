-- 014_roles_permissoes.sql — tabelas de papéis e permissões (fase M0, S-2)

CREATE TABLE IF NOT EXISTS roles (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nome TEXT NOT NULL UNIQUE,
    descricao TEXT
);

CREATE TABLE IF NOT EXISTS permissions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    chave TEXT NOT NULL UNIQUE,
    descricao TEXT
);

CREATE TABLE IF NOT EXISTS role_permissions (
    role_id INTEGER NOT NULL REFERENCES roles(id),
    permission_id INTEGER NOT NULL REFERENCES permissions(id),
    PRIMARY KEY (role_id, permission_id)
);

-- Atribui permissões padrão aos papéis
INSERT OR IGNORE INTO roles (nome, descricao) VALUES
    ('admin', 'Administrador — acesso total'),
    ('caixa', 'Operador de caixa — vendas e turno'),
    ('garcom', 'Garçom — lança itens em mesas'),
    ('gerente', 'Gerente — relatórios e cadastros');

INSERT OR IGNORE INTO permissions (chave, descricao) VALUES
    ('sale.create', 'Criar venda/pedido'),
    ('sale.cancel', 'Cancelar venda/pedido'),
    ('sale.discount', 'Aplicar desconto'),
    ('sale.discount.over_limit', 'Aplicar desconto acima do limite'),
    ('payment.cash', 'Receber pagamento em dinheiro'),
    ('payment.card', 'Receber pagamento com cartão'),
    ('payment.pix', 'Receber pagamento com Pix'),
    ('shift.open', 'Abrir turno de caixa'),
    ('shift.close', 'Fechar turno de caixa'),
    ('shift.sangria', 'Registrar sangria'),
    ('shift.suprimento', 'Registrar suprimento'),
    ('fiscal.emit', 'Emitir NFC-e'),
    ('fiscal.cancel', 'Cancelar NFC-e'),
    ('fiscal.configure', 'Configurar dados fiscais'),
    ('product.manage', 'Gerenciar produtos'),
    ('user.manage', 'Gerenciar usuários'),
    ('report.view', 'Visualizar relatórios'),
    ('config.view', 'Visualizar configurações');

-- Atribui permissões ao papel admin (todas)
INSERT OR IGNORE INTO role_permissions (role_id, permission_id)
SELECT r.id, p.id FROM roles r, permissions p WHERE r.nome = 'admin';

-- Atribui permissões ao papel caixa
INSERT OR IGNORE INTO role_permissions (role_id, permission_id)
SELECT r.id, p.id FROM roles r, permissions p
WHERE r.nome = 'caixa' AND p.chave IN (
    'sale.create', 'sale.cancel', 'sale.discount', 'payment.cash',
    'payment.card', 'payment.pix', 'shift.open', 'shift.close',
    'shift.sangria', 'shift.suprimento', 'fiscal.emit', 'fiscal.cancel',
    'report.view'
);

-- Atribui permissões ao papel garcom
INSERT OR IGNORE INTO role_permissions (role_id, permission_id)
SELECT r.id, p.id FROM roles r, permissions p
WHERE r.nome = 'garcom' AND p.chave IN ('sale.create');

-- Atribui permissões ao papel gerente
INSERT OR IGNORE INTO role_permissions (role_id, permission_id)
SELECT r.id, p.id FROM roles r, permissions p
WHERE r.nome = 'gerente' AND p.chave IN (
    'sale.create', 'sale.cancel', 'sale.discount', 'payment.cash',
    'payment.card', 'payment.pix', 'shift.open', 'shift.close',
    'fiscal.emit', 'fiscal.cancel', 'product.manage', 'report.view', 'config.view'
);
