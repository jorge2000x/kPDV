// Qt Quick Test (qmltestrunner) do DescontoDialog: a UI emite o desconto digitado.
// O cálculo vem do calculosController (backend); aqui usa-se um stub com o mesmo contrato,
// para testar a fiação da tela (entrada -> prévia -> sinal), não a regra.
import QtQuick
import QtTest
import "../../src/qml/components"

TestCase {
    name: "DescontoDialog"

    QtObject {
        id: calcStub
        function limiteDescontoGrandePercentual() { return 10 }
        function formatarBRL(c) { return "R$ " + (c / 100).toFixed(2).replace(".", ",") }
        function validarDesconto(subtotal, modo, texto) {
            if (modo === "valor" && texto === "12,50") {
                return { ok: true, erro: "", centavos: 1250, percentual: 12.5, novoTotal: subtotal - 1250, exigeSupervisor: false }
            }
            if (modo === "percentual" && texto === "10") {
                return { ok: true, erro: "", centavos: 1000, percentual: 10, novoTotal: subtotal - 1000, exigeSupervisor: false }
            }
            return { ok: false, erro: "Desconto maior que o subtotal", centavos: 0, percentual: 0, novoTotal: subtotal, exigeSupervisor: false }
        }
    }

    SignalSpy {
        id: spyDesc
        signalName: "descontoConfirmado"
    }

    Component {
        id: fabrica
        DescontoDialog { subtotalCentavos: 10000; calculos: calcStub }
    }

    function init() {
        spyDesc.clear()
    }

    function test_desconto_em_reais_emite_centavos() {
        var dlg = createTemporaryObject(fabrica, this)
        spyDesc.target = dlg
        findChild(dlg, "modoCombo").currentIndex = 0
        findChild(dlg, "valorField").text = "12,50"
        dlg.accept()
        compare(spyDesc.count, 1)
        compare(spyDesc.signalArguments[0][0], 1250)
        compare(spyDesc.signalArguments[0][1], 0)
    }

    function test_desconto_em_percentual_emite_percentual() {
        var dlg = createTemporaryObject(fabrica, this)
        spyDesc.target = dlg
        findChild(dlg, "modoCombo").currentIndex = 1
        findChild(dlg, "percentField").text = "10"
        dlg.accept()
        compare(spyDesc.count, 1)
        compare(spyDesc.signalArguments[0][0], 0)
        compare(spyDesc.signalArguments[0][1], 10)
    }

    function test_desconto_invalido_nao_e_aplicado() {
        var dlg = createTemporaryObject(fabrica, this)
        spyDesc.target = dlg
        findChild(dlg, "modoCombo").currentIndex = 0
        findChild(dlg, "valorField").text = "200,00"
        dlg.accept()
        compare(spyDesc.count, 0)
        compare(dlg.previa.ok, false)
    }

    function test_novo_total_mostra_subtotal_menos_desconto() {
        var dlg = createTemporaryObject(fabrica, this)
        findChild(dlg, "modoCombo").currentIndex = 0
        findChild(dlg, "valorField").text = "12,50"
        compare(dlg.calcularNovoTotal(), 8750)
    }
}
