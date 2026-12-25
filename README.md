# Project Evolve

Local-first, self-improving coding architecture using Ollama, pytest sandboxes, SHA-256 Failure Memory, and P2P proof verification.

## Quickstart
1. `pip install -r requirements.txt`
2. `ollama pull qwen2.5-coder:14b`
3. Run `python evolve_cli.py --prompt "..." --test path/to/test.py --out solution.py`

## App
Run `python3 evolve_service.py install` once. Evolve then runs in the background, starts when you log in, and has an
**Evolve AI** icon. `python3 evolve_service.py uninstall` removes that and keeps your data. This works on Mac, and on Linux
with systemd. Elsewhere, run `python3 node_server.py serve` and open http://127.0.0.1:8765. The previous interface is at `/classic`.

The server can run code, so without an access key it only answers on this computer. To use another `--host`, set
`EVOLVE_API_KEY` to a long random value. Browsers then ask for it: leave the username empty and use the key as the password.

## Nodes and sharing
On first run the app checks the computer, installs a model through Ollama and activates the node. Each node has its own
Ed25519 key, and its node ID is a fingerprint of that key.

Sharing is off until you turn it on in **Team**, under **Advanced**, or create or join a team. It uses a separate read-only port (8766). Both sides must accept the
connection. Lessons are signed by the node that proved them, and a received lesson is only used after its test passes in a
sandbox with no network and no access to your files (`sandbox-exec` on macOS, `bwrap` on Linux). Without a working sandbox,
including on Windows, received lessons are kept but not used.

Nodes find each other on the same local network. Across the internet, use a private network such as Tailscale.

## Team

Open **Team** to connect the computers in one office. One person creates the team and gives colleagues a code; they type it
on the same Wi-Fi and the admin lets them in. Anyone can suggest an answer, only the admin approves it, and approved answers are then used in
chats on every computer in the team.

A code works once, for 15 minutes, and only lets a computer ask. Both screens show the same six-digit number, and the admin
approves after comparing them. **History** lists who joined, who was removed and what was approved; each line carries a
fingerprint of the one before, so edits show. It is kept on each computer and can be saved as a spreadsheet.

Everything goes directly between the computers, encrypted with a team key. Removing a computer replaces that key. Chats,
documents and personal memory are never shared, and team answers are never sent to cloud models. Connecting to a computer
outside the team is under **Advanced** on the same page. Those replies are encrypted too, so both computers need this version.

## About you
"Remember that…" in a chat, or the **About you** page, saves a fact in `about_me.json` on this computer. Evolve may offer to
remember something, but only saves it when the user agrees. It is added to chats with local models, to cloud models only if the
user turns that on, and never to lessons, other nodes, websites or document answers. Passwords, card numbers and keys are refused.

## Ask your documents
Add folders in **Documents**, then choose **Documents** next to the message box and ask. Evolve indexes PDF, Word, Excel,
PowerPoint, CSV, HTML and text files into `docs.db` on this computer, finds matching passages and answers with sources.
With a cloud model, the question and the matching passages go to that provider, and the app asks first. Folders can only be
added from the computer that runs Evolve. `vendor/` holds unmodified copies of PDF.js (Apache 2.0) and pypdf (BSD 3-Clause).

## Intra Source

Open **Intra Source** to build a library of trusted files, pasted data and web pages. Each source is used only after a person
approves it, and only until its end date. In Intra Source mode, answers come from approved sources only:

- The model must point to the exact words it relies on. Fixed code finds those words in the approved copy and shows them.
- A sentence with a number or name that isn't in the source, or that a second check rejects, is dropped. Only the quote is shown.
- If nothing fits, Evolve says so. Cloud models are never used here.

A quote is always real, but the source itself can be wrong and a small model can miss a passage. Use **Test your sources** to
measure it on your own questions. Scanned PDFs can't be read yet.

## Websites
In **Websites**, describe a business and Evolve builds a page to change by chat. The model writes content and picks from set
styles; `site_design.py` draws the page, so an edit can't break the layout. Every version is kept in `sites/<id>/`. The ZIP
holds one HTML file per page plus the pictures, with fonts built in and nothing loaded from the internet. The request form opens the
visitor's email app. Fonts in `templates/fonts/` use the SIL Open Font License.

## Everyday answers
Small models are poor at arithmetic, so in chat the model only writes down the calculation. `calc.py` checks that its numbers come from
the conversation, works it out and shows the working. The model can still set up the wrong calculation, which is why the working is shown.

`python3 tests/office_test.py [model ...]` asks a running Evolve 62 everyday questions and marks the answers with fixed rules.
`python3 -m pytest tests/test_calc.py` tests the calculator.

## Brain Selection
The page asks what you will use Evolve for and suggests a model. `brain.py` decides with fixed rules and the results of our own office
test, which are in `catalog.json`. That file also lists the free models from the Ollama library that run on a personal computer; they can be
installed, marked as not tested. In a chat, Evolve suggests another model only when that test shows a clear difference.

## Approved models
`models.json` lists the models Evolve offers and the exact versions that were tested. Nodes fetch it from `main` once a day
and accept it only if it is signed by the key in `publisher_key.txt`. Updates are never automatic: the app keeps the old
version, tests both on the same tasks, and lets the user keep the new one or go back. Publishers use `publish_models.py`.

`portal.py` serves the public website in `site/`. Sign-up uses Supabase: run `site/supabase.sql` there once, then set
`SUPABASE_URL` and `SUPABASE_PUBLISHABLE_KEY` on the host. Never put a secret key there. `node_server.py` must not be put on a public host.

## License
Source-available under `LICENSE`. Commercial use requires written permission. Contributions follow the CLA in `CONTRIBUTING.md`.
