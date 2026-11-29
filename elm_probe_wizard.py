#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ELM327 Probe Wizard  /  ELM327 Autó Képességteszter (varázsló)

Magyar: lépésről lépésre végigvezet az ELM327 adapter és az autó (ECU) felmérésén.
        Csak olvas, nem módosít és nem töröl semmit az autón.
English: guides you step by step through probing an ELM327 adapter and the car's ECU.
        Read-only: it never writes to or clears anything in the car.

Indítás / Start:  start_elm_probe.bat  (dupla kattintás / double click)
Vagy / or:        py elm_probe_wizard.py

Szükséges / needs: Python 3 + tkinter (Windowson benne van), pyserial (a program fel tudja telepíteni).
"""
import csv
import datetime
import importlib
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

APP_VERSION = "2.0"

try:
    import serial  # pyserial
    import serial.tools.list_ports
except ImportError:
    serial = None


def reload_serial():
    """pyserial újratöltése telepítés után. True, ha elérhető."""
    global serial
    importlib.invalidate_caches()
    for name in [k for k in sys.modules if k == "serial" or k.startswith("serial.")]:
        del sys.modules[name]
    try:
        import serial as _s
        import serial.tools.list_ports  # noqa: F401
        serial = _s
        return True
    except ImportError:
        serial = None
        return False


# =========================================================================== STRINGS
LANG = "hu"

STR = {
    "hu": {
        "app_title": "ELM327 Autó Képességteszter",
        "lang_label": "Nyelv:",
        "btn_back": "‹ Vissza",
        "btn_next": "Tovább ›",
        "btn_stop": "Leállítás",
        "btn_log": "Részletes napló",
        "ready": "Készen áll.",
        "unknown": "ismeretlen",
        "step1": "1. Előkészületek",
        "step2": "2. Adapter csatlakoztatása",
        "step3": "3. Gyújtás be, motor áll",
        "step4": "4. Motor indítása",
        "step5": "5. Bővített vizsgálat (nem kötelező)",
        "step6": "6. Gázadásos napló (nem kötelező)",
        "step7": "7. Kész",
        "col_pid": "PID",
        "col_name": "Név",
        "col_off": "Gyújtás be, motor áll",
        "col_idle": "Alapjárat",
        "col_unit": "Egység",
        # 1. lépés
        "s1_intro": "Üdv! Ez a program kiolvassa az autód motorvezérlőjének (ECU) adatait egy ELM327 OBD2 adapteren keresztül, és megmutatja, mit tud az autó. A program csak olvas, nem módosít és nem töröl semmit az autón.\n\nA varázsló lépésről lépésre végigvezet a méréseken. A mezők mellett kis ⓘ jel van: ha ráviszed az egeret, megmutatja, mire való.",
        "s1_check_title": "Mielőtt elkezdesz, pipáld ki mindegyiket:",
        "s1_c1": "Az autó szabad téren áll, a kézifék be van húzva, a váltó üresben van.",
        "s1_c2": "A laptop töltőn van, és az alvó mód ki van kapcsolva.",
        "s1_c3": "Az ELM327 adapter nálam van. Ha telefonról is használtam, a telefonos appot bezártam, és a telefon Bluetooth-át kikapcsoltam (az adapter egyszerre csak egy eszközzel tud beszélni).",
        "s1_c4": "Bluetooth adapter esetén már párosítottam a laptoppal (Windows: Beállítások > Bluetooth és eszközök > Eszköz hozzáadása). WiFi adapternél tudom a hálózat nevét.",
        "s1_safety": "Biztonság: zárt garázsban ne járasd a motort (kipufogógáz!). A mérést csak álló autónál végezd, vezetés közben ne.",
        "s1_hint": "A Tovább gomb akkor aktiválódik, ha mindent kipipáltál.",
        # 2. lépés
        "s2_text": "1. Dugd az adaptert az autó OBD2 csatlakozójába (általában a kormány alatt, a műszerfal alsó részén van, vagy a kézifék alatt).\n2. Bluetooth esetén nyomd meg a Frissít gombot, és válaszd ki a KIMENŐ (Outgoing) COM portot. WiFi adapternél csatlakozz az adapter WiFi hálózatára, és válaszd a WiFi opciót.\n3. Nyomd meg a Kapcsolat tesztelése gombot. Ha a Laptop és az Adapter közötti vonal zöld lesz, mehetsz tovább.",
        "s2_conn_title": "Kapcsolat",
        "s2_mode_serial": "COM port (USB / Bluetooth)",
        "s2_mode_wifi": "WiFi adapter",
        "s2_refresh": "Frissít",
        "s2_baud": "Baud:",
        "s2_adv": "Haladó beállítások",
        "s2_dtc": "Hibakódok olvasása",
        "s2_vin": "VIN (alvázszám) kiolvasása",
        "s2_folder": "Mentés ide:",
        "s2_test": "Kapcsolat tesztelése",
        "s2_pyserial_missing": "Hiányzik a pyserial csomag, ezért a COM portok nem listázhatók.",
        "s2_install": "Telepítés most",
        "dg_pc": "Laptop",
        "dg_adapter": "ELM327 adapter",
        "dg_car": "Autó (ECU)",
        "tip_port": "A Windows a párosított Bluetooth adapterhez két COM portot hoz létre: egy KIMENŐT (Outgoing) és egy Bejövőt (Incoming). Mindig a Kimenőt használd. Itt látod, melyik melyik: Beállítások > Bluetooth és eszközök > További Bluetooth-beállítások > COM-portok fül. A mezőbe kézzel is beírhatod, pl. COM6.",
        "tip_baud": "Az adapter és a laptop közötti átviteli sebesség. Az Auto kipróbálja a szokásos értékeket. Csak akkor állítsd át, ha az Auto nem működik.",
        "tip_wifi": "A WiFi adapter saját hálózatot ad. A cím általában 192.168.0.10:35000. Amíg ehhez a hálózathoz csatlakozol, a laptopnak nincs internete.",
        "tip_dtc": "Kiolvassa az ECU-ban tárolt hibakódokat. Csak olvas, nem töröl semmit.",
        "tip_vin": "Kiolvassa az alvázszámot (VIN). Alapból ki van kapcsolva, hogy a naplóban ne legyen személyes azonosító. Csak akkor kapcsold be, ha tényleg szükséged van rá.",
        "tip_folder": "Ide menti a program a naplót (raw.jsonl), a jelentést (report.json) és a CSV fájlt.",
        "tip_test": "Megnyitja a portot, és az adapternek elküldi az újraindítás (ATZ) parancsot. Ez még nem kommunikál az autóval, csak az adapter életjelét ellenőrzi.",
        "conn_ok": "Az adapter válaszol: {info}",
        # 3. lépés
        "s3_text": "Most az autóval dolgozunk. A cél: megtudni, mit tud kiadni az ECU, és mik az értékek, amikor a motor áll.\n1. Fordítsd a kulcsot a GYÚJTÁS BE állásba (a műszerfal lámpái kigyulladnak), de a motort NE indítsd be.\n2. Dízelnél várd meg, amíg az izzítás jelzőfény kialszik.\n3. Nyomd meg a Mérés indítása gombot. Kb. fél-egy percig tart. Közben ne kapcsold ki a gyújtást.",
        "s3_start": "Mérés indítása",
        "tip_s3_start": "Felderíti, melyik protokollon beszél az autó, mely adatokat (PID-eket) támogatja az ECU, és kiolvassa ezek mostani értékét. Ez az alapállapot, amihez a járó motort hasonlítjuk majd.",
        "st_ign_proto": "Kapcsolat az autóval (protokoll)",
        "st_ign_pids": "Támogatott adatok felderítése",
        "st_ign_values": "Értékek kiolvasása",
        "st_ign_multi": "Gyors lekérdezés tesztje (2 érték 1 kérésben)",
        "st_ign_info": "Autó-azonosító adatok",
        "st_ign_dtc": "Hibakódok olvasása",
        "n_pids": "{n} támogatott adat",
        "speed_txt": "kb. {v} lekérdezés/mp",
        "multi_ok": "működik",
        "multi_no": "nem működik, egyesével kérdezünk",
        "dtc_none": "nincs hibakód",
        "hint_no_ecu": "Az ECU nem válaszolt. Be van kapcsolva a gyújtás? Az adapter jól be van dugva?",
        # 4. lépés
        "s4_text": "Most indítsd be a motort, és hagyd alapjáraton.\n1. Indítsd be a motort. Indításkor az akkufeszültség leeshet, és az olcsó adapterek ilyenkor újraindulhatnak. Ez nem baj: a program magától újracsatlakozik.\n2. Ne nyúlj a gázpedálhoz.\n3. Nyomd meg a Mérés indítása gombot. A táblázatban az alapjárati értékek megjelennek a motor nélküli értékek mellett.",
        "s4_safety": "Biztonság: szabad téren, kézifék behúzva, váltó üresben!",
        "s4_start": "Mérés indítása",
        "tip_s4_start": "Kiolvassa az adatok alapjárati értékét (és az akkumulátor/generátor feszültséget), hogy össze lehessen vetni a motor nélküli állapottal.",
        "st_idle_volt": "Akkumulátor / generátor feszültség",
        "st_idle_values": "Értékek kiolvasása (alapjárat)",
        "st_idle_dtc": "Hibakódok olvasása",
        # 5. lépés
        "s5_text": "Ez a lépés nem kötelező. Az ECU a szabványos adatokon kívül gyártó-specifikus adatokat is kiadhat. Itt végigkérdezzük a Mode 21 azonosítókat (00-tól FF-ig), és megnézzük, melyikre válaszol az ECU. Az eredményt a következő lépés (gázadásos napló) fel tudja használni.\n1. Hagyd a motort alapjáraton, és ne nyúlj a pedálhoz.\n2. Nyomd meg a Pásztázás indítása gombot. Kb. 1-2 percig tart, a folyamatjelző mutatja az állását.\n3. Ha nem akarod, egyszerűen nyomd meg a Tovább gombot.",
        "s5_header": "Kérés fejléc (CAN cím):",
        "tip_header": "A motorvezérlő jellemzően a 7E0 címen érhető el (a válasz 7E8-on jön). Ha nem tudod, hagyd a 7E0-t.",
        "s5_start": "Pásztázás indítása",
        "tip_s5_start": "Csak olvasó kéréseket küld (Mode 21), semmit nem módosít. Sok kérés megy ki, ezért csak álló autónál és jó akkumulátorral csináld. A Leállítás gombbal bármikor megszakítható.",
        "s5_result": "Eredmény: {n} azonosító adott adatot, {m} további azonosító hibakóddal válaszolt (pl. védett vagy másik formátumú).",
        "scan_confirm_title": "Pásztázás",
        "scan_confirm": "A pásztázás sok kérést küld az ECU-nak.\nCsak álló autónál, jó akkumulátorral, szabad téren csináld.\nFolytatod?",
        "scan_progress": "Pásztázás: {a}/{b}",
        # 6. lépés
        "s6_text": "Ez a lépés sem kötelező, de ebből derül ki leginkább, melyik adat mit jelent. A program egy gázadási tervet mutat (alapjárat, 1500, 2000, 2500 fordulat, alapjárat), és közben naplózza az adatokat egy CSV fájlba.\n1. A motor legyen bemelegedve (hűtővíz kb. 70 °C fölött). Hidegen ne pörgesd.\n2. Kézifék behúzva, váltó üresben, szabad téren.\n3. Nyomd meg a Napló indítása gombot, és kövesd a kijelzőt: a pedált lassan, egyenletesen nyomd, és tartsd a célfordulaton, amíg a számláló le nem jár.\n4. A végén a CSV elmentődik.",
        "s6_ids": "A Mode 21 azonosítókat is naplózza (ha volt pásztázás)",
        "tip_s6_ids": "Ha az előző lépésben találtál azonosítókat, azokat is naplózza. Ebből lehet később kideríteni, melyik azonosító melyik mérőértéknek felel meg.",
        "s6_start": "Napló indítása",
        "tip_s6_start": "Kb. másfél percig tart. Az adatok a rev_log.csv fájlba kerülnek a mentési mappában.",
        "cold_title": "Hideg motor",
        "cold_msg": "A hűtővíz hőmérséklete {t} °C, a motor még nem melegedett be. Hidegen ne pörgesd a motort.\nFolytatod?",
        "coach_ready": "Nyomd meg a Napló indítása gombot.",
        "coach_idle": "Alapjárat – ne nyúlj a pedálhoz",
        "coach_rpm": "Tartsd {rpm} fordulaton",
        "coach_left": "Hátra: {s} mp",
        "coach_now": "Fordulat: {rpm}",
        "coach_done": "A napló kész.",
        "chart_rpm": "Fordulat",
        "chart_map": "MAP",
        "chart_maf": "MAF",
        "chart_rail": "Rail nyomás",
        # 7. lépés
        "s7_text": "Kész! A mérési eredmények ebben a mappában vannak:\n{path}\n\nKüldd el a report.json fájlt (és ha készült, a rev_log.csv-t). A VIN-t a program nem menti, ha nem kapcsoltad be. A raw.jsonl a teljes nyers napló, ezt csak akkor kell elküldeni, ha kérik.",
        "s7_text_nopath": "Még nincs mérés. Menj vissza a 2. lépéshez.",
        "s7_open": "Mappa megnyitása",
        "s7_new": "Új mérés indítása",
        # hibák, üzenetek
        "err_title": "Hiba",
        "err_prefix": "HIBA: ",
        "err_unexpected": "Váratlan hiba történt. A részletek a naplóban és a crash.txt fájlban vannak.",
        "err_no_pyserial": "Hiányzik a pyserial. A 2. lépésben a Telepítés most gombbal feltelepítheted.",
        "err_port_none": "Nincs kiválasztott COM port. Nyomd meg a Frissít gombot, és válassz egyet.",
        "err_port_open": "A {port} nem nyitható meg: {err}\nLehet, hogy más program (pl. telefonos app, másik példány) használja, vagy rossz portot választottál (Bluetooth esetén a Kimenő portot kell).",
        "err_no_reply": "Az adapter nem válaszolt. Be van dugva az autóba? Rossz portot választottál? A telefonos app még csatlakozik hozzá?",
        "err_wifi": "A WiFi adapter nem érhető el ({err}). Csatlakoztál az adapter WiFi hálózatára?",
        "err_header": "A fejléc 3 hexa karakter legyen, pl. 7E0.",
        "err_folder": "Add meg a mentési mappát.",
        "err_wifi_addr": "Add meg a WiFi címet, pl. 192.168.0.10:35000.",
        "log_open": "{port} megnyitása, {baud} baud...",
        "reconnecting": "Az adapter nem válaszol, újracsatlakozás...",
        "stopped": "Leállítva. Az eddigi eredmények mentve.",
        "installing": "pyserial telepítése, kérlek várj...",
        "install_ok": "A pyserial telepítve.",
        "install_fail": "A telepítés nem sikerült: {err}",
        "msg_done": "Kész.",
    },
    "en": {
        "app_title": "ELM327 Vehicle Capability Tester",
        "lang_label": "Language:",
        "btn_back": "‹ Back",
        "btn_next": "Next ›",
        "btn_stop": "Stop",
        "btn_log": "Detailed log",
        "ready": "Ready.",
        "unknown": "unknown",
        "step1": "1. Preparation",
        "step2": "2. Connect the adapter",
        "step3": "3. Ignition on, engine off",
        "step4": "4. Start the engine",
        "step5": "5. Extended scan (optional)",
        "step6": "6. Rev-up log (optional)",
        "step7": "7. Done",
        "col_pid": "PID",
        "col_name": "Name",
        "col_off": "Ignition on, engine off",
        "col_idle": "Idle",
        "col_unit": "Unit",
        "s1_intro": "Welcome! This program reads data from your car's engine control unit (ECU) through an ELM327 OBD2 adapter and shows what the car can do. It only reads: it never changes or clears anything in the car.\n\nThe wizard guides you step by step. Small ⓘ marks next to the fields explain what they are for when you hover over them.",
        "s1_check_title": "Before you start, tick every item:",
        "s1_c1": "The car is outdoors, the handbrake is on and the gearbox is in neutral.",
        "s1_c2": "The laptop is plugged in and sleep mode is turned off.",
        "s1_c3": "I have the ELM327 adapter. If I also used it from a phone, I closed the phone app and turned off the phone's Bluetooth (the adapter can talk to one device at a time).",
        "s1_c4": "For a Bluetooth adapter I have already paired it with the laptop (Windows: Settings > Bluetooth & devices > Add device). For a WiFi adapter I know its network name.",
        "s1_safety": "Safety: never run the engine in a closed garage (exhaust gas!). Only measure while the car is stationary, never while driving.",
        "s1_hint": "The Next button becomes active once everything is ticked.",
        "s2_text": "1. Plug the adapter into the car's OBD2 socket (usually under the dashboard, near the steering wheel).\n2. For Bluetooth, press Refresh and choose the OUTGOING COM port. For a WiFi adapter, connect to the adapter's WiFi network and choose the WiFi option.\n3. Press Test connection. When the line between the Laptop and the Adapter turns green, continue.",
        "s2_conn_title": "Connection",
        "s2_mode_serial": "COM port (USB / Bluetooth)",
        "s2_mode_wifi": "WiFi adapter",
        "s2_refresh": "Refresh",
        "s2_baud": "Baud:",
        "s2_adv": "Advanced settings",
        "s2_dtc": "Read trouble codes",
        "s2_vin": "Read VIN",
        "s2_folder": "Save to:",
        "s2_test": "Test connection",
        "s2_pyserial_missing": "The pyserial package is missing, so COM ports cannot be listed.",
        "s2_install": "Install now",
        "dg_pc": "Laptop",
        "dg_adapter": "ELM327 adapter",
        "dg_car": "Car (ECU)",
        "tip_port": "For a paired Bluetooth adapter Windows creates two COM ports: an OUTGOING one and an Incoming one. Always use the Outgoing one. You can see which is which in Settings > Bluetooth & devices > More Bluetooth settings > COM Ports tab. You can also type it in, e.g. COM6.",
        "tip_baud": "Transfer speed between the adapter and the laptop. Auto tries the usual values. Only change it if Auto does not work.",
        "tip_wifi": "A WiFi adapter creates its own network. The address is usually 192.168.0.10:35000. While you are connected to it, the laptop has no internet.",
        "tip_dtc": "Reads the trouble codes stored in the ECU. Read-only, nothing is cleared.",
        "tip_vin": "Reads the vehicle identification number (VIN). Off by default so the log contains no personal identifier. Turn it on only if you really need it.",
        "tip_folder": "The program saves the log (raw.jsonl), the report (report.json) and the CSV file here.",
        "tip_test": "Opens the port and sends the adapter a reset (ATZ) command. It does not talk to the car yet, it only checks that the adapter is alive.",
        "conn_ok": "The adapter responds: {info}",
        "s3_text": "Now we work with the car. Goal: find out what the ECU can report and what the values are with the engine off.\n1. Turn the key to IGNITION ON (dashboard lights come on) but do NOT start the engine.\n2. On a diesel, wait until the glow plug light goes out.\n3. Press Start measurement. It takes about half a minute to a minute. Do not switch the ignition off meanwhile.",
        "s3_start": "Start measurement",
        "tip_s3_start": "Finds out which protocol the car speaks, which data (PIDs) the ECU supports and reads their current values. This is the baseline the running engine is compared to.",
        "st_ign_proto": "Link to the car (protocol)",
        "st_ign_pids": "Discovering supported data",
        "st_ign_values": "Reading values",
        "st_ign_multi": "Fast query test (2 values in 1 request)",
        "st_ign_info": "Vehicle identification data",
        "st_ign_dtc": "Reading trouble codes",
        "n_pids": "{n} supported items",
        "speed_txt": "about {v} queries/s",
        "multi_ok": "works",
        "multi_no": "not supported, querying one by one",
        "dtc_none": "no trouble codes",
        "hint_no_ecu": "The ECU did not respond. Is the ignition on? Is the adapter plugged in firmly?",
        "s4_text": "Now start the engine and let it idle.\n1. Start the engine. Battery voltage can dip during starting and cheap adapters may restart. That is fine: the program reconnects by itself.\n2. Do not touch the accelerator pedal.\n3. Press Start measurement. The idle values will appear next to the engine-off values in the table.",
        "s4_safety": "Safety: outdoors, handbrake on, gearbox in neutral!",
        "s4_start": "Start measurement",
        "tip_s4_start": "Reads the idle values (and the battery/alternator voltage) so they can be compared with the engine-off state.",
        "st_idle_volt": "Battery / alternator voltage",
        "st_idle_values": "Reading values (idle)",
        "st_idle_dtc": "Reading trouble codes",
        "s5_text": "This step is optional. Besides the standard data, an ECU may offer manufacturer-specific data. Here we ask for every Mode 21 identifier (00 to FF) and see which ones the ECU answers. The next step (rev-up log) can use the result.\n1. Keep the engine idling and do not touch the pedal.\n2. Press Start scan. It takes about 1-2 minutes, the progress bar shows how far it is.\n3. If you do not want it, just press Next.",
        "s5_header": "Request header (CAN address):",
        "tip_header": "The engine ECU is usually reachable at 7E0 (the reply comes on 7E8). If you do not know, leave 7E0.",
        "s5_start": "Start scan",
        "tip_s5_start": "Sends read-only requests (Mode 21), changes nothing. It sends many requests, so only do it with the car stationary and a healthy battery. The Stop button can interrupt it at any time.",
        "s5_result": "Result: {n} identifiers returned data, {m} more answered with an error code (e.g. protected or another format).",
        "scan_confirm_title": "Scan",
        "scan_confirm": "The scan sends many requests to the ECU.\nOnly do it with the car stationary, a healthy battery, outdoors.\nContinue?",
        "scan_progress": "Scanning: {a}/{b}",
        "s6_text": "This step is also optional, but it is what best reveals which data means what. The program shows a rev plan (idle, 1500, 2000, 2500 rpm, idle) and logs the data to a CSV file meanwhile.\n1. The engine should be warm (coolant above about 70 °C). Do not rev a cold engine.\n2. Handbrake on, gearbox in neutral, outdoors.\n3. Press Start log and follow the display: press the pedal slowly and steadily and hold the target speed until the counter runs out.\n4. The CSV is saved at the end.",
        "s6_ids": "Also log the Mode 21 identifiers (if a scan was done)",
        "tip_s6_ids": "If you found identifiers in the previous step, they are logged too. This lets us find out later which identifier matches which measured value.",
        "s6_start": "Start log",
        "tip_s6_start": "Takes about a minute and a half. The data goes to rev_log.csv in the save folder.",
        "cold_title": "Cold engine",
        "cold_msg": "The coolant temperature is {t} °C, the engine has not warmed up. Do not rev a cold engine.\nContinue?",
        "coach_ready": "Press Start log.",
        "coach_idle": "Idle - do not touch the pedal",
        "coach_rpm": "Hold {rpm} rpm",
        "coach_left": "Left: {s} s",
        "coach_now": "Engine speed: {rpm}",
        "coach_done": "The log is done.",
        "chart_rpm": "Engine speed",
        "chart_map": "MAP",
        "chart_maf": "MAF",
        "chart_rail": "Rail pressure",
        "s7_text": "Done! The results are in this folder:\n{path}\n\nSend the report.json file (and rev_log.csv if it was created). The VIN is not saved unless you turned it on. raw.jsonl is the complete raw log, only send it if asked.",
        "s7_text_nopath": "No measurement yet. Go back to step 2.",
        "s7_open": "Open folder",
        "s7_new": "Start a new measurement",
        "err_title": "Error",
        "err_prefix": "ERROR: ",
        "err_unexpected": "An unexpected error occurred. Details are in the log and in crash.txt.",
        "err_no_pyserial": "pyserial is missing. Use the Install now button in step 2.",
        "err_port_none": "No COM port selected. Press Refresh and choose one.",
        "err_port_open": "{port} cannot be opened: {err}\nAnother program (e.g. a phone app, another instance) may be using it, or you chose the wrong port (for Bluetooth use the Outgoing one).",
        "err_no_reply": "The adapter did not respond. Is it plugged into the car? Wrong port? Is the phone app still connected to it?",
        "err_wifi": "The WiFi adapter is not reachable ({err}). Did you connect to the adapter's WiFi network?",
        "err_header": "The header must be 3 hex characters, e.g. 7E0.",
        "err_folder": "Enter the save folder.",
        "err_wifi_addr": "Enter the WiFi address, e.g. 192.168.0.10:35000.",
        "log_open": "Opening {port}, {baud} baud...",
        "reconnecting": "The adapter does not respond, reconnecting...",
        "stopped": "Stopped. Results so far are saved.",
        "installing": "Installing pyserial, please wait...",
        "install_ok": "pyserial installed.",
        "install_fail": "Installation failed: {err}",
        "msg_done": "Done.",
    },
}


def set_lang(lang):
    global LANG
    LANG = lang if lang in STR else "hu"


def tr(key, **kw):
    s = STR.get(LANG, {}).get(key)
    if s is None:
        s = STR["hu"].get(key, key)
    return s.format(**kw) if kw else s


# =========================================================================== PROTOCOL
SAFE_SERVICES = {"01", "02", "03", "07", "09", "0A", "21", "22"}


def _u(b):
    return b[0] * 256 + b[1]


# PID -> (név HU, név EN, egység, hossz, dekódoló)
PIDS = {
    0x01: ("Állapot (hibajelző, hibakódok)", "Monitor status (MIL, DTC count)", "", 4, None),
    0x04: ("Motorterhelés", "Engine load", "%", 1, lambda b: b[0] * 100 / 255),
    0x05: ("Hűtővíz hőm.", "Coolant temp", "°C", 1, lambda b: b[0] - 40),
    0x0A: ("Üzemanyag nyomás", "Fuel pressure", "kPa", 1, lambda b: b[0] * 3),
    0x0B: ("MAP (szívócső nyomás)", "MAP (manifold pressure)", "kPa", 1, lambda b: b[0]),
    0x0C: ("Fordulatszám", "Engine speed", "rpm", 2, lambda b: _u(b) / 4),
    0x0D: ("Sebesség", "Vehicle speed", "km/h", 1, lambda b: b[0]),
    0x0E: ("Gyújtás előrehozás", "Timing advance", "°", 1, lambda b: b[0] / 2 - 64),
    0x0F: ("Szívólevegő hőm.", "Intake air temp", "°C", 1, lambda b: b[0] - 40),
    0x10: ("MAF (levegőtömeg)", "MAF (air mass)", "g/s", 2, lambda b: _u(b) / 100),
    0x11: ("Fojtószelep", "Throttle", "%", 1, lambda b: b[0] * 100 / 255),
    0x1C: ("OBD szabvány", "OBD standard", "", 1, None),
    0x1F: ("Motor üzemidő", "Run time", "s", 2, lambda b: _u(b)),
    0x21: ("Táv a hibajelző égése óta", "Distance with MIL on", "km", 2, lambda b: _u(b)),
    0x23: ("Rail nyomás", "Fuel rail pressure", "kPa", 2, lambda b: _u(b) * 10),
    0x2F: ("Tankszint", "Fuel level", "%", 1, lambda b: b[0] * 100 / 255),
    0x33: ("Külső légnyomás", "Barometric pressure", "kPa", 1, lambda b: b[0]),
    0x42: ("Vezérlő feszültség", "Control module voltage", "V", 2, lambda b: _u(b) / 1000),
    0x46: ("Külső hőm.", "Ambient temp", "°C", 1, lambda b: b[0] - 40),
    0x49: ("Gázpedál D", "Accelerator pedal D", "%", 1, lambda b: b[0] * 100 / 255),
    0x5C: ("Olajhőm.", "Oil temp", "°C", 1, lambda b: b[0] - 40),
    0x5E: ("Üzemanyag-fogyasztás", "Fuel rate", "L/h", 2, lambda b: _u(b) / 20),
    0x62: ("Tényleges nyomaték", "Actual torque", "%", 1, lambda b: b[0] - 125),
    0x63: ("Referencia nyomaték", "Reference torque", "Nm", 2, lambda b: _u(b)),
}


def pid_name(pid):
    e = PIDS.get(pid)
    if not e:
        return tr("unknown")
    return e[0] if LANG == "hu" else e[1]


def pid_value(pid, data):
    e = PIDS.get(pid)
    if e and e[4] and len(data) >= e[3]:
        return round(e[4](data), 3)
    return None


class Stopped(Exception):
    pass


class ProbeError(Exception):
    pass


class SerialTransport:
    def __init__(self, port, baud):
        if serial is None:
            raise ProbeError(tr("err_no_pyserial"))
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
    def __init__(self, transport, logfile, stop, emit=None):
        self.t = transport
        self.log = logfile
        self.stop = stop
        self.emit = emit
        self.verbose = True
        self.last_ms = 0
        self.header = None      # None = alapértelmezett (funkcionális 7DF)
        self.st = 0x32          # ATST alapérték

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
            lines = lines[1:]  # visszhang
        ms = int((time.time() - t0) * 1000)
        self.last_ms = ms
        if self.log:
            self.log.write(json.dumps(
                {"ts": datetime.datetime.now().isoformat(timespec="milliseconds"),
                 "cmd": cmd, "resp": lines, "ms": ms}, ensure_ascii=False) + "\n")
            self.log.flush()
        if self.emit and self.verbose:
            self.emit("log", "> %s  ->  %s  [%d ms]" % (cmd, " | ".join(lines) if lines else "-", ms))
        return lines

    def init(self):
        out = {}
        self.cmd("ATZ", 3.0)
        # ATS1: a szóközök kellenek a megbízható feldolgozáshoz
        for c in ("ATE0", "ATL0", "ATS1", "ATH1", "ATAT1"):
            out[c] = self.cmd(c)
        self.header = None
        self.st = 0x32
        return out

    def warmup(self):
        self.cmd("ATSP0")
        return self.cmd("0100", 12.0)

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


# ---- válasz-feldolgozás
def parse_line(line):
    """-> (fejléc vagy None, bájtok) vagy None"""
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
    """CAN (ISO-TP) keretek összefűzése. -> [(fejléc, adatbájtok)]"""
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
    for hdr in buf:  # csonka válasz
        msgs.append((hdr, buf[hdr]))
    return msgs


def _legacy_bytes(line):
    if not re.fullmatch(r"[0-9A-Fa-f\s:]+", line):
        return []
    return [int(t, 16) for t in re.split(r"[\s:]+", line) if len(t) == 2]


def find_resp(lines, sid, id_bytes):
    """Pozitív válasz adatbájtjai vagy None."""
    marker = [sid + 0x40] + id_bytes
    for _h, p in parse_messages(lines):
        if p[:len(marker)] == marker:
            return p[len(marker):]
    for l in lines:  # nem CAN protokollok
        b = _legacy_bytes(l)
        for i in range(len(b) - len(marker) + 1):
            if b[i:i + len(marker)] == marker:
                return b[i + len(marker):]
    return None


def find_nrc(lines, sid):
    for _h, p in parse_messages(lines):
        if len(p) >= 3 and p[0] == 0x7F and p[1] == sid:
            return p[2]
    return None


def parse_multi01(lines):
    """01 xx yy kérés válasza -> {pid: bájtok}"""
    out = {}
    for _h, p in parse_messages(lines):
        if p and p[0] == 0x41:
            i = 1
            while i < len(p) and p[i] in PIDS:
                pid, n = p[i], PIDS[p[i]][3]
                if i + 1 + n > len(p):
                    break
                out[pid] = p[i + 1:i + 1 + n]
                i += 1 + n
    return out


def decode_dtcs(lines):
    codes = []
    for _h, p in parse_messages(lines):
        if p and p[0] == 0x43 and len(p) >= 2:
            body = p[2:2 + 2 * p[1]]
            for i in range(0, len(body) - 1, 2):
                b1, b2 = body[i], body[i + 1]
                if b1 == 0 and b2 == 0:
                    continue
                codes.append("%s%d%X%02X" % ("PCBU"[(b1 >> 6) & 3], (b1 >> 4) & 3, b1 & 0xF, b2))
    return codes


def is_text(data):
    return (len(data) >= 3 and all(0x20 <= b <= 0x7E for b in data)
            and any(chr(b).isalnum() for b in data))


# ---- mérési lépések
def adapter_info(elm):
    return {c: elm.cmd(c) for c in ("ATI", "AT@1", "AT@2", "ATRV")}


def probe_protocol(elm):
    elm.cmd("ATSP0")
    r = elm.cmd("0100", 12.0)
    ok = find_resp(r, 0x01, [0x00]) is not None
    return {"resp": r, "ok": ok, "protocol": elm.cmd("ATDP"), "protocol_num": elm.cmd("ATDPN")}


def supported_pids(elm):
    supported, base = set(), 0x00
    while base <= 0xE0:
        r = elm.cmd("01%02X" % base, 6.0)
        d = find_resp(r, 0x01, [base])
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


def read_mode01(elm, pids, repeat, out, emit):
    times = []
    for pid in pids:
        entry = {"name": pid_name(pid), "samples": []}
        out["%02X" % pid] = entry
        for _ in range(repeat):
            r = elm.cmd("01%02X" % pid, 3.0)
            times.append(elm.last_ms)
            d = find_resp(r, 0x01, [pid])
            if d is None:
                continue
            sample = {"raw": " ".join("%02X" % x for x in d)}
            v = pid_value(pid, d)
            if v is not None:
                sample["value"] = v
                sample["unit"] = PIDS[pid][2]
            entry["samples"].append(sample)
            emit("pid", {"pid": "%02X" % pid, "value": sample.get("value", ""),
                         "unit": sample.get("unit", ""), "raw": sample["raw"]})
    if times:
        avg = sum(times) / len(times)
        return {"avg_ms_per_request": round(avg, 1), "approx_pid_per_s": round(1000 / avg, 1) if avg else None}
    return {}


def test_multi_pid(elm, pids):
    cand = [p for p in (0x0C, 0x0B, 0x05, 0x0D, 0x0F) if p in pids][:2]
    if len(cand) < 2:
        return {"tested": False, "ok": False}
    req = "01" + "".join("%02X" % p for p in cand)
    r = elm.cmd(req, 5.0)
    got = parse_multi01(r)
    return {"tested": True, "request": req, "ok": all(p in got for p in cand), "resp": r}


def read_mode09(elm, vin):
    out = {}
    for pid in (0x00, 0x04, 0x06, 0x0A, 0x02):
        if pid == 0x02 and not vin:
            continue
        out["09%02X" % pid] = elm.cmd("09%02X" % pid, 6.0)
    return out


def read_dtcs(elm):
    raw = {c: elm.cmd(c, 6.0) for c in ("03", "07", "0A")}
    return {"raw": raw, "stored": decode_dtcs(raw["03"]), "pending": decode_dtcs(raw["07"])}


def read_local_id(elm, lid, sid=0x21):
    """Mode 21 (KWP helyi azonosító) olvasás 'várj' (78) kezeléssel.
    -> (állapot: ok/nrc/none, adat vagy NRC, [(másik_azonosító, adat)])"""
    req = "%02X%02X" % (sid, lid)
    lines = elm.cmd(req, 2.0)
    extras = []

    def collect(ls):
        for _h, p in parse_messages(ls):
            if len(p) >= 2 and p[0] == sid + 0x40 and p[1] != lid:
                extras.append((p[1], p[2:]))

    collect(lines)
    data = find_resp(lines, sid, [lid])
    if data is not None:
        return "ok", data, extras
    nrc = find_nrc(lines, sid)
    if nrc == 0x78:  # az ECU még dolgozik: hosszabb várakozással újrakérjük
        old = elm.st
        elm.set_timeout(0xFF)
        try:
            lines = elm.cmd(req, 3.0)
        finally:
            elm.set_timeout(old, force=True)
        collect(lines)
        data = find_resp(lines, sid, [lid])
        if data is not None:
            return "ok", data, extras
        nrc = find_nrc(lines, sid)
    if nrc is not None:
        return "nrc", nrc, extras
    return "none", None, extras


# =========================================================================== SESSION
class Session:
    def __init__(self, cfg, emit):
        self.cfg = cfg
        self.emit = emit
        self.stop = threading.Event()
        self.elm = None
        self.logfile = None
        self.outdir = None
        self.supported = []
        self.hits = {}
        self.scan_header = "7E0"
        self.report = {"app": "elm_probe_wizard " + APP_VERSION,
                       "started": datetime.datetime.now().isoformat(timespec="seconds"),
                       "config": {k: v for k, v in cfg.items() if k != "out"}}

    def ensure_out(self):
        if self.outdir is None:
            self.outdir = pathlib.Path(self.cfg["out"]) / datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
            self.outdir.mkdir(parents=True, exist_ok=True)
            self.logfile = open(self.outdir / "raw.jsonl", "a", encoding="utf-8")
            if self.elm:
                self.elm.log = self.logfile
            self.emit("outdir", str(self.outdir))
        return self.outdir

    def connect(self):
        cfg = self.cfg
        if self.elm:
            self.elm.t.close()
            self.elm = None
        if cfg["mode"] == "wifi":
            host, _, port = cfg["wifi"].partition(":")
            try:
                t = TcpTransport(host.strip(), int(port or 35000))
            except (OSError, ValueError) as e:
                raise ProbeError(tr("err_wifi", err=e))
            elm = Elm(t, self.logfile, self.stop, self.emit)
            if not elm.cmd("ATZ", 4.0):
                t.close()
                raise ProbeError(tr("err_no_reply"))
            self.elm = elm
            return
        if serial is None:
            raise ProbeError(tr("err_no_pyserial"))
        if not cfg["port"]:
            raise ProbeError(tr("err_port_none"))
        bauds = [int(cfg["baud"])] if cfg["baud"] != "Auto" else [38400, 115200, 9600, 230400, 500000]
        for baud in bauds:
            self.emit("log", tr("log_open", port=cfg["port"], baud=baud))
            try:
                t = SerialTransport(cfg["port"], baud)
            except Exception as e:  # noqa: BLE001
                raise ProbeError(tr("err_port_open", port=cfg["port"], err=e))
            elm = Elm(t, self.logfile, self.stop, self.emit)
            try:
                lines = elm.cmd("ATZ", 3.5)
            except Stopped:
                t.close()
                raise
            if any(k in l.upper() for l in lines for k in ("ELM", "OBD", "OK")):
                self.elm = elm
                return
            t.close()
        raise ProbeError(tr("err_no_reply"))

    def reconnect(self):
        last = None
        for _ in range(6):
            try:
                self.connect()
                self.elm.init()
                if self.logfile:
                    self.elm.log = self.logfile
                return
            except ProbeError as e:
                last = e
                for _i in range(20):
                    if self.stop.is_set():
                        raise Stopped()
                    time.sleep(0.1)
        raise last

    def reinit(self, warm=True):
        """Minden fázis elején: él-e az adapter, és a beállítások (echo, szóköz, fejléc) rendben vannak-e."""
        if self.elm is None or not self.elm.alive():
            self.emit("log", tr("reconnecting"))
            self.reconnect()
        else:
            self.elm.init()
        if warm:
            self.elm.warmup()

    def save(self):
        if self.outdir is not None:
            (self.outdir / "report.json").write_text(
                json.dumps(self.report, indent=2, ensure_ascii=False), encoding="utf-8")

    def close(self):
        if self.elm:
            self.elm.t.close()
        if self.logfile:
            try:
                self.logfile.close()
            except Exception:  # noqa: BLE001
                pass


def stage_fn(s, phase):
    def stage(sid, state, detail=""):
        s.emit("stage", {"phase": phase, "id": sid, "state": state, "detail": detail})
    return stage


def phase_connect(s):
    s.emit("link", {"pc_adapter": "work", "adapter_ecu": "idle"})
    s.connect()
    elm = s.elm
    s.ensure_out()
    s.report["init"] = elm.init()
    info = adapter_info(elm)
    s.report["adapter"] = info
    cap = s.cfg["wifi"] if s.cfg["mode"] == "wifi" else s.cfg["port"]
    s.emit("link", {"pc_adapter": "ok", "cap1": cap})
    ati = (info.get("ATI") or [""])[0]
    volt = (info.get("ATRV") or [""])[0]
    s.emit("conn_ok", ("%s  %s" % (ati, volt)).strip())
    return True


def phase_ign(s):
    st = stage_fn(s, "ign")
    s.reinit(warm=False)
    elm = s.elm
    s.emit("link", {"adapter_ecu": "work"})
    st("proto", "run")
    prot = probe_protocol(elm)
    s.report["protocol"] = prot
    if not prot["ok"]:
        s.emit("link", {"adapter_ecu": "fail"})
        st("proto", "fail", tr("hint_no_ecu"))
        return False
    s.emit("link", {"adapter_ecu": "ok", "cap2": " / ".join(prot["protocol"])})
    st("proto", "ok", " / ".join(prot["protocol"]))

    st("pids", "run")
    s.supported = supported_pids(elm)
    s.report["mode01_supported"] = ["%02X" % p for p in s.supported]
    st("pids", "ok", tr("n_pids", n=len(s.supported)))

    st("values", "run")
    vals = {}
    s.report["ign_values"] = vals
    timing = read_mode01(elm, s.supported, 3, vals, lambda k, p: s.emit(k, dict(p, col="off")))
    s.report["timing"] = timing
    st("values", "ok", tr("speed_txt", v=timing.get("approx_pid_per_s", "?")))
    s.report["voltage_ign"] = elm.cmd("ATRV")

    st("multi", "run")
    m = test_multi_pid(elm, s.supported)
    s.report["multi_pid"] = m
    st("multi", "ok" if m.get("ok") else "warn", tr("multi_ok") if m.get("ok") else tr("multi_no"))

    st("info", "run")
    s.report["mode09"] = read_mode09(elm, s.cfg["vin"])
    st("info", "ok")

    if s.cfg["dtc"]:
        st("dtc", "run")
        d = read_dtcs(elm)
        s.report["dtc"] = d
        codes = d["stored"] + d["pending"]
        st("dtc", "ok" if not codes else "warn", ", ".join(codes) if codes else tr("dtc_none"))
    else:
        st("dtc", "ok", "-")
    return True


def phase_idle(s):
    st = stage_fn(s, "idle")
    s.reinit(warm=True)
    elm = s.elm
    s.emit("link", {"adapter_ecu": "work"})
    if not s.supported:
        s.supported = supported_pids(elm)
        s.report["mode01_supported"] = ["%02X" % p for p in s.supported]
    if not s.supported:
        s.emit("link", {"adapter_ecu": "fail"})
        st("values", "fail", tr("hint_no_ecu"))
        return False
    s.emit("link", {"adapter_ecu": "ok"})

    st("volt", "run")
    v = elm.cmd("ATRV")
    s.report["voltage_idle"] = v
    st("volt", "ok", v[0] if v else "")

    st("values", "run")
    vals = {}
    s.report["idle_values"] = vals
    timing = read_mode01(elm, s.supported, 3, vals, lambda k, p: s.emit(k, dict(p, col="idle")))
    s.report["timing_idle"] = timing
    st("values", "ok", tr("speed_txt", v=timing.get("approx_pid_per_s", "?")))

    if s.cfg["dtc"]:
        st("dtc", "run")
        d = read_dtcs(elm)
        s.report["dtc_idle"] = d
        codes = d["stored"] + d["pending"]
        st("dtc", "ok" if not codes else "warn", ", ".join(codes) if codes else tr("dtc_none"))
    else:
        st("dtc", "ok", "-")
    return True


def phase_scan(s, header="7E0"):
    s.reinit(warm=True)
    elm = s.elm
    s.scan_header = header
    hits, nrcs, total = {}, {}, 0
    elm.verbose = False
    try:
        elm.set_timeout(0x19)
        elm.ensure_header(header)
        for lid in range(0x100):
            status, val, extras = read_local_id(elm, lid)
            total += 1
            if status == "ok":
                hits["%02X" % lid] = " ".join("%02X" % x for x in val)
                s.emit("log", "21%02X -> %s" % (lid, hits["%02X" % lid]))
            elif status == "nrc" and val != 0x31:
                nrcs["%02X" % lid] = "%02X" % val
            for eid, edata in extras:
                hits.setdefault("%02X" % eid, " ".join("%02X" % x for x in edata))
            s.emit("progress", (lid + 1, 256))
    finally:
        elm.verbose = True
        try:
            elm.ensure_header(None, force=True)
            elm.set_timeout(0x32, force=True)
        except Exception:  # noqa: BLE001
            pass
    s.hits = hits
    s.report["scan21"] = {"header": header, "requests": total, "hits": dict(sorted(hits.items())),
                          "other_nrc": nrcs}
    s.emit("scan_result", {"n": len(hits), "m": len(nrcs)})
    return True


DEFAULT_PLAN = [("coach_idle", None, 15), ("coach_rpm", 1500, 20), ("coach_rpm", 2000, 20),
                ("coach_rpm", 2500, 20), ("coach_idle", None, 15)]
EXTRA_COLS = {0x10: "maf_gs", 0x23: "rail_kpa", 0x04: "load_pct", 0x05: "coolant_c",
              0x0F: "iat_c", 0x0D: "speed_kmh", 0x11: "throttle_pct"}


def phase_log(s, use_ids=True, plan=None):
    plan = plan or DEFAULT_PLAN
    s.reinit(warm=True)
    elm = s.elm
    elm.verbose = False
    multi_ok = s.report.get("multi_pid", {}).get("ok", True)
    ids = []
    if use_ids:
        for k, v in sorted(s.hits.items()):
            try:
                data = list(bytes.fromhex(v.replace(" ", "")))
            except ValueError:
                continue
            if not is_text(data):
                ids.append(int(k, 16))
    extra_pids = [p for p in EXTRA_COLS if p in s.supported]
    items = [("pid", p) for p in extra_pids] + [("lid", i) for i in ids]
    cols = ["t_s", "phase", "target_rpm", "rpm", "map_kpa", "batt_v"] + \
           [EXTRA_COLS[p] for p in extra_pids] + ["id_%02X" % i for i in ids]
    path = s.ensure_out() / "rev_log.csv"
    last, idx, it, t0 = {}, 0, 0, time.time()
    try:
        with open(path, "w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=cols, restval="")
            w.writeheader()
            for pi, (label, target, secs) in enumerate(plan):
                t_end = time.time() + secs
                while time.time() < t_end:
                    elm.ensure_header(None)
                    if multi_ok:
                        got = parse_multi01(elm.cmd("010C0B", 3.0))
                    else:
                        got = {}
                        for p in (0x0C, 0x0B):
                            d = find_resp(elm.cmd("01%02X" % p, 3.0), 0x01, [p])
                            if d:
                                got[p] = d
                    if 0x0C in got:
                        last["rpm"] = pid_value(0x0C, got[0x0C])
                    if 0x0B in got:
                        last["map_kpa"] = pid_value(0x0B, got[0x0B])
                    if items:
                        kind, key = items[idx % len(items)]
                        idx += 1
                        if kind == "pid":
                            elm.ensure_header(None)
                            d = find_resp(elm.cmd("01%02X" % key, 3.0), 0x01, [key])
                            if d:
                                last[EXTRA_COLS[key]] = pid_value(key, d)
                        else:
                            elm.ensure_header(s.scan_header)
                            status, val, _x = read_local_id(elm, key)
                            if status == "ok":
                                last["id_%02X" % key] = " ".join("%02X" % x for x in val)
                    it += 1
                    if it % 10 == 0:
                        m = re.search(r"[\d.]+", " ".join(elm.cmd("ATRV")) or "")
                        if m:
                            last["batt_v"] = float(m.group(0))
                    row = {"t_s": round(time.time() - t0, 2), "phase": pi,
                           "target_rpm": target if target else ""}
                    row.update(last)
                    w.writerow(row)
                    fh.flush()
                    s.emit("sample", {"t": row["t_s"], "phase": pi, "label": label, "target": target,
                                      "left": max(0, int(t_end - time.time())),
                                      "rpm": last.get("rpm"), "map": last.get("map_kpa"),
                                      "maf": last.get("maf_gs"), "rail": last.get("rail_kpa")})
    finally:
        elm.verbose = True
        try:
            elm.ensure_header(None, force=True)
        except Exception:  # noqa: BLE001
            pass
    s.report["rev_log"] = {"file": path.name, "plan": [[a, b, c] for a, b, c in plan],
                           "logged_ids": ["%02X" % i for i in ids], "extra_pids": ["%02X" % p for p in extra_pids]}
    s.emit("log", tr("coach_done"))
    return True


PHASES = {"connect": phase_connect, "ign": phase_ign, "idle": phase_idle, "scan": phase_scan, "log": phase_log}


def run_phase(s, name, kw):
    ok = False
    try:
        ok = bool(PHASES[name](s, **kw))
    except Stopped:
        s.emit("log", tr("stopped"))
    except ProbeError as e:
        s.emit("log", tr("err_prefix") + str(e))
        if name == "connect":
            s.emit("link", {"pc_adapter": "fail"})
        s.emit("error", str(e))
    except Exception:  # noqa: BLE001
        tb = traceback.format_exc()
        try:
            (s.ensure_out() / "crash.txt").write_text(tb, encoding="utf-8")
        except Exception:  # noqa: BLE001
            pass
        s.emit("log", tr("err_prefix") + "\n" + tb)
        s.emit("error", tr("err_unexpected"))
    finally:
        try:
            s.save()
        except Exception:  # noqa: BLE001
            pass
        s.emit("phase_end", {"phase": name, "ok": ok})


# =========================================================================== SETTINGS
SETTINGS_FILE = pathlib.Path.home() / ".elm_probe_wizard.json"


def load_settings():
    try:
        return json.loads(SETTINGS_FILE.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return {}


def save_settings(d):
    try:
        SETTINGS_FILE.write_text(json.dumps(d), encoding="utf-8")
    except Exception:  # noqa: BLE001
        pass


# =========================================================================== GUI
C_HEAD, C_SIDE, C_ACTIVE = "#1f2937", "#f3f4f6", "#dbeafe"
C_OK, C_RUN, C_WARN, C_FAIL, C_WAIT = "#16a34a", "#2563eb", "#d97706", "#dc2626", "#9ca3af"
STATE_COLOR = {"wait": C_WAIT, "run": C_RUN, "ok": C_OK, "warn": C_WARN, "fail": C_FAIL}
STAGES = {
    "ign": ["proto", "pids", "values", "multi", "info", "dtc"],
    "idle": ["volt", "values", "dtc"],
}
CHART_SERIES = [("rpm", "chart_rpm", "#2563eb", 0, 3500), ("map", "chart_map", "#dc2626", 80, 250),
                ("maf", "chart_maf", "#16a34a", 0, 60), ("rail", "chart_rail", "#7c3aed", 0, 160000)]
STEP_COUNT = 7


def create_app():
    import tkinter as tk
    from tkinter import messagebox, ttk

    F_BODY = ("Segoe UI", 10)
    F_BOLD = ("Segoe UI", 10, "bold")
    F_H1 = ("Segoe UI", 15, "bold")
    F_SMALL = ("Segoe UI", 9)
    F_INFO = ("Segoe UI Symbol", 11, "bold")

    class Tooltip:
        def __init__(self, widget, key):
            self.w, self.key, self.tip = widget, key, None
            widget.bind("<Enter>", self.show)
            widget.bind("<Leave>", self.hide)
            widget.bind("<ButtonPress>", self.hide)

        def show(self, _e=None):
            if self.tip:
                return
            x = self.w.winfo_rootx() + 16
            y = self.w.winfo_rooty() + self.w.winfo_height() + 4
            self.tip = tk.Toplevel(self.w)
            self.tip.wm_overrideredirect(True)
            self.tip.wm_geometry("+%d+%d" % (x, y))
            tk.Label(self.tip, text=tr(self.key), justify="left", wraplength=360, bg="#fffbe6", fg="#222",
                     relief="solid", borderwidth=1, padx=8, pady=6, font=F_SMALL).pack()

        def hide(self, _e=None):
            if self.tip:
                self.tip.destroy()
                self.tip = None

    class Chart:
        def __init__(self, canvas):
            self.c, self.data = canvas, []

        def clear(self):
            self.data = []
            self.redraw()

        def add(self, sample):
            self.data.append(sample)
            self.data = self.data[-600:]
            self.redraw()

        def redraw(self):
            c = self.c
            c.delete("all")
            w = int(c.winfo_width() or 640)
            h = int(c.winfo_height() or 220)
            if w < 80:
                w = 640
            pad, bottom = 12, h - 26
            c.create_rectangle(pad, 8, w - pad, bottom, outline="#d1d5db")
            n = len(self.data)
            for i, (key, lk, color, lo, hi) in enumerate(CHART_SERIES):
                c.create_text(pad + i * 130, h - 12, anchor="w", text="■ " + tr(lk), fill=color, font=F_SMALL)
                pts = []
                for j, d in enumerate(self.data):
                    v = d.get(key)
                    if v is None:
                        continue
                    x = pad + (w - 2 * pad) * j / max(n - 1, 1)
                    y = bottom - (min(max(v, lo), hi) - lo) / float(hi - lo) * (bottom - 12)
                    pts += [x, y]
                if len(pts) >= 4:
                    c.create_line(*pts, fill=color, width=2)

    class App(tk.Tk):
        def __init__(self):
            super().__init__()
            self.settings = load_settings()
            set_lang(self.settings.get("lang", "hu"))
            self.geometry("1080x800")
            self.minsize(960, 700)
            self.q = queue.Queue()
            self.session = None
            self.running = False
            self.cur = 0
            self.done = set()
            self.connected = False
            self.outdir_text = ""
            self.pid_data = {}
            self.stage_state = {}
            self.stage_widgets = {}
            self.link = {"pc_adapter": "idle", "adapter_ecu": "idle", "cap1": "", "cap2": ""}
            self.log_lines = []
            self.bind_list = []
            self.wrap_labels = []
            self.trees = []
            self.action_btns = []
            self.scan_counts = None
            self.coach_state = {"rpm": None, "target": None, "left": 0, "label": "coach_ready"}
            self.v_mode = tk.StringVar(value=self.settings.get("mode", "serial"))
            self.v_port = tk.StringVar(value=self.settings.get("port", ""))
            self.v_baud = tk.StringVar(value="Auto")
            self.v_wifi = tk.StringVar(value="192.168.0.10:35000")
            self.v_dtc = tk.BooleanVar(value=True)
            self.v_vin = tk.BooleanVar(value=False)
            self.v_out = tk.StringVar(value=str(pathlib.Path.home() / "elm_probe_logs"))
            self.v_header = tk.StringVar(value="7E0")
            self.v_logids = tk.BooleanVar(value=True)
            self.check_vars = [tk.BooleanVar(value=False) for _ in range(4)]
            self._build()
            self.refresh_ports()
            self._refresh_texts()
            self.show_step(0)
            self.protocol("WM_DELETE_WINDOW", self.on_close)
            self.after(100, self._poll)

        # ---------------------------------------------------------------- helpers
        def reg(self, widget, key, opt="text"):
            self.bind_list.append((widget, key, opt))
            widget.configure(**{opt: tr(key)})
            return widget

        def text_label(self, parent, key, **kw):
            lbl = tk.Label(parent, justify="left", anchor="w", wraplength=720, font=F_BODY, **kw)
            self.reg(lbl, key)
            self.wrap_labels.append(lbl)
            return lbl

        def info(self, parent, key):
            lbl = tk.Label(parent, text="ⓘ", fg="#1f6feb", cursor="question_arrow", font=F_INFO)
            Tooltip(lbl, key)
            return lbl

        def button(self, parent, key, command, action=False):
            b = ttk.Button(parent, command=command)
            self.reg(b, key)
            if action:
                self.action_btns.append(b)
            return b

        def _on_resize(self, ev):
            w = max(360, ev.width - 40)
            for lbl in self.wrap_labels:
                lbl.configure(wraplength=w)

        # ---------------------------------------------------------------- layout
        def _build(self):
            style = ttk.Style(self)
            try:
                style.theme_use("vista" if sys.platform.startswith("win") else "clam")
            except tk.TclError:
                pass
            head = tk.Frame(self, bg=C_HEAD)
            head.pack(side="top", fill="x")
            self.reg(tk.Label(head, font=("Segoe UI", 13, "bold"), bg=C_HEAD, fg="white", padx=12, pady=8),
                     "app_title").pack(side="left")
            lang = tk.Frame(head, bg=C_HEAD)
            lang.pack(side="right", padx=10)
            self.reg(tk.Label(lang, bg=C_HEAD, fg="#cbd5e1", font=F_SMALL), "lang_label").pack(side="left", padx=4)
            for code in ("hu", "en"):
                ttk.Button(lang, text=code.upper(), width=4,
                           command=lambda c=code: self.set_language(c)).pack(side="left", padx=2)

            self.nav = tk.Frame(self, pady=6)
            self.nav.pack(side="bottom", fill="x")
            self.logframe = tk.Frame(self)
            self.logbox = tk.Text(self.logframe, height=9, wrap="none", font=("Consolas", 9), state="disabled")
            lsb = ttk.Scrollbar(self.logframe, orient="vertical", command=self.logbox.yview)
            self.logbox.configure(yscrollcommand=lsb.set)
            self.logbox.pack(side="left", fill="both", expand=True)
            lsb.pack(side="right", fill="y")
            self.log_visible = False

            self.btn_back = self.button(self.nav, "btn_back", self.go_back)
            self.btn_back.pack(side="left", padx=10)
            self.btn_log = self.button(self.nav, "btn_log", self.toggle_log)
            self.btn_log.pack(side="left", padx=4)
            self.status = tk.Label(self.nav, anchor="w", font=F_SMALL, fg="#374151")
            self.status.pack(side="left", padx=12, fill="x", expand=True)
            self.btn_next = self.button(self.nav, "btn_next", self.go_next)
            self.btn_next.pack(side="right", padx=10)
            self.btn_stop = self.button(self.nav, "btn_stop", self.stop_run)
            self.btn_stop.pack(side="right", padx=4)
            self.btn_stop.configure(state="disabled")

            body = tk.Frame(self)
            body.pack(side="top", fill="both", expand=True)
            side = tk.Frame(body, width=240, bg=C_SIDE)
            side.pack(side="left", fill="y")
            side.pack_propagate(False)
            self.step_lbls = []
            for _i in range(STEP_COUNT):
                lbl = tk.Label(side, anchor="w", justify="left", padx=12, pady=9, bg=C_SIDE,
                               font=F_BODY, wraplength=215)
                lbl.pack(fill="x")
                self.step_lbls.append(lbl)
            self.content = tk.Frame(body)
            self.content.pack(side="left", fill="both", expand=True, padx=16, pady=10)
            self.content.bind("<Configure>", self._on_resize)

            self.frames = []
            builders = [self._step1, self._step2, self._step3, self._step4, self._step5, self._step6, self._step7]
            for i, b in enumerate(builders):
                f = tk.Frame(self.content)
                self.reg(tk.Label(f, font=F_H1, anchor="w"), "step%d" % (i + 1)).pack(fill="x", pady=(0, 8))
                b(f)
                self.frames.append(f)

        # ---------------------------------------------------------------- steps
        def _step1(self, f):
            self.text_label(f, "s1_intro").pack(fill="x", pady=(0, 10))
            self.reg(tk.Label(f, font=F_BOLD, anchor="w"), "s1_check_title").pack(fill="x")
            for i, key in enumerate(("s1_c1", "s1_c2", "s1_c3", "s1_c4")):
                cb = tk.Checkbutton(f, variable=self.check_vars[i], command=self.update_nav, justify="left",
                                    anchor="w", wraplength=720, font=F_BODY)
                self.reg(cb, key)
                self.wrap_labels.append(cb)
                cb.pack(fill="x", pady=2)
            self.text_label(f, "s1_safety", fg=C_FAIL).pack(fill="x", pady=(12, 4))
            self.text_label(f, "s1_hint", fg="#6b7280").pack(fill="x")

        def _step2(self, f):
            self.text_label(f, "s2_text").pack(fill="x", pady=(0, 6))
            self.pyserial_box = tk.Frame(f)
            self.pyserial_msg = tk.Label(self.pyserial_box, fg=C_FAIL, font=F_BODY)
            self.reg(self.pyserial_msg, "s2_pyserial_missing")
            self.pyserial_msg.pack(side="left")
            self.button(self.pyserial_box, "s2_install", self.install_pyserial).pack(side="left", padx=8)
            self.pyserial_box.pack(fill="x", pady=2)

            conn = ttk.LabelFrame(f, padding=6)
            self.reg(conn, "s2_conn_title")
            conn.pack(fill="x", pady=4)
            r0 = tk.Frame(conn)
            r0.pack(fill="x", pady=2)
            rb = ttk.Radiobutton(r0, variable=self.v_mode, value="serial")
            self.reg(rb, "s2_mode_serial")
            rb.pack(side="left")
            self.port_cb = ttk.Combobox(r0, textvariable=self.v_port, width=46)
            self.port_cb.pack(side="left", padx=6)
            self.button(r0, "s2_refresh", self.refresh_ports).pack(side="left")
            self.info(r0, "tip_port").pack(side="left", padx=4)
            self.reg(tk.Label(r0, font=F_BODY), "s2_baud").pack(side="left", padx=(12, 2))
            ttk.Combobox(r0, textvariable=self.v_baud, width=8, state="readonly",
                         values=["Auto", "38400", "115200", "9600", "230400", "500000"]).pack(side="left")
            self.info(r0, "tip_baud").pack(side="left", padx=4)
            r1 = tk.Frame(conn)
            r1.pack(fill="x", pady=2)
            rb2 = ttk.Radiobutton(r1, variable=self.v_mode, value="wifi")
            self.reg(rb2, "s2_mode_wifi")
            rb2.pack(side="left")
            ttk.Entry(r1, textvariable=self.v_wifi, width=24).pack(side="left", padx=6)
            self.info(r1, "tip_wifi").pack(side="left", padx=4)

            adv = ttk.LabelFrame(f, padding=6)
            self.reg(adv, "s2_adv")
            adv.pack(fill="x", pady=4)
            a0 = tk.Frame(adv)
            a0.pack(fill="x")
            c1 = ttk.Checkbutton(a0, variable=self.v_dtc)
            self.reg(c1, "s2_dtc")
            c1.pack(side="left")
            self.info(a0, "tip_dtc").pack(side="left", padx=(2, 16))
            c2 = ttk.Checkbutton(a0, variable=self.v_vin)
            self.reg(c2, "s2_vin")
            c2.pack(side="left")
            self.info(a0, "tip_vin").pack(side="left", padx=2)
            a1 = tk.Frame(adv)
            a1.pack(fill="x", pady=(4, 0))
            self.reg(tk.Label(a1, font=F_BODY), "s2_folder").pack(side="left")
            ttk.Entry(a1, textvariable=self.v_out, width=60).pack(side="left", padx=6)
            self.info(a1, "tip_folder").pack(side="left")

            t = tk.Frame(f)
            t.pack(fill="x", pady=8)
            self.button(t, "s2_test", self.do_connect, action=True).pack(side="left")
            self.info(t, "tip_test").pack(side="left", padx=4)
            self.conn_status = tk.Label(t, font=F_BODY, anchor="w")
            self.conn_status.pack(side="left", padx=10)
            self.link_canvas = tk.Canvas(f, width=700, height=130, highlightthickness=0)
            self.link_canvas.pack(anchor="w", pady=4)
            self.draw_link()

        def _stage_list(self, parent, phase):
            box = tk.Frame(parent)
            for sid in STAGES[phase]:
                row = tk.Frame(box)
                row.pack(fill="x", pady=1)
                dot = tk.Label(row, text="●", fg=C_WAIT, font=("Segoe UI", 12), width=2)
                dot.pack(side="left")
                self.reg(tk.Label(row, anchor="w", font=F_BODY), "st_%s_%s" % (phase, sid)).pack(side="left")
                det = tk.Label(row, anchor="w", fg="#4b5563", font=F_SMALL)
                det.pack(side="left", padx=10)
                self.stage_widgets[(phase, sid)] = (dot, det)
                self.stage_state[(phase, sid)] = ("wait", "")
            return box

        def _make_tree(self, parent, height=8):
            fr = tk.Frame(parent)
            cols = ("pid", "name", "off", "idle", "unit")
            tv = ttk.Treeview(fr, columns=cols, show="headings", height=height)
            for c, w in zip(cols, (55, 260, 160, 100, 70)):
                tv.column(c, width=w, anchor="center" if c in ("off", "idle") else "w")
                tv.heading(c, text=tr("col_" + c))
            sb = ttk.Scrollbar(fr, orient="vertical", command=tv.yview)
            tv.configure(yscrollcommand=sb.set)
            tv.pack(side="left", fill="both", expand=True)
            sb.pack(side="right", fill="y")
            self.trees.append(tv)
            return fr

        def _measure_step(self, f, text_key, start_key, tip_key, cmd, phase, safety_key=None):
            self.text_label(f, text_key).pack(fill="x", pady=(0, 4))
            if safety_key:
                self.text_label(f, safety_key, fg=C_FAIL).pack(fill="x", pady=(0, 4))
            row = tk.Frame(f)
            row.pack(fill="x", pady=4)
            self.button(row, start_key, cmd, action=True).pack(side="left")
            self.info(row, tip_key).pack(side="left", padx=4)
            pb = ttk.Progressbar(row, mode="indeterminate", length=160)
            pb.pack(side="right")
            setattr(self, "pb_" + phase, pb)
            self._stage_list(f, phase).pack(fill="x", pady=4)
            self._make_tree(f).pack(fill="both", expand=True, pady=4)

        def _step3(self, f):
            self._measure_step(f, "s3_text", "s3_start", "tip_s3_start", self.do_ign, "ign")

        def _step4(self, f):
            self._measure_step(f, "s4_text", "s4_start", "tip_s4_start", self.do_idle, "idle", "s4_safety")

        def _step5(self, f):
            self.text_label(f, "s5_text").pack(fill="x", pady=(0, 6))
            r = tk.Frame(f)
            r.pack(fill="x", pady=4)
            self.reg(tk.Label(r, font=F_BODY), "s5_header").pack(side="left")
            ttk.Entry(r, textvariable=self.v_header, width=8).pack(side="left", padx=6)
            self.info(r, "tip_header").pack(side="left", padx=(0, 16))
            self.button(r, "s5_start", self.do_scan, action=True).pack(side="left")
            self.info(r, "tip_s5_start").pack(side="left", padx=4)
            self.scan_pb = ttk.Progressbar(f, mode="determinate", maximum=256, length=500)
            self.scan_pb.pack(anchor="w", pady=8)
            self.scan_lbl = tk.Label(f, anchor="w", font=F_BODY)
            self.scan_lbl.pack(fill="x")
            self.scan_res = tk.Label(f, anchor="w", justify="left", font=F_BOLD, wraplength=720)
            self.scan_res.pack(fill="x", pady=6)
            self.wrap_labels.append(self.scan_res)

        def _step6(self, f):
            self.text_label(f, "s6_text").pack(fill="x", pady=(0, 4))
            r = tk.Frame(f)
            r.pack(fill="x", pady=2)
            c = ttk.Checkbutton(r, variable=self.v_logids)
            self.reg(c, "s6_ids")
            c.pack(side="left")
            self.info(r, "tip_s6_ids").pack(side="left", padx=(2, 16))
            self.button(r, "s6_start", self.do_log, action=True).pack(side="left")
            self.info(r, "tip_s6_start").pack(side="left", padx=4)
            self.coach_title = tk.Label(f, anchor="w", font=("Segoe UI", 13, "bold"))
            self.coach_title.pack(fill="x", pady=(6, 0))
            self.coach_info = tk.Label(f, anchor="w", font=F_BODY, fg="#374151")
            self.coach_info.pack(fill="x")
            self.coach = tk.Canvas(f, height=46, highlightthickness=0)
            self.coach.pack(fill="x", pady=4)
            self.chart_canvas = tk.Canvas(f, height=230, highlightthickness=1, highlightbackground="#d1d5db")
            self.chart_canvas.pack(fill="both", expand=True, pady=4)
            self.chart = Chart(self.chart_canvas)
            self.draw_coach()

        def _step7(self, f):
            self.s7_lbl = tk.Label(f, anchor="w", justify="left", font=F_BODY, wraplength=720)
            self.s7_lbl.pack(fill="x", pady=6)
            self.wrap_labels.append(self.s7_lbl)
            r = tk.Frame(f)
            r.pack(fill="x", pady=8)
            self.button(r, "s7_open", self.open_out).pack(side="left", padx=(0, 8))
            self.button(r, "s7_new", self.new_measurement).pack(side="left")

        # ---------------------------------------------------------------- drawing
        def draw_link(self):
            c = self.link_canvas
            c.delete("all")
            col = {"idle": "#9ca3af", "work": C_RUN, "ok": C_OK, "fail": C_FAIL}
            for x, key in ((10, "dg_pc"), (285, "dg_adapter"), (560, "dg_car")):
                c.create_rectangle(x, 25, x + 130, 90, fill="#ffffff", outline="#374151", width=2)
                c.create_text(x + 65, 57, text=tr(key), font=F_BOLD, width=118)
            c.create_line(140, 57, 285, 57, fill=col[self.link["pc_adapter"]], width=6)
            c.create_line(415, 57, 560, 57, fill=col[self.link["adapter_ecu"]], width=6)
            c.create_text(212, 80, text=self.link.get("cap1", ""), font=F_SMALL, fill="#374151")
            c.create_text(487, 80, text=self.link.get("cap2", ""), font=F_SMALL, fill="#374151", width=140)

        def draw_coach(self):
            c = self.coach
            c.delete("all")
            w = int(c.winfo_width() or 700)
            if w < 80:
                w = 700
            mx = 3000.0
            st = self.coach_state
            c.create_rectangle(2, 8, w - 2, 36, fill="#f3f4f6", outline="#d1d5db")
            target, rpm = st["target"], st["rpm"]
            if target:
                x1 = 2 + (w - 4) * max(target - 150, 0) / mx
                x2 = 2 + (w - 4) * (target + 150) / mx
                c.create_rectangle(x1, 8, x2, 36, fill="#bbf7d0", outline="#86efac")
            if rpm is not None:
                good = target and abs(rpm - target) <= 150
                color = C_OK if good else (C_WARN if target else C_RUN)
                c.create_rectangle(2, 14, 2 + (w - 4) * min(rpm, mx) / mx, 30, fill=color, outline=color)
            for tick in range(0, 3001, 500):
                x = 2 + (w - 4) * tick / mx
                c.create_line(x, 36, x, 42, fill="#6b7280")
                c.create_text(x, 44, text=str(tick), font=("Segoe UI", 7), fill="#6b7280", anchor="n")

        def update_coach_texts(self):
            st = self.coach_state
            if st["label"] == "coach_rpm":
                self.coach_title.configure(text=tr("coach_rpm", rpm=st["target"]))
            else:
                self.coach_title.configure(text=tr(st["label"]))
            if st["rpm"] is not None:
                self.coach_info.configure(text="%s    %s" % (tr("coach_now", rpm=int(st["rpm"])),
                                                              tr("coach_left", s=st["left"])))
            else:
                self.coach_info.configure(text="")

        # ---------------------------------------------------------------- state rendering
        def set_stage(self, phase, sid, state, detail):
            self.stage_state[(phase, sid)] = (state, detail)
            w = self.stage_widgets.get((phase, sid))
            if w:
                w[0].configure(fg=STATE_COLOR.get(state, C_WAIT))
                w[1].configure(text=detail)

        def reset_stages(self, phase):
            for sid in STAGES[phase]:
                self.set_stage(phase, sid, "wait", "")

        def _pid_row(self, pidhex):
            d = self.pid_data[pidhex]
            pid = int(pidhex, 16)

            def show(x):
                if x is None:
                    return ""
                v = x["value"]
                return ("%g" % v) if isinstance(v, (int, float)) else x["raw"]
            unit = ""
            for k in ("idle", "off"):
                if d.get(k) and d[k]["unit"]:
                    unit = d[k]["unit"]
            return (pidhex, pid_name(pid), show(d.get("off")), show(d.get("idle")), unit)

        def update_trees(self, pidhex=None):
            for tv in self.trees:
                keys = [pidhex] if pidhex else sorted(self.pid_data)
                for k in keys:
                    vals = self._pid_row(k)
                    if tv.exists(k):
                        tv.item(k, values=vals)
                    else:
                        tv.insert("", "end", iid=k, values=vals)

        def _refresh_sidebar(self):
            for i, lbl in enumerate(self.step_lbls):
                mark = "✓ " if i in self.done else ""
                lbl.configure(text=mark + tr("step%d" % (i + 1)),
                              bg=C_ACTIVE if i == self.cur else C_SIDE,
                              font=F_BOLD if i == self.cur else F_BODY)

        def _refresh_texts(self):
            for w, key, opt in self.bind_list:
                w.configure(**{opt: tr(key)})
            for tv in self.trees:
                for c in ("pid", "name", "off", "idle", "unit"):
                    tv.heading(c, text=tr("col_" + c))
            self.update_trees()
            self._refresh_sidebar()
            self.draw_link()
            self.chart.redraw()
            self.update_coach_texts()
            self._refresh_s7()
            self.status.configure(text=tr("ready"))
            self.refresh_pyserial_box()

        def _refresh_s7(self):
            if self.outdir_text:
                self.s7_lbl.configure(text=tr("s7_text", path=self.outdir_text))
            else:
                self.s7_lbl.configure(text=tr("s7_text_nopath"))

        def set_language(self, lang):
            set_lang(lang)
            self.settings["lang"] = lang
            save_settings(self.settings)
            self._refresh_texts()

        # ---------------------------------------------------------------- navigation
        def can_next(self):
            if self.cur == 0:
                return all(v.get() for v in self.check_vars)
            if self.cur == 1:
                return self.connected
            if self.cur == 2:
                return 2 in self.done
            if self.cur == 3:
                return 3 in self.done
            return self.cur < STEP_COUNT - 1

        def update_nav(self):
            idle = not self.running
            self.btn_back.configure(state="normal" if (idle and self.cur > 0) else "disabled")
            show_next = self.cur < STEP_COUNT - 1
            self.btn_next.configure(state="normal" if (idle and show_next and self.can_next()) else "disabled")

        def show_step(self, i):
            for fr in self.frames:
                fr.pack_forget()
            self.frames[i].pack(fill="both", expand=True)
            self.cur = i
            if i == 5:
                self.done.add(5)
            if i == 6:
                self.done.add(6)
                self._refresh_s7()
            self._refresh_sidebar()
            self.update_nav()

        def go_next(self):
            if self.cur < STEP_COUNT - 1:
                self.show_step(self.cur + 1)

        def go_back(self):
            if self.cur > 0:
                self.show_step(self.cur - 1)

        def toggle_log(self):
            if self.log_visible:
                self.logframe.pack_forget()
            else:
                self.logframe.pack(side="bottom", fill="x", before=self.nav)
            self.log_visible = not self.log_visible

        def append_log(self, text):
            self.log_lines.append(text)
            if len(self.log_lines) > 3000:
                self.log_lines = self.log_lines[-2000:]
            self.logbox.configure(state="normal")
            self.logbox.insert("end", text + "\n")
            self.logbox.see("end")
            self.logbox.configure(state="disabled")

        # ---------------------------------------------------------------- settings / config
        def refresh_pyserial_box(self):
            if serial is None:
                self.pyserial_box.pack(fill="x", pady=2)
            else:
                self.pyserial_box.pack_forget()

        def refresh_ports(self):
            ports = []
            if serial is not None:
                try:
                    for p in serial.tools.list_ports.comports():
                        ports.append("%s - %s" % (p.device, p.description))
                except Exception:  # noqa: BLE001
                    ports = []
            self.port_cb["values"] = ports
            if ports and not self.v_port.get():
                self.v_port.set(ports[0])
            self.refresh_pyserial_box()

        def install_pyserial(self):
            self.status.configure(text=tr("installing"))

            def work():
                try:
                    flags = 0x08000000 if sys.platform.startswith("win") else 0
                    r = subprocess.run([sys.executable, "-m", "pip", "install", "--disable-pip-version-check",
                                        "pyserial"], capture_output=True, text=True, creationflags=flags)
                    self.q.put(("pip_done", (r.returncode == 0, (r.stdout + r.stderr)[-500:])))
                except Exception as e:  # noqa: BLE001
                    self.q.put(("pip_done", (False, str(e))))
            threading.Thread(target=work, daemon=True).start()

        def _cfg(self):
            hdr = self.v_header.get().strip().upper()
            if hdr and not re.fullmatch(r"[0-9A-F]{3}", hdr):
                raise ValueError(tr("err_header"))
            if not self.v_out.get().strip():
                raise ValueError(tr("err_folder"))
            if self.v_mode.get() == "wifi" and not self.v_wifi.get().strip():
                raise ValueError(tr("err_wifi_addr"))
            port = self.v_port.get().split(" - ")[0].strip()
            self.settings.update({"port": self.v_port.get(), "mode": self.v_mode.get(), "lang": LANG})
            save_settings(self.settings)
            return {"mode": self.v_mode.get(), "wifi": self.v_wifi.get().strip(), "port": port,
                    "baud": self.v_baud.get(), "out": self.v_out.get().strip(), "dtc": self.v_dtc.get(),
                    "vin": self.v_vin.get()}

        # ---------------------------------------------------------------- running phases
        def set_running(self, running):
            self.running = running
            st = "disabled" if running else "normal"
            for b in self.action_btns:
                b.configure(state=st)
            self.btn_stop.configure(state="normal" if running else "disabled")
            self.update_nav()

        def start_phase(self, name, **kw):
            if self.running:
                return
            try:
                cfg = self._cfg()
            except ValueError as e:
                messagebox.showerror(tr("err_title"), str(e))
                return
            emit = lambda k, p: self.q.put((k, p))  # noqa: E731
            if name == "connect":
                if self.session:
                    self.session.stop.set()
                    self.session.close()
                self.session = Session(cfg, emit)
                self.connected = False
                self.done.discard(1)
                self.link.update({"pc_adapter": "idle", "adapter_ecu": "idle", "cap1": "", "cap2": ""})
                self.draw_link()
                self.conn_status.configure(text="", fg="#374151")
            elif self.session is None or self.session.elm is None:
                messagebox.showerror(tr("err_title"), tr("err_no_reply"))
                return
            else:
                self.session.cfg = cfg
            self.session.stop.clear()
            self.set_running(True)
            self.status.configure(text="...")
            threading.Thread(target=run_phase, args=(self.session, name, kw), daemon=True).start()

        def do_connect(self):
            self.start_phase("connect")

        def do_ign(self):
            self.reset_stages("ign")
            for k in list(self.pid_data):
                self.pid_data[k].pop("off", None)
            self.pb_ign.start(12)
            self.start_phase("ign")
            if not self.running:
                self.pb_ign.stop()

        def do_idle(self):
            self.reset_stages("idle")
            for k in list(self.pid_data):
                self.pid_data[k].pop("idle", None)
            self.pb_idle.start(12)
            self.start_phase("idle")
            if not self.running:
                self.pb_idle.stop()

        def do_scan(self):
            if not messagebox.askokcancel(tr("scan_confirm_title"), tr("scan_confirm")):
                return
            self.scan_pb["value"] = 0
            self.scan_res.configure(text="")
            self.start_phase("scan", header=self.v_header.get().strip().upper() or "7E0")

        def do_log(self):
            d = self.pid_data.get("05", {}).get("idle")
            if d and isinstance(d.get("value"), (int, float)) and d["value"] < 60:
                if not messagebox.askyesno(tr("cold_title"), tr("cold_msg", t=int(d["value"]))):
                    return
            self.chart.clear()
            self.coach_state.update({"rpm": None, "target": None, "left": 0, "label": "coach_idle"})
            self.start_phase("log", use_ids=self.v_logids.get())

        def stop_run(self):
            if self.session:
                self.session.stop.set()
            self.status.configure(text=tr("btn_stop") + "...")

        def open_out(self):
            if not self.outdir_text:
                return
            try:
                if sys.platform.startswith("win"):
                    os.startfile(self.outdir_text)  # noqa: S606
                elif sys.platform == "darwin":
                    subprocess.Popen(["open", self.outdir_text])
                else:
                    subprocess.Popen(["xdg-open", self.outdir_text])
            except Exception as e:  # noqa: BLE001
                messagebox.showinfo("", "%s\n\n(%s)" % (self.outdir_text, e))

        def new_measurement(self):
            if self.session:
                self.session.stop.set()
                self.session.close()
                self.session = None
            self.connected = False
            self.done = set()
            self.pid_data = {}
            self.outdir_text = ""
            for tv in self.trees:
                tv.delete(*tv.get_children())
            for ph in STAGES:
                self.reset_stages(ph)
            self.chart.clear()
            self.scan_res.configure(text="")
            self.scan_pb["value"] = 0
            self.link.update({"pc_adapter": "idle", "adapter_ecu": "idle", "cap1": "", "cap2": ""})
            self.draw_link()
            self.conn_status.configure(text="")
            self.show_step(1)

        # ---------------------------------------------------------------- events
        def _poll(self):
            try:
                while True:
                    kind, payload = self.q.get_nowait()
                    self._handle(kind, payload)
            except queue.Empty:
                pass
            self.after(100, self._poll)

        def _handle(self, kind, p):
            if kind == "log":
                self.append_log(p)
            elif kind == "stage":
                self.set_stage(p["phase"], p["id"], p["state"], p["detail"])
            elif kind == "link":
                self.link.update(p)
                self.draw_link()
            elif kind == "conn_ok":
                self.conn_status.configure(text=tr("conn_ok", info=p), fg=C_OK)
            elif kind == "pid":
                row = self.pid_data.setdefault(p["pid"], {})
                row[p["col"]] = {"value": p["value"], "unit": p["unit"], "raw": p["raw"]}
                self.update_trees(p["pid"])
            elif kind == "progress":
                self.scan_pb["value"] = p[0]
                self.status.configure(text=tr("scan_progress", a=p[0], b=p[1]))
            elif kind == "scan_result":
                self.scan_counts = p
                self.scan_res.configure(text=tr("s5_result", n=p["n"], m=p["m"]))
            elif kind == "sample":
                self.chart.add(p)
                self.coach_state.update({"rpm": p["rpm"], "target": p["target"], "left": p["left"],
                                         "label": p["label"]})
                self.update_coach_texts()
                self.draw_coach()
            elif kind == "outdir":
                self.outdir_text = p
                self._refresh_s7()
            elif kind == "error":
                messagebox.showerror(tr("err_title"), p)
            elif kind == "pip_done":
                ok, msg = p
                if ok and reload_serial():
                    self.status.configure(text=tr("install_ok"))
                    self.refresh_ports()
                else:
                    self.status.configure(text=tr("install_fail", err=msg))
                    messagebox.showerror(tr("err_title"), tr("install_fail", err=msg))
            elif kind == "phase_end":
                phase, ok = p["phase"], p["ok"]
                for pb in (getattr(self, "pb_ign", None), getattr(self, "pb_idle", None)):
                    if pb is not None:
                        pb.stop()
                for sid in STAGES.get(phase, []):
                    state, detail = self.stage_state.get((phase, sid), ("wait", ""))
                    if state == "run":
                        self.set_stage(phase, sid, "fail", detail)
                if phase == "connect" and ok:
                    self.connected = True
                    self.done.add(1)
                if phase == "ign" and ok:
                    self.done.add(2)
                if phase == "idle" and ok:
                    self.done.add(3)
                if phase == "scan" and ok:
                    self.done.add(4)
                if phase == "log" and ok:
                    self.coach_state["label"] = "coach_done"
                    self.coach_state["target"] = None
                    self.update_coach_texts()
                    self.draw_coach()
                    self.done.add(5)
                self.set_running(False)
                self._refresh_sidebar()
                self.status.configure(text=tr("msg_done") if ok else tr("ready"))

        def on_close(self):
            if self.session:
                self.session.stop.set()
                self.session.close()
            self.destroy()

    return App()


def run_gui():
    create_app().mainloop()


if __name__ == "__main__":
    run_gui()
