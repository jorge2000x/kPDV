import QtQuick
import org.kde.kirigami as Kirigami

// Janela de entrada do app. LoginPage é uma Kirigami.Page (página, não janela):
// carregada direto na engine, não aparece nada na tela. Esta janela a hospeda.
Kirigami.ApplicationWindow {
    id: janela

    title: "kPDV — Login"
    width: 480
    height: 640
    visible: true

    pageStack.initialPage: LoginPage {}
}
