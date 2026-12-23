# Contratos entre camadas

Assinaturas estáveis. Mudar um contrato é uma tarefa própria, revisada, nunca um efeito colateral.

## Pacotes
```
kpdv/
  __main__.py          # aplica o estilo, abre o banco, sobe o QML
  dominio/             # puro: dinheiro.py, calculo.py, opcoes.py, pedido.py, nota.py, documento.py, erros.py
  infra/db/            # conexao.py, migracoes/, repos/<agregado>.py
  infra/fiscal/        # motor.py (protocolo), simulado.py, acbr.py
  infra/impressao/     # driver.py, escpos.py, simulada.py, documentos.py, fila.py
  infra/backup.py
  servicos/            # casos de uso: abrem a transação e juntam dominio + infra
  ui/                  # controladores e modelos PySide6, um por tela
  ui/qml/
tests/{dominio,infra,servicos,ui}
```
`servicos` é o único lugar que abre transação. `ui` chama `servicos`; nunca `infra` direto.

## Erros
```python
class ErroDeNegocio(Exception):      # mensagem pronta para o usuário, em PT-BR
    codigo: str                      # estável, para testes: "mesa.ocupada"
```
Serviços devolvem o resultado ou levantam `ErroDeNegocio`. Controladores capturam e devolvem a QML
`{"ok": bool, "erro": str, "dados": ...}` em todo `@Slot` que muda estado.

## Domínio (assinaturas mínimas)
```python
arredondar(valor: Decimal) -> int
preco_unitario(base: int, escolhas: Sequence[Escolha]) -> int
total_linha(unit: int, qtd_mil: int, desconto: int) -> int
totais(linhas: Sequence[int], desconto: int, taxa_bps: int) -> Totais   # subtotal, desconto, taxa, total
ratear(valor: int, pesos: Sequence[int]) -> list[int]                    # sum(resultado) == valor
dividir_igual(total: int, partes: int) -> list[int]
validar_escolhas(grupos: Sequence[Grupo], escolhas: Sequence[Escolha]) -> None
documento_valido(cpf_ou_cnpj: str) -> bool
```

## Motor fiscal
```python
class MotorFiscal(Protocol):
    def status(self) -> StatusSefaz: ...
    def emitir(self, dados: DadosNota) -> Retorno: ...            # autorizada | rejeitada | sem_conexao | timeout
    def emitir_contingencia(self, dados: DadosNota) -> Retorno: ...
    def transmitir(self, xml: str) -> Retorno: ...
    def consultar(self, chave: str) -> Retorno: ...
    def cancelar(self, chave: str, protocolo: str, justificativa: str) -> Retorno: ...
    def inutilizar(self, serie: int, inicial: int, final: int, justificativa: str) -> Retorno: ...
```
`Retorno(situacao, codigo, motivo, chave, protocolo, xml)`. O simulado permite escolher a situação nos testes.

## Impressão
```python
class Impressora(Protocol):
    def enviar(self, dados: bytes) -> None: ...   # levanta ErroImpressao
    def disponivel(self) -> bool: ...
```
Documentos são funções puras `dados -> bytes`, testadas por comparação de texto. A fila grava antes de enviar.

## Interface
- Caminho dos dados: `~/.local/share/kpdv2/` (respeitar `XDG_DATA_HOME`).
- Todo campo e botão usado em teste tem `objectName`.
- Datas gravadas em UTC; exibidas em `America/Fortaleza`.
