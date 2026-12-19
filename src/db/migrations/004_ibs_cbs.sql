-- 004_ibs_cbs.sql — parâmetros de vigência e limites (planos 10 e 12)
INSERT OR IGNORE INTO parametros (chave, valor) VALUES
    ('ibs_cbs_obrigatorio', '0'),
    ('desconto_grande_percentual', '10'),
    ('bloqueio_tela_minutos', '5');
