// Qt Quick Test (qmltestrunner) do PinPad: entrada, limite de dígitos e confirmação.
import QtQuick
import QtTest
import "../../src/qml/components"

TestCase {
    name: "PinPad"

    SignalSpy {
        id: spyPin
        signalName: "pinEntered"
    }

    Component {
        id: fabrica
        PinPad {}
    }

    function init() {
        spyPin.clear()
    }

    function test_pressionar_acumula_digitos() {
        var pad = createTemporaryObject(fabrica, this)
        pad.pressionar("1")
        pad.pressionar("2")
        compare(pad.pin, "12")
    }

    function test_limite_de_digitos_e_respeitado() {
        var pad = createTemporaryObject(fabrica, this, { maxDigitos: 6 })
        for (var i = 0; i < 9; i++) pad.pressionar("7")
        compare(pad.pin.length, 6)
    }

    function test_apagar_remove_ultimo_digito() {
        var pad = createTemporaryObject(fabrica, this)
        pad.pressionar("4")
        pad.pressionar("5")
        pad.apagar()
        compare(pad.pin, "4")
    }

    function test_confirmar_desabilitado_abaixo_do_minimo() {
        var pad = createTemporaryObject(fabrica, this)
        pad.pressionar("1")
        pad.pressionar("2")
        pad.pressionar("3")
        var btn = findChild(pad, "btnConfirmarPin")
        verify(btn !== null)
        compare(btn.enabled, false)
    }

    function test_confirmar_emite_pin_e_limpa() {
        var pad = createTemporaryObject(fabrica, this)
        spyPin.target = pad
        "1234".split("").forEach(function (d) { pad.pressionar(d) })
        var btn = findChild(pad, "btnConfirmarPin")
        compare(btn.enabled, true)
        btn.click()
        compare(spyPin.count, 1)
        compare(spyPin.signalArguments[0][0], "1234")
        compare(pad.pin, "")
    }
}
