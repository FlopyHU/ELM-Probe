# ELM-Probe

> **English** | [Magyar](#magyar)

---

## English

A Python diagnostic & capability-probing utility for **ELM327-based OBD-II scanners** (USB/Serial, Bluetooth SPP, and WiFi TCP). It inspects adapter/protocol behavior, discovers supported Mode 01 PIDs, measures request timing/multi-PID support, reads Mode 09 / DTCs (optional), scans Mode 21 / Mode 22 identifiers, and saves structured logs (`raw.jsonl`, `report.json`, and `crash.txt` on unexpected errors).

### Why It Exists (Use Cases)
- Building custom OBD-II telemetry, logging, or tuning tools and need to know **which PIDs, services, and protocols an ECU/adapter actually supports** before writing production code.
- Reverse-engineering and mapping **Mode 21** (`ReadDataByLocalIdentifier`) / **Mode 22** responses and raw CAN/ELM frames.
- Checking adapter responsiveness, timeout behavior (`ATST`), and request throughput (`ms` / PIDs per second).

> **⚠️ Strongly Recommended: Use the ELM Probe Wizard (`elm_probe_wizard.py`)**
> Using the **ELM Probe Wizard** is **strongly recommended** over jumping straight into raw manual probing or unguided scans. It walks you through connection checks, safe read-only options, and scan parameters step by step so you don't miss prerequisites (ignition ON, healthy battery, free COM port) or hammer the ECU unnecessarily.

### Requirements & Setup

#### What You Need
- **Python 3.x** (with `tkinter` included for the GUI, typically bundled on Windows Python installations)
- **`pyserial`** (`pip install pyserial`) for USB/COM and Bluetooth SPP adapters
- **ELM327 adapter** (USB, Bluetooth SPP, or WiFi TCP — e.g. `192.168.0.10:35000`)
- **Vehicle in ignition-ON state** (and **engine running** for live engine/sensor PIDs such as RPM, MAF, rail pressure, etc.; **stationary vehicle with a healthy battery** for Mode 21/22 scans)

#### Installation & Run
```bash
pip install pyserial
python elm_probe_wizard.py
# Or run the GUI prober directly:
python elm_probe_gui.py
