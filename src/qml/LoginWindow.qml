import QtQuick
import org.kde.kirigami as Kirigami

// Janela de entrada do app. Sem nenhum administrador, abre o primeiro acesso;
// com admin, abre o login. Depois de criar o admin, volta para o login.
Kirigami.ApplicationWindow {
    id: janela

    title: qsTr("kPDV")
    width: Kirigami.Units.gridUnit * 27
    height: Kirigami.Units.gridUnit * 36
    visible: true

    pageStack.initialPage: setupController.precisaAdmin ? paginaSetup : paginaLogin

    Component {
        id: paginaSetup
        SetupAdminPage {}
    }

    Component {
        id: paginaLogin
        LoginPage {}
    }

    Connections {
        target: setupController
        function onAdminCriado() {
            janela.pageStack.replace(paginaLogin)
        }
    }
}
