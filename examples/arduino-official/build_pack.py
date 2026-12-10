"""Build a traceable CC BY-SA pack from pinned official Arduino source snapshots."""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).parent
REVISION = '2abb89d4ead23308d75d367a0a8e77b2b3284197'
BASE = 'https://github.com/arduino/help-center-content/blob/' + REVISION + '/'
LICENSE = 'CC-BY-SA-4.0'
LICENSE_URL = 'https://creativecommons.org/licenses/by-sa/4.0/'
FILES = sorted((ROOT / 'sources').glob('[0-9][0-9]-*.md'))
PATHS = [
 'content/Software Support/Upload/If-your-board-is-not-detected-by-Arduino-IDE.md',
 'content/Hardware Support/Nano Family/Select-the-right-processor-for-Arduino-Nano.md',
 'content/Hardware Support/Nano Family/Classic-Nano-is-detected-as-unknown-FT232R-USB-UART-Windows.md',
 'content/Software Support/IDE Settings/COM-port-number-changes-when-connecting-board-on-different-ports-or-in-bootloader-mode.md',
 'content/Software Support/Upload/If-Arduino-IDE-detects-a-different-board-than-the-one-youve-connected.md',
 'content/Software Support/Upload/Failed-uploading-no-upload-port-provided.md',
 'content/Hardware Support/Nano Family/Select-pin-numbering-for-Nano-ESP32-in-Arduino-IDE.md',
 'content/Software Support/Upload/If-your-sketch-doesnt-upload.md',
]
SOURCES = [p.read_text(encoding='utf-8') for p in FILES]
GROUPS = {
 'ALL': 'Arduino boards (general IDE checks)',
 'NANO': 'Arduino Nano (classic)',
 'NANO-ESP32': 'Arduino Nano ESP32',
 'UNO-R4-WIFI': 'Arduino UNO R4 WiFi',
 'NATIVE-USB': 'Arduino boards with native USB',
 'UNO-MEGA': 'Arduino UNO Rev3 or earlier / Mega',
}
CONCEPTS = {
 'usb-link':'USB data connection',
 'usb-identification':'USB device identification',
 'port-selection':'Serial port selection',
 'port-contention':'Serial port contention',
 'bootloader':'Board-specific bootloader',
 'board-configuration':'Board configuration',
 'usb-bridge':'USB bridge firmware',
}
CASES = []

def add(group, component, symptom, cause, check, aliases, concepts, source, first, last, heading, scope):
    text = SOURCES[source]
    start = text.index(first)
    end = text.index(last, start) + len(last)
    evidence = text[start:end]
    first_line = text[:start].count('\n') + 1
    last_line = text[:end].count('\n') + 1
    identifier = f'ARD{len(CASES)+1:02d}'
    from urllib.parse import quote
    url = BASE + quote(PATHS[source], safe='/') + f'#L{first_line}-L{last_line}'
    CASES.append(dict(id=identifier,equipment_id=group,equipment=GROUPS[group],component=component,
       symptom=symptom,cause=cause,check=check,aliases=aliases,
       concepts=[dict(id=c,name=CONCEPTS[c]) for c in concepts],section_id=identifier,
       section_title=heading,manual='Arduino Help Center / official troubleshooting documentation',
       evidence=evidence,source_url=url,source_revision=REVISION,source_license=LICENSE,
       source_author='Arduino and help-center-content contributors',
       source_path=PATHS[source],source_sha256=hashlib.sha256(FILES[source].read_bytes()).hexdigest(),
       source_start_line=first_line,source_end_line=last_line,
       source_excerpt_sha256=hashlib.sha256(evidence.encode()).hexdigest(),scope_note=scope))

add('ALL','USB connection','Board not detected','USB connection may not carry data',
 'Check for a data-capable USB cable and test a direct computer connection, as described in the source.',
 'missing port not showing no device charge only cable usb hub', ['usb-link'],0,
 'A common reason for a board not being detected',
 '* *Try a Different USB Port*: If the board is still not detected, try a different USB port on your computer.',
 'Check board connection','General IDE connection checks; a lit power LED alone does not establish a data connection.')
add('ALL','IDE port selection','No upload port provided','No port has been selected',
 'Select the connected board and port in the Arduino IDE 2 board selector or Tools > Port menu.',
 'failed uploading no port selected missing upload port', ['port-selection','board-configuration'],5,
 'The error will occur if no **port** has been selected.',
 '* Alternatively, manually select the port with the **Tools > Port** menu bar option.',
 'Select a port','If no port is detected at all, follow the separate board-not-detected case.')
add('NANO','FTDI USB driver','FT232R USB UART warning in Windows','FTDI driver may be missing',
 'Use the linked official Arduino instructions to install the latest FTDI driver for this FT232R-based device.',
 'unknown device usb serial port driver not detected windows warning', ['usb-link'],2,
 'When connecting an FTDI FT232R-based device',
 'The problem can be solved by [downloading and installing the latest FTDI driver](https://support.arduino.cc/hc/en-us/articles/4411305694610).',
 'Classic Nano / FT232R on Windows','Applies to FTDI FT232R-based devices such as the official classic Nano; not every third-party Nano uses this chip.')
add('NANO','IDE processor selection','Sketch upload fails','Selected processor or bootloader may not match this Nano',
 'Check Tools > Processor: the source distinguishes ATmega328P, Old Bootloader, and ATmega168 variants.',
 'upload failed old bootloader processor cannot communicate nano', ['board-configuration','bootloader'],1,
 'Three processor options are available:',
 '4. Click on one of the options to change the selection.',
 'About the processor options','Classic Arduino Nano; the source ties Old Bootloader to boards purchased before 2018 and ATmega168 to some third-party variants.')
add('NANO-ESP32','Arduino bootloader','Detected as generic ESP32','Arduino bootloader may be missing',
 'Confirm the board is Nano ESP32, then follow the source link for restoring its default Arduino bootloader.',
 'wrong board identification generic esp32 detected incorrect', ['usb-identification'],4,
 '* If you\'re using an **Arduino Nano ESP32**',
 '(https://support.arduino.cc/hc/en-us/articles/9810414060188-Reset-the-Arduino-bootloader-on-the-Nano-ESP32).',
 'Nano ESP32 identified as generic ESP32','Nano ESP32 only. The similarly named UNO R4 WiFi symptom has a different firmware path.')
add('UNO-R4-WIFI','USB bridge','Detected as generic ESP32','USB bridge firmware may be missing',
 'Confirm the board is UNO R4 WiFi, then consult the source link for restoring its USB connectivity firmware.',
 'wrong board identification generic esp32 detected incorrect', ['usb-identification','usb-bridge'],4,
 '* If you\'re using an **Arduino UNO R4 WiFi**',
 '(https://support.arduino.cc/hc/en-us/articles/16379769332892-Restore-the-USB-connectivity-firmware-on-UNO-R4-WiFi-with-espflash).',
 'UNO R4 WiFi identified as ESP32','UNO R4 WiFi only. Do not substitute the Nano ESP32 bootloader procedure.')
add('NATIVE-USB','Sketch and native USB','Sketch upload fails','Running sketch may interfere with USB communication',
 'Verify that the board supports this reset mode; consult the full source instructions to enter bootloader mode and reselect its port.',
 'upload failed resetting native usb bootloader reset double press', ['bootloader','port-selection'],7,
 'Many Arduino boards have native USB functionality.',
 'Select the correct port for your board from the _Tools > Port_ menu or the board selector, as the port may change when the bootloader runs.',
 'Try a bootloader reset if your board supports it','Explicit exclusion in source: UNO R3, Mega and classic Nano use dedicated USB-to-serial chips and do not support this bootloader-mode procedure.')
add('NATIVE-USB','Windows serial enumeration','COM port number changes','Windows enumerates modes and USB connections separately',
 'Check the current port in Arduino IDE; the source says changing COM numbers by mode or USB connection is not itself an upload problem.',
 'different port after reset bootloader com changed windows', ['port-selection'],3,
 'Windows enumerates a new different COM port',
 'Of course, the COM port number will be reflected on Arduino IDE but this is not a problem to upload sketches and the board will function as usual.',
 'COM numbers depend on mode and physical port','Windows behavior; this case explains enumeration and does not recommend forcing or reassigning COM numbers.')
add('ALL','Serial port access','Sketch upload fails','Another program may be using the serial port',
 'Close other applications using the serial port and keep only one IDE and serial monitor instance active.',
 'upload failed busy port blocked serial monitor in use', ['port-contention','port-selection'],7,
 '### Check for busy or blocked ports {#busy-port}',
 '1. Ensure only one instance of the Arduino IDE and serial monitor is active, and close other applications that may be using the serial port.',
 'Check for busy or blocked ports','A possible contention cause, not a diagnosis of every upload failure.')
add('ALL','IDE board selector','Wrong board name selected','A previous manual board selection can be remembered',
 'Inspect the board selector; use its Reset arrow when present or select the correct board manually.',
 'incorrect identification wrong board detected remembered selection', ['board-configuration'],4,
 'While Arduino IDE will detect and select most boards automatically',
 '(https://support.arduino.cc/hc/en-us/articles/4406856349970-Select-board-and-port-in-Arduino-IDE#other-board-and-port).',
 'Reset manual board selection','A remembered selection is separate from firmware-related identification errors.')
add('NANO-ESP32','IDE pin numbering','ESP32 library does not function correctly','Nano pin mapping differs from common ESP32 numbering',
 'Review Tools > Pin Numbering and select the numbering expected by the library; preserve the board-specific context.',
 'library incompatible gpio arduino pin numbering mapping wrong pins', ['board-configuration'],6,
 'By default, Nano ESP32 uses pin mapping consistent',
 '* **By GPIO number (legacy):** Standard for most ESP32 boards.',
 'Select pin numbering','Nano ESP32 only; this records configuration choices, not instructions to rewire powered hardware.')
add('UNO-MEGA','USB-to-serial firmware','Board recognized as unknown or DFU device','USB-to-serial firmware may be missing or corrupted',
 'Match the reported device name and board family to this source, then consult its linked USB-to-serial firmware restoration instructions.',
 'unknown composite device atmega16u2 atmega8u2 dfu not detected', ['usb-bridge'],0,
 '* If you\'re using an **UNO (Rev3 or earlier)**',
 '(https://support.arduino.cc/hc/en-us/articles/4408887452434-Flash-the-USB-to-serial-firmware-for-UNO-Rev3-and-earlier-and-Mega-boards).',
 'UNO / Mega USB-to-serial recognition','UNO Rev3 or earlier and Mega; neither UNO R4 WiFi nor Nano ESP32 is included in this firmware procedure.')

pack = dict(schema_version=2,synthetic=False,name='Arduino troubleshooting: official source pack',
 description='Twelve curated documentation cases across six board scopes. These are official-source summaries, not observed repair incidents or tested fixes.',
 license=LICENSE,license_url=LICENSE_URL,
 attribution='Adapted from Arduino Help Center by Arduino and contributors, CC BY-SA 4.0. ManualGraph added case labels, summaries, aliases and concept links; evidence excerpts are unchanged Markdown. No endorsement implied.',
 source_revision=REVISION,retrieved_at='2026-12-10',cases=CASES)
(ROOT/'arduino-official.json').write_text(json.dumps(pack,ensure_ascii=False,indent=2)+'\n',encoding='utf-8',newline='\n')
manifest = dict(repository='https://github.com/arduino/help-center-content',revision=REVISION,
 license=LICENSE,retrieved_at='2026-12-10',files=[dict(snapshot=p.name,upstream_path=path,
 sha256=hashlib.sha256(p.read_bytes()).hexdigest()) for p,path in zip(FILES,PATHS)],
 case_count=len(CASES),equipment_scope_count=len(GROUPS))
upstream = json.loads((ROOT/'upstream-blobs.json').read_text(encoding='utf-8'))
for entry, original in zip(manifest['files'], upstream):
    content = (ROOT/'sources'/entry['snapshot']).read_bytes()
    git_hash = hashlib.sha1(b'blob ' + str(len(content)).encode() + b'\0' + content).hexdigest()
    assert git_hash == original['git_blob_sha'], entry['snapshot']
    entry['git_blob_sha'] = git_hash
(ROOT/'source-manifest.json').write_text(json.dumps(manifest,indent=2)+'\n',encoding='utf-8',newline='\n')
print(json.dumps(dict(cases=len(CASES),scopes=len(GROUPS),sources=len(FILES),evidence_characters=sum(len(r['evidence']) for r in CASES))))
