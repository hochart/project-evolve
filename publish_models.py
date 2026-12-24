"""For the Evolve publisher only: approve model versions and sign the list that every node reads.

  python3 publish_models.py init                      make your signing key (once)
  python3 publish_models.py approve qwen2.5-coder:7b  approve the version installed in Ollama on this computer
  python3 publish_models.py approve --all             approve every listed model that is installed here
  python3 publish_models.py add phi5:4b --name "Phi 5" --family Microsoft --size 2.8 --about "General use"
  python3 publish_models.py remove phi5:4b
  python3 publish_models.py show

After a change, commit models.json (and publisher_key.txt the first time) and push to main.
"""
import argparse
import base64
import json
import os
from datetime import date
from pathlib import Path

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

import model_list
from node_setup import installed_models

SECRET = Path.home() / ".evolve_publisher" / "key.pem"


def load_key() -> Ed25519PrivateKey:
    if not SECRET.exists():
        raise SystemExit("No signing key yet. Run: python3 publish_models.py init")
    return serialization.load_pem_private_key(SECRET.read_bytes(), password=None)


def public_text(key: Ed25519PrivateKey) -> str:
    raw = key.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)
    return base64.b64encode(raw).decode("ascii")


def init() -> None:
    if not SECRET.exists():
        SECRET.parent.mkdir(mode=0o700, exist_ok=True)
        pem = Ed25519PrivateKey.generate().private_bytes(
            serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption())
        with os.fdopen(os.open(SECRET, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb") as f:
            f.write(pem)
        print(f"Made your signing key: {SECRET}")
        print("Keep a private backup. Never commit or share it. Anyone who has it can approve models for every node.")
    public = public_text(load_key())
    if model_list.PUBLISHER_KEY.exists() and model_list.PUBLISHER_KEY.read_text(encoding="ascii").strip() != public:
        raise SystemExit("publisher_key.txt belongs to a different key. Existing nodes trust that one, so nothing was changed.")
    model_list.PUBLISHER_KEY.write_text(public + "\n", encoding="ascii")
    save(json.loads(model_list.BUNDLED.read_text(encoding="utf-8"))["list"])


def save(listing) -> None:
    key = load_key()
    if not model_list.PUBLISHER_KEY.exists() or model_list.PUBLISHER_KEY.read_text(encoding="ascii").strip() != public_text(key):
        raise SystemExit("Your key doesn't match publisher_key.txt, so nodes would refuse this list.")
    listing["version"] += 1
    listing["published"] = date.today().isoformat()
    model_list.check_shape(listing)
    signature = base64.b64encode(key.sign(model_list.signed_bytes(listing))).decode("ascii")
    tmp = model_list.BUNDLED.with_name("models.json.tmp")
    tmp.write_text(json.dumps({"list": listing, "signature": signature}, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    os.replace(tmp, model_list.BUNDLED)
    print(f"Signed list version {listing['version']}. Commit models.json and publisher_key.txt, then push to main.")


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("init")
    sub.add_parser("show")
    a = sub.add_parser("approve")
    a.add_argument("ids", nargs="*")
    a.add_argument("--all", action="store_true")
    d = sub.add_parser("add")
    d.add_argument("id")
    for flag in ("--name", "--family", "--about"):
        d.add_argument(flag, required=True)
    d.add_argument("--size", type=float, required=True, help="download size in GB")
    d.add_argument("--cloud", action="store_true")
    sub.add_parser("remove").add_argument("id")
    args = p.parse_args()

    if args.cmd == "init":
        return init()
    listing = json.loads(model_list.BUNDLED.read_text(encoding="utf-8"))["list"]
    by_id = {m["id"]: m for m in listing["models"]}
    here = model_list.platform_name()

    if args.cmd == "show":
        print(f"Version {listing['version']}, {listing.get('published', 'not published')}")
        for m in listing["models"]:
            systems = ", ".join(f"{s} {v['approved'][:12]}" for s, v in m.get("versions", {}).items())
            print(f"  {m['id']:24} {systems or 'no approved version yet'}")
        return
    if args.cmd == "add":
        if args.id in by_id:
            raise SystemExit(f"{args.id} is already listed.")
        listing["models"].append({"id": args.id, "name": args.name, "family": args.family, "size_gb": args.size, "about": args.about,
                                  **({"cloud": True} if args.cloud else {})})
        return save(listing)
    if args.cmd == "remove":
        if args.id not in by_id:
            raise SystemExit(f"{args.id} isn't listed.")
        listing["models"].remove(by_id[args.id])
        return save(listing)

    installed = installed_models()
    if installed is None:
        raise SystemExit("Ollama isn't running on this computer.")
    digests = {m["name"]: m["digest"] for m in installed}
    ids = [i for i in by_id if i in digests and not by_id[i].get("cloud")] if args.all else args.ids
    changed = False
    for i in ids:
        if i not in by_id:
            raise SystemExit(f"{i} isn't in the list. Use add first.")
        if i not in digests:
            raise SystemExit(f"{i} isn't installed here. Install and try it before approving it.")
        v = by_id[i].setdefault("versions", {}).get(here)
        if v and v["approved"] == digests[i]:
            print(f"  {i}: already approved")
            continue
        history = [x for x in ([v["approved"], *v["previous"]] if v else []) if x != digests[i]]
        by_id[i]["versions"][here] = {"approved": digests[i], "previous": history[:20], "date": date.today().isoformat()}
        print(f"  {i}: approved {digests[i][:12]} for {here}")
        changed = True
    if changed:
        save(listing)
    else:
        print("Nothing to approve.")


if __name__ == "__main__":
    main()
