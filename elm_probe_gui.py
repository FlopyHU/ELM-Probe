#!/usr/bin/env python3
"""
ELM327 autó képességteszter - grafikus felülettel (csak olvasó).

Telepítés (Windows):
    pip install pyserial
Indítás:
    python elm_probe_gui.py

A tesztelő:
  - csatlakozik az adapterhez (COM port: USB / Bluetooth SPP, vagy WiFi TCP),
  - azonosítja az adaptert és a protokollt,
  - kiolvassa a Mode 01 támogatott PID-eket és az értékeiket,
  - kipróbálja, bírja-e az adapter a többszörös PID kérést,
  - opcionálisan Mode 09 / hibakódok / Mode 21 / Mode 22 pásztázás.
Mindent naplóz (raw.jsonl), a végén report.json készül.
Hiba esetén crash.txt is keletkezik a részletes hibaüzenettel.

Biztonság: csak olvasó szolgáltatások mennek ki (01,02,03,07,09,0A,21,22).
"""
import datetime
import json
import os
import pathlib
import queue
import re
import socket
import subprocess
import sys
import threading
import time
import traceback

try:
    import serial  # pyserial
    import serial.tools.list_ports
except ImportError:
    serial = None

SAFE_SERVICES = {"01", "02", "03", "07", "09", "0A", "21", "22"}

# PID -> (név, egység, hossz bájtban, dekódoló)
PIDS = {
    0x04: ("Motorterhelés", "%", 1, lambda b: b[0] * 100 / 255),
    0x05: ("Hűtővíz hőm.", "°C", 1, lambda b: b[0] - 40),
    0x0A: ("Tüzelőanyag nyomás", "kPa", 1, lambda b: b[0] * 3),
    0x0B: ("MAP (szívócső nyomás)", "kPa", 1, lambda b: b[0]),
    0x0C: ("Fordulatszám", "rpm", 2, lambda b: (b[0] * 256 + b[1]) / 4),
    0x0D: ("Sebesség", "km/h", 1, lambda b: b[0]),
    0x0E: ("Gyújtás előrehozás", "°", 1, lambda b: b[0] / 2 - 64),
    0x0F: ("Szívólevegő hőm.", "°C", 1, lambda b: b[0] - 40),
    0x10: ("MAF", "g/s", 2, lambda b: (b[0] * 256 + b[1]) / 100),
    0x11: ("Fojtószelep", "%", 1, lambda b: b[0] * 100 / 255),
    0x1F: ("Motor üzemidő", "s", 2, lambda b: b[0] * 256 + b[1]),
    0x23: ("Rail nyomás", "kPa", 2, lambda b: (b[0] * 256 + b[1]) * 10),
    0x2F: ("Tankszint", "%", 1, lambda b: b[0] * 100 / 255),
    0x33: ("Külső légnyomás", "kPa", 1, lambda b: b[0]),
    0x42: ("Vezérlő fesz.", "V", 2, lambda b: (b[0] * 256 + b[1]) / 1000),
    0x46: ("Külső hőm.", "°C", 1, lambda b: b[0] - 40),
    0x49: ("Gázpedál D", "%", 1, lambda b: b[0] * 100 / 255),
    0x5C: ("Olajhőm.", "°C", 1, lambda b: b[0] - 40),
    0x5E: ("Üzemanyag-fogyasztás", "L/h", 2, lambda b: (b[0] * 256 + b[1]) / 20),
    0x62: ("Tényleges nyomaték", "%", 1, lambda b: b[0] - 125),
    0x63: ("Referencia nyomaték", "Nm", 2, lambda b: b[0] * 256 + b[1]),
}


class Stopped(Exception):
    pass


class ProbeError(Exception):
    pass


# --------------------------------------------------------------------------- transport
class SerialTransport:
    def __init__(self, port, baud):
        if serial is None:
            raise ProbeError("Hiányzik a pyserial. Telepítsd: pip install pyserial")
        self.ser = serial.Serial(port, baud, timeout=0.05, write_timeout=2)

    def write(self, data):
        self.ser.write(data)

    def read_some(self):
        return self.ser.read(self.ser.in_waiting or 1)

    def flush(self):
        self.ser.reset_input_buffer()

    def close(self):
        try:
            self.ser.close()
        except Exception:  # noqa: BLE001
            pass


class TcpTransport:
    def __init__(self, host, port):
        self.sock = socket.create_connection((host, port), timeout=5)
        self.sock.settimeout(0.05)

    def write(self, data):
        self.sock.sendall(data)

    def read_some(self):
        try:
            return self.sock.recv(1024)
        except socket.timeout:
            return b""

    def flush(self):
        try:
            while self.sock.recv(1024):
                pass
        except socket.timeout:
            pass

    def close(self):
        try:
            self.sock.close()
        except Exception:  # noqa: BLE001
            pass


# --------------------------------------------------------------------------- ELM
class Elm:
    def __init__(self, transport, logfile, stop, emit=None):
        self.t = transport
        self.log = logfile
        self.stop = stop
        self.emit = emit
        self.verbose = True
        self.last_ms = 0

    @staticmethod
    def is_safe(cmd):
        c = cmd.replace(" ", "").upper()
        if c.startswith("AT") or c.startswith("ST"):
            return True
        return c[:2] in SAFE_SERVICES

    def cmd(self, cmd, timeout=5.0):
        if self.stop.is_set():
            raise Stopped()
        if not self.is_safe(cmd):
            raise ValueError(f"Nem engedélyezett kérés: {cmd}")
        self.t.flush()
        t0 = time.time()
        self.t.write((cmd + "\r").encode("ascii"))
        buf = b""
        while time.time() - t0 < timeout:
            chunk = self.t.read_some()
            if chunk:
                buf += chunk
                if b">" in buf:
                    break
        text = buf.decode("ascii", "ignore").replace(">", "")
        lines = [l.strip() for l in re.split(r"[\r\n]+", text) if l.strip()]
        if lines and lines[0].upper().replace(" ", "") == cmd.upper().replace(" ", ""):
            lines = lines[1:]  # visszhang
        ms = int((time.time() - t0) * 1000)
        self.last_ms = ms
        if self.log:
            self.log.write(json.dumps(
                {"ts": datetime.datetime.now().isoformat(timespec="milliseconds"),
                 "cmd": cmd, "resp": lines, "ms": ms}, ensure_ascii=False) + "\n")
            self.log.flush()
        if self.emit and self.verbose:
            self.emit("log", f"> {cmd}  ->  {' | '.join(lines) if lines else '(nincs válasz)'}  [{ms} ms]")
        return lines

    def init(self):
        out = {}
        self.cmd("ATZ", 3.0)
        # ATS1: a szóközök kellenek a megbízható feldolgozáshoz
        for c in ("ATE0", "ATL0", "ATS1", "ATH1", "ATAT1"):
            out[c] = self.cmd(c)
        return out


def to_bytes(line):
    """Egy válaszsor hexa bájtjai. A 3 karakteres fejléc és hosszsor kimarad."""
    if not re.fullmatch(r"[0-9A-Fa-f\s:]+", line):
        return []
    return [int(t, 16) for t in re.split(r"[\s:]+", line) if len(t) == 2]


def find_positive(lines, sid, id_bytes):
    marker = [sid + 0x40] + id_bytes
    for l in lines:
        b = to_bytes(l)
        for i in range(len(b) - len(marker) + 1):
            if b[i:i + len(marker)] == marker:
                return b[:i], b[i + len(marker):]
    return None


def find_negative(lines, sid):
    for l in lines:
        b = to_bytes(l)
        for i in range(len(b) - 2):
            if b[i] == 0x7F and b[i + 1] == sid:
                return b[i + 2]
    return None


# --------------------------------------------------------------------------- stages
def connect(cfg, logfile, stop, emit):
    if cfg["mode"] == "wifi":
        host, _, port = cfg["wifi"].partition(":")
        emit("log", f"WiFi csatlakozás: {host}:{port or 35000}")
        try:
            t = TcpTransport(host.strip(), int(port or 35000))
        except OSError as e:
            raise ProbeError(f"A WiFi adapter nem érhető el ({e}). Csatlakoztál az adapter WiFi hálózatára?")
        elm = Elm(t, logfile, stop, emit)
        elm.cmd("ATZ", 4.0)
        return elm

    if serial is None:
        raise ProbeError("Hiányzik a pyserial. Telepítsd: pip install pyserial")
    if not cfg["port"]:
        raise ProbeError("Nincs kiválasztott COM port.")
    bauds = [int(cfg["baud"])] if cfg["baud"] != "Auto" else [38400, 115200, 9600, 230400, 500000]
    for baud in bauds:
        emit("log", f"{cfg['port']} megnyitása, {baud} baud...")
        try:
            t = SerialTransport(cfg["port"], baud)
        except Exception as e:  # noqa: BLE001
            raise ProbeError(f"A {cfg['port']} nem nyitható meg: {e}\n"
                             "Más program (pl. Car Scanner, OP-COM) használhatja, vagy rossz a port.")
        elm = Elm(t, logfile, stop, emit)
        try:
            lines = elm.cmd("ATZ", 3.5)
        except Stopped:
            t.close()
            raise
        if any("ELM" in l.upper() or "OBD" in l.upper() or "OK" in l.upper() for l in lines):
            emit("log", f"Az adapter válaszolt {baud} baudon.")
            return elm
        t.close()
    raise ProbeError("Az adapter egyik baudrate-en sem válaszolt az ATZ-re.")


def adapter_info(elm):
    return {c: elm.cmd(c) for c in ("ATI", "AT@1", "AT@2", "ATRV")}


def probe_protocols(elm, probe_all):
    result = {}

    def try_proto(label):
        r = elm.cmd("0100", 12.0)
        ok = find_positive(r, 0x01, [0x00]) is not None
        return {"resp": r, "ok": ok}

    elm.cmd("ATSP0")
    res = try_proto("auto")
    res["protocol"] = elm.cmd("ATDP")
    res["protocol_num"] = elm.cmd("ATDPN")
    result["auto"] = res
    if probe_all:
        for n in range(1, 10):
            elm.cmd(f"ATSP{n}")
            result[f"ATSP{n}"] = try_proto(f"ATSP{n}")
        elm.cmd("ATSP0")
        elm.cmd("0100", 12.0)
    return result


def supported_pids(elm):
    supported = set()
    base = 0x00
    while base <= 0xE0:
        r = elm.cmd(f"01{base:02X}", 6.0)
        pos = find_positive(r, 0x01, [base])
        if not pos or len(pos[1]) < 4:
            break
        mask = int.from_bytes(bytes(pos[1][:4]), "big")
        for i in range(32):
            if mask & (1 << (31 - i)):
                supported.add(base + i + 1)
        if not mask & 1:
            break
        base += 0x20
    return sorted(p for p in supported if p % 0x20 != 0)


def read_mode01(elm, pids, repeat, out, emit):
    times = []
    for pid in pids:
        entry = {"name": PIDS.get(pid, ("ismeretlen",))[0], "samples": []}
        out[f"{pid:02X}"] = entry
        for _ in range(repeat):
            r = elm.cmd(f"01{pid:02X}", 3.0)
            times.append(elm.last_ms)
            pos = find_positive(r, 0x01, [pid])
            if not pos:
                continue
            data = pos[1]
            sample = {"raw": " ".join(f"{x:02X}" for x in data)}
            if pid in PIDS:
                _name, unit, n, fn = PIDS[pid]
                if len(data) >= n:
                    sample["value"] = round(fn(data), 3)
                    sample["unit"] = unit
            entry["samples"].append(sample)
            emit("pid", {"pid": f"{pid:02X}", "name": entry["name"],
                         "value": sample.get("value", ""), "unit": sample.get("unit", ""),
                         "raw": sample["raw"]})
    if times:
        avg = sum(times) / len(times)
        return {"avg_ms_per_request": round(avg, 1), "approx_pid_per_s": round(1000 / avg, 1) if avg else None}
    return {}


def test_multi_pid(elm, pids):
    """Két PID egy kérésben (01 0C 0B): bírja-e az adapter és az ECU."""
    cand = [p for p in (0x0C, 0x0B, 0x05, 0x0D, 0x0F) if p in pids][:2]
    if len(cand) < 2:
        return {"tested": False}
    req = "01" + "".join(f"{p:02X}" for p in cand)
    r = elm.cmd(req, 5.0)
    got = {}
    for l in r:
        b = to_bytes(l)
        if 0x41 in b:
            i = b.index(0x41) + 1
            while i < len(b) and b[i] in PIDS:
                pid, n = b[i], PIDS[b[i]][2]
                if i + 1 + n > len(b):
                    break
                got[pid] = b[i + 1:i + 1 + n]
                i += 1 + n
    return {"tested": True, "request": req, "ok": all(p in got for p in cand), "resp": r}


def read_mode09(elm, vin):
    out = {}
    for pid in (0x00, 0x02, 0x04, 0x06, 0x0A):
        if pid == 0x02 and not vin:
            continue
        out[f"09{pid:02X}"] = elm.cmd(f"09{pid:02X}", 6.0)
    return out


def read_dtcs(elm):
    return {c: elm.cmd(c, 6.0) for c in ("03", "07", "0A")}


def scan(elm, sid, start, end, scan_timeout, emit):
    width = 1 if sid == 0x21 else 2
    elm.verbose = False
    elm.cmd(f"ATST{scan_timeout:02X}")
    hits, nrcs, total, stopped = [], {}, 0, False
    try:
        for i in range(start, end + 1):
            idb = list(i.to_bytes(width, "big"))
            req = f"{sid:02X}" + "".join(f"{x:02X}" for x in idb)
            r = elm.cmd(req, 2.0)
            total += 1
            pos = find_positive(r, sid, idb)
            if pos:
                data = " ".join(f"{x:02X}" for x in pos[1])
                hits.append({"id": f"{i:0{width * 2}X}", "data": data})
                emit("log", f"TALÁLAT {req} -> {data}")
            else:
                nrc = find_negative(r, sid)
                if nrc is not None and nrc != 0x31:
                    nrcs[f"{i:0{width * 2}X}"] = f"{nrc:02X}"
            if total % 128 == 0:
                emit("status", f"Pásztázás: {total}/{end - start + 1}, találat: {len(hits)}")
    except Stopped:
        stopped = True
    elm.verbose = True
    if not stopped:
        elm.cmd("ATST32")
    return {"service": f"{sid:02X}", "range": f"{start:X}-{end:X}", "requests": total,
            "hits": hits, "other_nrc": nrcs, "stopped": stopped}


def run_probe(cfg, emit, stop):
    """A teljes mérés. emit(kind, payload): log / status / pid / done / error."""
    outdir = pathlib.Path(cfg["out"]) / datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    outdir.mkdir(parents=True, exist_ok=True)
    report = {"started": datetime.datetime.now().isoformat(timespec="seconds"),
              "config": {k: v for k, v in cfg.items() if k != "out"}}
    elm = None
    try:
        with open(outdir / "raw.jsonl", "w", encoding="utf-8") as logfile:
            emit("status", "Csatlakozás...")
            elm = connect(cfg, logfile, stop, emit)
            report["init"] = elm.init()
            report["adapter"] = adapter_info(elm)
            emit("log", f"Adapter: {report['adapter'].get('ATI')}  {report['adapter'].get('AT@1')}  "
                        f"{report['adapter'].get('ATRV')}")

            emit("status", "Protokoll keresése (gyújtás legyen bekapcsolva)...")
            report["protocols"] = probe_protocols(elm, cfg["probe_all"])
            auto = report["protocols"]["auto"]
            emit("log", f"Protokoll: {auto['protocol']} -> {'ÉRVÉNYES VÁLASZ' if auto['ok'] else 'NINCS VÁLASZ'}")

            if cfg["header"]:
                elm.cmd(f"ATSH{cfg['header']}")
                elm.cmd(f"ATCRA{int(cfg['header'], 16) + 8:03X}")
                report["header"] = cfg["header"]

            if auto["ok"]:
                emit("status", "Támogatott PID-ek...")
                pids = supported_pids(elm)
                report["mode01_supported"] = [f"{p:02X}" for p in pids]
                emit("log", f"Támogatott Mode 01 PID-ek ({len(pids)}): {' '.join(report['mode01_supported'])}")

                emit("status", "PID értékek olvasása...")
                report["mode01_values"] = {}
                report["timing"] = read_mode01(elm, pids, cfg["repeat"], report["mode01_values"], emit)
                emit("log", f"Sebesség: {report['timing']}")

                emit("status", "Többszörös PID kérés tesztje...")
                report["multi_pid"] = test_multi_pid(elm, pids)
                emit("log", f"Többszörös PID kérés: {report['multi_pid']}")

                report["mode09"] = read_mode09(elm, cfg["vin"])
                if cfg["dtc"]:
                    report["dtc"] = read_dtcs(elm)
            else:
                emit("log", "Az ECU nem válaszolt a 0100-ra. Gyújtás be? Próbáld a 'Minden protokoll' opcióval.")

            if cfg["scan21"]:
                emit("status", "Mode 21 pásztázás...")
                report["scan21"] = scan(elm, 0x21, 0x00, 0xFF, cfg["scan_timeout"], emit)
                if stop.is_set():
                    raise Stopped()
            if cfg["scan22"]:
                a, b = cfg["scan22"]
                emit("status", "Mode 22 pásztázás...")
                report["scan22"] = scan(elm, 0x22, a, b, cfg["scan_timeout"], emit)
                if stop.is_set():
                    raise Stopped()
        emit("log", "Kész.")
    except Stopped:
        emit("log", "Leállítva a felhasználó által. Az eddigi eredmények mentve.")
    except ProbeError as e:
        emit("log", f"HIBA: {e}")
        emit("error", str(e))
    except Exception:  # noqa: BLE001
        tb = traceback.format_exc()
        (outdir / "crash.txt").write_text(tb, encoding="utf-8")
        emit("log", "VÁRATLAN HIBA:\n" + tb)
        emit("error", "Váratlan hiba történt, részletek a naplóban és a crash.txt-ben.")
    finally:
        if elm:
            elm.t.close()
        try:
            (outdir / "report.json").write_text(json.dumps(report, indent=2, ensure_ascii=False),
                                                encoding="utf-8")
        except Exception:  # noqa: BLE001
            pass
        emit("done", str(outdir))


# --------------------------------------------------------------------------- GUI
def run_gui():
    import tkinter as tk
    from tkinter import messagebox, ttk

    try:  # éles megjelenítés Windows alatt
        import ctypes
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:  # noqa: BLE001
        pass

    class App(tk.Tk):
        def __init__(self):
            super().__init__()
            self.title("ELM327 autó képességteszter")
            self.geometry("980x760")
            self.q = queue.Queue()
            self.stop = threading.Event()
            self.worker = None
            self.outdir = None
            self.rows = {}
            self._build()
            self.refresh_ports()
            self.after(100, self._poll)
            self.protocol("WM_DELETE_WINDOW", self._close)

        def _build(self):
            pad = {"padx": 6, "pady": 3}

            conn = ttk.LabelFrame(self, text="Kapcsolat")
            conn.pack(fill="x", padx=8, pady=(8, 4))
            self.mode = tk.StringVar(value="serial")
            ttk.Radiobutton(conn, text="COM port (USB / Bluetooth)", variable=self.mode,
                            value="serial").grid(row=0, column=0, sticky="w", **pad)
            self.port = ttk.Combobox(conn, width=48, state="readonly")
            self.port.grid(row=0, column=1, **pad)
            ttk.Button(conn, text="Frissít", command=self.refresh_ports).grid(row=0, column=2, **pad)
            ttk.Label(conn, text="Baud:").grid(row=0, column=3, **pad)
            self.baud = ttk.Combobox(conn, width=8, state="readonly",
                                     values=["Auto", "38400", "115200", "9600", "230400", "500000"])
            self.baud.set("Auto")
            self.baud.grid(row=0, column=4, **pad)
            ttk.Radiobutton(conn, text="WiFi adapter", variable=self.mode,
                            value="wifi").grid(row=1, column=0, sticky="w", **pad)
            self.wifi = ttk.Entry(conn, width=22)
            self.wifi.insert(0, "192.168.0.10:35000")
            self.wifi.grid(row=1, column=1, sticky="w", **pad)

            opt = ttk.LabelFrame(self, text="Beállítások")
            opt.pack(fill="x", padx=8, pady=4)
            self.probe_all = tk.BooleanVar(value=False)
            self.dtc = tk.BooleanVar(value=False)
            self.vin = tk.BooleanVar(value=False)
            self.scan21 = tk.BooleanVar(value=False)
            ttk.Checkbutton(opt, text="Minden protokoll kipróbálása", variable=self.probe_all).grid(
                row=0, column=0, sticky="w", **pad)
            ttk.Checkbutton(opt, text="Hibakódok olvasása", variable=self.dtc).grid(
                row=0, column=1, sticky="w", **pad)
            ttk.Checkbutton(opt, text="VIN kiolvasása", variable=self.vin).grid(
                row=0, column=2, sticky="w", **pad)
            ttk.Label(opt, text="Mintaszám/PID:").grid(row=0, column=3, **pad)
            self.repeat = ttk.Spinbox(opt, from_=1, to=20, width=4)
            self.repeat.set("2")
            self.repeat.grid(row=0, column=4, **pad)

            ttk.Label(opt, text="Kérés fejléc (pl. 7E0):").grid(row=1, column=0, sticky="w", **pad)
            self.header = ttk.Entry(opt, width=8)
            self.header.grid(row=1, column=1, sticky="w", **pad)
            ttk.Checkbutton(opt, text="Mode 21 pásztázás (00-FF)", variable=self.scan21).grid(
                row=1, column=2, sticky="w", **pad)
            ttk.Label(opt, text="Mode 22 tartomány (pl. F000-F0FF):").grid(row=2, column=0, sticky="w", **pad)
            self.scan22 = ttk.Entry(opt, width=14)
            self.scan22.grid(row=2, column=1, sticky="w", **pad)
            ttk.Label(opt, text="Pásztázás timeout (hex ATST):").grid(row=2, column=2, sticky="e", **pad)
            self.scan_to = ttk.Entry(opt, width=5)
            self.scan_to.insert(0, "19")
            self.scan_to.grid(row=2, column=3, sticky="w", **pad)

            ttk.Label(opt, text="Mentés ide:").grid(row=3, column=0, sticky="w", **pad)
            self.out = ttk.Entry(opt, width=60)
            self.out.insert(0, str(pathlib.Path.home() / "elm_probe_logs"))
            self.out.grid(row=3, column=1, columnspan=4, sticky="w", **pad)

            bar = ttk.Frame(self)
            bar.pack(fill="x", padx=8, pady=4)
            self.btn_start = ttk.Button(bar, text="Indítás", command=self.start)
            self.btn_start.pack(side="left", padx=4)
            self.btn_stop = ttk.Button(bar, text="Leállítás", command=self.stop_run, state="disabled")
            self.btn_stop.pack(side="left", padx=4)
            self.btn_open = ttk.Button(bar, text="Eredmények mappa", command=self.open_out, state="disabled")
            self.btn_open.pack(side="left", padx=4)
            self.progress = ttk.Progressbar(bar, mode="indeterminate", length=160)
            self.progress.pack(side="right", padx=4)
            self.status = ttk.Label(bar, text="Készen áll.")
            self.status.pack(side="right", padx=8)

            pane = ttk.PanedWindow(self, orient="vertical")
            pane.pack(fill="both", expand=True, padx=8, pady=4)

            tf = ttk.Frame(pane)
            cols = ("pid", "name", "value", "unit", "raw")
            self.tree = ttk.Treeview(tf, columns=cols, show="headings", height=9)
            for c, t, w in (("pid", "PID", 60), ("name", "Név", 260), ("value", "Érték", 110),
                            ("unit", "Egység", 70), ("raw", "Nyers bájtok", 200)):
                self.tree.heading(c, text=t)
                self.tree.column(c, width=w, anchor="w")
            sb = ttk.Scrollbar(tf, orient="vertical", command=self.tree.yview)
            self.tree.configure(yscrollcommand=sb.set)
            self.tree.pack(side="left", fill="both", expand=True)
            sb.pack(side="right", fill="y")
            pane.add(tf, weight=2)

            lf = ttk.Frame(pane)
            self.logbox = tk.Text(lf, height=12, wrap="none", font=("Consolas", 9))
            lsb = ttk.Scrollbar(lf, orient="vertical", command=self.logbox.yview)
            self.logbox.configure(yscrollcommand=lsb.set, state="disabled")
            self.logbox.pack(side="left", fill="both", expand=True)
            lsb.pack(side="right", fill="y")
            pane.add(lf, weight=3)

        # ---- műveletek
        def refresh_ports(self):
            ports = []
            if serial is not None:
                for p in serial.tools.list_ports.comports():
                    ports.append(f"{p.device} - {p.description}")
            self.port["values"] = ports
            if ports and not self.port.get():
                self.port.set(ports[0])

        def log(self, text):
            self.logbox.configure(state="normal")
            self.logbox.insert("end", text + "\n")
            self.logbox.see("end")
            self.logbox.configure(state="disabled")

        def start(self):
            try:
                cfg = self._collect()
            except ValueError as e:
                messagebox.showerror("Hibás beállítás", str(e))
                return
            if cfg["scan21"] or cfg["scan22"]:
                if not messagebox.askokcancel(
                        "Pásztázás",
                        "A Mode 21/22 pásztázás sok kérést küld az ECU-nak.\n\n"
                        "Csak álló autónál, jó akkumulátorral futtasd, és ne vezess közben.\n"
                        "Folytatod?"):
                    return
            self.stop.clear()
            self.rows.clear()
            self.tree.delete(*self.tree.get_children())
            self.btn_start.configure(state="disabled")
            self.btn_stop.configure(state="normal")
            self.progress.start(12)
            self.worker = threading.Thread(
                target=run_probe, args=(cfg, lambda k, p: self.q.put((k, p)), self.stop), daemon=True)
            self.worker.start()

        def _collect(self):
            cfg = {"mode": self.mode.get(), "wifi": self.wifi.get().strip(), "baud": self.baud.get(),
                   "port": self.port.get().split(" - ")[0].strip(), "out": self.out.get().strip(),
                   "probe_all": self.probe_all.get(), "dtc": self.dtc.get(), "vin": self.vin.get(),
                   "scan21": self.scan21.get(), "scan22": None}
            try:
                cfg["repeat"] = max(1, min(20, int(self.repeat.get())))
            except ValueError:
                raise ValueError("A mintaszám egész szám legyen.")
            hdr = self.header.get().strip().upper()
            if hdr and not re.fullmatch(r"[0-9A-F]{3}", hdr):
                raise ValueError("A fejléc 3 hexa karakter legyen, pl. 7E0.")
            cfg["header"] = hdr
            try:
                cfg["scan_timeout"] = int(self.scan_to.get().strip() or "19", 16)
            except ValueError:
                raise ValueError("A pásztázás timeout hexa szám legyen (pl. 19).")
            rng = self.scan22.get().strip()
            if rng:
                m = re.fullmatch(r"([0-9A-Fa-f]{1,4})(?:-([0-9A-Fa-f]{1,4}))?", rng)
                if not m:
                    raise ValueError("A Mode 22 tartomány formátuma: F000-F0FF")
                a = int(m.group(1), 16)
                b = int(m.group(2) or m.group(1), 16)
                if b < a:
                    raise ValueError("A tartomány vége kisebb, mint az eleje.")
                cfg["scan22"] = (a, b)
            if not cfg["out"]:
                raise ValueError("Add meg a mentési mappát.")
            if cfg["mode"] == "serial" and not cfg["port"]:
                raise ValueError("Válassz COM portot (Frissít gomb), vagy használd a WiFi módot.")
            return cfg

        def stop_run(self):
            self.stop.set()
            self.status.configure(text="Leállítás...")

        def open_out(self):
            if not self.outdir:
                return
            try:
                if sys.platform.startswith("win"):
                    os.startfile(self.outdir)  # noqa: S606
                elif sys.platform == "darwin":
                    subprocess.Popen(["open", self.outdir])
                else:
                    subprocess.Popen(["xdg-open", self.outdir])
            except Exception as e:  # noqa: BLE001
                messagebox.showinfo("Mappa", f"{self.outdir}\n\n({e})")

        def _poll(self):
            try:
                while True:
                    kind, payload = self.q.get_nowait()
                    if kind == "log":
                        self.log(payload)
                    elif kind == "status":
                        self.status.configure(text=payload)
                    elif kind == "pid":
                        vals = (payload["pid"], payload["name"], payload["value"],
                                payload["unit"], payload["raw"])
                        if payload["pid"] in self.rows:
                            self.tree.item(self.rows[payload["pid"]], values=vals)
                        else:
                            self.rows[payload["pid"]] = self.tree.insert("", "end", values=vals)
                    elif kind == "error":
                        messagebox.showerror("Hiba", payload)
                    elif kind == "done":
                        self.outdir = payload
                        self.progress.stop()
                        self.btn_start.configure(state="normal")
                        self.btn_stop.configure(state="disabled")
                        self.btn_open.configure(state="normal")
                        self.status.configure(text=f"Kész. Eredmények: {payload}")
            except queue.Empty:
                pass
            self.after(100, self._poll)

        def _close(self):
            self.stop.set()
            self.destroy()

    App().mainloop()


if __name__ == "__main__":
    run_gui()
