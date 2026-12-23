# Índice do plano

Só o orquestrador marca as caixas. Cada etapa termina com um AppImage e o aceite do dono; a tela da etapa seguinte só começa depois. Domínio, banco e serviços podem andar antes.

## Tarefas

### Etapa 0: Base ([detalhes](etapa-0.md))
- [ ] T0.1 Esqueleto do projeto e CI
- [ ] T0.2 Protótipos das telas para aprovação (após T0.1)
- [ ] T0.3 Domínio: dinheiro, cálculo e documento (após T0.1)
- [ ] T0.4 Banco e migrações (após T0.1)
- [ ] T0.5 Casca do aplicativo (após T0.2, T0.4)
- [ ] T0.6 AppImage (após T0.5)
- [ ] T0.7 Prova do ACBrLibNFe (após T0.1)

### Etapa 1: Cadastro ([detalhes](etapa-1.md))
- [ ] T1.1 Repositórios e serviços de cardápio (após T0.3, T0.4)
- [ ] T1.2 Tela de Cadastro (após T1.1, T0.5)

### Etapa 2: Venda ([detalhes](etapa-2.md))
- [ ] T2.1 Pedido: lançar, alterar, cancelar (após T1.1)
- [ ] T2.2 Pagamento e divisão (após T2.1)
- [ ] T2.3 Tela de Venda (após T2.1, T0.5)
- [ ] T2.4 Tela de Pagamento (após T2.2, T2.3)

### Etapa 3: Mesas ([detalhes](etapa-3.md))
- [ ] T3.1 Serviço de mesas (após T2.2)
- [ ] T3.2 Tela de Mesas (após T3.1, T2.4)

### Etapa 4: Impressora ([detalhes](etapa-4.md))
- [ ] T4.1 Documentos, fila e impressora simulada (após T3.1)
- [ ] T4.2 Driver USB Elgin (após T4.1)
- [ ] T4.3 Impressão nas telas (após T4.1, T3.2)

### Etapa 5: Fiscal simulado ([detalhes](etapa-5.md))
- [ ] T5.1 Estados da nota e motor simulado (após T2.2)
- [ ] T5.2 Telas de Notas e emissão no pagamento (após T5.1, T2.4)
- [ ] T5.3 DANFE e QR Code (após T5.1, T4.1)

### Etapa 6: Homologação SEFAZ ([detalhes](etapa-6.md))
- [ ] T6.1 Configuração fiscal (após T5.2, T0.7)
- [ ] T6.2 Motor ACBrLib e dados da nota (após T6.1)
- [ ] T6.3 Cancelar, inutilizar, contingência reais (após T6.2)
- [ ] T6.4 Emissão posterior (após T6.2)

### Etapa 7: Produção ([detalhes](etapa-7.md))
- [ ] T7.1 Backup e restauração (após T5.2)
- [ ] T7.2 Checklist e primeira nota real (após T6.3, T6.4, T7.1, T4.3, T5.3)

## Ondas (tarefas da mesma onda podem rodar em paralelo)

1. T0.1
2. T0.2, T0.3, T0.4, T0.7
3. T0.5, T1.1
4. T0.6, T1.2, T2.1
5. T2.2, T2.3
6. T2.4, T3.1, T5.1
7. T3.2, T4.1, T5.2
8. T4.2, T4.3, T5.3, T6.1, T7.1
9. T6.2
10. T6.3, T6.4
11. T7.2

Antes de rodar em paralelo, confira se as tarefas não listam o mesmo arquivo. Se listarem, rode em sequência.

## Papéis
- **Orquestrador:** distribui tarefas, faz merge, mantém este índice, leva dúvidas ao dono.
- **Implementador:** uma tarefa, um PR.
- **Revisor:** contexto novo; lê tarefa, ESPEC, DECISOES e o diff; não corrige, aponta.
- **Dono:** aprova protótipos, testa o AppImage, responde bloqueios.

## Prompt para lançar um implementador

> Trabalhe no repositório kPDV, branch `v2`. Leia `AGENTS.md`. Execute somente a tarefa <ID> de `docs/plano/etapa-<N>.md`. Ao terminar, abra o PR descrito no AGENTS.md e diga o que não verificou.

## Prompt para lançar um revisor

> Revise o PR da tarefa <ID> contra `docs/plano/etapa-<N>.md`, `docs/ESPEC.md`, `docs/DECISOES.md` e `AGENTS.md`. Rode os testes. Liste só problemas concretos, com arquivo, linha e como reproduzir.
