# ELM-Probe

> **English** | [Magyar](#magyar)

---

## English

A Python diagnostic, capability-probing, and experimental dashboard toolset for **ELM327-based OBD-II scanners** (USB/Serial, Bluetooth SPP, and WiFi TCP).

> **⚠️ Strongly Recommended: Use the ELM Probe Wizard (`elm_probe_wizard.py`)**
> Using the **ELM Probe Wizard** is **strongly recommended** over jumping straight into manual probing or unguided scans. It guides you step by step through connection checks, safe read-only options, and scan parameters so prerequisites (ignition ON, healthy battery, free COM port) and ECU load stay under control.

> **🧪 Beta / DevTool Notice (`elm_dash.py`)**
> `ELM Dash` (`elm_dash.py`, v1.0) is a **Windows BETA test version and DevTool** intended for developers and tinkerers who want to experiment with live OBD-II gauges, calculated channels, CSV logging, and the **KWP lab (Mode 21)** workflow. Because it is an early beta/dev build, expect occasional UI or polling quirks. A dedicated, cleaner **Android Auto-compatible Kotlin version** is planned/in progress to avoid these beta limitations.

### Tools Included
- **ELM Probe Wizard (`elm_probe_wizard.py`)** *(Strongly Recommended)*: Guided setup and safe probing flow for connection, protocol, PID, and scan configuration.
- **ELM Probe GUI (`elm_probe_gui.py`)**: Capability prober that checks adapter/protocol behavior, discovers supported Mode 01 PIDs, measures request timing and multi-PID support, optionally reads Mode 09 and DTCs, scans Mode 21 / Mode 22 IDs, and writes `raw.jsonl`, `report.json`, and `crash.txt`.
- **ELM Dash (`elm_dash.py`)** *(BETA / DevTool)*: Multi-page "performance monitor" style dashboard (`1280x720` logical canvas, `F11` fullscreen, `EN`/`HU` UI, custom units, live graph, trip & `0–100` / `60–100 km/h` timers, read-only diagnostics, CSV recorder, and experimental Mode 21 **KWP lab** with quiet-window pacing and byte-change tracking).

### Requirements & Setup

#### What You Need
- **Python 3.x** (with `tkinter` for the GUI/dashboard, standard on Windows Python installations)
- **`pyserial`** (`pip install pyserial`) for USB/COM and Bluetooth SPP adapters
- **ELM327 adapter** (USB, Bluetooth SPP, or WiFi TCP — e.g., `192.168.0.10:35000`)
- **Vehicle with ignition ON** (**engine running** for live engine/sensor PIDs such as RPM, boost/MAP, MAF, or rail pressure; **stationary vehicle with a healthy battery** for Mode 21/22 scans and KWP lab sessions)

#### Installation & Run
```bash
pip install pyserial
python elm_probe_wizard.py
# Or run the capability prober directly:
python elm_probe_gui.py
# Or run the BETA Windows DevTool dashboard:
python elm_dash.py
