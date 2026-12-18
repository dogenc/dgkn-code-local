"""VRAM/RAM-Rechner: Gewichte + KV-Cache je Kontextlänge, selbstkalibrierend über Ollama /api/ps.

Gesamtbedarf(ctx) = Basis (Gewichte + Puffer) + KV-Cache(ctx)
  - KV-Cache/Token = Σ über Attention-Schichten  kv_heads × (key_len + value_len) × Bytes/Element
    (rekurrente/SSM-Schichten haben keinen KV-Cache, Sliding-Window-Schichten max. Fenstergröße)
  - Basis: geschätzt aus Dateigröße, nach dem ersten Laden aus Ollamas echtem Verbrauch geeicht.
Nutzbarer VRAM = VRAM gesamt − von anderen Programmen belegt − Reserve
  - Reserve: Startwert 1 GB, wird geeicht, sobald Ollama ein Modell nur teilweise in die GPU legt.
"""
from __future__ import annotations

import json
import os
from dataclasses import dataclass

from .config import CONFIG_DIR

GB = 1024 ** 3
CALIB_FILE = CONFIG_DIR / "calib.json"
CTX_STEPS = [2048, 4096, 8192, 12288, 16384, 24576, 32768, 49152, 65536, 98304, 131072, 196608, 262144,
             393216, 524288, 1048576]
KV_BYTES = {"f16": 2.0, "q8_0": 1.0625, "q4_0": 0.5625}
DEFAULT_RESERVE = 1.0 * GB
UNCAL_OVERHEAD = 0.35 * GB


def kv_type() -> str:
    t = (os.environ.get("OLLAMA_KV_CACHE_TYPE") or "f16").lower()
    return t if t in KV_BYTES else "f16"


@dataclass
class ModelArch:
    name: str
    file_size: int
    max_ctx: int
    kv_per_token: float          # Bytes pro Token (bei f16)
    sliding_kv_per_token: float  # Anteil der Sliding-Window-Schichten
    sliding_window: int
    attn_layers: int
    total_layers: int

    @classmethod
    def from_show(cls, name: str, show: dict, file_size: int) -> "ModelArch":
        mi = show.get("model_info") or {}
        arch = mi.get("general.architecture", "")

        def g(key, default=None):
            return mi.get(f"{arch}.{key}", default)

        layers = int(g("block_count", 0) or 0)
        heads = g("attention.head_count", 0) or 0
        kv_heads = g("attention.head_count_kv", heads) or heads
        emb = int(g("embedding_length", 0) or 0)
        h0 = heads[0] if isinstance(heads, list) and heads else heads
        head_dim = (emb // h0) if (emb and h0) else 128
        k_len = int(g("attention.key_length", head_dim) or head_dim)
        v_len = int(g("attention.value_length", head_dim) or head_dim)

        # Welche Schichten haben einen KV-Cache?
        recurrent = g("attention.recurrent_layers")
        if isinstance(recurrent, list) and recurrent:
            attn_mask = [not bool(r) for r in recurrent]
        else:
            interval = int(g("full_attention_interval", 0) or 0)
            if interval > 1 and arch.startswith(("qwen3next", "qwen35", "jamba", "falcon_h")):
                attn_mask = [(i + 1) % interval == 0 for i in range(layers)]
            else:
                attn_mask = [True] * layers
        if isinstance(kv_heads, list):
            per_layer_heads = [int(x or 0) for x in kv_heads] + [0] * max(0, len(attn_mask) - len(kv_heads))
        else:
            per_layer_heads = [int(kv_heads or 0)] * len(attn_mask)

        # Sliding Window (z.B. Gemma): diese Schichten wachsen nur bis zur Fenstergröße
        window = int(g("attention.sliding_window", 0) or 0)
        pattern = g("attention.sliding_window_pattern")
        sliding = [False] * len(attn_mask)
        if window and isinstance(pattern, list) and pattern:
            sliding = [bool(pattern[i % len(pattern)]) for i in range(len(attn_mask))]
        elif window and arch.startswith("gemma3"):
            sliding = [(i + 1) % 6 != 0 for i in range(len(attn_mask))]

        full, slid, n_attn = 0.0, 0.0, 0
        for i, is_attn in enumerate(attn_mask):
            if not is_attn:
                continue
            n_attn += 1
            per = per_layer_heads[i] * (k_len + v_len)
            if sliding[i]:
                slid += per
            else:
                full += per
        ctx = int(g("context_length", 0) or 0)
        return cls(name, int(file_size or 0), ctx, full, slid, window, n_attn, len(attn_mask))

    def kv_bytes(self, ctx: int, kvt: str | None = None) -> float:
        b = KV_BYTES[kvt or kv_type()]
        sl_ctx = min(ctx, self.sliding_window) if self.sliding_window else ctx
        return (self.kv_per_token * ctx + self.sliding_kv_per_token * sl_ctx) * b


# ====================================================================== Kalibrierung

def _load_calib() -> dict:
    try:
        return json.loads(CALIB_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _save_calib(d: dict) -> None:
    try:
        CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        CALIB_FILE.write_text(json.dumps(d, indent=2), encoding="utf-8")
    except OSError:
        pass


class Estimator:
    def __init__(self):
        self.calib = _load_calib()

    def base(self, m: ModelArch) -> tuple[float, bool]:
        """(Basisbedarf ohne KV, geeicht?)"""
        c = self.calib.get("models", {}).get(m.name)
        if c:
            return float(c), True
        return m.file_size + UNCAL_OVERHEAD, False

    @property
    def reserve(self) -> float:
        return float(self.calib.get("reserve", DEFAULT_RESERVE))

    def calibrate(self, m: ModelArch, ps_entry: dict, vram_total: int, vram_used: int,
                  all_loaded_vram: int) -> bool:
        """Mit echtem Verbrauch aus /api/ps nachjustieren. True wenn sich etwas geändert hat."""
        size = int(ps_entry.get("size") or 0)
        size_vram = int(ps_entry.get("size_vram") or 0)
        ctx = int(ps_entry.get("context_length") or 0)
        if not size or not ctx:
            return False
        changed = False
        base = max(0.0, size - m.kv_bytes(ctx))
        models = self.calib.setdefault("models", {})
        if abs(models.get(m.name, 0) - base) > 32 * 1024 ** 2:
            models[m.name] = base
            changed = True
        if vram_total and size_vram and size_vram < size - 64 * 1024 ** 2:
            # Ollama hat nur teilweise in die GPU geladen → so viel war tatsächlich nutzbar
            others = max(0, vram_used - all_loaded_vram)
            reserve = max(0.25 * GB, vram_total - others - size_vram)
            if abs(self.reserve - reserve) > 64 * 1024 ** 2:
                self.calib["reserve"] = reserve
                changed = True
        if changed:
            _save_calib(self.calib)
        return changed

    # ------------------------------------------------------------------ Rechnen
    def usable_vram(self, vram_total: int, vram_used: int, ollama_vram: int) -> float:
        if not vram_total:
            return 0.0
        others = max(0, vram_used - ollama_vram)
        return max(0.0, vram_total - others - self.reserve)

    def fit(self, m: ModelArch, ctx: int, usable_vram: float, ram_avail: float) -> dict:
        base, calibrated = self.base(m)
        kv = m.kv_bytes(ctx)
        total = base + kv
        gpu = min(total, usable_vram)
        cpu = max(0.0, total - usable_vram)
        level = "gpu" if cpu <= 0 else "partial" if cpu <= ram_avail * 0.8 else "oom"
        return {"base": base, "kv": kv, "total": total, "gpu": gpu, "cpu": cpu,
                "cpu_pct": cpu / total if total else 0, "level": level, "calibrated": calibrated}

    def steps(self, m: ModelArch, current: int | None = None) -> list[int]:
        mx = m.max_ctx or 131072
        st = [s for s in CTX_STEPS if s <= mx]
        if mx not in st and mx < CTX_STEPS[-1]:
            st.append(mx)
        if current and current not in st and current <= mx:
            st.append(current)
        return sorted(set(st))

    def recommend(self, m: ModelArch, usable_vram: float, ram_avail: float) -> tuple[int, str]:
        """Empfohlene Kontextlänge + Begründung."""
        steps = [s for s in self.steps(m) if s >= 8192] or self.steps(m)
        fitting = [s for s in steps if self.fit(m, s, usable_vram, ram_avail)["level"] == "gpu"]
        if fitting:
            best = min(fitting[-1], 65536)  # mehr als 64k bringt lokal selten etwas und kostet Tempo
            return best, "größter Kontext, der komplett in den VRAM passt"
        # Modell passt ohnehin nicht ganz in die GPU: Kontext klein halten, KV-Cache ≤ ~1 GB
        ok = [s for s in steps if m.kv_bytes(s) <= 1.0 * GB]
        best = max(8192, min(ok[-1] if ok else 8192, 32768))
        return best, "Modell passt nicht komplett in den VRAM – Kontext moderat, damit wenig auf die CPU wandert"
