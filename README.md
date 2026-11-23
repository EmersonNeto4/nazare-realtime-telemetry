# Nazaré big-wave telemetry — SIC 2026/27

> **Rascunho.** Este README é um entregável (secção 7 do enunciado): tem de explicar como arrancar a plataforma a partir de um clone limpo **em Windows, macOS e Linux**. Será completado na Parte C/F.

## Requisitos
- Docker Desktop (Windows, macOS) ou Docker Engine + plugin compose (Linux), com ≥ 8 GB de memória para o Docker.
- Portas livres em `127.0.0.1`: 9094, 8181, 8888, 3000.
- Acesso à internet no primeiro arranque (`alarms-init` descarrega os plugins do GitHub).
- Windows: manter os line endings LF (`.gitattributes`); não converter os `.sh` para CRLF.

## 1. Token (único passo antes do arranque)

```powershell
# Windows PowerShell
docker run --rm -v "${PWD}:/work" -w /work python:3.12-slim python scripts/make_token.py
```
```bash
# macOS / Linux
docker run --rm -v "$PWD:/work" -w /work python:3.12-slim python scripts/make_token.py
```

## 2. Arranque

```
docker compose up -d --build
docker compose ps -a
```

<!-- TODO (Parte C/F): resultado esperado, heat, verify, URLs, paragem, resolução de problemas. -->
