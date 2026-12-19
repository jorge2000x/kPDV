"""Segurança: hash de senha/PIN, permissões por papel, validação de certificado. Plano 12."""

from __future__ import annotations

import hashlib
import hmac
import secrets
from dataclasses import dataclass
from datetime import datetime, timedelta

from src.domain.erros import RegraDeNegocioError, ValidationError

# ---------- Hash de senha / PIN ----------

def hash_senha(senha: str, salt: bytes | None = None) -> str:
    """Hash de senha/PIN com sal por usuário.

    Prefere Argon2id (``argon2-cffi``; formato ``argon2id$<phc>``) — é o
    algoritmo do M1/C-2. Sem a lib instalada, cai para scrypt (formato
    legado ``scrypt$n$r$p$salt$hash``), cuja verificação continua aceita.
    """
    try:
        from argon2 import PasswordHasher
        hasher = PasswordHasher(
            time_cost=3, memory_cost=64 * 1024, parallelism=2, hash_len=32, salt_len=16
        )
        return "argon2id$" + hasher.hash(senha)
    except ImportError:
        pass
    if salt is None:
        salt = secrets.token_bytes(16)
    n, r, p = 2**14, 8, 1
    dk = hashlib.scrypt(senha.encode(), salt=salt, n=n, r=r, p=p, dklen=64)
    return f"scrypt${n}${r}${p}${salt.hex()}${dk.hex()}"


def verificar_senha(senha: str, hash_armazenado: str) -> bool:
    """Verifica senha contra hash Argon2id ou scrypt legado (timing-safe)."""
    if hash_armazenado.startswith("argon2id$"):
        try:
            from argon2 import PasswordHasher
            encoded = hash_armazenado.removeprefix("argon2id$")
            return PasswordHasher().verify(encoded, senha)
        except Exception:  # noqa: BLE001 — lib ausente/hash inválido = não confere
            return False
    try:
        partes = hash_armazenado.split("$")
        if partes[0] != "scrypt":
            return False
        n, r, p = int(partes[1]), int(partes[2]), int(partes[3])
        salt = bytes.fromhex(partes[4])
        hash_esperado = bytes.fromhex(partes[5])
        dk = hashlib.scrypt(senha.encode(), salt=salt, n=n, r=r, p=p, dklen=len(hash_esperado))
        return hmac.compare_digest(dk, hash_esperado)
    except (ValueError, IndexError):
        return False


def hash_pin(pin: str) -> str:
    """PIN de 4–6 dígitos para login rápido."""
    if not pin.isdigit() or not (4 <= len(pin) <= 6):
        raise ValidationError("PIN deve ter 4–6 dígitos")
    return hash_senha(pin)


# ---------- Controle de tentativas de login ----------

@dataclass
class TentativasLogin:
    contador: int = 0
    bloqueado_ate: datetime | None = None

    def registrar_falha(self, agora: datetime) -> None:
        self.contador += 1
        if self.contador >= 5:
            # Bloqueio crescente: 1min, 2min, 4min... O contador NÃO zera ao
            # bloquear — só no sucesso. Assim, falhar de novo após o prazo
            # dobra o bloqueio em vez de voltar a 1 minuto.
            minutos = 2 ** (self.contador - 5)
            self.bloqueado_ate = agora + timedelta(minutes=minutos)

    def registrar_sucesso(self) -> None:
        self.contador = 0
        self.bloqueado_ate = None

    def esta_bloqueado(self, agora: datetime) -> bool:
        return self.bloqueado_ate is not None and agora < self.bloqueado_ate


# ---------- Permissões por papel ----------

PAPEIS = ("admin", "caixa", "garcom")

# Matriz de permissões: ação → conjunto de papeles permitidos
PERMISSOES: dict[str, set[str]] = {
    "lancar_item": {"admin", "caixa", "garcom"},
    "enviar_cozinha": {"admin", "caixa", "garcom"},
    "desconto_pequeno": {"admin", "caixa", "garcom"},  # até X%
    "desconto_grande": {"admin", "caixa"},
    "fechar_comanda": {"admin", "caixa"},
    "emitir_nfce": {"admin", "caixa"},
    "abrir_caixa": {"admin", "caixa"},
    "fechar_caixa": {"admin", "caixa"},
    "sangria": {"admin", "caixa"},
    "cancelar_pagamento": {"admin", "caixa"},
    "cancelar_item": {"admin", "caixa"},
    "cancelar_pedido": {"admin", "caixa"},
    "cancelar_nfce": {"admin", "caixa"},
    "inutilizar": {"admin", "caixa"},
    "cadastros": {"admin"},
    "gerenciar_cadastros": {"admin"},
    "gerenciar_usuarios": {"admin"},
    "gerenciar_clientes": {"admin", "caixa"},
    "gerenciar_estoque": {"admin", "caixa"},
    "config_fiscal": {"admin"},
    "config_impressoras": {"admin"},
    "config_parametros": {"admin"},
    "restaurar_backup": {"admin"},
    "trocar_ambiente": {"admin"},
    "exportar_relatorios": {"admin", "caixa"},
    "ver_relatorios": {"admin", "caixa"},
    # Operações de salão (mesas/itens) — qualquer papel operacional
    "transferir_item": {"admin", "caixa", "garcom"},
    "transferir_mesa": {"admin", "caixa", "garcom"},
    "juntar_mesas": {"admin", "caixa", "garcom"},
    "imprimir_conferencia": {"admin", "caixa", "garcom"},
    "solicitar_pre_conta": {"admin", "caixa", "garcom"},
}


# Catálogo granular (spec M1/C-2): chave pública -> ação interna da matriz.
# A tela de matriz (PermissoesPage) edita estas chaves nas tabelas
# roles/permissions/role_permissions; quando ``conn`` é passado a
# ``exigir_papel``, a matriz do banco prevalece sobre a hardcoded acima.
PERMISSAO_CATALOGO: dict[str, str] = {
    "sale.discount.item": "desconto_pequeno",
    "sale.discount.over_limit": "desconto_grande",
    "sale.cancel": "cancelar_pedido",
    "item.cancel.after_kot": "cancelar_item",
    "shift.open": "abrir_caixa",
    "shift.close": "fechar_caixa",
    "shift.sangria": "sangria",
    "fiscal.cancel": "cancelar_nfce",
    "admin.menu": "gerenciar_cadastros",
    "admin.users": "gerenciar_usuarios",
    "admin.printers": "config_impressoras",
    "admin.config": "config_fiscal",
}

ACAO_PARA_PERMISSAO: dict[str, str] = {v: k for k, v in PERMISSAO_CATALOGO.items()}


def _permitido_no_banco(conn, acao: str, papel: str) -> bool | None:
    """Consulta a matriz persistida; ``None`` = sem regra no banco (usa a hardcoded)."""
    chave = ACAO_PARA_PERMISSAO.get(acao)
    if conn is None or chave is None:
        return None
    try:
        row = conn.execute(
            """SELECT (rp.role_id IS NOT NULL) AS permitido
               FROM permissions p
               LEFT JOIN roles r ON r.nome = ?
               LEFT JOIN role_permissions rp
                 ON rp.permission_id = p.id AND rp.role_id = r.id
               WHERE p.chave = ?""",
            (papel, chave),
        ).fetchone()
    except Exception:  # noqa: BLE001 — banco sem as tabelas: volta ao hardcoded
        return None
    if row is None:
        return None
    return bool(row[0])


def exigir_papel(acao: str, papel: str, conn=None) -> None:
    """Levanta RegraDeNegocioError se o papel não tem permissão para a ação.

    Com ``conn``, a matriz editável (roles/permissions) prevalece para as
    ações do catálogo granular; sem ``conn`` (ou ação fora do catálogo),
    vale a matriz hardcoded ``PERMISSOES``.
    """
    do_banco = _permitido_no_banco(conn, acao, papel)
    if do_banco is not None:
        if not do_banco:
            raise RegraDeNegocioError(
                f"permissão negada: '{papel}' não pode '{acao}'"
            )
        return
    permitido = PERMISSOES.get(acao)
    if permitido is None:
        raise RegraDeNegocioError(f"ação desconhecida: {acao}")
    if papel not in permitido:
        raise RegraDeNegocioError(
            f"permissão negada: '{papel}' não pode '{acao}'"
        )


def pode(acao: str, papel: str) -> bool:
    permitido = PERMISSOES.get(acao, set())
    return papel in permitido


# ---------- Validação de certificado A1 ----------

@dataclass
class InfoCertificado:
    cnpj: str | None
    validade_ate: datetime | None
    alias: str | None


def validar_certificado(info: InfoCertificado, cnpj_emitente: str,
                         agora: datetime | None = None) -> list[str]:
    """Valida certificado A1. Retorna lista de alertas (vazia = ok)."""
    agora = agora or datetime.now()
    alertas: list[str] = []
    if info.cnpj is None:
        alertas.append("Não foi possível extrair o CNPJ do certificado")
    elif "".join(c for c in info.cnpj if c.isdigit()) != "".join(c for c in cnpj_emitente if c.isdigit()):
        alertas.append(
            f"CNPJ do certificado ({info.cnpj}) difere do emitente ({cnpj_emitente})"
        )
    if info.validade_ate is not None:
        if info.validade_ate < agora:
            alertas.append("Certificado VENCIDO")
        elif info.validade_ate - agora < timedelta(days=30):
            alertas.append(
                f"Certificado vence em {(info.validade_ate - agora).days} dias — renove em breve"
            )
    return alertas


# ---------- Validação de CNPJ / CPF ----------

def validar_cnpj(cnpj: str) -> bool:
    """Valida CNPJ com dígitos verificadores (módulo 11)."""
    d = "".join(c for c in cnpj if c.isdigit())
    if len(d) != 14:
        return False
    if d == d[0] * 14:
        return False
    def calc(base: str, pesos: list[int]) -> int:
        soma = sum(int(digit) * peso for digit, peso in zip(base, pesos, strict=True))
        resto = soma % 11
        return 0 if resto < 2 else 11 - resto
    pesos1 = [5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2]
    pesos2 = [6] + pesos1
    dv1 = calc(d[:12], pesos1)
    dv2 = calc(d[:12] + str(dv1), pesos2)
    return d[12] == str(dv1) and d[13] == str(dv2)


def validar_cpf(cpf: str) -> bool:
    """Valida CPF com dígitos verificadores (módulo 11)."""
    d = "".join(c for c in cpf if c.isdigit())
    if len(d) != 11:
        return False
    if d == d[0] * 11:
        return False
    def calc(base: str) -> int:
        soma = sum(int(digit) * (len(base) + 1 - i) for i, digit in enumerate(base))
        resto = soma % 11
        return 0 if resto < 2 else 11 - resto
    dv1 = calc(d[:9])
    dv2 = calc(d[:9] + str(dv1))
    return d[9] == str(dv1) and d[10] == str(dv2)
