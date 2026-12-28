import threading
from datetime import datetime, timedelta, timezone


LIMITE_DIARIO = 50
FUSO_BRASILIA = timezone(timedelta(hours=-3))

# shortcut: contagem em memória, zera quando o app reinicia;
# usar banco se a demo passar a ter mais de um processo.
_trava = threading.Lock()
_uso = {"dia": None, "total": 0}


def reservar_consulta() -> bool:
    """
    Conta uma consulta à IA no limite diário, somando todos os
    visitantes. Retorna False quando o limite já foi atingido.
    """
    hoje = datetime.now(FUSO_BRASILIA).date()

    with _trava:
        if _uso["dia"] != hoje:
            _uso.update(dia=hoje, total=0)

        if _uso["total"] >= LIMITE_DIARIO:
            return False

        _uso["total"] += 1
        return True
