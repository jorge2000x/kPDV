# Etapa 1: Cadastro

## T1.1 Repositórios e serviços de cardápio
- **Depende de:** T0.3, T0.4
- **Arquivos:** kpdv/infra/db/repos/cardapio.py, kpdv/servicos/cadastro.py, kpdv/dominio/opcoes.py
- **Fazer:** Categorias, produtos, grupos, opções, vínculos, mesas, formas de pagamento. Excluir item já vendido apenas desativa.
- **Testes:**
  - test_excluir_vendido_desativa
  - test_grupo_define_preco_exige_uma_escolha
  - test_minimo_maximo_de_escolhas
  - test_combo_fixo_e_escolhido (D16)
  - test_produto_sem_dados_fiscais_e_sinalizado
- **Aceite:**
  - [ ] CRUD completo pelos serviços

## T1.2 Tela de Cadastro
- **Depende de:** T1.1, T0.5
- **Arquivos:** kpdv/ui/cadastro.py, kpdv/ui/qml/cadastro/
- **Fazer:** Abas do protótipo, lista com busca, formulário FormCard, erros na própria tela. Grupos de opções criados com nomes livres.
- **Testes:**
  - tests/ui/test_cadastro.py: criar grupo, ligar ao produto, reabrir e conferir
- **Aceite:**
  - [ ] dono cadastra o cardápio real sem ajuda
