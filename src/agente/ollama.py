"""Adaptador para rodar a camada LLM com um modelo local e gratuito, via Ollama.

Imita a interface do cliente do Claude usada em llm.py (`cliente.beta.messages.create`),
então CamadaLLM funciona igual com qualquer um dos dois: só muda quem responde.
As mesmas validações e o mesmo guarda-corpo valem para a resposta do modelo local.

Pré-requisito: Ollama instalado e rodando (https://ollama.com) e o modelo baixado:
    ollama pull qwen2.5:1.5b
Usa só a biblioteca padrão do Python (urllib): nenhuma dependência nova.
"""
from __future__ import annotations

import json
import os
import urllib.request
from types import SimpleNamespace

MODELO_PADRAO = "qwen2.5:1.5b"


class ClienteOllama:
    def __init__(self, url: str | None = None, timeout: float = 300):
        self.url = (url or os.environ.get("OLLAMA_URL", "http://localhost:11434")).rstrip("/")
        self.timeout = timeout
        self.beta = SimpleNamespace(messages=SimpleNamespace(create=self._create))

    def _create(self, model, max_tokens, system, messages, output_config=None, **_ignorados):
        """Uma chamada a /api/chat do Ollama, devolvida no mesmo formato da resposta do Claude.

        Parâmetros que só existem na API da Anthropic (betas, fallbacks, effort) são ignorados.
        Erros de rede viram OSError, que CamadaLLM trata seguindo sem o LLM.
        """
        corpo = {"model": model, "stream": False,
                 "messages": [{"role": "system", "content": system}] + messages,
                 # temperatura 0: a mesma frase gera sempre a mesma extração
                 "options": {"temperature": 0, "num_predict": max_tokens}}
        formato = (output_config or {}).get("format")
        if formato:
            corpo["format"] = formato["schema"]     # o Ollama restringe a saída a este JSON Schema
        req = urllib.request.Request(f"{self.url}/api/chat", data=json.dumps(corpo).encode(),
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=self.timeout) as r:
            d = json.loads(r.read())
        return SimpleNamespace(
            stop_reason="max_tokens" if d.get("done_reason") == "length" else "end_turn",
            content=[SimpleNamespace(type="text", text=d["message"]["content"])],
            usage=SimpleNamespace(input_tokens=d.get("prompt_eval_count", 0),
                                  output_tokens=d.get("eval_count", 0)))
