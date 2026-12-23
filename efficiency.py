import json
import os
import platform
import sqlite3
import subprocess
import urllib.request
from pathlib import Path
from typing import Dict, List

ROUTING_DB = Path(__file__).parent / "routing_log.db"

def get_total_ram_gb() -> float:
    try:
        if platform.system() == "Darwin":
            out = subprocess.check_output(["sysctl", "-n", "hw.memsize"], text=True).strip()
            return round(int(out) / (1024 ** 3), 1)
        elif platform.system() == "Linux":
            with open("/proc/meminfo", encoding="utf-8") as f:
                for line in f:
                    if line.startswith("MemTotal:"):
                        kb = int(line.split()[1])
                        return round(kb / (1024 ** 2), 1)
    except Exception:
        pass
    return 0.0

def list_ollama_models() -> List[Dict]:
    try:
        with urllib.request.urlopen("http://localhost:11434/api/tags", timeout=5) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        models = []
        for m in data.get("models", []):
            models.append({
                "name": m.get("name"),
                "size_gb": round(m.get("size", 0) / (1024 ** 3), 2),
                "quantization": m.get("details", {}).get("quantization_level", "unknown"),
                "parameter_size": m.get("details", {}).get("parameter_size", "unknown"),
            })
        return models
    except Exception:
        return []

def recommend_tier(ram_gb: float) -> Dict:
    if ram_gb >= 32:
        return {"tier": "high_node", "default_arm": "decomposed_7b", "max_model": "14b-32b (Q4_K_M)"}
    elif ram_gb >= 16:
        return {"tier": "standard_node", "default_arm": "fast_7b", "max_model": "7b-14b (Q4_K_M)"}
    return {"tier": "edge_node", "default_arm": "fast_7b", "max_model": "3b-7b (Q4_K_M)"}

def summarize_routing_efficiency(db_path: Path = ROUTING_DB) -> List[Dict]:
    if not db_path.exists():
        return []
    with sqlite3.connect(db_path) as conn:
        conn.row_factory = sqlite3.Row
        rows = conn.execute("""
            SELECT
                arm_id,
                COUNT(*) AS runs,
                ROUND(AVG(passed) * 100, 1) AS pass_rate_pct,
                ROUND(AVG(latency_sec), 2) AS avg_latency_sec,
                ROUND(AVG(tokens_used), 0) AS avg_tokens,
                ROUND(AVG(passed) / MAX(AVG(latency_sec), 0.1), 3) AS pass_per_sec
            FROM routing_log
            GROUP BY arm_id
            ORDER BY pass_per_sec DESC
        """).fetchall()
    return [dict(r) for r in rows]

def build_node_profile() -> Dict:
    ram_gb = get_total_ram_gb()
    return {
        "os": f"{platform.system()} {platform.machine()}",
        "cpu_cores": os.cpu_count() or 1,
        "ram_gb": ram_gb,
        "node_recommendation": recommend_tier(ram_gb),
        "installed_ollama_models": list_ollama_models(),
        "arm_efficiency": summarize_routing_efficiency(),
    }

if __name__ == "__main__":
    profile = build_node_profile()
    out_path = Path(__file__).parent / "node_profile.json"
    out_path.write_text(json.dumps(profile, indent=2), encoding="utf-8")
    print(json.dumps(profile, indent=2))
    print(f"\nSaved node profile to {out_path}")
