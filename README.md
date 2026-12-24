# Project Evolve

Local-first, self-improving coding architecture using Ollama, pytest sandboxes, SHA-256 Failure Memory, and P2P proof verification.

## Quickstart
1. `pip install -r requirements.txt`
2. `ollama pull qwen2.5-coder:14b`
3. Run `python evolve_cli.py --prompt "..." --test path/to/test.py --out solution.py`

## App
Run `python3 node_server.py serve`, then open http://127.0.0.1:8765. The previous interface is at `/classic`.

The server can run code, so without an access key it only answers on this computer. To use another `--host`, set
`EVOLVE_API_KEY` to a long random value. Browsers then ask for it: leave the username empty and use the key as the password.

## License
Source-available under `LICENSE`. Commercial use requires written permission. Contributions follow the CLA in `CONTRIBUTING.md`.
