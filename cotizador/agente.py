"""Chat por terminal con el agente cotizador.

    python agente.py

Requiere haber ejecutado antes: python configurar_agente.py
"""

import json
import sys
from pathlib import Path

import anthropic

from herramientas import ejecutar

ESTADO = Path(__file__).resolve().parent / ".agente.json"


def turno(client: anthropic.Anthropic, session_id: str, texto: str) -> None:
    """Envía un mensaje y procesa eventos hasta que el agente termina su respuesta."""
    with client.beta.sessions.events.stream(session_id=session_id) as stream:
        client.beta.sessions.events.send(
            session_id=session_id,
            events=[{"type": "user.message", "content": [{"type": "text", "text": texto}]}],
        )
        print("\nAgente: ", end="", flush=True)
        for event in stream:
            if event.type == "agent.message":
                for block in event.content:
                    if block.type == "text":
                        print(block.text, end="", flush=True)
            elif event.type == "agent.custom_tool_use":
                print(f"\n  [consultando {event.name}…]", flush=True)
                resultado, es_error = ejecutar(event.name, event.input or {})
                client.beta.sessions.events.send(
                    session_id=session_id,
                    events=[{
                        "type": "user.custom_tool_result",
                        "custom_tool_use_id": event.id,
                        "content": [{"type": "text", "text": resultado}],
                        "is_error": es_error,
                    }],
                )
                if event.name == "guardar_cotizacion" and not es_error:
                    print(f"  [cotización guardada: {json.loads(resultado)['archivo']}]", flush=True)
            elif event.type == "session.error":
                print(f"\n[error de sesión: {getattr(event, 'error', event)}]", flush=True)
            elif event.type == "session.status_idle":
                if event.stop_reason.type != "requires_action":
                    break
            elif event.type == "session.status_terminated":
                print("\n[sesión terminada]")
                sys.exit(1)
    print()


def main() -> None:
    if not ESTADO.exists():
        sys.exit("Primero ejecuta: python configurar_agente.py")
    ids = json.loads(ESTADO.read_text())
    client = anthropic.Anthropic()
    session = client.beta.sessions.create(
        agent=ids["agent_id"],
        environment_id=ids["environment_id"],
        title="Cotización minera",
    )
    print("Cotizador minero — escribe tu solicitud (o 'salir').")
    while True:
        try:
            texto = input("\nTú: ").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if texto.lower() in {"salir", "exit", "quit"}:
            break
        if texto:
            turno(client, session.id, texto)


if __name__ == "__main__":
    main()
