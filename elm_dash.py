#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ELM Dash műszerfal ELM327 adapterhez Tesztként erre --> (Opel Astra H 1.7 CDTI / Z17DTH, EDC16)

Valós adatok közvetlenül az OBD2 portról. Mért és számolt értékek, minden órát
cserélhetsz a felette / alatta lévő nyilakkal, az oldalakat a címsor melletti nyilakkal.


Szükséges: Python 3 + tkinter + pyserial (a start_elm_dash.bat telepíti)

Csak olvas: az autón semmit nem módosít és nem töröl.
"""
import collections
import csv
import datetime
import json
import math
import os
import pathlib
import queue
import re
import socket
import subprocess
import sys
import textwrap
import threading
import time
import traceback

APP_NAME = "ELM Dash"
APP_VERSION = "1.0"

try:
    import serial
    import serial.tools.list_ports
except ImportError:
    serial = None

# =========================================================================== TEXTS
LANG = "hu"
STR = {
    "hu": {
        "st_connecting": "Csatlakozás...", "st_waiting_ecu": "Várakozás az ECU-ra (gyújtás be?)",
        "st_recovering": "CAN helyreállítás...", "dg_read_calid": "Kalibrációs azonosító olvasása", "set_bgtrip": "Háttér útszámláló",
        "st_running": "Élő adat", "st_error": "Hiba", "st_disconnected": "Nincs kapcsolat",
        "st_kwp_wait": "KWP váltás, várj {left:.0f} mp", "st_lab": "KWP labor fut",
        "nav_dash": "Műszerek", "nav_data": "Adatok", "nav_graph": "Grafikon", "nav_trip": "Út",
        "nav_diag": "Diagnosztika", "nav_log": "Naplózás", "nav_lab": "KWP labor", "nav_set": "Beállítások",
        "page1": "Performance monitor", "page2": "Motor", "page3": "Levegő és töltés",
        "page4": "Üzemanyag", "page5": "Menet", "page6": "Egyéni",
        "kind_m": "mért", "kind_c": "számolt", "na": "--",
        "est": "becsült érték",
        "d_title": "Összes adat", "g_title": "Élő grafikon", "t_title": "Út és időmérés",
        "dg_title": "Diagnosztika", "l_title": "Naplózás CSV-be", "lab_title": "KWP labor (Mode 21)",
        "s_title": "Beállítások",
        "trip_time": "Út ideje", "trip_dist": "Megtett út", "trip_avg": "Átlagsebesség", "trip_max": "Max sebesség",
        "trip_fuel": "Fogyasztott (becsült)", "trip_cons": "Átlagfogyasztás",
        "pk_boost": "Max töltés", "pk_power": "Max teljesítmény", "pk_torque": "Max nyomaték",
        "pk_rail": "Max rail nyomás", "pk_rpm": "Max fordulat",
        "t0100": "0-100 km/h", "t60100": "60-100 km/h", "last": "utolsó", "best": "legjobb",
        "armed": "Készen: állj, majd indulj", "running": "Mérés fut...", "idle_t": "Várakozik",
        "reset_trip": "Út nullázása", "reset_peaks": "Csúcsok nullázása", "reset_timers": "Időmérők nullázása",
        "pause": "Szünet", "resume": "Folytatás",
        "win30": "30 mp", "win60": "60 mp", "win300": "5 perc",
        "dg_adapter": "Adapter és kapcsolat", "dg_ecu": "ECU adatok", "dg_dtc": "Hibakódok",
        "dg_read_dtc": "Hibakódok olvasása", "dg_read_kwp": "ECU azonosító (KWP, ~10 mp szünet)",
        "dg_mil_on": "Hibajelző lámpa: BE", "dg_mil_off": "Hibajelző lámpa: ki",
        "dg_none": "nincs hibakód", "dg_stored": "Tárolt", "dg_pending": "Függő", "dg_perm": "Állandó",
        "dg_readonly": "Törlés nincs: a program csak olvas.",
        "dg_supported": "Támogatott PID-ek", "dg_calid": "Kalibrációs azonosító", "dg_cvn": "CVN",
        "dg_proto": "Protokoll", "dg_ver": "Adapter", "dg_volt": "Adapter feszültség",
        "dg_rate": "Lekérdezés", "dg_group": "PID/kérés", "dg_fail": "Hibás válasz", "dg_recon": "Újracsatlakozás",
        "log_start": "Felvétel indítása", "log_stop": "Felvétel leállítása", "log_open": "Mappa megnyitása",
        "log_rate": "Mintavétel", "log_rows": "Sorok", "log_file": "Fájl", "log_none": "Nincs aktív felvétel.",
        "log_info": "Minden mért és számolt érték egy CSV-be kerül (alapegységekben: kPa, °C, km/h, kW, Nm). Excelben vagy a Python elemzéssel megnyitható.",
        "lab_info": "Kísérleti: az ECU a gyártói (Mode 21) kéréseket csak akkor szolgálja ki, ha az utolsó szabványos OBD kérés óta kb. 5 mp eltelt. A labor ezért leállítja az élő adatot, kivár, majd végigkérdezi az azonosítókat. Közben nincs fordulatszám a képernyőn, használd a műszerfali kijelzőt. Cél: lássuk, melyik bájt változik gázadásra.",
        "lab_start": "Labor indítása", "lab_stop": "Vissza az élő adathoz",
        "lab_phase": "Szakasz", "lab_hold_idle": "Alapjárat", "lab_hold": "Tartsd {rpm} fordulaton",
        "lab_next": "Következő szakasz", "lab_id": "ID", "lab_bytes": "Bájtok", "lab_chg": "Vált.",
        "lab_wait": "Várakozás: {left:.0f} mp (nem megy kérés az ECU felé)",
        "lab_csv": "Mentés: {file}",
        "set_conn": "Kapcsolat", "set_units": "Mértékegységek és kinézet", "set_engine": "Motor és kalibráció",
        "set_type": "Típus", "set_port": "COM port", "set_wifi": "WiFi cím", "set_baud": "Baud",
        "set_rawlog": "Nyers napló", "set_connect": "Csatlakozás", "set_disconnect": "Kapcsolat bontása",
        "set_refresh": "Portok frissítése",
        "set_p": "Nyomás", "set_t": "Hőmérséklet", "set_v": "Sebesség", "set_pw": "Teljesítmény",
        "set_tq": "Nyomaték", "set_accent": "Színtéma",
        "set_disp": "Lökettérfogat (l)", "set_maxtq": "Max nyomaték (Nm)", "set_qmax": "Max befecskendezés (mg/löket)",
        "set_cal": "Fogyasztás kalibráció", "set_baro": "Külső légnyomás", "set_lang": "Nyelv",
        "set_reset_pages": "Oldalak visszaállítása", "set_baro_now": "Légnyomás beállítása most",
        "set_on": "be", "set_off": "ki", "set_serial": "COM / USB / Bluetooth", "set_wifi_t": "WiFi",
        "set_baro_auto": "auto (gyújtás be értékéből)", "set_baro_fixed": "fix 101,3 kPa",
        "set_hint": "Kattints egy sorra a módosításhoz. Bal fele: kisebb / előző, jobb fele: nagyobb / következő. F11: teljes képernyő.",
        "wifi_prompt": "WiFi adapter címe (pl. 192.168.0.10:35000):",
        "need_pyserial": "A pyserial nincs telepítve (py -m pip install pyserial).",
        "boost": "Töltőnyomás", "map": "MAP (abszolút)", "rpm": "Fordulatszám", "speed": "Sebesség",
        "maf": "Levegőtömeg (MAF)", "load": "Motorterhelés", "power": "Teljesítmény", "torque": "Nyomaték",
        "rail": "Rail nyomás", "fuel_lh": "Fogyasztás (l/h)", "cons": "Fogyasztás (l/100 km)",
        "cons_avg": "Átlagfogyasztás", "coolant": "Hűtővíz", "iat": "Szívólevegő", "battery": "Akkufeszültség",
        "ve": "Töltési hatásfok", "mg": "Levegő mg/löket", "lambda": "Lambda", "throttle": "Szívócső szelep",
        "ratio": "Fordulat/sebesség", "accel": "Gyorsulás", "oil": "Olajhőmérséklet", "pedal": "Gázpedál",
        "fuel_rate": "Fogyasztás (ECU)", "ambient": "Külső hőm.", "fuel_level": "Tankszint",
    },
    "en": {
        "st_connecting": "Connecting...", "st_waiting_ecu": "Waiting for ECU (ignition on?)",
        "st_recovering": "Recovering CAN link...", "dg_read_calid": "Read calibration ID", "set_bgtrip": "Background trip counter",
        "st_running": "Live data", "st_error": "Error", "st_disconnected": "Disconnected",
        "st_kwp_wait": "KWP switch, wait {left:.0f} s", "st_lab": "KWP lab running",
        "nav_dash": "Gauges", "nav_data": "Data", "nav_graph": "Graph", "nav_trip": "Trip",
        "nav_diag": "Diagnostics", "nav_log": "Logging", "nav_lab": "KWP lab", "nav_set": "Settings",
        "page1": "Performance monitor", "page2": "Engine", "page3": "Air & boost",
        "page4": "Fuel", "page5": "Driving", "page6": "Custom",
        "kind_m": "measured", "kind_c": "calculated", "na": "--",
        "est": "estimated value",
        "d_title": "All data", "g_title": "Live graph", "t_title": "Trip and timing",
        "dg_title": "Diagnostics", "l_title": "Logging to CSV", "lab_title": "KWP lab (Mode 21)",
        "s_title": "Settings",
        "trip_time": "Trip time", "trip_dist": "Distance", "trip_avg": "Average speed", "trip_max": "Top speed",
        "trip_fuel": "Fuel used (est.)", "trip_cons": "Average consumption",
        "pk_boost": "Peak boost", "pk_power": "Peak power", "pk_torque": "Peak torque",
        "pk_rail": "Peak rail pressure", "pk_rpm": "Peak engine speed",
        "t0100": "0-100 km/h", "t60100": "60-100 km/h", "last": "last", "best": "best",
        "armed": "Ready: stop, then go", "running": "Timing...", "idle_t": "Waiting",
        "reset_trip": "Reset trip", "reset_peaks": "Reset peaks", "reset_timers": "Reset timers",
        "pause": "Pause", "resume": "Resume",
        "win30": "30 s", "win60": "60 s", "win300": "5 min",
        "dg_adapter": "Adapter and link", "dg_ecu": "ECU data", "dg_dtc": "Trouble codes",
        "dg_read_dtc": "Read trouble codes", "dg_read_kwp": "ECU identity (KWP, ~10 s pause)",
        "dg_mil_on": "Warning lamp: ON", "dg_mil_off": "Warning lamp: off",
        "dg_none": "no trouble codes", "dg_stored": "Stored", "dg_pending": "Pending", "dg_perm": "Permanent",
        "dg_readonly": "No clearing: this program is read-only.",
        "dg_supported": "Supported PIDs", "dg_calid": "Calibration ID", "dg_cvn": "CVN",
        "dg_proto": "Protocol", "dg_ver": "Adapter", "dg_volt": "Adapter voltage",
        "dg_rate": "Query rate", "dg_group": "PIDs/request", "dg_fail": "Bad replies", "dg_recon": "Reconnects",
        "log_start": "Start recording", "log_stop": "Stop recording", "log_open": "Open folder",
        "log_rate": "Sample rate", "log_rows": "Rows", "log_file": "File", "log_none": "No active recording.",
        "log_info": "Every measured and calculated value goes into one CSV (base units: kPa, °C, km/h, kW, Nm). Open it in Excel or analyse it with Python.",
        "lab_info": "Experimental: the ECU only answers manufacturer (Mode 21) requests when about 5 s have passed since the last standard OBD request. The lab therefore pauses live data, waits, then polls the identifiers. There is no engine speed on screen meanwhile, use the instrument cluster. Goal: see which bytes change with throttle.",
        "lab_start": "Start lab", "lab_stop": "Back to live data",
        "lab_phase": "Phase", "lab_hold_idle": "Idle", "lab_hold": "Hold {rpm} rpm",
        "lab_next": "Next phase", "lab_id": "ID", "lab_bytes": "Bytes", "lab_chg": "Chg.",
        "lab_wait": "Waiting: {left:.0f} s (no requests are sent to the ECU)",
        "lab_csv": "Saving: {file}",
        "set_conn": "Connection", "set_units": "Units and look", "set_engine": "Engine and calibration",
        "set_type": "Type", "set_port": "COM port", "set_wifi": "WiFi address", "set_baud": "Baud",
        "set_rawlog": "Raw log", "set_connect": "Connect", "set_disconnect": "Disconnect",
        "set_refresh": "Refresh ports",
        "set_p": "Pressure", "set_t": "Temperature", "set_v": "Speed", "set_pw": "Power",
        "set_tq": "Torque", "set_accent": "Colour theme",
        "set_disp": "Displacement (l)", "set_maxtq": "Max torque (Nm)", "set_qmax": "Max injection (mg/stroke)",
        "set_cal": "Fuel calibration", "set_baro": "Ambient pressure", "set_lang": "Language",
        "set_reset_pages": "Reset pages", "set_baro_now": "Set ambient pressure now",
        "set_on": "on", "set_off": "off", "set_serial": "COM / USB / Bluetooth", "set_wifi_t": "WiFi",
        "set_baro_auto": "auto (from ignition-on value)", "set_baro_fixed": "fixed 101.3 kPa",
        "set_hint": "Click a row to change it. Left half: lower / previous, right half: higher / next. F11: full screen.",
        "wifi_prompt": "WiFi adapter address (e.g. 192.168.0.10:35000):",
        "need_pyserial": "pyserial is not installed (py -m pip install pyserial).",
        "boost": "Boost", "map": "MAP (absolute)", "rpm": "Engine speed", "speed": "Speed",
        "maf": "Air mass (MAF)", "load": "Engine load", "power": "Power", "torque": "Torque",
        "rail": "Rail pressure", "fuel_lh": "Fuel flow (l/h)", "cons": "Consumption (l/100 km)",
        "cons_avg": "Average consumption", "coolant": "Coolant", "iat": "Intake air", "battery": "Battery voltage",
        "ve": "Volumetric efficiency", "mg": "Air mg/stroke", "lambda": "Lambda", "throttle": "Intake flap",
        "ratio": "Engine speed / speed", "accel": "Acceleration", "oil": "Oil temperature", "pedal": "Accelerator pedal",
        "fuel_rate": "Fuel rate (ECU)", "ambient": "Ambient temp", "fuel_level": "Fuel level",
    },
}


def T(key, **kw):
    s = STR.get(LANG, {}).get(key)
    if s is None:
        s = STR["hu"].get(key, key)
    return s.format(**kw) if kw else s


# =========================================================================== PROTOCOL CORE
SAFE_SERVICES = {"01", "02", "03", "07", "09", "0A", "21", "22"}


class Stopped(Exception):
    pass


class ProbeError(Exception):
    pass


def _u(b):
    return b[0] * 256 + b[1]


# pid -> (kulcs, hossz bájt, dekódoló)
PID_DEC = {
    0x04: ("load", 1, lambda b: b[0] * 100 / 255.0),
    0x05: ("coolant", 1, lambda b: b[0] - 40.0),
    0x0B: ("map", 1, lambda b: float(b[0])),
    0x0C: ("rpm", 2, lambda b: _u(b) / 4.0),
    0x0D: ("speed", 1, lambda b: float(b[0])),
    0x0F: ("iat", 1, lambda b: b[0] - 40.0),
    0x10: ("maf", 2, lambda b: _u(b) / 100.0),
    0x11: ("throttle", 1, lambda b: b[0] * 100 / 255.0),
    0x23: ("rail", 2, lambda b: _u(b) * 10.0),
    0x2F: ("fuel_level", 1, lambda b: b[0] * 100 / 255.0),
    0x33: ("baro_pid", 1, lambda b: float(b[0])),
    0x42: ("ecu_volt", 2, lambda b: _u(b) / 1000.0),
    0x46: ("ambient", 1, lambda b: b[0] - 40.0),
    0x49: ("pedal", 1, lambda b: b[0] * 100 / 255.0),
    0x5C: ("oil", 1, lambda b: b[0] - 40.0),
    0x5E: ("fuel_rate", 2, lambda b: _u(b) / 20.0),
    0x62: ("torque_pct", 1, lambda b: b[0] - 125.0),
    0x63: ("torque_ref", 2, lambda b: float(_u(b))),
}
PID_LEN = {pid: v[1] for pid, v in PID_DEC.items()}
PID_LEN.update({0x01: 4, 0x1C: 1, 0x1F: 2, 0x21: 2, 0x0A: 1, 0x0E: 1})

# lekérdezési időköz másodpercben (0 = minden ciklusban)
POLL = {0x0C: 0.0, 0x0B: 0.0, 0x10: 0.2, 0x0D: 0.2, 0x04: 0.25, 0x23: 0.3, 0x49: 0.25, 0x62: 0.25,
        0x5E: 0.5, 0x11: 1.0, 0x05: 4.0, 0x0F: 4.0, 0x5C: 4.0, 0x63: 15.0, 0x33: 15.0, 0x46: 15.0,
        0x42: 4.0, 0x2F: 15.0}
OBD_TIMEOUT = 0.6          # egy 01xx kérés várakozási ideje (mp); a normál válasz ~0,15-0,2 mp alatt megjön
KEY_TO_PID = {v[0]: pid for pid, v in PID_DEC.items()}
# számolt csatornák függőségei (mely nyers értékek kellenek hozzájuk)
DEPS = {"boost": ["map", "baro_pid"], "power": ["rpm", "load", "torque_pct", "torque_ref"],
        "torque": ["rpm", "load", "torque_pct", "torque_ref"], "fuel_lh": ["rpm", "load", "fuel_rate"],
        "cons": ["rpm", "load", "speed", "fuel_rate"], "cons_avg": ["rpm", "load", "speed", "fuel_rate"],
        "ve": ["rpm", "map", "maf", "iat"], "mg": ["rpm", "maf"], "lambda": ["rpm", "load", "maf", "fuel_rate"],
        "ratio": ["rpm", "speed"], "accel": ["speed"], "battery": []}
POLL_ORDER = [0x0C, 0x0B, 0x10, 0x0D, 0x04, 0x23, 0x49, 0x62, 0x5E, 0x11, 0x05, 0x0F, 0x5C, 0x63, 0x33,
              0x46, 0x42, 0x2F]
PLAUS = {"iat": (-50, 130), "coolant": (-40, 160), "rpm": (0, 9000), "map": (10, 500), "maf": (0, 700),
         "load": (0, 100), "speed": (0, 350), "rail": (0, 300000), "throttle": (0, 100),
         "battery": (5, 20), "oil": (-40, 200), "baro_pid": (50, 120), "pedal": (0, 100)}


class SerialTransport:
    def __init__(self, port, baud):
        if serial is None:
            raise ProbeError(T("need_pyserial"))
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


class Elm:
    def __init__(self, transport, stop, log=None):
        self.t = transport
        self.stop = stop
        self.log = log
        self.last_ms = 0
        self.header = None
        self.st = 0x32

    @staticmethod
    def is_safe(cmd):
        c = cmd.replace(" ", "").upper()
        if c.startswith("AT") or c.startswith("ST"):
            return True
        return c[:2] in SAFE_SERVICES

    def cmd(self, cmd, timeout=5.0, force=False):
        if self.stop.is_set() and not force:
            raise Stopped()
        if not self.is_safe(cmd):
            raise ValueError("Not allowed: " + cmd)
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
            lines = lines[1:]
        self.last_ms = int((time.time() - t0) * 1000)
        if self.log:
            try:
                self.log.write(json.dumps({"ts": datetime.datetime.now().isoformat(timespec="milliseconds"),
                                           "cmd": cmd, "resp": lines, "ms": self.last_ms},
                                          ensure_ascii=False) + "\n")
                self.log.flush()
            except Exception:  # noqa: BLE001
                pass
        return lines

    def init(self, reset=True, proto="6"):
        """Egyetlen reset (ha kell), fix időzítés (ATAT0 + ATST32) és fix CAN 11/500 (ATSP6)."""
        out = {}
        if reset:
            self.cmd("ATZ", 3.0)
        for c in ("ATE0", "ATL0", "ATS1", "ATH1", "ATAT0", "ATST32"):
            out[c] = self.cmd(c)
        if proto:
            out["ATSP"] = self.cmd("ATSP%s" % proto)
        self.header = None
        self.st = 0x32
        return out

    def alive(self):
        try:
            lines = self.cmd("ATI", 2.0)
        except Stopped:
            raise
        except Exception:  # noqa: BLE001
            return False
        return any("ELM" in l.upper() for l in lines)

    def ensure_header(self, h, force=False):
        if h == self.header:
            return
        if h is None:
            self.cmd("ATSH7DF", force=force)
            self.cmd("ATCRA", force=force)
        else:
            self.cmd("ATSH%s" % h, force=force)
            self.cmd("ATCRA%03X" % (int(h, 16) + 8), force=force)
        self.header = h

    def set_timeout(self, st, force=False):
        self.cmd("ATST%02X" % st, force=force)
        self.st = st


def parse_line(line):
    if not re.fullmatch(r"[0-9A-Fa-f\s:]+", line):
        return None
    toks = [t for t in re.split(r"[\s:]+", line) if t]
    if not toks:
        return None
    hdr = None
    if len(toks[0]) == 3:
        hdr = toks[0].upper()
        toks = toks[1:]
    return hdr, [int(t, 16) for t in toks if len(t) == 2]


def parse_messages(lines):
    """ISO-TP keretek összefűzése -> [(fejléc, adatbájtok)]"""
    msgs, buf, need = [], {}, {}
    for line in lines:
        p = parse_line(line)
        if not p or not p[1]:
            continue
        hdr, d = p
        t = d[0] >> 4
        if t == 0:
            msgs.append((hdr, d[1:1 + (d[0] & 0x0F)]))
        elif t == 1 and len(d) >= 2:
            total = ((d[0] & 0x0F) << 8) | d[1]
            buf[hdr] = d[2:]
            need[hdr] = total
            if len(buf[hdr]) >= total:
                msgs.append((hdr, buf.pop(hdr)[:total]))
                need.pop(hdr)
        elif t == 2 and hdr in buf:
            buf[hdr] += d[1:]
            if len(buf[hdr]) >= need[hdr]:
                msgs.append((hdr, buf.pop(hdr)[:need[hdr]]))
                need.pop(hdr)
    for hdr in buf:
        msgs.append((hdr, buf[hdr]))
    return msgs


def find_resp(lines, sid, id_bytes):
    marker = [sid + 0x40] + id_bytes
    for _h, p in parse_messages(lines):
        if p[:len(marker)] == marker:
            return p[len(marker):]
    return None


def find_nrc(lines, sid):
    for _h, p in parse_messages(lines):
        if len(p) >= 3 and p[0] == 0x7F and p[1] == sid:
            return p[2]
    return None


def parse_multi01(lines):
    out = {}
    for _h, p in parse_messages(lines):
        if p and p[0] == 0x41:
            i = 1
            while i < len(p) and p[i] in PID_LEN:
                pid, n = p[i], PID_LEN[p[i]]
                if i + 1 + n > len(p):
                    break
                out[pid] = p[i + 1:i + 1 + n]
                i += 1 + n
    return out


def decode_dtcs(lines):
    codes = []
    for _h, p in parse_messages(lines):
        if p and p[0] in (0x43, 0x47, 0x4A) and len(p) >= 2:
            body = p[2:2 + 2 * p[1]]
            for i in range(0, len(body) - 1, 2):
                b1, b2 = body[i], body[i + 1]
                if b1 == 0 and b2 == 0:
                    continue
                codes.append("%s%d%X%02X" % ("PCBU"[(b1 >> 6) & 3], (b1 >> 4) & 3, b1 & 0xF, b2))
    return codes


def supported_pids(elm):
    supported, base = set(), 0x00
    while base <= 0xE0:
        d = find_resp(elm.cmd("01%02X" % base, 6.0), 0x01, [base])
        if not d or len(d) < 4:
            break
        mask = int.from_bytes(bytes(d[:4]), "big")
        for i in range(32):
            if mask & (1 << (31 - i)):
                supported.add(base + i + 1)
        if not mask & 1:
            break
        base += 0x20
    return sorted(p for p in supported if p % 0x20 != 0)


def read_with_pending(elm, req, sid, id_bytes, timeout=2.0):
    """Kérés a 'várj' (NRC 78) válasz kezelésével. -> (állapot, adat/NRC, [(másik_id, adat)])"""
    lines = elm.cmd(req, timeout)
    extras = []

    def collect(ls):
        for _h, p in parse_messages(ls):
            if len(p) >= 2 and p[0] == sid + 0x40 and p[1:1 + len(id_bytes)] != id_bytes:
                extras.append((p[1], p[2:]))

    collect(lines)
    data = find_resp(lines, sid, id_bytes)
    if data is not None:
        return "ok", data, extras
    nrc = find_nrc(lines, sid)
    if nrc == 0x78:
        old = elm.st
        elm.set_timeout(0xFF)
        try:
            lines = elm.cmd(req, 3.0)
        finally:
            elm.set_timeout(old, force=True)
        collect(lines)
        data = find_resp(lines, sid, id_bytes)
        if data is not None:
            return "ok", data, extras
        nrc = find_nrc(lines, sid)
    if nrc is not None:
        return "nrc", nrc, extras
    return "none", None, extras


KWP_QUIET = 5.3          # ennyi mp szabványos (7DF) kérés nélkül szolgálja ki az ECU a fizikai Mode 21-et
KWP_IDS = [0x20, 0x24, 0x25, 0x2C, 0x2D, 0x2E, 0x40, 0x41, 0x42, 0x43, 0x45, 0x46, 0x51, 0x52, 0x53, 0x54,
           0x5F, 0x71, 0x72, 0x75, 0x7C, 0xA0, 0xA8, 0xB0, 0xB4, 0xB9, 0xCB, 0xDB, 0xDC]
KWP_INFO_IDS = [0x71, 0x72, 0x75, 0xDB, 0xDC]


def pack_chunks(pids):
    """PID-ek csoportosítása úgy, hogy a válasz egyetlen CAN keretbe férjen (<= 7 bájt).
    A többkeretes (flow control-os) válaszok ezen az ELM klónon idővel megakasztották az ECU-t."""
    chunks, cur, size = [], [], 1
    for p in pids:
        n = 1 + PID_LEN.get(p, 1)
        if cur and size + n > 7:
            chunks.append(cur)
            cur, size = [], 1
        cur.append(p)
        size += n
    if cur:
        chunks.append(cur)
    return chunks


# =========================================================================== OBD WORKER
class ObdWorker(threading.Thread):
    def __init__(self, cfg, emit):
        super().__init__(daemon=True)
        self.cfg = dict(cfg)
        self.emit = emit
        self.stop_ev = threading.Event()
        self.cmds = queue.Queue()
        self.elm = None
        self.rawlog = None
        self.last_obd = 0.0
        self.supported = []
        self.n_stat = self.ms_stat = self.pid_stat = 0
        self.stats = {"req": 0, "fail": 0, "ms_sum": 0.0, "reconnects": 0}
        self.lab_phase = ""
        self.lab_stop = False
        self.need_keys = {"rpm", "map"}
        self.proto = "6"

    # ---- vezérlés
    def post(self, name, *args):
        self.cmds.put((name, args))

    def stop(self):
        self.stop_ev.set()

    def pause(self, secs):
        t_end = time.time() + secs
        while time.time() < t_end:
            if self.stop_ev.is_set():
                raise Stopped()
            time.sleep(0.05)

    def obd(self, cmd, timeout=OBD_TIMEOUT):
        lines = self.elm.cmd(cmd, timeout)
        self.last_obd = time.time()
        return lines

    # ---- fő szál
    def run(self):
        try:
            while not self.stop_ev.is_set():
                try:
                    self.emit("state", {"s": "connecting"})
                    self.connect()
                    self.link_up()
                    self.poll_loop()
                except Stopped:
                    break
                except ProbeError as e:
                    self.emit("state", {"s": "error", "msg": str(e)})
                    self.stats["reconnects"] += 1
                    self.close_link()
                    self.pause(3.0)
                except Exception:  # noqa: BLE001
                    tb = traceback.format_exc()
                    self.emit("log", tb)
                    self.emit("state", {"s": "error", "msg": tb.strip().splitlines()[-1]})
                    self.stats["reconnects"] += 1
                    self.close_link()
                    self.pause(3.0)
        except Stopped:
            pass
        finally:
            self.close_link()
            self.emit("state", {"s": "disconnected"})

    def close_link(self):
        if self.elm:
            self.elm.t.close()
            self.elm = None

    def open_rawlog(self):
        if self.rawlog or not self.cfg.get("rawlog"):
            return
        try:
            d = pathlib.Path(self.cfg["out"])
            d.mkdir(parents=True, exist_ok=True)
            self.rawlog = open(d / ("dash_raw_%s.jsonl" % datetime.datetime.now().strftime("%Y%m%d_%H%M%S")),
                               "a", encoding="utf-8")
        except Exception:  # noqa: BLE001
            self.rawlog = None

    def connect(self):
        cfg = self.cfg
        self.close_link()
        self.open_rawlog()
        if cfg["mode"] == "wifi":
            host, _, port = cfg["wifi"].partition(":")
            try:
                t = TcpTransport(host.strip(), int(port or 35000))
            except (OSError, ValueError) as e:
                raise ProbeError("WiFi: %s" % e)
            elm = Elm(t, self.stop_ev, self.rawlog)
            if not elm.cmd("ATZ", 4.0):
                t.close()
                raise ProbeError("No reply from adapter")
            self.elm = elm
            return
        if serial is None:
            raise ProbeError(T("need_pyserial"))
        if not cfg["port"]:
            raise ProbeError("No COM port selected")
        bauds = [int(cfg["baud"])] if cfg["baud"] != "Auto" else [38400, 115200, 9600, 230400, 500000]
        for baud in bauds:
            try:
                t = SerialTransport(cfg["port"], baud)
            except Exception as e:  # noqa: BLE001
                raise ProbeError("%s: %s" % (cfg["port"], e))
            elm = Elm(t, self.stop_ev, self.rawlog)
            lines = elm.cmd("ATZ", 3.5)
            if any(k in l.upper() for l in lines for k in ("ELM", "OBD", "OK")):
                self.elm = elm
                return
            t.close()
        raise ProbeError("No reply from adapter")

    def probe_ecu(self, timeout=4.0):
        return find_resp(self.obd("0100", timeout), 0x01, [0x00]) is not None

    def wait_for_ecu(self, info=None):
        """Várakozás az ECU-ra (gyújtás be). Először fix ATSP6, időnként automatikus protokollkeresés."""
        tries = 0
        while True:
            self.emit("state", {"s": "waiting_ecu"})
            if self.probe_ecu(12.0 if self.proto == "0" else 4.0):
                return
            if info is not None:
                self.emit("adapter", dict(info, ATRV=(self.elm.cmd("ATRV") or [""])[0]))
            tries += 1
            self.pause(2.0)
            if tries % 4 == 3:       # más protokollú autó: automatikus keresés
                self.proto = "0"
                self.elm.init(reset=False, proto="0")
            elif tries % 4 == 0 and self.proto == "0":
                self.proto = "6"
                self.elm.init(reset=False, proto="6")

    def link_up(self):
        elm = self.elm
        self.proto = "6"
        elm.init(reset=False, proto=self.proto)     # a connect() ATZ-je volt az egyetlen reset
        info = {c: (elm.cmd(c) or [""])[0] for c in ("ATI", "AT@1", "ATRV")}
        self.wait_for_ecu(info)
        dpn = (elm.cmd("ATDPN") or [""])[0].lstrip("A")
        if dpn:
            self.proto = dpn
        info["protocol"] = (elm.cmd("ATDP") or [""])[0]
        self.emit("adapter", info)
        self.supported = supported_pids(elm)
        self.last_obd = time.time()
        self.static_info()
        self.emit("ecu", {"supported": self.supported})
        self.emit("state", {"s": "running"})

    def static_info(self):
        """Indulásnál csak egykeretes kérések: állapot (MIL) és hibakódok."""
        out = {"supported": self.supported}
        try:
            if 0x01 in self.supported:
                d = find_resp(self.obd("0101"), 0x01, [0x01])
                if d:
                    out["mil"] = bool(d[0] & 0x80)
                    out["dtc_count"] = d[0] & 0x7F
            out.update(self.read_dtcs())
        except Stopped:
            raise
        except Exception:  # noqa: BLE001
            pass
        self.emit("ecu", out)

    def read_calid(self):
        """Kalibrációs azonosító (többkeretes válasz, ezért csak kérésre)."""
        out = {}
        st, data, _x = read_with_pending(self.elm, "0904", 0x09, [0x04], 4.0)
        self.last_obd = time.time()
        if st == "ok" and data:
            out["cal_id"] = bytes(b for b in data[1:] if 32 <= b < 127).decode("ascii", "ignore")
        st, data, _x = read_with_pending(self.elm, "0906", 0x09, [0x06], 4.0)
        self.last_obd = time.time()
        if st == "ok" and data:
            out["cvn"] = " ".join("%02X" % b for b in data[1:])
        self.emit("ecu", out)

    def read_dtcs(self):
        res = {}
        for key, c in (("stored", "03"), ("pending", "07"), ("permanent", "0A")):
            res[key] = decode_dtcs(self.obd(c, 3.0))
        self.emit("dtc", res)
        return res

    # ---- élő lekérdezés
    def request_chunk(self, chunk):
        """Egy egykeretes (<= 7 bájtos válaszú), legfeljebb 3 PID-es kérés. -> {pid: bájtok}"""
        lines = self.obd("01" + "".join("%02X" % p for p in chunk))
        self.n_stat += 1
        self.ms_stat += self.elm.last_ms
        self.pid_stat += len(chunk)
        self.stats["req"] += 1
        got = parse_multi01(lines)
        if not any(p in got for p in chunk):
            self.stats["fail"] += 1
        return got

    def recover(self):
        """Az ATRV él, de a 01xx kérésekre NO DATA jön. Fokozatos CAN-helyreállítás:
        1) ATPC (protokoll lezárása) + újranyitás, 2) ATWS (meleg újraindítás) + init, 3) ATZ + init."""
        self.stats["recover"] = self.stats.get("recover", 0) + 1
        self.emit("state", {"s": "recovering"})
        if not self.elm.alive():                      # maga az adapter sem válaszol: újra kell nyitni a portot
            raise ProbeError("Adapter lost")
        steps = (("ATPC", False), ("ATWS", True), ("ATZ", True))
        for name, full in steps:
            if self.stop_ev.is_set():
                raise Stopped()
            try:
                self.elm.cmd(name, 3.0)
                self.pause(0.3)
                if name == "ATPC":
                    self.elm.cmd("ATSP%s" % self.proto)
                else:
                    self.elm.init(reset=False, proto=self.proto)
                if self.probe_ecu(5.0):
                    self.emit("state", {"s": "running"})
                    return True
            except (Stopped, ProbeError):
                raise
            except Exception:  # noqa: BLE001
                raise ProbeError("Adapter lost")
        # az ECU/gyújtás nem válaszol: türelmesen várunk (nem nyitjuk újra a portot feleslegesen)
        self.wait_for_ecu()
        self.emit("state", {"s": "running"})
        return True

    def pick_chunk(self, now, want, last):
        """A legrégebben lejárt PID kerül a kérésbe, mellé a többi lejárt, ha belefér egy CAN keretbe."""
        due = []
        for p in want:
            r = (now - last.get(p, 0.0)) / max(POLL[p], 0.05)
            if r >= 1.0:
                due.append((r, p))
        if not due:
            return None
        due.sort(reverse=True)
        chunk = [due[0][1]]
        size = 1 + (1 + PID_LEN[chunk[0]])
        for _r, p in due[1:]:
            n = 1 + PID_LEN[p]
            if size + n <= 7 and len(chunk) < 3:
                chunk.append(p)
                size += n
        return chunk

    def poll_loop(self):
        last = {}
        bad = 0
        t_volt, t_stat = 0.0, time.time()
        self.n_stat = self.ms_stat = self.pid_stat = 0
        data = {}
        while True:
            if self.stop_ev.is_set():
                raise Stopped()
            self.process_cmds()
            now = time.time()
            want = [KEY_TO_PID[k] for k in self.need_keys if k in KEY_TO_PID and KEY_TO_PID[k] in self.supported]
            want.sort(key=lambda p: POLL_ORDER.index(p) if p in POLL_ORDER else 99)
            chunk = self.pick_chunk(now, want, last)
            got_any = False
            if chunk:
                got = self.request_chunk(chunk)
                t_done = time.time()
                for p in chunk:
                    last[p] = t_done
                for p, d in got.items():
                    if p in PID_DEC:
                        key, n, fn = PID_DEC[p]
                        if len(d) >= n:
                            data[key] = fn(d)
                            got_any = True
                bad = 0 if got else bad + 1
            else:
                time.sleep(0.02)
            if time.time() - t_volt > 2.0:
                t_volt = time.time()
                m = re.search(r"([\d.]+)", " ".join(self.elm.cmd("ATRV", 1.0)) or "")
                if m:
                    data["battery"] = float(m.group(1))
                    got_any = True
            if got_any:
                self.emit("data", dict(data))
            if bad >= 3:
                bad = 0
                self.recover()
                last.clear()
            if time.time() - t_stat > 2.0:
                dt = time.time() - t_stat
                if self.n_stat:
                    self.emit("stats", {"req_s": round(self.n_stat / dt, 1), "ms": round(self.ms_stat / self.n_stat),
                                        "fail": self.stats["fail"], "reconnects": self.stats["reconnects"],
                                        "recover": self.stats.get("recover", 0),
                                        "group": round(self.pid_stat / float(self.n_stat), 1),
                                        "want": len(want)})
                t_stat, self.n_stat, self.ms_stat, self.pid_stat = time.time(), 0, 0.0, 0

    # ---- parancsok
    def process_cmds(self):
        while True:
            try:
                name, args = self.cmds.get_nowait()
            except queue.Empty:
                return
            if name == "dtc":
                self.read_dtcs()
            elif name == "need":
                self.need_keys = set(args[0]) if args else set()
            elif name == "calid":
                self.read_calid()
            elif name == "kwp_info":
                self.kwp_info()
            elif name == "lab_start":
                self.lab(args[0] if args else KWP_IDS)
            elif name == "lab_phase":
                self.lab_phase = args[0] if args else ""
            elif name == "lab_stop":
                self.lab_stop = True

    def kwp_wait(self):
        while True:
            left = KWP_QUIET - (time.time() - self.last_obd)
            if left <= 0:
                return
            self.emit("state", {"s": "kwp_wait", "left": left})
            self.pause(min(0.2, left))

    def kwp_info(self):
        elm = self.elm
        res = {}
        self.kwp_wait()
        try:
            elm.ensure_header("7E0")
            elm.set_timeout(0x19)
            for lid in KWP_INFO_IDS:
                st, val, _x = read_with_pending(elm, "21%02X" % lid, 0x21, [lid])
                if st == "ok":
                    res["%02X" % lid] = val
        finally:
            try:
                elm.ensure_header(None, force=True)
                elm.set_timeout(0x32, force=True)
            except Exception:  # noqa: BLE001
                pass
        self.emit("kwp", {k: bytes(b for b in v if 32 <= b < 127).decode("ascii", "ignore") or
                          " ".join("%02X" % b for b in v) for k, v in res.items()})
        self.emit("state", {"s": "running"})

    def lab(self, ids):
        elm = self.elm
        self.lab_stop = False
        d = pathlib.Path(self.cfg["out"])
        d.mkdir(parents=True, exist_ok=True)
        path = d / ("kwp_lab_%s.csv" % datetime.datetime.now().strftime("%Y%m%d_%H%M%S"))
        self.emit("lab_file", path.name)
        self.kwp_wait()
        t0 = time.time()
        try:
            with open(path, "w", newline="", encoding="utf-8") as fh:
                w = csv.writer(fh)
                w.writerow(["t_s", "phase", "id", "status", "hex"])
                elm.ensure_header("7E0")
                elm.set_timeout(0x19)
                self.emit("state", {"s": "lab"})
                while not self.lab_stop:
                    for lid in ids:
                        self.process_cmds_lab()
                        if self.lab_stop:
                            break
                        st, val, extras = read_with_pending(elm, "21%02X" % lid, 0x21, [lid])
                        hx = " ".join("%02X" % b for b in val) if st == "ok" else ""
                        w.writerow([round(time.time() - t0, 2), self.lab_phase, "%02X" % lid, st, hx])
                        fh.flush()
                        self.emit("lab", {"id": lid, "hex": hx, "status": st, "t": time.time() - t0,
                                          "nrc": val if st == "nrc" else None})
        finally:
            try:
                elm.ensure_header(None, force=True)
                elm.set_timeout(0x32, force=True)
            except Exception:  # noqa: BLE001
                pass
            self.last_obd = 0.0
        self.emit("state", {"s": "running"})

    def process_cmds_lab(self):
        while True:
            try:
                name, args = self.cmds.get_nowait()
            except queue.Empty:
                return
            if name == "lab_phase":
                self.lab_phase = args[0] if args else ""
            elif name == "lab_stop":
                self.lab_stop = True
        if self.stop_ev.is_set():
            raise Stopped()


# =========================================================================== CHANNELS & UNITS
UNITS = {
    "p": [("bar", lambda v: v / 100.0, 2), ("kPa", lambda v: v, 0), ("psi", lambda v: v * 0.1450377, 1)],
    "ph": [("bar", lambda v: v / 100.0, 0), ("MPa", lambda v: v / 1000.0, 1), ("psi", lambda v: v * 0.1450377, 0)],
    "t": [("°C", lambda v: v, 0), ("°F", lambda v: v * 1.8 + 32.0, 0)],
    "v": [("km/h", lambda v: v, 0), ("mph", lambda v: v * 0.621371, 0)],
    "pw": [("kW", lambda v: v, 0), ("PS", lambda v: v * 1.359622, 0), ("hp", lambda v: v * 1.341022, 0)],
    "tq": [("Nm", lambda v: v, 0), ("lb-ft", lambda v: v * 0.7375621, 0)],
}
DEFAULT_UNITS = {"p": 0, "ph": 0, "t": 0, "v": 0, "pw": 1, "tq": 0}

# id: (qty, plain_unit, lo, hi, decimals, kind, warn, origin, source)
CH = collections.OrderedDict([
    ("boost", ("p", "", -100, 150, 2, "C", None, 0.0, None)),
    ("rpm", ("", "rpm", 0, 5000, 0, "M", 4600, None, "rpm")),
    ("power", ("pw", "", 0, 110, 0, "C", None, None, None)),
    ("torque", ("tq", "", 0, 300, 0, "C", None, None, None)),
    ("speed", ("v", "", 0, 240, 0, "M", None, None, "speed")),
    ("map", ("p", "", 0, 250, 2, "M", None, None, "map")),
    ("maf", ("", "g/s", 0, 80, 1, "M", None, None, "maf")),
    ("load", ("", "%", 0, 100, 0, "M", None, None, "load")),
    ("rail", ("ph", "", 0, 180000, 0, "M", None, None, "rail")),
    ("fuel_lh", ("", "l/h", 0, 30, 1, "C", None, None, None)),
    ("cons", ("", "l/100km", 0, 30, 1, "C", None, None, None)),
    ("cons_avg", ("", "l/100km", 0, 15, 1, "C", None, None, None)),
    ("coolant", ("t", "", 40, 130, 0, "M", 105, None, "coolant")),
    ("iat", ("t", "", -20, 80, 0, "M", None, None, "iat")),
    ("battery", ("", "V", 8, 16, 1, "M", None, None, None)),
    ("ve", ("", "%", 0, 120, 0, "C", None, None, None)),
    ("mg", ("", "mg", 0, 900, 0, "C", None, None, None)),
    ("lambda", ("", "λ", 0, 10, 1, "C", None, None, None)),
    ("throttle", ("", "%", 0, 100, 0, "M", None, None, "throttle")),
    ("ratio", ("", "rpm/kmh", 0, 120, 0, "C", None, None, None)),
    ("accel", ("", "g", -1, 1, 2, "C", None, 0.0, None)),
    ("oil", ("t", "", 40, 150, 0, "M", 130, None, "oil")),
    ("pedal", ("", "%", 0, 100, 0, "M", None, None, "pedal")),
    ("fuel_rate", ("", "l/h", 0, 30, 1, "M", None, None, "fuel_rate")),
    ("ambient", ("t", "", -30, 50, 0, "M", None, None, "ambient")),
    ("fuel_level", ("", "%", 0, 100, 0, "M", None, None, "fuel_level")),
])
ESTIMATED = {"power", "torque", "fuel_lh", "cons", "cons_avg", "lambda"}
ALWAYS = {"boost", "power", "torque", "fuel_lh", "cons", "cons_avg", "battery", "ve", "mg", "lambda", "ratio",
          "accel"}
KEY_BY_CH = {k: (v[8] or k) for k, v in CH.items()}
DEFAULT_PAGES = [["boost", "rpm", "power"], ["coolant", "load", "torque"], ["maf", "map", "ve"],
                 ["rail", "fuel_lh", "cons"], ["speed", "rpm", "battery"], ["iat", "throttle", "mg"]]
DEFAULT_RIBBON = ["coolant", "iat", "battery", "load", "cons_avg"]
ACCENTS = [("#38bdf8", "Cyan"), ("#34d399", "Green"), ("#fbbf24", "Amber"), ("#f87171", "Red"),
           ("#e5e7eb", "White")]
TORQUE_CURVE = [(600, 70), (800, 105), (1000, 135), (1250, 175), (1500, 210), (1800, 235), (2000, 240),
                (2500, 240), (3000, 228), (3500, 205), (4000, 180), (4400, 160), (4800, 135), (5200, 100),
                (6000, 60)]


def ch_name(ch):
    return T(ch)


def unit_of(ch, units):
    qty, plain, lo, hi, dec = CH[ch][0], CH[ch][1], CH[ch][2], CH[ch][3], CH[ch][4]
    if qty in UNITS:
        idx = min(units.get(qty, DEFAULT_UNITS[qty]), len(UNITS[qty]) - 1)
        label, fn, d = UNITS[qty][idx]
        return label, fn, d
    return plain, (lambda v: v), dec


def fmt_val(ch, v, units):
    if v is None:
        return "--", unit_of(ch, units)[0]
    label, fn, dec = unit_of(ch, units)
    x = fn(v)
    if round(x, dec) == 0:
        x = 0.0
    return ("%.*f" % (dec, x)), label


def disp_range(ch, units):
    label, fn, dec = unit_of(ch, units)
    lo, hi = CH[ch][2], CH[ch][3]
    return fn(lo), fn(hi), dec, label


def nice_step(span, n=7):
    raw = span / float(n)
    mag = 10 ** math.floor(math.log10(raw))
    for m in (1, 2, 2.5, 5, 10):
        if raw <= m * mag:
            return m * mag
    return 10 * mag


def interp(points, x):
    if x <= points[0][0]:
        return points[0][1]
    for (x0, y0), (x1, y1) in zip(points, points[1:]):
        if x <= x1:
            return y0 + (y1 - y0) * (x - x0) / float(x1 - x0)
    return points[-1][1]


# =========================================================================== TELEMETRY
MAX_AGE = {"rpm": 1.4, "map": 1.4, "maf": 1.8, "speed": 1.8, "load": 1.8, "rail": 2.0, "throttle": 3.5,
           "coolant": 12, "iat": 12, "battery": 6, "oil": 12, "pedal": 1.8, "fuel_rate": 2.5, "baro_pid": 120,
           "ambient": 120, "fuel_level": 120, "torque_pct": 1.8, "torque_ref": 120}


class Telemetry:
    def __init__(self, settings):
        self.s = settings
        self.raw, self.stamp = {}, {}
        self.vals = {}
        self.minmax = {}
        self.hist = {ch: collections.deque(maxlen=4000) for ch in CH}
        self.spd_hist = collections.deque(maxlen=40)
        self.baro = float(settings.get("baro", 101.3))
        self.baro_src = "default"
        self.fuel_gs = 0.0
        self.t_last = None
        self.t_last_feed = 0.0
        self.supported_keys = set()
        self.reset_trip()
        self.reset_peaks()
        self.reset_timers()

    # ---- nullázók
    def reset_trip(self):
        self.trip = {"time": 0.0, "dist": 0.0, "fuel": 0.0, "vmax": 0.0, "moving": 0.0}

    def reset_peaks(self):
        self.peaks = {}

    def reset_timers(self):
        self.timers = {"s0": "idle", "t0": 0.0, "last0": None, "best0": None,
                       "s1": "idle", "t1": 0.0, "last1": None, "best1": None, "prev": None}

    def reset_minmax(self):
        self.minmax = {}

    # ---- bemenet
    def feed(self, d, now):
        self.t_last_feed = now
        for k, v in d.items():
            if v is None:
                continue
            lo, hi = PLAUS.get(k, (-1e9, 1e9))
            if lo <= v <= hi:
                self.raw[k] = v
                self.stamp[k] = now
        self.supported_keys |= set(d.keys())
        self.derive(now)

    def refresh(self, now):
        """Adat nélkül is újraszámol: az elévült értékek eltűnnek (nem marad kifagyott szám)."""
        self.derive(now, record=False)

    def fresh(self, now):
        return {k: v for k, v in self.raw.items() if now - self.stamp.get(k, 0) <= MAX_AGE.get(k, 5)}

    # ---- számolás
    def derive(self, now, record=True):
        s = self.s
        r = self.fresh(now)
        v = {}
        rpm, mp, maf, load, spd, iat = (r.get(k) for k in ("rpm", "map", "maf", "load", "speed", "iat"))
        for k in ("rpm", "map", "maf", "load", "speed", "iat", "rail", "coolant", "throttle", "battery", "oil",
                  "pedal", "fuel_rate", "ambient", "fuel_level"):
            v[k] = r.get(k)
        # külső légnyomás
        if r.get("baro_pid"):
            self.baro, self.baro_src = r["baro_pid"], "pid"
        elif s.get("baro_mode", "auto") == "auto" and rpm is not None and rpm < 50 and mp and 80 <= mp <= 110:
            self.baro, self.baro_src = float(mp), "keyon"
        elif s.get("baro_mode") == "fixed":
            self.baro, self.baro_src = 101.3, "fixed"
        v["boost"] = (mp - self.baro) if mp is not None else None
        disp = float(s.get("disp", 1.686))
        cyl = int(s.get("cyl", 4))
        running = rpm is not None and rpm > 300
        # nyomaték, teljesítmény
        torque = power = None
        if running and (load is not None or r.get("torque_pct") is not None):
            if r.get("torque_pct") is not None and r.get("torque_ref"):
                torque = max(0.0, r["torque_pct"] / 100.0 * r["torque_ref"])
            else:
                scale = float(s.get("maxtq", 240)) / 240.0
                torque = max(0.0, min(load, 100.0) / 100.0 * interp(TORQUE_CURVE, rpm) * scale)
            power = torque * rpm * 2 * math.pi / 60.0 / 1000.0
        elif rpm is not None:
            torque = power = 0.0
        v["torque"], v["power"] = torque, power
        # levegő
        v["ve"] = v["mg"] = None
        if running and maf is not None:
            v["mg"] = maf * 1000.0 / (rpm * cyl / 120.0)
            if mp is not None and iat is not None:
                rho = mp * 1000.0 / (287.05 * (iat + 273.15))
                th = disp * rpm / 120.0 * rho
                v["ve"] = maf / th * 100.0 if th > 0 else None
        # üzemanyag
        fuel_gs = None
        if r.get("fuel_rate") is not None:
            fuel_gs = r["fuel_rate"] * float(s.get("density", 0.835)) / 3.6
        elif rpm is not None and load is not None:
            if running:
                qmax = float(s.get("qmax", 45.0))
                fuel_gs = (load / 100.0 * qmax * cyl * rpm / 120.0 / 1000.0) * float(s.get("cal", 1.0))
            else:
                fuel_gs = 0.0
        self.fuel_gs = fuel_gs or 0.0
        dens = float(s.get("density", 0.835))
        v["fuel_lh"] = fuel_gs * 3.6 / dens if fuel_gs is not None else None
        v["cons"] = None
        if v["fuel_lh"] is not None and spd is not None and spd > 3:
            v["cons"] = min(99.9, v["fuel_lh"] / spd * 100.0)
        v["lambda"] = None
        if fuel_gs and fuel_gs > 0.02 and maf is not None:
            v["lambda"] = maf / fuel_gs / 14.5
        v["ratio"] = (rpm / spd) if (rpm is not None and spd is not None and spd >= 5 and rpm > 300) else None
        # gyorsulás (g)
        v["accel"] = None
        if spd is not None and not record:
            v["accel"] = self.vals.get("accel")
        elif spd is not None:
            self.spd_hist.append((now, spd))
            old = [x for x in self.spd_hist if now - x[0] >= 0.8]
            if old:
                t0, s0 = old[-1]
                if now - t0 > 0.1:
                    v["accel"] = max(-1.5, min(1.5, (spd - s0) / 3.6 / (now - t0) / 9.81))
        # átlagfogyasztás és út
        tr = self.trip
        if record:
            dt = 0.0 if self.t_last is None else min(1.0, max(0.0, now - self.t_last))
            self.t_last = now
            tr["time"] += dt
            if spd is not None:
                tr["dist"] += spd * dt / 3600.0
                tr["vmax"] = max(tr["vmax"], spd)
                if spd > 2:
                    tr["moving"] += dt
            tr["fuel"] += (v["fuel_lh"] or 0.0) * dt / 3600.0
        v["cons_avg"] = (tr["fuel"] / tr["dist"] * 100.0) if tr["dist"] > 0.3 else None
        if record:
            self.update_timers(spd, now)
        self.vals = v
        if not record:
            return
        for ch, x in v.items():
            if x is None or ch not in CH:
                continue
            mm = self.minmax.setdefault(ch, [x, x])
            mm[0], mm[1] = min(mm[0], x), max(mm[1], x)
            self.hist[ch].append((now, x))
        for ch in ("boost", "power", "torque", "rail", "rpm", "speed"):
            if v.get(ch) is not None:
                self.peaks[ch] = max(self.peaks.get(ch, v[ch]), v[ch])

    def update_timers(self, spd, now):
        t = self.timers
        if spd is None:
            return
        prev = t["prev"]
        # 0-100
        if t["s0"] in ("idle", "done") and spd <= 1:
            t["s0"] = "armed"
        elif t["s0"] == "armed" and spd >= 2:
            t["s0"], t["t0"] = "run", (prev[0] if prev else now)
        elif t["s0"] == "run":
            if spd >= 100:
                tc = now
                if prev and spd > prev[1]:
                    tc = prev[0] + (100 - prev[1]) / (spd - prev[1]) * (now - prev[0])
                t["last0"] = tc - t["t0"]
                t["best0"] = t["last0"] if t["best0"] is None else min(t["best0"], t["last0"])
                t["s0"] = "done"
            elif spd <= 1:
                t["s0"] = "armed"
        # 60-100
        if t["s1"] in ("idle", "done") and spd < 58:
            t["s1"] = "armed"
        elif t["s1"] == "armed" and spd >= 60:
            tc = now
            if prev and spd > prev[1] and prev[1] < 60:
                tc = prev[0] + (60 - prev[1]) / (spd - prev[1]) * (now - prev[0])
            t["s1"], t["t1"] = "run", tc
        elif t["s1"] == "run":
            if spd >= 100:
                tc = now
                if prev and spd > prev[1]:
                    tc = prev[0] + (100 - prev[1]) / (spd - prev[1]) * (now - prev[0])
                t["last1"] = tc - t["t1"]
                t["best1"] = t["last1"] if t["best1"] is None else min(t["best1"], t["last1"])
                t["s1"] = "done"
            elif spd < 58:
                t["s1"] = "armed"
        t["prev"] = (now, spd)

    def available(self, ch):
        key = CH[ch][8]
        if ch in ALWAYS or key is None:
            return True
        if ch in ("rpm", "speed", "map", "maf", "load", "rail", "coolant", "iat", "throttle"):
            return True
        return key in self.supported_keys

    def avail_list(self):
        return [ch for ch in CH if self.available(ch)]


# =========================================================================== GFX LAYER
BLACK, PANEL, LINE, DIM, TXT = "#000000", "#0d1013", "#2a3038", "#7d8794", "#f2f5f8"
OKC, WARNC, BADC = "#34d399", "#fbbf24", "#f87171"
FONT = "Segoe UI"
FONT_NUM = "Segoe UI Semilight"
W, H = 1280, 720
GAUGE_CY, GAUGE_R = 374, 138


class Gfx:
    """Logikai 1280x720 koordináták -> vászon pixelek."""

    def __init__(self, canvas):
        self.c = canvas
        self.s, self.ox, self.oy = 1.0, 0.0, 0.0
        self.tag = "dyn"
        self.muted = False

    def size(self, w, h):
        self.s = max(0.2, min(w / float(W), h / float(H)))
        self.ox, self.oy = (w - W * self.s) / 2.0, (h - H * self.s) / 2.0

    def to_logical(self, x, y):
        return (x - self.ox) / self.s, (y - self.oy) / self.s

    def _p(self, pts):
        out = []
        for i in range(0, len(pts), 2):
            out += [self.ox + pts[i] * self.s, self.oy + pts[i + 1] * self.s]
        return out

    def line(self, pts, color, width=1, cap="round"):
        if self.muted:
            return
        self.c.create_line(*self._p(pts), fill=color, width=max(1.0, width * self.s), capstyle=cap,
                           joinstyle="round", tags=self.tag)

    def rect(self, x0, y0, x1, y1, fill="", outline="", width=1):
        if self.muted:
            return
        p = self._p([x0, y0, x1, y1])
        self.c.create_rectangle(*p, fill=fill, outline=outline, width=max(1.0, width * self.s) if outline else 0,
                                tags=self.tag)

    def rrect(self, x0, y0, x1, y1, r, fill="", outline="", width=1):
        if self.muted:
            return
        pts = [x0 + r, y0, x1 - r, y0, x1, y0, x1, y0 + r, x1, y1 - r, x1, y1, x1 - r, y1, x0 + r, y1, x0, y1,
               x0, y1 - r, x0, y0 + r, x0, y0]
        self.c.create_polygon(*self._p(pts), smooth=True, fill=fill, outline=outline,
                              width=max(1.0, width * self.s) if outline else 0, tags=self.tag)

    def oval(self, cx, cy, r, fill="", outline="", width=1):
        if self.muted:
            return
        p = self._p([cx - r, cy - r, cx + r, cy + r])
        self.c.create_oval(*p, fill=fill, outline=outline, width=max(1.0, width * self.s) if outline else 0,
                           tags=self.tag)

    def arc(self, cx, cy, r, start, extent, color, width):
        if self.muted or abs(extent) < 0.05:
            return
        p = self._p([cx - r, cy - r, cx + r, cy + r])
        self.c.create_arc(*p, start=start, extent=extent, style="arc", outline=color,
                          width=max(1.0, width * self.s), tags=self.tag)

    def poly(self, pts, fill):
        if self.muted:
            return
        self.c.create_polygon(*self._p(pts), fill=fill, outline="", tags=self.tag)

    def text(self, x, y, text, size, color=TXT, anchor="center", bold=False, num=False):
        if self.muted:
            return
        fam = FONT_NUM if (num and not bold) else FONT
        px = -max(7, int(round(size * self.s)))
        font = (fam, px, "bold") if bold else (fam, px)
        self.c.create_text(self.ox + x * self.s, self.oy + y * self.s, text=text, fill=color, anchor=anchor,
                           font=font, tags=self.tag)


# =========================================================================== SETTINGS FILE
SETTINGS_FILE = pathlib.Path.home() / ".elm_dash.json"


def default_settings():
    return {"lang": "hu", "mode": "serial", "port": "", "wifi": "192.168.0.10:35000", "baud": "Auto",
            "units": dict(DEFAULT_UNITS), "pages": [list(p) for p in DEFAULT_PAGES], "ribbon": list(DEFAULT_RIBBON),
            "accent": 0, "disp": 1.686, "cyl": 4, "maxtq": 240.0, "qmax": 45.0, "cal": 1.0, "density": 0.835,
            "baro_mode": "auto", "baro": 101.3, "rawlog": True, "bg_trip": False,
            "out": str(pathlib.Path.home() / "elm_dash_logs"), "page": 0}


def load_settings():
    s = default_settings()
    try:
        d = json.loads(SETTINGS_FILE.read_text(encoding="utf-8"))
        for k, v in d.items():
            if k == "units" and isinstance(v, dict):
                s["units"].update(v)
            else:
                s[k] = v
    except Exception:  # noqa: BLE001
        pass
    # érvénytelen csatornák kiszűrése
    s["pages"] = [[c if c in CH else "rpm" for c in (p + ["rpm"] * 3)[:3]] for p in s["pages"]] or \
                 [list(p) for p in DEFAULT_PAGES]
    s["ribbon"] = [c if c in CH else "coolant" for c in (s["ribbon"] + DEFAULT_RIBBON)[:5]]
    return s


def save_settings(s):
    try:
        SETTINGS_FILE.write_text(json.dumps(s, indent=1), encoding="utf-8")
    except Exception:  # noqa: BLE001
        pass


# =========================================================================== RECORDER
class Recorder:
    def __init__(self):
        self.fh = None
        self.w = None
        self.rows = 0
        self.path = None
        self.t0 = 0.0
        self.last = 0.0

    @property
    def active(self):
        return self.fh is not None

    def start(self, folder):
        d = pathlib.Path(folder)
        d.mkdir(parents=True, exist_ok=True)
        self.path = d / ("dash_%s.csv" % datetime.datetime.now().strftime("%Y%m%d_%H%M%S"))
        self.fh = open(self.path, "w", newline="", encoding="utf-8")
        self.w = csv.writer(self.fh)
        heads = []
        for ch in CH:
            qty = CH[ch][0]
            base = {"p": "kPa", "ph": "kPa", "t": "C", "v": "kmh", "pw": "kW", "tq": "Nm"}.get(qty, CH[ch][1])
            heads.append("%s_%s" % (ch, re.sub(r"[^A-Za-z0-9]+", "", base) or "x"))
        self.w.writerow(["time", "t_s"] + heads)
        self.rows, self.t0, self.last = 0, time.time(), 0.0

    def add(self, vals, rate_hz):
        now = time.time()
        if not self.fh or now - self.last < 1.0 / max(1, rate_hz):
            return
        self.last = now
        row = [datetime.datetime.now().isoformat(timespec="milliseconds"), round(now - self.t0, 3)]
        for ch in CH:
            x = vals.get(ch)
            row.append("" if x is None else round(x, 4))
        self.w.writerow(row)
        self.rows += 1
        if self.rows % 20 == 0:
            self.fh.flush()

    def stop(self):
        if self.fh:
            self.fh.close()
        self.fh = self.w = None


# =========================================================================== APP
NAV = [("dash", "nav_dash"), ("data", "nav_data"), ("graph", "nav_graph"), ("trip", "nav_trip"),
       ("diag", "nav_diag"), ("log", "nav_log"), ("lab", "nav_lab"), ("set", "nav_set")]
LAB_PLAN = [("lab_hold_idle", None, 15), ("lab_hold", 1500, 20), ("lab_hold", 2000, 20),
            ("lab_hold", 2500, 20), ("lab_hold_idle", None, 15)]


class Dash:
    """A teljes alkalmazás logikája és rajzolása. A vászon bármilyen create_* API-t támogató objektum lehet."""

    def __init__(self, canvas, root=None):
        global LANG
        self.root = root
        self.settings = load_settings()
        LANG = self.settings.get("lang", "hu")
        self.c = canvas
        self.g = Gfx(canvas)
        self.tel = Telemetry(self.settings)
        self.q = queue.Queue()
        self.worker = None
        self.screen = "dash"
        self.page = min(self.settings.get("page", 0), len(self.settings["pages"]) - 1)
        self.hits = []
        self.static_key = None
        self.disp = {}
        self.t_frame = time.time()
        self.conn = {"s": "disconnected", "msg": "", "left": 0}
        self.adapter, self.ecu, self.dtc, self.kwp, self.stats = {}, {}, None, {}, {}
        self.lab = {"rows": {}, "running": False, "phase_i": 0, "phase_t0": 0.0, "file": "", "n": 0}
        self.rec = Recorder()
        self.log_rate = 5
        self.graph = {"slots": ["rpm", "boost", "rail"], "win": 60, "pause": False, "frozen": None}
        self.ports = []
        self.sent_need = None
        self.msg = ""
        self.msg_t = 0.0
        self.refresh_ports()
        self.fullscreen = False

    # ---------------------------------------------------------------- helpers
    @property
    def accent(self):
        return ACCENTS[self.settings.get("accent", 0) % len(ACCENTS)][0]

    @property
    def units(self):
        return self.settings["units"]

    def refresh_ports(self):
        ports = []
        if serial is not None:
            try:
                ports = ["%s - %s" % (p.device, p.description) for p in serial.tools.list_ports.comports()]
            except Exception:  # noqa: BLE001
                ports = []
        self.ports = ports
        cur = self.settings.get("port", "")
        if ports and not any(p.split(" - ")[0] == cur.split(" - ")[0] for p in ports):
            self.settings["port"] = ports[0]

    def toast(self, text):
        self.msg, self.msg_t = text, time.time()

    def needed_keys(self):
        """Csak azokat a nyers adatokat kérjük az ECU-tól, amik a mostani képernyőn látszanak (és a függőségeik)."""
        chs = set()
        scr = self.screen
        if scr == "dash":
            chs |= set(self.settings["pages"][self.page]) | set(self.settings["ribbon"])
        elif scr == "data":
            chs |= set(self.tel.avail_list())
        elif scr == "graph":
            chs |= set(self.graph["slots"])
        elif scr == "trip":
            chs |= {"speed", "rpm", "load", "boost", "power", "torque", "rail", "cons_avg"}
        if self.rec.active:                       # felvétel közben minden csatorna kell
            chs |= set(self.tel.avail_list())
        if self.settings.get("bg_trip"):          # háttér útszámláló: sebesség + terhelés + fordulat
            chs |= {"speed", "rpm", "load"}
        keys = set()
        for ch in chs:
            if ch not in CH:
                continue
            deps = DEPS.get(ch)
            keys |= set(deps) if deps is not None else {CH[ch][8] or ch}
        return frozenset(k for k in keys if k in KEY_TO_PID)

    def sync_need(self):
        keys = self.needed_keys()
        if self.worker and keys != self.sent_need:
            self.worker.post("need", keys)
            self.sent_need = keys

    def wrap(self, x, y, text, size, color, chars, line_h, max_lines=4):
        for i, ln in enumerate(textwrap.wrap(text, chars)[:max_lines]):
            self.g.text(x, y + i * line_h, ln, size, color, "w")

    def save(self):
        self.settings["page"] = self.page
        self.settings["lang"] = LANG
        save_settings(self.settings)

    # ---------------------------------------------------------------- worker control
    def connect(self):
        self.disconnect()
        self.save()
        cfg = {"mode": self.settings["mode"], "wifi": self.settings["wifi"],
               "port": self.settings["port"].split(" - ")[0].strip(), "baud": self.settings["baud"],
               "out": self.settings["out"], "rawlog": self.settings["rawlog"]}
        self.worker = ObdWorker(cfg, lambda k, p: self.q.put((k, p)))
        self.sent_need = None
        self.worker.start()
        self.sync_need()

    def disconnect(self):
        if self.worker:
            self.worker.stop()
            self.worker = None
        self.conn = {"s": "disconnected", "msg": "", "left": 0}

    def drain(self):
        now = time.time()
        try:
            while True:
                kind, p = self.q.get_nowait()
                self.handle(kind, p, now)
        except queue.Empty:
            pass

    def handle(self, kind, p, now):
        if kind == "data":
            self.tel.feed(p, now)
            if self.rec.active:
                self.rec.add(self.tel.vals, self.log_rate)
        elif kind == "state":
            self.conn = dict(p)
        elif kind == "adapter":
            self.adapter.update(p)
        elif kind == "ecu":
            self.ecu.update(p)
            if p.get("supported"):
                self.tel.supported_keys |= {PID_DEC[x][0] for x in p["supported"] if x in PID_DEC}
        elif kind == "dtc":
            self.dtc = p
        elif kind == "kwp":
            self.kwp = p
        elif kind == "stats":
            self.stats = p
        elif kind == "lab_file":
            self.lab["file"] = p
        elif kind == "lab":
            row = self.lab["rows"].setdefault(p["id"], {"hex": "", "prev": "", "chg": 0, "status": "", "nrc": None})
            if p["status"] == "ok":
                if row["hex"] and row["hex"] != p["hex"]:
                    row["chg"] += 1
                    row["prev"] = row["hex"]
                row["hex"] = p["hex"]
            row["status"], row["nrc"] = p["status"], p["nrc"]
            self.lab["n"] += 1
        elif kind == "log":
            self.toast(str(p).strip().splitlines()[-1][:120] if str(p).strip() else "")

    # ---------------------------------------------------------------- input
    def on_click(self, ex, ey):
        x, y = self.g.to_logical(ex, ey)
        for x0, y0, x1, y1, cb in reversed(self.hits):
            if x0 <= x <= x1 and y0 <= y <= y1:
                cb(x, y)
                return

    def on_key(self, key):
        if self.screen == "dash":
            if key == "Left":
                self.change_page(-1)
            elif key == "Right":
                self.change_page(1)

    def change_page(self, d):
        n = len(self.settings["pages"])
        self.page = (self.page + d) % n
        self.save()

    def swap(self, slot, d):
        avail = self.tel.avail_list()
        cur = self.settings["pages"][self.page][slot]
        if cur not in avail:
            avail = avail + [cur]
        i = avail.index(cur)
        self.settings["pages"][self.page][slot] = avail[(i + d) % len(avail)]
        self.disp.pop("slot%d" % slot, None)
        self.save()

    def goto(self, screen):
        self.screen = screen
        if screen == "set":
            self.refresh_ports()

    # ---------------------------------------------------------------- drawing primitives
    def hit(self, x0, y0, x1, y1, cb):
        self.hits.append((x0, y0, x1, y1, cb))

    def button(self, x0, y0, x1, y1, label, cb, active=False, size=20, color=None):
        g = self.g
        g.rrect(x0, y0, x1, y1, 10, fill="#161b21" if not active else "#1d2a36",
                outline=self.accent if active else LINE, width=2 if active else 1)
        g.text((x0 + x1) / 2.0, (y0 + y1) / 2.0, label, size, color or (TXT if active else "#c3ccd6"), bold=active)
        self.hit(x0, y0, x1, y1, lambda x, y: cb())

    def frame_chrome(self, title):
        g = self.g
        g.rect(0, 0, W, H, fill=BLACK)
        g.rect(0, 0, W, 48, fill=PANEL)
        g.line([0, 48, W, 48], LINE, 1)
        g.rect(0, 664, W, H, fill=PANEL)
        g.line([0, 664, W, 664], LINE, 1)
        bw = W / float(len(NAV))
        for i, (key, lk) in enumerate(NAV):
            x0 = i * bw
            act = self.screen == key
            g.text(x0 + bw / 2.0, 692, T(lk), 19, TXT if act else DIM, bold=act)
            if act:
                g.line([x0 + 30, 664, x0 + bw - 30, 664], self.accent, 4, "butt")
            self.hit(x0, 664, x0 + bw, H, (lambda k: (lambda x, y: self.goto(k)))(key))
        if title:
            g.text(W / 2.0, 92, title, 30, TXT)

    def status_bar(self):
        g = self.g
        s = self.conn.get("s", "disconnected")
        col = {"running": OKC, "lab": WARNC, "kwp_wait": WARNC, "waiting_ecu": WARNC, "connecting": WARNC,
               "recovering": WARNC}.get(s, BADC)
        g.oval(26, 24, 7, fill=col)
        txt = T("st_" + s, left=self.conn.get("left", 0)) if ("st_" + s) in STR["hu"] else s
        if s == "error" and self.conn.get("msg"):
            txt = "%s: %s" % (T("st_error"), self.conn["msg"][:70])
        g.text(44, 24, txt, 18, TXT if s == "running" else "#d0d7e0", "w")
        if s == "running" and self.stats:
            proto = self.adapter.get("protocol", "")
            short = "CAN 11/500" if "11/500" in proto else (proto[-16:] or "OBD")
            g.text(190, 24, "%s · %.1f req/s" % (short, self.stats.get("req_s", 0)), 15, DIM, "w")
        g.text(W / 2.0 + 90, 24, time.strftime("%H:%M"), 22, TXT, bold=True)
        right = []
        v = self.tel.vals
        if v.get("battery") is not None:
            right.append("%.1f V" % v["battery"])
        if v.get("coolant") is not None:
            right.append("%s %s" % fmt_val("coolant", v["coolant"], self.units))
        g.text(W - 20, 24, "   ".join(right), 19, "#d0d7e0", "e")
        if self.msg and time.time() - self.msg_t < 6:
            g.text(W / 2.0, 646, self.msg, 16, WARNC)

    # ---------------------------------------------------------------- dash screen
    def gauge_static(self, cx, cy, R, ch, slot):
        g, k = self.g, R / 150.0
        lo_d, hi_d, dec, ulabel = disp_range(ch, self.units)
        spec = CH[ch]
        g.oval(cx, cy, R, outline="#2a3038", width=3)
        g.oval(cx, cy, R - 18, outline="#14181d", width=1)
        g.arc(cx, cy, R - 10, 225 - 270, 270, "#1b2128", 10 * k)  # háttérív (225 -> -45)
        step = nice_step(hi_d - lo_d, 6)
        v = math.ceil(lo_d / step - 1e-9) * step
        n = 0
        while v <= hi_d + step * 1e-6 and n < 40:
            f = (v - lo_d) / (hi_d - lo_d)
            self.tick(cx, cy, R, f, 26 * k, 3.2 * k, "#9aa5b1")
            lab = ("%.0f" % v) if step >= 1 else ("%.*f" % (1 if step >= 0.1 else 2, v))
            if lo_d < 0 or step < 1 or abs(v) < 1000:
                tl = lab
            else:
                tl = "%.1f" % (v / 1000.0) if step < 1000 else "%.0f" % (v / 1000.0)
            a = math.radians(225 - 270 * f)
            g.text(cx + (R - 50 * k) * math.cos(a), cy - (R - 50 * k) * math.sin(a), tl, 14 * k, "#8a95a2")
            for m in range(1, 5):
                fm = f + (step / 5.0 * m) / (hi_d - lo_d)
                if fm <= 1.0 + 1e-9:
                    self.tick(cx, cy, R, fm, 15 * k, 1.5 * k, "#4b5561")
            v += step
            n += 1
        if spec[6] is not None:
            fw = (spec[6] - spec[2]) / float(spec[3] - spec[2])
            g.arc(cx, cy, R - 4, 225 - 270, 0.0001, BADC, 1)
            g.arc(cx, cy, R - 4, -45, 270 * (1 - fw), BADC, 4 * k)
        g.text(cx, cy + 0.32 * R, ulabel, 20 * k, DIM)
        g.text(cx, cy + R + 24, ch_name(ch), 20, "#c3ccd6")
        if ch in ESTIMATED:
            g.text(cx, cy + 0.52 * R, "~ " + T("est"), 13 * k, "#5d6772")
        # nyilak
        avail = self.tel.avail_list()
        cur = ch if ch in avail else avail[0]
        i = avail.index(cur) if cur in avail else 0
        prv, nxt = avail[(i - 1) % len(avail)], avail[(i + 1) % len(avail)]
        ytop, ybot = cy - R - 40 * k, cy + R + 60 * k
        for yy, d, nm in ((ytop, -1, prv), (ybot, 1, nxt)):
            s = -1 if d < 0 else 1
            g.line([cx - 24, yy + 7 * s * -1, cx, yy + 7 * s, cx + 24, yy + 7 * s * -1], "#cfd6de", 4)
            g.text(cx, yy + (-24 if d < 0 else 26), ch_name(nm), 14, "#6b7684")
            self.hit(cx - 110, yy - 36, cx + 110, yy + 38, (lambda sl, dd: (lambda x, y: self.swap(sl, dd)))(slot, d))

    def tick(self, cx, cy, R, f, length, width, color):
        a = math.radians(225 - 270 * f)
        r0, r1 = R - 8 * (R / 150.0), R - 8 * (R / 150.0) - length
        self.g.line([cx + r0 * math.cos(a), cy - r0 * math.sin(a), cx + r1 * math.cos(a), cy - r1 * math.sin(a)],
                    color, width, "butt")

    def gauge_dynamic(self, cx, cy, R, ch, slot):
        g, k = self.g, R / 150.0
        spec = CH[ch]
        v = self.disp.get("slot%d" % slot)
        raw = self.tel.vals.get(ch)
        txt, _u = fmt_val(ch, v if raw is not None else None, self.units)
        lo, hi = spec[2], spec[3]
        if raw is not None and v is not None:
            f = max(0.0, min(1.0, (v - lo) / float(hi - lo)))
            fo = 0.0 if spec[7] is None else max(0.0, min(1.0, (spec[7] - lo) / float(hi - lo)))
            a0, a1 = 225 - 270 * max(f, fo), 225 - 270 * min(f, fo)
            col = self.accent
            if spec[6] is not None and v >= spec[6]:
                col = BADC
            elif spec[7] is not None and v < spec[7]:
                col = "#8ab4f8"
            g.arc(cx, cy, R - 10, a0, a1 - a0, col, 10 * k)
            ang = math.radians(225 - 270 * f)
            rr = R - 10
            g.oval(cx + rr * math.cos(ang), cy - rr * math.sin(ang), 7 * k, fill=TXT)
            # csúcsjelző az elmúlt 8 mp-ből
            h = [x[1] for x in self.tel.hist[ch] if time.time() - x[0] < 8.0]
            if h:
                pf = max(0.0, min(1.0, (max(h) - lo) / float(hi - lo)))
                pa = math.radians(225 - 270 * pf)
                g.line([cx + (R + 3) * math.cos(pa), cy - (R + 3) * math.sin(pa),
                        cx + (R - 15 * k) * math.cos(pa), cy - (R - 15 * k) * math.sin(pa)], TXT, 3 * k, "butt")
        size = 0.40 * R if len(txt) <= 4 else 0.31 * R
        g.text(cx, cy - 0.10 * R, txt, size, TXT, num=True)

    def dash_static(self):
        g = self.g
        title = T("page%d" % (self.page + 1)) if self.page < 6 else "Page %d" % (self.page + 1)
        self.frame_chrome(title)
        n = len(self.settings["pages"])
        g.text(W / 2.0 - 300, 92, "‹", 44, "#cfd6de")
        g.text(W / 2.0 + 300, 92, "›", 44, "#cfd6de")
        self.hit(W / 2.0 - 380, 56, W / 2.0 - 230, 130, lambda x, y: self.change_page(-1))
        self.hit(W / 2.0 + 230, 56, W / 2.0 + 380, 130, lambda x, y: self.change_page(1))
        for i in range(n):
            g.oval(W / 2.0 + (i - (n - 1) / 2.0) * 22, 124, 4.5, fill=self.accent if i == self.page else "#333b44")
        for slot, ch in enumerate(self.settings["pages"][self.page]):
            self.gauge_static(self.slot_x(slot), GAUGE_CY, GAUGE_R, ch, slot)
        for i in range(5):
            x0 = 40 + i * 240
            g.rrect(x0, 606, x0 + 224, 656, 10, fill="#0d1115", outline=LINE, width=1)
            self.hit(x0, 606, x0 + 224, 656, (lambda ii: (lambda x, y: self.cycle_ribbon(ii)))(i))

    @staticmethod
    def slot_x(slot):
        return 250 + slot * 390 if slot != 1 else 640

    def cycle_ribbon(self, i):
        avail = self.tel.avail_list()
        cur = self.settings["ribbon"][i]
        j = avail.index(cur) if cur in avail else 0
        self.settings["ribbon"][i] = avail[(j + 1) % len(avail)]
        self.save()

    def dash_dynamic(self):
        g = self.g
        now = time.time()
        dt = max(0.001, min(0.2, now - self.t_frame))
        a = 1 - math.exp(-dt * 14.0)
        for slot, ch in enumerate(self.settings["pages"][self.page]):
            key = "slot%d" % slot
            tgt = self.tel.vals.get(ch)
            cur = self.disp.get(key)
            if tgt is None:
                self.disp[key] = None
            elif cur is None or abs(tgt - cur) > (CH[ch][3] - CH[ch][2]) * 0.6:
                self.disp[key] = tgt
            else:
                self.disp[key] = cur + (tgt - cur) * a
            self.gauge_dynamic(self.slot_x(slot), GAUGE_CY, GAUGE_R, ch, slot)
        for i, ch in enumerate(self.settings["ribbon"]):
            x0 = 40 + i * 240
            txt, u = fmt_val(ch, self.tel.vals.get(ch), self.units)
            g.text(x0 + 14, 622, ch_name(ch), 13, DIM, "w")
            g.text(x0 + 212, 641, "%s %s" % (txt, u), 20, TXT, "e", bold=True)

    # ---------------------------------------------------------------- data screen
    def data_dynamic(self):
        g = self.g
        chs = self.tel.avail_list()
        per = int(math.ceil(len(chs) / 2.0))
        for i, ch in enumerate(chs):
            col, row = divmod(i, per)
            x0, y0 = 40 + col * 620, 118 + row * 40.5
            txt, u = fmt_val(ch, self.tel.vals.get(ch), self.units)
            mm = self.tel.minmax.get(ch)
            g.line([x0, y0 + 38, x0 + 590, y0 + 38], "#14181d", 1, "butt")
            g.text(x0, y0 + 14, ch_name(ch), 19, TXT, "w")
            g.text(x0 + 245, y0 + 14, T("kind_c") if CH[ch][5] == "C" else T("kind_m"), 12,
                   "#5d6772", "w")
            if mm:
                lo, _u1 = fmt_val(ch, mm[0], self.units)
                hi, _u2 = fmt_val(ch, mm[1], self.units)
                g.text(x0 + 330, y0 + 14, "%s .. %s" % (lo, hi), 13, "#69727e", "w")
            g.text(x0 + 590, y0 + 14, "%s %s" % (txt, u), 23, self.accent if txt != "--" else DIM, "e", bold=True)

    # ---------------------------------------------------------------- graph screen
    def graph_static(self):
        self.frame_chrome(T("g_title"))

    def graph_dynamic(self):
        g = self.g
        gr = self.graph
        for i, w_ in enumerate((30, 60, 300)):
            self.button(900 + i * 125, 62, 1015 + i * 125, 112, T("win%d" % w_), (lambda ww: (lambda: gr.update(win=ww)))(w_),
                        active=gr["win"] == w_, size=17)
        self.button(60, 62, 200, 112, T("resume") if gr["pause"] else T("pause"),
                    lambda: gr.update(pause=not gr["pause"]), active=gr["pause"], size=17)
        cols = [self.accent, "#fbbf24", "#f87171"]
        x0, y0, x1, y1 = 90, 160, 1190, 600
        g.rect(x0, y0, x1, y1, fill="#06080a", outline=LINE, width=1)
        for i in range(1, 5):
            yy = y0 + (y1 - y0) * i / 5.0
            g.line([x0, yy, x1, yy], "#12161b", 1, "butt")
        now = time.time()
        win = gr["win"]
        tref = gr["frozen"] if (gr["pause"] and gr["frozen"]) else now
        if not gr["pause"]:
            gr["frozen"] = now
        avail = self.tel.avail_list()
        for si, ch in enumerate(gr["slots"]):
            col = cols[si]
            cx = 70 + si * 360
            pts = [(t, v) for t, v in self.tel.hist[ch] if tref - win <= t <= tref]
            txt, u = fmt_val(ch, self.tel.vals.get(ch), self.units)
            g.rrect(cx, 118, cx + 340, 152, 8, fill="#0d1115", outline=col, width=2)
            g.text(cx + 14, 135, ch_name(ch), 16, col, "w", bold=True)
            g.text(cx + 326, 135, "%s %s" % (txt, u), 16, TXT, "e")

            def nxt(sl=si):
                a = self.tel.avail_list()
                cur = self.graph["slots"][sl]
                j = a.index(cur) if cur in a else 0
                self.graph["slots"][sl] = a[(j + 1) % len(a)]
            self.hit(cx, 118, cx + 340, 152, (lambda f: (lambda x, y: f()))(nxt))
            if len(pts) >= 2:
                label, fn, dec = unit_of(ch, self.units)
                vals = [fn(v) for _t, v in pts]
                lo, hi = min(vals), max(vals)
                span_min = (fn(CH[ch][3]) - fn(CH[ch][2])) * 0.06
                if hi - lo < span_min:
                    mid = (hi + lo) / 2.0
                    lo, hi = mid - span_min / 2.0, mid + span_min / 2.0
                pad = (hi - lo) * 0.08
                lo, hi = lo - pad, hi + pad
                path = []
                for (t, _v), vv in zip(pts, vals):
                    path += [x0 + (x1 - x0) * (t - (tref - win)) / float(win),
                             y1 - (y1 - y0) * (vv - lo) / float(hi - lo)]
                g.line(path, col, 3)
                ax = x0 - 8 if si == 0 else x1 + 8
                an = "e" if si == 0 else "w"
                if si < 2:
                    g.text(ax, y0 + 8, "%.*f" % (dec, hi), 13, col, an)
                    g.text(ax, y1 - 8, "%.*f" % (dec, lo), 13, col, an)
        g.text(x0, y1 + 22, "-%d s" % win, 14, DIM, "w")
        g.text(x1, y1 + 22, "0", 14, DIM, "e")

    # ---------------------------------------------------------------- trip screen
    def trip_static(self):
        self.frame_chrome(T("t_title"))

    def fmt_time(self, sec):
        sec = int(sec)
        return "%d:%02d:%02d" % (sec // 3600, sec % 3600 // 60, sec % 60)

    def trip_dynamic(self):
        g = self.g
        tr, tl = self.tel.trip, self.tel
        u = self.units
        dist_u = "km" if u.get("v", 0) == 0 else "mi"
        d_conv = 1.0 if dist_u == "km" else 0.621371
        tiles = [
            (T("trip_time"), self.fmt_time(tr["time"])),
            (T("trip_dist"), "%.1f %s" % (tr["dist"] * d_conv, dist_u)),
            (T("trip_avg"), "%.0f %s" % (unit_of("speed", u)[1](tr["dist"] / (tr["moving"] / 3600.0)) if tr["moving"] > 5 else 0,
                                         unit_of("speed", u)[0])),
            (T("trip_max"), "%s %s" % fmt_val("speed", tr["vmax"], u)),
            (T("trip_fuel"), "~ %.2f l" % tr["fuel"]),
            (T("trip_cons"), "~ %s l/100km" % (("%.1f" % tl.vals["cons_avg"]) if tl.vals.get("cons_avg") else "--")),
            (T("pk_boost"), "%s %s" % fmt_val("boost", tl.peaks.get("boost"), u)),
            (T("pk_power"), "~ %s %s" % fmt_val("power", tl.peaks.get("power"), u)),
            (T("pk_torque"), "~ %s %s" % fmt_val("torque", tl.peaks.get("torque"), u)),
            (T("pk_rail"), "%s %s" % fmt_val("rail", tl.peaks.get("rail"), u)),
            (T("pk_rpm"), "%s rpm" % fmt_val("rpm", tl.peaks.get("rpm"), u)[0]),
        ]
        for i, (lab, val) in enumerate(tiles):
            col, row = divmod(i, 6)
            x0, y0 = 40 + col * 420, 125 + row * 72
            g.rrect(x0, y0, x0 + 400, y0 + 62, 10, fill="#0d1115", outline=LINE, width=1)
            g.text(x0 + 16, y0 + 31, lab, 17, DIM, "w")
            g.text(x0 + 384, y0 + 31, val, 24, TXT, "e", bold=True)
        # időmérők
        t = tl.timers
        x0 = 880
        for j, (key, name, sk, lk, bk, tk_) in enumerate((("0", T("t0100"), "s0", "last0", "best0", "t0"),
                                                         ("1", T("t60100"), "s1", "last1", "best1", "t1"))):
            y0 = 125 + j * 150
            g.rrect(x0, y0, x0 + 360, y0 + 134, 12, fill="#0d1115", outline=self.accent, width=2)
            g.text(x0 + 18, y0 + 24, name, 20, self.accent, "w", bold=True)
            state = t[sk]
            if state == "run":
                big, sub = "%.1f s" % max(0.0, time.time() - t[tk_]), T("running")
            else:
                big = ("%.2f s" % t[lk]) if t[lk] else "--"
                sub = T("armed") if state == "armed" else T("idle_t")
            g.text(x0 + 18, y0 + 68, big, 38, TXT, "w", bold=True)
            g.text(x0 + 18, y0 + 106, sub, 15, DIM, "w")
            g.text(x0 + 342, y0 + 106, "%s %s" % (T("best"), ("%.2f s" % t[bk]) if t[bk] else "--"), 15, DIM, "e")
        self.button(880, 435, 1240, 480, T("reset_trip"), lambda: (tl.reset_trip(),), size=17)
        self.button(880, 490, 1240, 535, T("reset_peaks"), lambda: tl.reset_peaks(), size=17)
        self.button(880, 545, 1240, 590, T("reset_timers"), lambda: tl.reset_timers(), size=17)

    # ---------------------------------------------------------------- diag screen
    def diag_static(self):
        self.frame_chrome(T("dg_title"))

    def card(self, x0, y0, x1, y1, title):
        self.g.rrect(x0, y0, x1, y1, 12, fill="#0d1115", outline=LINE, width=1)
        self.g.text(x0 + 18, y0 + 26, title, 19, self.accent, "w", bold=True)

    def diag_dynamic(self):
        g = self.g
        a, e, st = self.adapter, self.ecu, self.stats
        self.card(30, 120, 420, 640, T("dg_adapter"))
        rows = [(T("dg_ver"), a.get("ATI", "-")), ("", a.get("AT@1", "")), (T("dg_volt"), a.get("ATRV", "-")),
                (T("dg_proto"), a.get("protocol", "-")),
                (T("dg_rate"), "%s req/s, %s ms" % (st.get("req_s", "-"), st.get("ms", "-"))),
                (T("dg_group"), str(st.get("group", e.get("group", "-")))), (T("dg_fail"), str(st.get("fail", 0))),
                (T("dg_recon"), "%s / %s" % (st.get("reconnects", 0), st.get("recover", 0)))]
        for i, (k, v) in enumerate(rows):
            g.text(48, 170 + i * 40, k, 15, DIM, "w")
            g.text(398, 170 + i * 40, str(v)[:34], 16, TXT, "e")
        self.card(440, 120, 840, 640, T("dg_ecu"))
        sup = " ".join("%02X" % p for p in e.get("supported", []))
        info = [(T("dg_calid"), e.get("cal_id", "-")), (T("dg_cvn"), e.get("cvn", "-"))]
        for k, v in sorted(self.kwp.items()):
            info.append(("KWP 21%s" % k, v))
        for i, (k, v) in enumerate(info[:9]):
            g.text(458, 170 + i * 36, k, 15, DIM, "w")
            g.text(822, 170 + i * 36, str(v)[:30], 16, TXT, "e")
        g.text(458, 505, T("dg_supported"), 15, DIM, "w")
        for i in range(0, len(sup), 38):
            g.text(458, 530 + (i // 38) * 22, sup[i:i + 38], 15, "#c3ccd6", "w")
        self.button(458, 585, 635, 625, T("dg_read_calid"), lambda: self.cmd("calid"), size=13)
        self.button(645, 585, 822, 625, T("dg_read_kwp"), lambda: self.cmd("kwp_info"), size=11)
        self.card(860, 120, 1250, 640, T("dg_dtc"))
        mil = e.get("mil")
        g.text(878, 168, T("dg_mil_on") if mil else T("dg_mil_off"), 17, BADC if mil else OKC, "w", bold=True)
        d = self.dtc
        y = 205
        if d is None:
            g.text(878, y, "-", 16, DIM, "w")
        else:
            total = sum(len(d.get(k, [])) for k in ("stored", "pending", "permanent"))
            if not total:
                g.text(878, y, T("dg_none"), 18, OKC, "w")
            for key, lk in (("stored", "dg_stored"), ("pending", "dg_pending"), ("permanent", "dg_perm")):
                for code in d.get(key, []):
                    g.text(878, y, "%s: %s" % (T(lk), code), 18, WARNC, "w")
                    y += 30
        g.text(878, 560, T("dg_readonly"), 13, "#6b7684", "w")
        self.button(878, 585, 1232, 625, T("dg_read_dtc"), lambda: self.cmd("dtc"), size=16)

    def cmd(self, name, *args):
        if self.worker and self.conn.get("s") == "running":
            self.worker.post(name, *args)
        else:
            self.toast(T("st_" + self.conn.get("s", "disconnected")) if ("st_" + self.conn.get("s", "")) in STR["hu"]
                       else "")

    # ---------------------------------------------------------------- log screen
    def log_static(self):
        self.frame_chrome(T("l_title"))

    def toggle_rec(self):
        if self.rec.active:
            self.rec.stop()
        else:
            try:
                self.rec.start(self.settings["out"])
            except Exception as ex:  # noqa: BLE001
                self.toast(str(ex))

    def open_folder(self, path):
        try:
            p = str(path)
            if sys.platform.startswith("win"):
                os.startfile(p)  # noqa: S606
            elif sys.platform == "darwin":
                subprocess.Popen(["open", p])
            else:
                subprocess.Popen(["xdg-open", p])
        except Exception as ex:  # noqa: BLE001
            self.toast(str(ex))

    def log_dynamic(self):
        g = self.g
        self.wrap(60, 140, T("log_info"), 16, DIM, 110, 24, 2)
        self.button(60, 200, 460, 270, T("log_stop") if self.rec.active else T("log_start"), self.toggle_rec,
                    active=self.rec.active, size=24, color=BADC if self.rec.active else None)
        self.button(480, 200, 780, 270, T("log_open"), lambda: self.open_folder(self.settings["out"]), size=20)
        g.text(60, 320, T("log_rate"), 18, DIM, "w")
        for i, hz in enumerate((1, 2, 5, 10)):
            self.button(240 + i * 110, 300, 340 + i * 110, 342, "%d Hz" % hz, (lambda h: (lambda: setattr(self, "log_rate", h)))(hz),
                        active=self.log_rate == hz, size=17)
        if self.rec.active:
            g.text(60, 400, "%s: %s" % (T("log_file"), self.rec.path), 17, TXT, "w")
            g.text(60, 440, "%s: %d" % (T("log_rows"), self.rec.rows), 20, self.accent, "w", bold=True)
        else:
            g.text(60, 400, T("log_none"), 18, DIM, "w")
        g.text(60, 500, str(self.settings["out"]), 15, "#69727e", "w")

    # ---------------------------------------------------------------- lab screen
    def lab_static(self):
        self.frame_chrome(T("lab_title"))

    def lab_toggle(self):
        L = self.lab
        if self.conn.get("s") == "lab":
            if self.worker:
                self.worker.post("lab_stop")
            L["running"] = False
            return
        if not (self.worker and self.conn.get("s") == "running"):
            self.toast(T("st_waiting_ecu"))
            return
        L.update({"running": True, "phase_i": 0, "phase_t0": time.time(), "rows": {}, "n": 0})
        self.worker.post("lab_phase", T(LAB_PLAN[0][0], rpm=LAB_PLAN[0][1]))
        self.worker.post("lab_start", KWP_IDS)

    def lab_dynamic(self):
        g = self.g
        L = self.lab
        s = self.conn.get("s")
        self.button(40, 120, 380, 175, T("lab_stop") if s in ("lab", "kwp_wait") else T("lab_start"),
                    self.lab_toggle, active=s in ("lab", "kwp_wait"), size=19)
        if s == "kwp_wait":
            g.text(400, 148, T("lab_wait", left=self.conn.get("left", 0)), 16, WARNC, "w")
        elif s == "lab":
            ph = LAB_PLAN[L["phase_i"] % len(LAB_PLAN)]
            left = max(0, ph[2] - (time.time() - L["phase_t0"]))
            txt = T(ph[0], rpm=ph[1])
            g.text(400, 138, "%s %d/%d: %s  (%.0f s)" % (T("lab_phase"), L["phase_i"] % len(LAB_PLAN) + 1,
                                                           len(LAB_PLAN), txt, left), 18, TXT, "w", bold=True)
            g.text(400, 162, T("lab_csv", file=L["file"]), 13, DIM, "w")
            if left <= 0:
                L["phase_i"] += 1
                L["phase_t0"] = time.time()
                nph = LAB_PLAN[L["phase_i"] % len(LAB_PLAN)]
                if self.worker:
                    self.worker.post("lab_phase", T(nph[0], rpm=nph[1]))
        else:
            self.wrap(400, 128, T("lab_info"), 13, DIM, 112, 19, 3)
        # táblázat
        g.text(40, 205, T("lab_id"), 14, DIM, "w")
        g.text(120, 205, T("lab_bytes"), 14, DIM, "w")
        g.text(1230, 205, T("lab_chg"), 14, DIM, "e")
        ids = KWP_IDS
        per = 15
        for i, lid in enumerate(ids):
            col, row = divmod(i, per)
            x0, y0 = 40 + col * 620, 222 + row * 28
            r = L["rows"].get(lid)
            g.text(x0, y0 + 10, "%02X" % lid, 15, self.accent, "w", bold=True)
            if r:
                hx = r["hex"] or ("NRC %02X" % r["nrc"] if r["nrc"] is not None else "-")
                g.text(x0 + 50, y0 + 10, hx[:48], 14, TXT if r["hex"] else "#69727e", "w")
                if r["chg"]:
                    g.text(x0 + 590, y0 + 10, str(r["chg"]), 14, WARNC, "e", bold=True)
            else:
                g.text(x0 + 50, y0 + 10, "·", 14, "#3a424c", "w")

    # ---------------------------------------------------------------- settings screen
    def set_static(self):
        self.frame_chrome(T("s_title"))

    def cycle(self, lst, cur, d):
        i = lst.index(cur) if cur in lst else 0
        return lst[(i + d) % len(lst)]

    def row(self, x, y, label, value, cb, w=380):
        g = self.g
        g.rrect(x, y, x + w, y + 54, 10, fill="#0d1115", outline=LINE, width=1)
        g.text(x + 14, y + 27, label, 15, DIM, "w")
        g.text(x + w - 14, y + 27, str(value)[:26], 17, TXT, "e", bold=True)
        mid = x + w * 0.45
        self.hit(x, y, x + w, y + 54, lambda px, py: cb(-1 if px < mid else 1))

    def set_dynamic(self):
        g, st = self.g, self.settings
        U = st["units"]
        g.text(40, 128, T("set_conn"), 18, self.accent, "w", bold=True)
        g.text(450, 128, T("set_units"), 18, self.accent, "w", bold=True)
        g.text(860, 128, T("set_engine"), 18, self.accent, "w", bold=True)

        def chg(key, lst, d):
            st[key] = self.cycle(lst, st[key], d)
            self.save()

        def unit(q, d):
            U[q] = (U.get(q, DEFAULT_UNITS[q]) + d) % len(UNITS[q])
            if q == "p":
                U["ph"] = U["p"] if U["p"] != 1 else 0
            self.save()

        def num(key, step, lo, hi, d):
            st[key] = round(min(hi, max(lo, float(st[key]) + step * d)), 3)
            self.save()

        def wifi(d):
            try:
                import tkinter.simpledialog as sd
                r = sd.askstring(APP_NAME, T("wifi_prompt"), initialvalue=st["wifi"])
                if r:
                    st["wifi"] = r.strip()
                    self.save()
            except Exception:  # noqa: BLE001
                pass

        def port(d):
            if not self.ports:
                self.refresh_ports()
            if self.ports:
                st["port"] = self.cycle(self.ports, st["port"], d)
                self.save()

        def lang(d):
            global LANG
            LANG = "en" if LANG == "hu" else "hu"
            self.static_key = None
            self.save()

        def baro_mode(d):
            st["baro_mode"] = "fixed" if st.get("baro_mode") == "auto" else "auto"
            self.save()

        def rawlog(d):
            st["rawlog"] = not st["rawlog"]
            self.save()

        def kind(d):
            st["mode"] = "wifi" if st["mode"] == "serial" else "serial"
            self.save()

        def bgtrip(d):
            st["bg_trip"] = not st.get("bg_trip", False)
            self.save()

        L = [
            (T("set_type"), T("set_serial") if st["mode"] == "serial" else T("set_wifi_t"), kind),
            (T("set_port"), st["port"].split(" - ")[0] or "-", port),
            (T("set_wifi"), st["wifi"], wifi),
            (T("set_baud"), st["baud"], lambda d: chg("baud", ["Auto", "38400", "115200", "9600", "230400", "500000"], d)),
            (T("set_rawlog"), T("set_on") if st["rawlog"] else T("set_off"), rawlog),
            (T("set_bgtrip"), T("set_on") if st.get("bg_trip") else T("set_off"), bgtrip),
            (T("set_lang"), LANG.upper(), lang),
        ]
        for i, (lab, val, cb) in enumerate(L):
            self.row(40, 150 + i * 56, lab, val, cb)
        M = [
            (T("set_p"), UNITS["p"][U.get("p", 0)][0], lambda d: unit("p", d)),
            (T("set_t"), UNITS["t"][U.get("t", 0)][0], lambda d: unit("t", d)),
            (T("set_v"), UNITS["v"][U.get("v", 0)][0], lambda d: unit("v", d)),
            (T("set_pw"), UNITS["pw"][U.get("pw", 1)][0], lambda d: unit("pw", d)),
            (T("set_tq"), UNITS["tq"][U.get("tq", 0)][0], lambda d: unit("tq", d)),
            (T("set_accent"), ACCENTS[st["accent"] % len(ACCENTS)][1],
             lambda d: (st.update(accent=(st["accent"] + d) % len(ACCENTS)), self.save(), setattr(self, "static_key", None))),
        ]
        for i, (lab, val, cb) in enumerate(M):
            self.row(450, 150 + i * 56, lab, val, cb)
        baro_txt = ("%.1f kPa" % self.tel.baro) if st.get("baro_mode") == "auto" else T("set_baro_fixed")
        E = [
            (T("set_disp"), "%.3f" % st["disp"], lambda d: num("disp", 0.01, 0.6, 6.0, d)),
            (T("set_maxtq"), "%.0f" % st["maxtq"], lambda d: num("maxtq", 5, 80, 900, d)),
            (T("set_qmax"), "%.1f" % st["qmax"], lambda d: num("qmax", 1, 10, 120, d)),
            (T("set_cal"), "x %.2f" % st["cal"], lambda d: num("cal", 0.02, 0.4, 2.5, d)),
            (T("set_baro"), "%s (%s)" % (baro_txt, st.get("baro_mode")), baro_mode),
        ]
        for i, (lab, val, cb) in enumerate(E):
            self.row(860, 150 + i * 56, lab, val, cb)
        self.button(860, 150 + 5 * 56, 1240, 150 + 5 * 56 + 54, T("set_baro_now"), self.baro_now, size=16)
        conn = self.conn.get("s") not in ("disconnected", "error") and self.worker is not None
        self.button(40, 566, 420, 622, T("set_disconnect") if conn else T("set_connect"),
                    self.disconnect if conn else self.connect, active=conn, size=21)
        self.button(450, 566, 830, 622, T("set_reset_pages"), self.reset_pages, size=17)
        self.button(860, 566, 1240, 622, T("set_refresh"), self.refresh_ports, size=17)
        g.text(40, 644, T("set_hint"), 14, "#69727e", "w")

    def baro_now(self):
        mp = self.tel.raw.get("map")
        if mp:
            self.tel.baro, self.tel.baro_src = float(mp), "manual"
            self.settings["baro"], self.settings["baro_mode"] = float(mp), "fixed"
            self.toast("%.1f kPa" % mp)
            self.save()

    def reset_pages(self):
        self.settings["pages"] = [list(p) for p in DEFAULT_PAGES]
        self.settings["ribbon"] = list(DEFAULT_RIBBON)
        self.page = 0
        self.save()

    # ---------------------------------------------------------------- frame
    def draw(self, w, h):
        """Egy képkocka kirajzolása. A static réteg csak változáskor készül újra."""
        c, g = self.c, self.g
        g.size(w, h)
        self.drain()
        if self.settings.get("baro_mode") == "auto" and self.tel.baro_src == "keyon":
            self.settings["baro"] = self.tel.baro
        now = time.time()
        self.sync_need()
        if now - self.tel.t_last_feed > 0.4:
            self.tel.refresh(now)
        self.hits = []
        c.delete("dyn")
        key = (self.screen, self.page, w, h, LANG, self.accent, tuple(sorted(self.units.items())),
               tuple(map(tuple, self.settings["pages"])), tuple(self.settings["ribbon"]),
               tuple(self.tel.avail_list()))
        fresh = key != self.static_key
        if fresh:
            c.delete("st")
            self.static_key = key
        g.tag = "st"
        g.muted = not fresh
        getattr(self, {"dash": "dash_static", "data": "frame_data", "graph": "graph_static", "trip": "trip_static",
                       "diag": "diag_static", "log": "log_static", "lab": "lab_static",
                       "set": "set_static"}[self.screen])()
        g.tag = "dyn"
        g.muted = False
        self.status_bar()
        getattr(self, {"dash": "dash_dynamic", "data": "data_dynamic", "graph": "graph_dynamic",
                       "trip": "trip_dynamic", "diag": "diag_dynamic", "log": "log_dynamic",
                       "lab": "lab_dynamic", "set": "set_dynamic"}[self.screen])()
        self.t_frame = now

    def frame_data(self):
        self.frame_chrome(T("d_title"))


# =========================================================================== TK SHELL
def run_gui():
    import tkinter as tk

    root = tk.Tk()
    root.title("%s %s" % (APP_NAME, APP_VERSION))
    root.geometry("1280x720")
    root.minsize(800, 450)
    root.configure(bg=BLACK)
    canvas = tk.Canvas(root, bg=BLACK, highlightthickness=0)
    canvas.pack(fill="both", expand=True)
    app = Dash(canvas, root)
    state = {"fs": False}

    def tick():
        try:
            w, h = canvas.winfo_width(), canvas.winfo_height()
            if w > 50 and h > 50:
                app.draw(w, h)
        except Exception:  # noqa: BLE001
            traceback.print_exc()
        root.after(40 if app.screen == "dash" else 90, tick)

    def toggle_fs(_e=None):
        state["fs"] = not state["fs"]
        root.attributes("-fullscreen", state["fs"])

    canvas.bind("<Button-1>", lambda e: app.on_click(e.x, e.y))
    root.bind("<F11>", toggle_fs)
    root.bind("<Escape>", lambda e: (state.update(fs=False), root.attributes("-fullscreen", False)))
    root.bind("<Left>", lambda e: app.on_key("Left"))
    root.bind("<Right>", lambda e: app.on_key("Right"))

    def on_close():
        try:
            app.rec.stop()
            app.disconnect()
            app.save()
        finally:
            root.destroy()

    root.protocol("WM_DELETE_WINDOW", on_close)
    if app.settings.get("port") or app.settings.get("mode") == "wifi":
        app.connect()
    tick()
    root.mainloop()


if __name__ == "__main__":
    try:
        run_gui()
    except Exception:  # noqa: BLE001
        tb = traceback.format_exc()
        try:
            (pathlib.Path.home() / "elm_dash_crash.txt").write_text(tb, encoding="utf-8")
        except Exception:  # noqa: BLE001
            pass
        try:
            import tkinter
            from tkinter import messagebox
            r = tkinter.Tk()
            r.withdraw()
            messagebox.showerror(APP_NAME, tb[-900:])
        except Exception:  # noqa: BLE001
            print(tb)
