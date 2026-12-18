"""Tests für den VRAM/RAM-Rechner."""
import pytest

from dgkn_code import estimate
from dgkn_code.estimate import GB, Estimator, ModelArch


def show(arch, **kv):
    return {"model_info": {"general.architecture": arch, **{f"{arch}.{k}": v for k, v in kv.items()}}}


@pytest.fixture(autouse=True)
def no_calib(tmp_path, monkeypatch):
    monkeypatch.setattr(estimate, "CALIB_FILE", tmp_path / "calib.json")
    monkeypatch.setattr(estimate, "CONFIG_DIR", tmp_path)
    monkeypatch.delenv("OLLAMA_KV_CACHE_TYPE", raising=False)


def llama8b():
    # Llama-3.1-8B: 32 Schichten, 8 KV-Heads, head_dim 128 → 128 KB/Token bei f16
    return ModelArch.from_show("llama", show("llama", block_count=32, **{"attention.head_count": 32,
                               "attention.head_count_kv": 8, "embedding_length": 4096, "context_length": 131072}),
                               int(4.9 * GB))


def test_llama_kv_per_token():
    m = llama8b()
    assert m.kv_per_token * 2 == 32 * 8 * 128 * 2 * 2  # Schichten × Heads × (K+V) × head_dim × 2 Byte
    assert abs(m.kv_bytes(8192) / GB - 1.0) < 0.01     # 8k Kontext ≈ 1 GB


def test_kv_quantization(monkeypatch):
    m = llama8b()
    f16 = m.kv_bytes(8192)
    monkeypatch.setenv("OLLAMA_KV_CACHE_TYPE", "q8_0")
    assert m.kv_bytes(8192) == pytest.approx(f16 * 1.0625 / 2)


def test_hybrid_recurrent_layers():
    rec = [True, True, True, False] * 8 + [False]
    m = ModelArch.from_show("q", show("qwen35", block_count=33, **{"attention.head_count": 16,
                            "attention.head_count_kv": 4, "attention.key_length": 256, "attention.value_length": 256,
                            "attention.recurrent_layers": rec, "embedding_length": 4096}), 6 * GB)
    assert m.attn_layers == 9 and m.total_layers == 33
    assert m.kv_per_token * 2 / 1024 == 36  # 36 KB/Token


def test_sliding_window_caps_kv():
    m = ModelArch.from_show("g", show("gemma3", block_count=12, **{"attention.head_count": 8,
                            "attention.head_count_kv": 4, "embedding_length": 2048, "attention.sliding_window": 1024}),
                            2 * GB)
    # 10 von 12 Schichten sind Sliding-Window → wachsen ab 1024 Tokens nicht mehr
    grow_full = m.kv_bytes(64000) - m.kv_bytes(32000)
    expected = 2 * 4 * (256 + 256) * 2 * 32000  # nur 2 globale Schichten wachsen
    assert grow_full == pytest.approx(expected)


def test_fit_and_recommend():
    e, m = Estimator(), llama8b()
    usable = 7.0 * GB
    f = e.fit(m, 8192, usable, 16 * GB)
    assert f["level"] == "gpu" and not f["calibrated"]
    rec, _ = e.recommend(m, usable, 16 * GB)
    assert e.fit(m, rec, usable, 16 * GB)["level"] == "gpu"
    nxt = [s for s in e.steps(m) if s > rec][0]
    assert e.fit(m, nxt, usable, 16 * GB)["level"] != "gpu"
    big = e.fit(m, 131072, usable, 4 * GB)
    assert big["level"] == "oom"


def test_recommend_when_model_too_big():
    e, m = Estimator(), llama8b()
    rec, why = e.recommend(m, 3 * GB, 32 * GB)
    assert 8192 <= rec <= 32768 and "nicht komplett" in why


def test_calibration_from_ps():
    e, m = Estimator(), llama8b()
    ps = {"size": int(6.2 * GB), "size_vram": int(5.0 * GB), "context_length": 8192}
    assert e.calibrate(m, ps, vram_total=8 * GB, vram_used=int(5.8 * GB), all_loaded_vram=int(5.0 * GB))
    base, cal = e.base(m)
    assert cal and base == pytest.approx(6.2 * GB - m.kv_bytes(8192))
    # 8 GB − 0.8 GB andere − 5.0 GB genutzt = 2.2 GB Reserve
    assert e.reserve == pytest.approx(2.2 * GB, rel=0.01)
    assert Estimator().base(m)[1]  # gespeichert und neu geladen


def test_steps_include_model_max():
    m = ModelArch("x", GB, 40960, 1000, 0, 0, 1, 1)
    st = Estimator().steps(m, current=20000)
    assert st[-1] == 40960 and 20000 in st and all(s <= 40960 for s in st)
