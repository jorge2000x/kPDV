import QtQuick
import org.kde.kirigami as Kirigami
import org.kde.kirigamiaddons.formcard as FormCard

FormCard.FormCardPage {
    title: "Configurações"

    FormCard.FormHeader {
        title: "Emitente e certificado"
    }

    FormCard.FormCard {
        FormCard.FormTextDelegate {
            text: "Configuração fiscal e de impressoras — em construção"
            description: "Ver docs/plans/12-configuracao-seguranca.md"
        }
    }
}
