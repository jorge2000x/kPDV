import QtQuick
import QtQuick.Controls as QQC2
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import KPdv

Kirigami.ScrollablePage {
    id: page
    title: "Auditoria"

    property var conn: null

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: Kirigami.Units.largeSpacing
        spacing: Kirigami.Units.largeSpacing

        Kirigami.SearchField {
            Layout.fillWidth: true
            placeholderText: "Buscar por ação ou usuário..."
        }

        ListView {
            id: auditList
            Layout.fillWidth: true
            Layout.fillHeight: true
            model: ListModel {
                ListElement { usuario: "admin"; acao: "login"; detalhe: "Login bem-sucedido"; data: "2026-12-18 14:00" }
                ListElement { usuario: "caixa1"; acao: "fechar_comanda"; detalhe: "Pedido #123"; data: "2026-12-18 14:05" }
                ListElement { usuario: "admin"; acao: "config_fiscal"; detalhe: "Alterou ambiente para produção"; data: "2026-12-18 14:10" }
            }
            clip: true
            delegate: Kirigami.Card {
                width: auditList.width
                contentItem: RowLayout {
                    ColumnLayout {
                        Layout.fillWidth: true
                        RowLayout {
                            QQC2.Label { text: model.acao; font.bold: true }
                            QQC2.Label { text: model.data; color: Kirigami.Theme.disabledTextColor }
                        }
                        QQC2.Label { text: model.usuario + ": " + model.detalhe }
                    }
                }
            }
        }
    }
}
