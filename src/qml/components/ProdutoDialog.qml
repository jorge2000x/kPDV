import QtQuick
import QtQuick.Controls as QQC2
import QtQuick.Dialogs
import QtQuick.Layouts
import org.kde.kirigami as Kirigami

Kirigami.Dialog {
    id: root

    property int produtoId: -1  // -1 = novo, >=0 = edição
    property var categorias: []
    property string fotoCaminho: ""

    function formatarGrade(jsonGrade) {
        if (!jsonGrade) return ""
        try {
            var g = JSON.parse(jsonGrade)
            return Object.keys(g).sort().map(function(k) {
                return k + "=" + calculosController.formatarBRL(g[k]).replace("R$ ", "")
            }).join("; ")
        } catch (e) { return "" }
    }

    title: produtoId < 0 ? "Novo produto" : "Editar produto"
    standardButtons: Kirigami.Dialog.Ok | Kirigami.Dialog.Cancel
    preferredWidth: Kirigami.Units.gridUnit * 22
    height: Kirigami.Units.gridUnit * 28
    modal: true

    signal produtoSalvo(var dados)

    function carregarProduto(dados) {
        produtoId = dados.produtoId || -1
        nomeField.text = dados.nome || ""
        categoriaCombo.currentIndex = Math.max(0, categorias.findIndex(function(c) { return c.id === dados.categoriaId }))
        precoField.text = dados.precoCentavos ? calculosController.formatarBRL(dados.precoCentavos).replace("R$ ", "") : ""
        custoField.text = dados.custoCentavos ? calculosController.formatarBRL(dados.custoCentavos).replace("R$ ", "") : ""
        codigoField.text = dados.codigoInterno || ""
        barrasField.text = dados.codigoBarras || ""
        ncmField.text = dados.ncm || ""
        cestField.text = dados.cest || ""
        cfopField.text = dados.cfop || "5102"
        csosnField.text = dados.csosnOuCst || "102"
        unidadeCombo.currentIndex = Math.max(0, ["UN", "KG", "G", "L", "ML", "PC", "DZ"].indexOf(dados.unidade || "UN"))
        origemCombo.currentIndex = dados.origem || 0
        icmsField.text = dados.aliquotaIcms || "0"
        pisField.text = dados.aliquotaPis || "0"
        cofinsField.text = dados.aliquotaCofins || "0"
        cstIbsField.text = dados.cstIbsCbs || ""
        cclassField.text = dados.cClassTrib || ""
        aliqIbsField.text = dados.aliquotaIbs || "0"
        aliqCbsField.text = dados.aliquotaCbs || "0"
        controlaEstoqueCheck.checked = dados.controlaEstoque || false
        ativoCheck.checked = dados.ativo !== false
        gradeField.text = formatarGrade(dados.precoGrade)
        fotoCaminho = ""
        estacaoCombo.currentIndex = Math.max(0, ["", "cozinha", "bar", "caixa", "nenhum"].indexOf(dados.estacao || ""))
    }

    FileDialog {
        id: fotoDialog
        title: qsTr("Selecionar foto do produto")
        fileMode: FileDialog.OpenFile
        nameFilters: ["Imagens (*.png *.jpg *.jpeg *.webp)"]
        onAccepted: {
            try {
                fotoCaminho = decodeURIComponent(String(selectedFile).replace(/^file:\/\//, ""))
            } catch (e) {
                fotoCaminho = String(selectedFile).replace(/^file:\/\//, "")
            }
        }
    }

    // Regras de cadastro: o backend converte e valida dinheiro/alíquota. OK só habilita
    // com dados válidos (antes o diálogo fechava e o cadastro era descartado sem aviso).
    readonly property var camposAliquota: [icmsField, pisField, cofinsField, aliqIbsField, aliqCbsField]
    readonly property string erroCadastro: {
        if (nomeField.text.trim().length === 0) return qsTr("Informe o nome do produto.")
        if (categoriaCombo.currentIndex < 0) return qsTr("Selecione a categoria.")
        if (cadastrosController.parseDinheiro(precoField.text) <= 0) return qsTr("Informe um preço maior que zero.")
        for (var i = 0; i < camposAliquota.length; i++) {
            if (!calculosController.aliquotaValida(camposAliquota[i].text))
                return qsTr("Alíquota inválida: use um número entre 0 e 100.")
        }
        return ""
    }
    Component.onCompleted: standardButton(Kirigami.Dialog.Ok).enabled = Qt.binding(function() { return root.erroCadastro === "" })

    onAccepted: {
        if (erroCadastro !== "") return
        var preco = cadastrosController.parseDinheiro(precoField.text)
        var custo = cadastrosController.parseDinheiro(custoField.text)

        var dados = {
            produtoId: produtoId,
            nome: nomeField.text.trim(),
            categoriaId: categorias[categoriaCombo.currentIndex].id,
            precoCentavos: preco,
            custoCentavos: custo,
            codigoInterno: codigoField.text.trim(),
            codigoBarras: barrasField.text.trim(),
            ncm: ncmField.text.trim(),
            cest: cestField.text.trim(),
            cfop: cfopField.text.trim(),
            csosnOuCst: csosnField.text.trim(),
            unidade: ["UN", "KG", "G", "L", "ML", "PC", "DZ"][unidadeCombo.currentIndex],
            origem: origemCombo.currentIndex,
            aliquotaIcms: parseFloat(icmsField.text.replace(",", ".")) || 0, // já validado acima
            aliquotaPis: parseFloat(pisField.text.replace(",", ".")) || 0,
            aliquotaCofins: parseFloat(cofinsField.text.replace(",", ".")) || 0,
            cstIbsCbs: cstIbsField.text.trim(),
            cClassTrib: cclassField.text.trim(),
            aliquotaIbs: parseFloat(aliqIbsField.text.replace(",", ".")) || 0,
            aliquotaCbs: parseFloat(aliqCbsField.text.replace(",", ".")) || 0,
            controlaEstoque: controlaEstoqueCheck.checked ? 1 : 0,
            ativo: ativoCheck.checked ? 1 : 0,
            precoGradeTexto: gradeField.text.trim(),
            fotoCaminho: root.fotoCaminho,
            estacao: ["", "cozinha", "bar", "caixa", "nenhum"][estacaoCombo.currentIndex],
        }
        root.produtoSalvo(dados)
    }

    QQC2.ScrollView {
        anchors.fill: parent
        clip: true

        ColumnLayout {
            width: root.availableWidth
            spacing: Kirigami.Units.largeSpacing

            QQC2.TabBar {
                id: tabBar
                Layout.fillWidth: true
                QQC2.TabButton { text: "Geral" }
                QQC2.TabButton { text: "Fiscal" }
                QQC2.TabButton { text: "IBS/CBS" }
            }

            StackLayout {
                Layout.fillWidth: true
                currentIndex: tabBar.currentIndex

                // ─── Aba Geral ───
                ColumnLayout {
                    Layout.fillWidth: true
                    QQC2.TextField { id: nomeField; placeholderText: "Nome *"; Layout.fillWidth: true }
                    QQC2.ComboBox {
                        id: categoriaCombo
                        model: root.categorias
                        textRole: "nome"
                        Layout.fillWidth: true
                    }
                    RowLayout {
                        QQC2.TextField { id: precoField; placeholderText: "Preço (R$) *"; inputMethodHints: Qt.ImhFormattedNumbersOnly; Layout.fillWidth: true }
                        QQC2.TextField { id: custoField; placeholderText: "Custo (R$)"; inputMethodHints: Qt.ImhFormattedNumbersOnly; Layout.fillWidth: true }
                    }
                    RowLayout {
                        QQC2.TextField { id: codigoField; placeholderText: "Código interno"; Layout.fillWidth: true }
                        QQC2.TextField { id: barrasField; placeholderText: "Código de barras"; Layout.fillWidth: true }
                    }
                    QQC2.ComboBox {
                        id: unidadeCombo
                        model: ["UN", "KG", "G", "L", "ML", "PC", "DZ"]
                        Layout.fillWidth: true
                    }
                    RowLayout {
                        QQC2.CheckBox { id: controlaEstoqueCheck; text: "Controla estoque" }
                        QQC2.CheckBox { id: ativoCheck; text: "Ativo"; checked: true }
                    }
                    QQC2.TextField {
                        id: gradeField
                        placeholderText: qsTr("Grade de preço (ex: P=29,90; M=39,90; G=49,90)")
                        Layout.fillWidth: true
                    }
                    QQC2.ComboBox {
                        id: estacaoCombo
                        Layout.fillWidth: true
                        model: ["Estação padrão (categoria)", "Cozinha", "Bar", "Caixa", "Nenhum"]
                    }
                    RowLayout {
                        Layout.fillWidth: true
                        QQC2.Button {
                            text: qsTr("Selecionar foto…")
                            icon.name: "document-open"
                            onClicked: fotoDialog.open()
                        }
                        QQC2.Label {
                            text: root.fotoCaminho
                                ? root.fotoCaminho.split("/").pop()
                                : "Sem foto"
                            color: Kirigami.Theme.disabledTextColor
                            Layout.fillWidth: true
                            elide: Text.ElideMiddle
                        }
                    }
                }

                // ─── Aba Fiscal ───
                ColumnLayout {
                    Layout.fillWidth: true
                    RowLayout {
                        QQC2.TextField { id: ncmField; placeholderText: "NCM * (8 dígitos)"; Layout.fillWidth: true; maximumLength: 8 }
                        QQC2.TextField { id: cestField; placeholderText: "CEST (7 dígitos)"; Layout.fillWidth: true; maximumLength: 7 }
                    }
                    RowLayout {
                        QQC2.TextField { id: cfopField; placeholderText: "CFOP *"; text: "5102"; Layout.fillWidth: true; maximumLength: 4 }
                        QQC2.TextField { id: csosnField; placeholderText: "CSOSN/CST *"; text: "102"; Layout.fillWidth: true }
                    }
                    QQC2.ComboBox {
                        id: origemCombo
                        model: ["0 - Nacional", "1 - Estrangeira", "2 - Importada", "3 - Nacional com importação", "4 - Nacional >70% importação", "5 - Nacional <40% importação", "6 - Estrangeira import. direta", "7 - Estrangeira <70% importação", "8 - Nacional <40% importação"]
                        Layout.fillWidth: true
                    }
                    RowLayout {
                        QQC2.TextField { id: icmsField; placeholderText: "ICMS %"; text: "0"; inputMethodHints: Qt.ImhFormattedNumbersOnly; Layout.fillWidth: true }
                        QQC2.TextField { id: pisField; placeholderText: "PIS %"; text: "0"; inputMethodHints: Qt.ImhFormattedNumbersOnly; Layout.fillWidth: true }
                        QQC2.TextField { id: cofinsField; placeholderText: "COFINS %"; text: "0"; inputMethodHints: Qt.ImhFormattedNumbersOnly; Layout.fillWidth: true }
                    }
                }

                // ─── Aba IBS/CBS ───
                ColumnLayout {
                    Layout.fillWidth: true
                    Kirigami.Heading { level: 4; text: qsTr("Reforma Tributária (IBS/CBS):") }
                    QQC2.TextField { id: cstIbsField; placeholderText: "CST IBS/CBS"; Layout.fillWidth: true }
                    QQC2.TextField { id: cclassField; placeholderText: "cClassTrib"; Layout.fillWidth: true }
                    RowLayout {
                        QQC2.TextField { id: aliqIbsField; placeholderText: "Alíquota IBS (%)"; inputMethodHints: Qt.ImhFormattedNumbersOnly; Layout.fillWidth: true }
                        QQC2.TextField { id: aliqCbsField; placeholderText: "Alíquota CBS (%)"; inputMethodHints: Qt.ImhFormattedNumbersOnly; Layout.fillWidth: true }
                    }
                }
            }
        }
    }
}
