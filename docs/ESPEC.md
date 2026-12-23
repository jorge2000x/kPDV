# kPDV 2 — Plano e especificação

Cópia de 22/12/2026 do documento de plano. Em conflito, vale `docs/DECISOES.md`, depois este arquivo.

## Objetivo e escopo

O kPDV 2 é um PDV de restaurante local, reescrito do zero, que na primeira versão vende, emite NFC-e e imprime sem nenhum recurso pela metade. Restaurante na Paraíba, Simples Nacional, um computador com teclado e mouse.

| Área | Entra na versão 1 |
| --- | --- |
| Venda | Balcão e mesa, venda por peso, opções personalizáveis, combos, desconto, CPF na nota, várias formas de pagamento, dividir conta |
| Mesas | Mapa em grade, abrir, transferir, juntar, pré-conta, fechar |
| Cadastro | Categorias, produtos, grupos de opções, combos, mesas, formas de pagamento |
| Configurações | Empresa, fiscal, impressora, taxa de serviço, backup |
| Notas fiscais | NFC-e: emitir, consultar, cancelar, contingência offline, inutilizar, exportar XML do mês |
| Impressora | Elgin i7 ou i7 Plus (USB, 80 mm): DANFE NFC-e, pré-conta, pedido da cozinha, teste |

**Regra de qualidade:** uma função só aparece na tela quando funciona de ponta a ponta. Sem botão decorativo.

**Decisões**

- Mesma stack: Python, PySide6, Kirigami, Kirigami Addons e SQLite.
- Código todo novo. O atual serve apenas de consulta.
- Sem login na versão 1: um operador só. Usuários e permissões vão para o roadmap.
- Sem abrir e fechar caixa na versão 1. Cada venda grava data e forma de pagamento, então o resumo do dia continua possível.

## Arquitetura e banco de dados

São quatro camadas, e cada uma só conversa com a de baixo. As regras de negócio não dependem do Qt, então dá para testá-las sem abrir janela.

| Camada | Pasta | Faz | Não faz |
| --- | --- | --- | --- |
| Tela (QML) | `kpdv/ui/qml` | Mostra estado e chama ações | Calcular, validar, acessar o banco |
| Ponte (PySide6) | `kpdv/ui` | Modelos e controladores, um por tela; tarefas em segundo plano | SQL e regra de negócio |
| Domínio | `kpdv/dominio` | Totais, rateio, troco, validações, estados do pedido e da nota | Importar Qt ou SQLite |
| Infraestrutura | `kpdv/infra` | SQLite, motor fiscal, impressora, backup | Decidir regra de negócio |

**Regras de código**

- Dinheiro em centavos inteiros e quantidade em milésimos inteiros. Nunca `float`.
- Uma ação do usuário é uma transação (`BEGIN IMMEDIATE`).
- Toda ação devolve sucesso ou um erro com mensagem. A tela só avança em caso de sucesso.
- SEFAZ e impressora rodam fora da thread da interface, com fila persistida no banco.
- Senha do certificado no chaveiro do sistema, nunca em log.

**Tabelas**

| Tabela | Guarda |
| --- | --- |
| `categoria`, `produto` | Cardápio, unidade (UN ou KG) e dados fiscais (NCM, CFOP, CSOSN, CST e classificação de IBS/CBS) |
| `grupo_opcao`, `opcao` | Grupos criados no cadastro: tipo de escolha, mínimo, máximo e preço de cada opção |
| `produto_grupo` | Quais grupos cada produto usa e em que ordem |
| `mesa` | Número, nome e área. Livre ou ocupada vem dos pedidos abertos |
| `pedido`, `pedido_item`, `pedido_item_opcao` | Venda de balcão ou mesa, com nome e preço copiados no momento do lançamento |
| `forma_pagamento`, `pagamento` | Formas, códigos da SEFAZ, valores e troco |
| `nota`, `nota_evento`, `inutilizacao` | Estado, chave, protocolo, XML e histórico |
| `numeracao` | Próximo número por série e ambiente |
| `impressora`, `fila_impressao`, `config` | Dispositivo, trabalhos pendentes e ajustes |

## Telas

Uma janela com barra lateral de cinco destinos: Venda, Mesas, Notas, Cadastro e Configurações. Tudo funciona só com teclado, e cada erro aparece na própria tela onde a ação foi feita.

### Venda

Duas colunas: produtos à esquerda, comanda à direita (mínimo de 420 px). Cada item da comanda usa duas linhas, para nada se sobrepor: nome e subtotal em cima, quantidade e ações embaixo.

| Ação | Atalho | Regra |
| --- | --- | --- |
| Nova venda de balcão | F2 | Pede confirmação se houver itens |
| Buscar por nome, código ou EAN | F4 | Enter lança o primeiro resultado. `3*` antes do código lança três |
| Editar item | F6 | Opções do produto e observação |
| CPF ou CNPJ na nota | F7 | Valida o dígito |
| Receber | F8 | Várias formas, troco só em dinheiro, dividir por pessoa ou por item |
| Desconto | F9 | No item ou na venda, em R$ ou %, nunca deixa total negativo |

- Produto por peso abre o campo de quilos, e o operador digita o peso lido na balança.
- Uma venda só é concluída quando os pagamentos cobrem o total.

### Mesas

- Grade de cartões por área: número, livre ou ocupada, total e tempo aberta.
- Ações: abrir, lançar itens (abre a Venda), transferir, juntar, imprimir pré-conta, receber e cancelar com motivo.
- Uma comanda por mesa na versão 1. Para separar a conta, usa-se o dividir conta.
- Ligar e desligar a taxa de serviço por conta.

### Cadastro

- Abas: produtos, categorias, grupos de opções, mesas e formas de pagamento.
- Lista com busca e um formulário FormCard para criar e editar.
- Excluir algo já vendido apenas desativa, para o histórico não mudar.
- Produto sem dados fiscais obrigatórios fica marcado na lista antes de ser vendido.

### Notas fiscais

- Lista por período e status: pendente, autorizada, rejeitada, contingência, cancelada.
- Detalhe com chave, protocolo e o motivo da rejeição em português.
- Ações: reenviar, consultar, reimprimir, cancelar, inutilizar faixa e exportar os XMLs do mês em um zip.

### Configurações

- Empresa: CNPJ, inscrição estadual, endereço.
- Fiscal: certificado A1, ambiente, série, próximo número e botão de testar a SEFAZ.
- Impressora: detectar USB, imprimir teste, cortar papel.
- Geral: taxa de serviço, backup manual e automático.

## Regras de negócio

Estas são as regras propostas. Cada uma vira um teste automático antes de a tela existir, e a tela não pode contorná-las.

**Pedido e itens**

- Um pedido está aberto, concluído ou cancelado. Nada é apagado. Na versão 1, nada bloqueia a venda: não há turno de caixa, login nem permissão.
- Nome e preço são copiados no lançamento. Mudar o cardápio não altera um pedido aberto.
- “Enviar para a cozinha” imprime na Elgin só os itens ainda não enviados.
- Item já enviado não muda. Só pode ser cancelado, com motivo, e sai um cupom de cancelamento para a cozinha.
- Depois do primeiro pagamento, os itens ficam travados até o pagamento ser removido.

**Valores**

- Item: (preço base ou do tamanho + opções) × quantidade − desconto do item.
- Por peso: preço do quilo × peso digitado, arredondado ao centavo (meio para cima).
- Total: soma dos itens − desconto da venda + taxa de serviço.
- Taxa de serviço: só em mesas, percentual configurável, calculada após os descontos e removível a pedido do cliente.
- Os pagamentos precisam cobrir o total. Troco só em dinheiro. Cartão e Pix passam na maquininha à parte, e o sistema só registra forma e valor.
- Dividir a conta calcula as parcelas e gera uma única nota com vários pagamentos. Centavos que sobram vão para a primeira parcela.

**Mesas**

- Mesa ocupada é a que tem pedido aberto. A pré-conta marca a mesa, e um novo lançamento desfaz a marca.
- Transferir leva o pedido para uma mesa livre. Juntar move os itens para a mesa de destino e libera a de origem.

**Venda e nota**

- Ao receber, o operador escolhe **Receber e emitir** (padrão) ou **Receber sem emitir agora**.
- Venda sem nota fica listada em Notas como “a emitir”, com alerta. Ela não some nem pode ser escondida.
- A NFC-e é obrigatória em cada venda ao consumidor. Deixar vendas sem emitir gera risco fiscal, então confirme o uso com o contador.
- Venda concluída não é editada. Para corrigir, cancela-se com motivo, e a nota só pode ser cancelada em até 30 minutos.

### Opções personalizáveis de produto

No cadastro, você cria grupos de opções com o nome que quiser e liga cada grupo aos produtos. O mesmo grupo serve para vários produtos.

| Exemplo de grupo | Escolha | Obrigatório | Preço |
| --- | --- | --- | --- |
| Tamanho | Uma | Sim | Cada opção define o preço |
| Adicionais | Várias, com quantidade | Não | Soma ao item |
| Retirar | Várias | Não | Não altera |
| Ponto da carne | Uma | Sim | Não altera |
| Bebida do combo | Uma entre produtos cadastrados | Sim | Incluída ou com diferença |

- Cada grupo define mínimo, máximo e a ordem em que aparece.
- Todo item aceita observação livre.
- As opções escolhidas saem no pedido da cozinha, na pré-conta e na comanda.
- Na nota, o combo sai como os produtos que o compõem, com o preço rateado, porque bebida e lanche costumam ter tributação diferente. O contador precisa confirmar.

## Fiscal e impressão

O desenvolvimento começa com um emissor simulado e passa para a homologação real quando houver certificado A1 e credenciamento na SEFAZ-PB. Sem os dois, nada de fiscal pode ser declarado pronto.

| Tema | O que a versão 1 faz | Fonte |
| --- | --- | --- |
| IBS e CBS | Campos desde o início. Para o Simples, a validação em produção está prevista para 04/01/2027 (fonte secundária, confirmar) | [Calendário da NT 2025.002](https://apogeu.tech/blog/nt-2025-002-calendario-nfe-nfce), [NT v1.61](https://cgibs.gov.br/upload/arquivos/202612/18063654-acesse-a-nt-2025-002-v1-61-rtc-nf-e-ibs-cbs-is-atc-16-cgibs-e-rfb-1.pdf) |
| QR Code | Só a versão 3, que dispensa o CSC | [NT 2025.001](https://www.fiscaldevtools.com.br/blog/qrcode-nfce-especificacoes) |
| Cancelamento | Até 30 minutos após a autorização (PB) | [SEFAZ-PB](https://inventti.com.br/sefaz-paraiba-alteracao-no-prazo-para-solicitacao-do-cancelamento-da-nfc-e/) |
| Contingência offline | Imprime, guarda na fila e transmite quando a conexão voltar. A partir de 05/04/2027, o limite é o primeiro dia útil seguinte | [Ajuste SINIEF 43/2026](https://www.comunidadecontabilbrasil.com/noticias/post/confaz-altera-regras-de-contingencia-da-nfc-e-por-meio-do-ajuste-sinief-7HaNWDW5W5IgEpG) |
| Destinatário com CNPJ | Permitido na NFC-e | [Ajuste SINIEF 12/2026](https://migrate.info/blog/brasil/ajustes-sinief-10-12-13-2026-danfe-simplificado-tipo-2-cnpj-nfce) |

**Motor fiscal: ACBrLibNFe**, isolado atrás de uma interface com duas implementações, a real e a simulada.

- A [versão Demo](https://www.projetoacbr.com.br/forum/topic/63052-acbrlib-demo-download-livre/) só emite em homologação e para após 30 minutos. Serve para desenvolver.
- Para produção há duas saídas: compilar dos fontes, que o projeto publica como [código aberto LGPL](https://acbr.sourceforge.io/ACBrLib/Questesimportantes.html), ou assinar o [ACBr Pro](https://projetoacbr.com.br/pro/), R$ 1.500 por ano, anunciado como exclusivo para software houses.
- Primeira tarefa técnica: provar que a biblioteca compila ou carrega no Aurora e dentro do AppImage.

**Estados da nota:** pendente → autorizada ou rejeitada. Sem conexão: pendente → contingência → autorizada ou rejeitada. Autorizada → cancelada. Um timeout nunca gera número novo antes de consultar a chave.

**Impressora Elgin i7 ou i7 Plus, USB, 80 mm** ([ficha da i7 Plus](https://www.dicomp.com.br/downloads/materiais_apoio/datasheet/33954-1.pdf): ESC/POS, guilhotina, Linux)

- Comandos ESC/POS enviados direto ao dispositivo USB, com regra udev instalada pelo próprio app (ele pede a senha).
- Quatro documentos: DANFE NFC-e com QR Code, pré-conta, pedido da cozinha e página de teste.
- Falha de impressão nunca desfaz a venda. O trabalho fica na fila, com aviso e botão de tentar de novo.
- Uma impressora simulada gera o mesmo cupom em arquivo, para os testes.

## Etapas

Cada etapa termina com um AppImage que você testa. A seguinte só começa depois do seu aceite.

| Etapa | Entrega | Aceite |
| --- | --- | --- |
| 0. Base | Mockups das cinco telas para sua aprovação; depois janela com Breeze, banco, CI e AppImage | Telas aprovadas e app abrindo no seu Aurora com o tema certo |
| 1. Cadastro | Produtos, grupos de opções, combos, categorias, mesas | Cadastrar o cardápio real |
| 2. Venda | Balcão, peso, desconto, pagamento, dividir conta | Fazer dez vendas só pelo teclado, sem sobreposição em 1366×768 |
| 3. Mesas | Grade, transferir, juntar, pré-conta | Atender três mesas ao mesmo tempo |
| 4. Impressora | Detecção USB, teste, pré-conta | Cupom sai correto na sua impressora |
| 5. Fiscal simulado | Fluxo completo de notas sem SEFAZ | Todos os estados reproduzidos, inclusive queda de internet |
| 6. Homologação | ACBrLib com certificado, DANFE com QR Code | SEFAZ-PB autoriza, cancela, inutiliza e aceita contingência |
| 7. Produção | Backup, restauração, checklist | Primeira nota real |

**Qualidade em todas as etapas:** testes de domínio e banco, teste que abre cada tela no CI e captura de tela de cada uma em 1366×768 para você revisar.

## Roadmap (depois da versão 1)

1. Usuários e permissões, com senha de supervisor para cancelar e dar desconto.
2. Caixa: abertura, sangria, suprimento e fechamento.
3. Cozinha: impressora do setor e tela de pedidos.
4. Relatórios de vendas.
5. Meio a meio, delivery, clientes e NF-e modelo 55.
6. Estoque e registro do garçom.

## A confirmar

- [x] Caixa e usuários ficam fora da versão 1.
- [x] O código novo entra em um branch limpo (`v2`) do repositório atual.
- [ ] Impressora Elgin: confirmar na etiqueta se é i7 ou i7 Plus.
- [ ] Existe contador para informar CSOSN, NCM e a classificação de IBS/CBS dos produtos?
- [ ] O restaurante já é credenciado para emitir NFC-e, e quem providencia o certificado A1?
