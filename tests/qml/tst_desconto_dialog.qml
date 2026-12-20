// Qt Quick Test (qmltestrunner) do DescontoDialog: a UI emite o desconto digitado.
// Os valores são conferidos em centavos/percentual, como o componente entrega ao controller.
import QtQuick
import QtTest
import "../../src/qml/components"

TestCase {
    name: "DescontoDialog"

    SignalSpy {
        id: spyDesc
        signalName: "descontoConfirmado"
    }

    Component {
        id: fabrica
        DescontoDialog { subtotalCentavos: 10000 }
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

    function test_desconto_maior_que_subtotal_e_recusado() {
        var dlg = createTemporaryObject(fabrica, this)
        spyDesc.target = dlg
        findChild(dlg, "modoCombo").currentIndex = 0
        findChild(dlg, "valorField").text = "200,00"
        dlg.accept()
        compare(spyDesc.count, 0)
    }

    function test_novo_total_mostra_subtotal_menos_desconto() {
        var dlg = createTemporaryObject(fabrica, this)
        findChild(dlg, "modoCombo").currentIndex = 0
        findChild(dlg, "valorField").text = "12,50"
        compare(dlg.calcularNovoTotal(), 8750)
    }
}
