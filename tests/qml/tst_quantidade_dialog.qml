// Qt Quick Test (qmltestrunner) do QuantidadeDialog: aceita quantidade válida, recusa inválida.
import QtQuick
import QtTest
import "../../src/qml/components"

TestCase {
    name: "QuantidadeDialog"

    SignalSpy {
        id: spyQtd
        signalName: "quantidadeConfirmada"
    }

    Component {
        id: fabrica
        QuantidadeDialog { modoDecimal: true; unidade: "KG" }
    }

    function init() {
        spyQtd.clear()
    }

    function test_aceita_peso_com_virgula() {
        var dlg = createTemporaryObject(fabrica, this)
        spyQtd.target = dlg
        findChild(dlg, "qtdField").text = "0,350"
        dlg.accept()
        compare(spyQtd.count, 1)
        fuzzyCompare(spyQtd.signalArguments[0][0], 0.35, 0.0001)
    }

    function test_recusa_zero() {
        var dlg = createTemporaryObject(fabrica, this)
        spyQtd.target = dlg
        findChild(dlg, "qtdField").text = "0"
        dlg.accept()
        compare(spyQtd.count, 0)
    }

    function test_recusa_campo_vazio() {
        var dlg = createTemporaryObject(fabrica, this)
        spyQtd.target = dlg
        findChild(dlg, "qtdField").text = ""
        dlg.accept()
        compare(spyQtd.count, 0)
    }
}
