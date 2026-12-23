"""Repositórios: funções finas de SQL que recebem uma ``sqlite3.Connection``.

Módulos previstos (um por agregado, sem dependência de Qt):
    config_emitente, usuarios, produtos, mesas, pedidos, caixa, notas, fila_impressao

Models/controllers chamam os repositórios; o SQL não vaza para a camada Qt.
Veja docs/plans/02-banco-de-dados.md.
"""
