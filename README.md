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

## Nodes and sharing
On first run the app checks the computer, installs a model through Ollama and activates the node. Each node has its own
Ed25519 key, and its node ID is a fingerprint of that key.

Sharing is off until you turn it on in **Network**. It uses a separate read-only port (8766). Both sides must accept the
connection. Lessons are signed by the node that proved them, and a received lesson is only used after its test passes in a
sandbox with no network and no access to your files (`sandbox-exec` on macOS, `bwrap` on Linux). Without a working sandbox,
including on Windows, received lessons are kept but not used.

Nodes find each other on the same local network. Across the internet, use a private network such as Tailscale.

## Approved models
`models.json` lists the models Evolve offers and the exact versions that were tested. Nodes fetch it from `main` once a day
and accept it only if it is signed by the key in `publisher_key.txt`. Updates are never automatic: the app keeps the old
version, tests both on the same tasks, and lets the user keep the new one or go back. Publishers use `publish_models.py`.

`portal.py` is the public website. `node_server.py` must not be put on a public host.

## License
Source-available under `LICENSE`. Commercial use requires written permission. Contributions follow the CLA in `CONTRIBUTING.md`.
