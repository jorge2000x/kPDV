# Etapa 7: Produção

## T7.1 Backup e restauração
- **Depende de:** T5.2
- **Arquivos:** kpdv/infra/backup.py, kpdv/ui/qml/config/
- **Fazer:** Backup manual e diário pela API do SQLite; restauração aplicada na próxima abertura.
- **Testes:**
  - restaurar recupera vendas e XMLs
  - backup corrompido é recusado
- **Aceite:**
  - [ ] dono restaura num teste

## T7.2 Checklist e primeira nota real
- **Depende de:** T6.3, T6.4, T7.1, T4.3, T5.3
- **Arquivos:** docs/producao.md
- **Fazer:** Ambiente de produção, numeração, licença do motor, roteiro de contingência.
- **Testes:**
  - ensaio completo em homologação
- **Aceite:**
  - [ ] primeira nota real autorizada
