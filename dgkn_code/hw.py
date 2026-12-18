"""Hardware-Erkennung (GPU, CPU, RAM) + Live-Werte. Ohne Zusatzpakete."""
from __future__ import annotations

import ctypes
import json
import shutil
import subprocess
import sys
from dataclasses import dataclass, field

IS_WINDOWS = sys.platform == "win32"
GB = 1024 ** 3
MB = 1024 ** 2
_NO_WINDOW = 0x08000000 if IS_WINDOWS else 0  # CREATE_NO_WINDOW

# JEDEC-Herstellercodes (wie sie Windows oft liefert) und Teilenummer-Präfixe
JEDEC = {
    "80CE": "Samsung", "CE00": "Samsung", "00CE": "Samsung",
    "80AD": "SK Hynix", "AD00": "SK Hynix", "00AD": "SK Hynix",
    "802C": "Micron", "2C00": "Micron", "002C": "Micron",
    "859B": "Crucial", "9B85": "Crucial", "0198": "Kingston", "9801": "Kingston",
    "04CD": "G.Skill", "CD04": "G.Skill", "029E": "Corsair", "9E02": "Corsair",
    "04CB": "ADATA", "CB04": "ADATA", "0443": "Ramaxel", "8551": "Qimonda",
}
PART_PREFIX = [
    ("CT", "Crucial"), ("BL", "Crucial Ballistix"), ("MT", "Micron"), ("M4", "Samsung"), ("M3", "Samsung"),
    ("HMA", "SK Hynix"), ("HMC", "SK Hynix"), ("HMT", "SK Hynix"), ("KF", "Kingston Fury"), ("KVR", "Kingston"),
    ("KHX", "Kingston HyperX"), ("F4-", "G.Skill"), ("F5-", "G.Skill"), ("CM", "Corsair"), ("AD", "ADATA"),
    ("TF", "TeamGroup"), ("PSD", "Patriot"),
]
MEM_TYPE = {20: "DDR", 21: "DDR2", 24: "DDR3", 26: "DDR4", 30: "LPDDR4", 34: "DDR5", 35: "LPDDR5"}
FORM = {8: "DIMM", 12: "SO-DIMM"}


@dataclass
class StaticInfo:
    gpu_name: str = ""
    gpu_vram: int = 0           # Bytes
    gpu_driver: str = ""
    nvidia: bool = False
    cpu_name: str = ""
    cpu_cores: int = 0
    cpu_threads: int = 0
    ram_total: int = 0
    ram_desc: str = ""          # z.B. "32 GB Crucial DDR5-5600 (2×16 GB SO-DIMM)"
    ram_modules: list[dict] = field(default_factory=list)


@dataclass
class LiveInfo:
    vram_used: int = 0
    vram_total: int = 0
    gpu_util: int = 0
    gpu_temp: float = 0.0
    ram_total: int = 0
    ram_avail: int = 0
    ok: bool = False


def _run(argv: list[str], timeout: float = 8) -> str:
    try:
        r = subprocess.run(argv, capture_output=True, timeout=timeout, creationflags=_NO_WINDOW)
        return r.stdout.decode("utf-8", "replace")
    except (OSError, subprocess.SubprocessError):
        return ""


def _brand(manufacturer: str, part: str) -> str:
    m = (manufacturer or "").strip()
    p = (part or "").strip().upper()
    by_part = next((name for pre, name in PART_PREFIX if p.startswith(pre)), "")
    by_code = JEDEC.get(m.upper().replace(" ", "")[:4], "")
    if m and not by_code and not m.upper().startswith(("0X", "UNKNOWN")) and not all(c in "0123456789ABCDEF" for c in m.upper()):
        by_code = m.replace(" Technology", "").replace(" Electronics", "").replace(", Inc.", "")
    if by_part and by_code and by_part.split()[0] != by_code.split()[0]:
        return f"{by_part} ({by_code})"
    return by_part or by_code or "unbekannt"


def ram_status() -> tuple[int, int]:
    """(gesamt, verfügbar) in Bytes."""
    if IS_WINDOWS:
        class MEMORYSTATUSEX(ctypes.Structure):
            _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong),
                        ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                        ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                        ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
                        ("sullAvailExtendedVirtual", ctypes.c_ulonglong)]
        st = MEMORYSTATUSEX()
        st.dwLength = ctypes.sizeof(MEMORYSTATUSEX)
        if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(st)):
            return st.ullTotalPhys, st.ullAvailPhys
        return 0, 0
    try:
        info = {}
        with open("/proc/meminfo") as f:
            for line in f:
                k, v = line.split(":")
                info[k] = int(v.split()[0]) * 1024
        return info.get("MemTotal", 0), info.get("MemAvailable", 0)
    except OSError:
        return 0, 0


def detect_static() -> StaticInfo:
    s = StaticInfo()
    if shutil.which("nvidia-smi"):
        out = _run(["nvidia-smi", "--query-gpu=name,memory.total,driver_version", "--format=csv,noheader,nounits"])
        line = out.strip().splitlines()[0] if out.strip() else ""
        parts = [x.strip() for x in line.split(",")]
        if len(parts) >= 3:
            s.gpu_name = parts[0].replace("NVIDIA ", "").replace("GeForce ", "")
            s.gpu_vram = int(float(parts[1])) * MB
            s.gpu_driver = parts[2]
            s.nvidia = True
    if IS_WINDOWS:
        ps = ("$c=Get-CimInstance Win32_Processor|Select-Object -First 1 Name,NumberOfCores,NumberOfLogicalProcessors;"
              "$m=@(Get-CimInstance Win32_PhysicalMemory|Select-Object Manufacturer,PartNumber,Capacity,Speed,"
              "ConfiguredClockSpeed,SMBIOSMemoryType,FormFactor);"
              "$g=@(Get-CimInstance Win32_VideoController|Select-Object Name,AdapterRAM);"
              "@{cpu=$c;mem=$m;gpu=$g}|ConvertTo-Json -Depth 4 -Compress")
        raw = _run(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", ps], timeout=15)
        try:
            d = json.loads(raw)
        except ValueError:
            d = {}
        cpu = d.get("cpu") or {}
        s.cpu_name = " ".join((cpu.get("Name") or "").replace("(R)", "").replace("(TM)", "").replace("CPU", "").split())
        s.cpu_cores = int(cpu.get("NumberOfCores") or 0)
        s.cpu_threads = int(cpu.get("NumberOfLogicalProcessors") or 0)
        mods = d.get("mem") or []
        if isinstance(mods, dict):
            mods = [mods]
        s.ram_modules = mods
        if not s.gpu_name:
            gpus = d.get("gpu") or []
            if isinstance(gpus, dict):
                gpus = [gpus]
            if gpus:
                best = max(gpus, key=lambda g: g.get("AdapterRAM") or 0)
                s.gpu_name = best.get("Name") or ""
                s.gpu_vram = int(best.get("AdapterRAM") or 0)
    s.ram_total = ram_status()[0]
    s.ram_desc = _ram_desc(s)
    return s


def _ram_desc(s: StaticInfo) -> str:
    total_gb = round(s.ram_total / GB)
    if not s.ram_modules:
        return f"{total_gb} GB"
    m0 = s.ram_modules[0]
    brands = {_brand(m.get("Manufacturer", ""), m.get("PartNumber", "")) for m in s.ram_modules}
    brand = " / ".join(sorted(brands))
    mtype = MEM_TYPE.get(int(m0.get("SMBIOSMemoryType") or 0), "")
    speed = m0.get("ConfiguredClockSpeed") or m0.get("Speed") or ""
    sizes = [round(int(m.get("Capacity") or 0) / GB) for m in s.ram_modules]
    form = FORM.get(int(m0.get("FormFactor") or 0), "")
    layout = f"{len(sizes)}×{sizes[0]} GB" if len(set(sizes)) == 1 else "+".join(f"{x}" for x in sizes) + " GB"
    installed = sum(sizes)
    return f"{installed} GB {brand} {mtype}{'-' + str(speed) if speed else ''} ({layout}{' ' + form if form else ''})"


def detect_live(static: StaticInfo) -> LiveInfo:
    li = LiveInfo()
    li.ram_total, li.ram_avail = ram_status()
    if static.nvidia:
        out = _run(["nvidia-smi", "--query-gpu=memory.used,memory.total,utilization.gpu,temperature.gpu",
                    "--format=csv,noheader,nounits"], timeout=5)
        parts = [x.strip() for x in (out.strip().splitlines() or [""])[0].split(",")]
        try:
            li.vram_used = int(float(parts[0])) * MB
            li.vram_total = int(float(parts[1])) * MB
            li.gpu_util = int(float(parts[2]))
            li.gpu_temp = float(parts[3])
            li.ok = True
        except (ValueError, IndexError):
            pass
    else:
        li.vram_total = static.gpu_vram
    return li
