"""
API HTTP das automações (etapa 10). Só traduz HTTP para automacoes_corporativas.

Executar localmente:
    python -m uvicorn api_automacoes:app --host 127.0.0.1 --port 8600

Autenticação: cabeçalho `Authorization: Bearer pop_...` (token emitido por um
administrador). Qualquer recusa responde 401 com a mesma mensagem.
"""

import hashlib
import threading
import time
from collections import deque
from datetime import date, datetime
from functools import lru_cache

from fastapi import Depends, FastAPI, Header, HTTPException

import automacoes_corporativas as ac
import banco
from periodos_metricas import FUSO_PADRAO

MENSAGEM_RECUSA = "Não autorizado."
MENSAGEM_LIMITE = "Limite de chamadas excedido. Tente novamente em instantes."
LIMITE_CHAMADAS = 30
JANELA_SEGUNDOS = 60.0


class LimitadorChamadas:
    """Janela deslizante por token, em memória.

    shortcut: vale para um único processo; com vários workers ou
    servidores, trocar por um contador compartilhado.
    """

    def __init__(self, limite: int, janela: float, relogio=time.monotonic):
        self.limite, self.janela, self.relogio = limite, janela, relogio
        self._chamadas: dict[str, deque] = {}
        self._trava = threading.Lock()

    def permitir(self, token: str) -> bool:
        # Chave = hash: o token em claro não fica guardado na memória do limitador.
        chave = hashlib.sha256(token.encode("utf-8")).hexdigest()
        agora = self.relogio()
        with self._trava:
            fila = self._chamadas.setdefault(chave, deque())
            while fila and agora - fila[0] >= self.janela:
                fila.popleft()
            if len(fila) >= self.limite:
                return False
            fila.append(agora)
            return True


limitador = LimitadorChamadas(LIMITE_CHAMADAS, JANELA_SEGUNDOS)


@lru_cache(maxsize=1)
def _fabrica_padrao():
    engine = banco.criar_engine_banco(banco.carregar_database_url(obrigatoria=True))
    return banco.criar_fabrica_sessoes(engine)


def obter_fabrica():
    return _fabrica_padrao()


def hoje_local() -> date:
    return datetime.now(FUSO_PADRAO).date()


def _token(authorization: str | None) -> str:
    esquema, _, valor = (authorization or "").partition(" ")
    if esquema.lower() != "bearer" or not valor.strip():
        raise HTTPException(401, MENSAGEM_RECUSA, headers={"WWW-Authenticate": "Bearer"})
    return valor.strip()


# Sem /docs nem /openapi.json: a API não se descreve para quem não tem token.
app = FastAPI(title="Automações do assistente", docs_url=None, redoc_url=None, openapi_url=None)


@app.get("/automacoes/revisoes-vencidas")
def revisoes_vencidas(
    authorization: str | None = Header(default=None),
    fabrica=Depends(obter_fabrica),
    hoje: date = Depends(hoje_local),
):
    token = _token(authorization)
    # Antes de consultar o banco: também freia tentativas com tokens inválidos repetidos.
    if not limitador.permitir(token):
        raise HTTPException(429, MENSAGEM_LIMITE, headers={"Retry-After": str(int(JANELA_SEGUNDOS))})
    try:
        with banco.abrir_sessao(fabrica) as sessao:
            itens = ac.listar_revisoes_vencidas(sessao, token=token, hoje=hoje)
    except ac.ErroAutomacao:
        raise HTTPException(401, MENSAGEM_RECUSA, headers={"WWW-Authenticate": "Bearer"}) from None
    return {"data_referencia": hoje.isoformat(), "quantidade": len(itens), "itens": itens}
