# EDA Simulation Guide: KiCad & Fritzing with ngspice (Ubuntu & Windows)

A practical engineering guide to setting up, compiling, and running **SPICE circuit simulations (`ngspice`)** in both **KiCad** and **Fritzing** on **Ubuntu Linux** and **Windows** — including real-world troubleshooting notes, CLI batch workflows, and SPICE modeling tips for LEDs and pushbuttons.

---

## 1. Tool Overview: When to Use What?

| Tool | Simulation Engine | Best For | Interactive Mouse Clicks? |
| :--- | :--- | :--- | :--- |
| **KiCad 9** | Built-in `ngspice` (`libngspice`) | Accurate analog/mixed-signal analysis (`.tran`, `.ac` Bode, `.op`, `.dc`), custom `.lib`/`.subckt` vendor models, CLI automation. | No (time-window batch solve; use `VPULSE` + `SW` for buttons). |
| **Fritzing 1.0+** | Built-in `ngspice` (`libngspice`) | Quick breadboard/schematic sanity checks, DC operating point, and component over-current alerts (e.g. burning an LED). | Basic component state updates via simulation mode. |
| **SimulIDE / Falstad** | Custom real-time solvers | Live interactive clicking on pushbuttons, switches, potentiometers, and instant LED visual feedback. | Yes (real-time). |

---

## 2. KiCad + ngspice

### 2.1 Ubuntu Linux
1. **Install KiCad & ngspice:**
   - Recommended: install or build **KiCad 9.x** + `ngspice` (`sudo apt install ngspice libngspice0-dev`).
2. **Schematic Setup (`eeschema`):**
   - Place passive/semiconductor parts (`Device:R`, `Device:C`, `Device:D`, etc.) and sources from the **`Simulation_SPICE`** library (`VSIN`, `VPULSE`, `VDC`).
   - **Always place a `GND` symbol** (SPICE node `0`); otherwise the solver fails to converge.
   - Add a text directive on the schematic, e.g.:
     - Transient: `.tran 10u 5m`
     - AC / Bode sweep: `.ac dec 20 10 100k`
3. **Run in GUI:**
   - Go to **Inspect → Simulator** → click **Run/Stop Simulation (▶)** → double-click signals like `V(/vin)` or `V(/vout)` in the right-hand signal list (or click wires with the **Probe** tool).
4. **Automated CLI Batch Workflow:**
   ```bash
   kicad-cli sch export netlist --format spice -o circuit.cir circuit.kicad_sch
   ngspice -b circuit.cir
   ```

### 2.2 Windows
1. Download and install the official **KiCad 9.x** Windows installer from [kicad.org](https://www.kicad.org/download/windows/).
2. **`ngspice.dll` is bundled out of the box** — no extra installation or `PATH` setup is required.
3. For third-party components (MOSFETs, op-amps, LEDs), double-click the symbol → **Simulation Model** → point to your `.lib` / `.mod` file and verify pin mapping (`Sim.Pins`).

---

## 3. Fritzing + ngspice

Since Fritzing 1.0, `ngspice` is integrated natively via `libngspice` (`sharedspice.h`) in `src/simulation/ngspice_simulator.cpp`.

### 3.1 Ubuntu Linux (Building Latest `develop` with Isolated Qt 6.8.3)
Ubuntu 24.04 ships **Qt 6.4.2** by default, while recent `fritzing-app` commits require **Qt ≥ 6.5.3** (`QDomDocument::ParseResult` / `ParseOption`). You can build cleanly without touching system Qt by installing an isolated Qt 6.8.3 toolchain via `aqtinstall`:

1. **Install isolated Qt 6.8.3 (with `qtserialport`, `qtimageformats`, and `qt5compat` for `QuaZip-Qt6`):**
   ```bash
   aqt install-qt linux desktop 6.8.3 linux_gcc_64 -m qtserialport qtimageformats qt5compat -O "$HOME/Qt"
   ```
2. **System dependencies (Ubuntu):**
   ```bash
   sudo apt install build-essential libngspice0-dev libquazip1-qt6-dev libpolyclipping-dev libboost-dev libssl-dev
   ```
3. **Configure & Build (`fritzing-app` + `fritzing-parts`):**
   ```bash
   mkdir -p build && cd build
   "$HOME/Qt/6.8.3/gcc_64/bin/qmake6" PREFIX=/usr/local \
       QMAKE_RPATHDIR+="$HOME/Qt/6.8.3/gcc_64/lib" \
       QT+=core5compat \
       ../phoenix.pro
   make -j"$(nproc)"
   sudo make install
   ```
4. **Critical Runtime Fix for `libngspice.so`:**
   Fritzing's `NgSpiceSimulator::init()` searches for `libngspice.so` **only** inside `QCoreApplication::libraryPaths()` (which points to your isolated Qt `plugins/` directory, not `/usr/lib/x86_64-linux-gnu/`). Without this symlink, clicking Simulate raises *"An error occurred when starting the simulation"*:
   ```bash
   ln -sfn /usr/lib/x86_64-linux-gnu/libngspice.so "$HOME/Qt/6.8.3/gcc_64/plugins/libngspice.so"
   ```
5. **Launch Fritzing:**
   ```bash
   LD_LIBRARY_PATH="$HOME/Qt/6.8.3/gcc_64/lib" /usr/local/bin/fritzing
   ```
6. **Preventing GNOME Wayland *"Fritzing is not responding"* during large bin loading (e.g. `Adafruit` at 34%):**
   - Large bins like `adafruit.fzb` contain **1,050+ parts**. In `src/utils/fileprogressdialog.cpp` (`FileProgressDialog::settingItemSlot()`), `ProcessEventBlocker::processEvents()` was only called when the integer progress bar value changed. On GNOME Mutter (Wayland/X11), failing to answer compositor `ping` events for ~5 seconds triggers the *"Fritzing is not responding"* dialog even though it is still loading normally.
   - **Fix:** Call `ProcessEventBlocker::processEvents(10)` on every item inside `FileProgressDialog::settingItemSlot()` (even when the integer percentage hasn't incremented yet) so heavy embedded-PNG SVG decodes (such as Adafruit's `Wiz5500` or `I2C Solenoid Driver`) never starve the desktop compositor's ping loop.

> See [examples/fritzing_scripts/rebuild_ubuntu_qt68.sh](examples/fritzing_scripts/rebuild_ubuntu_qt68.sh) for a complete, reusable build script.

### 3.2 Windows
1. **Prebuilt Official Release (Recommended):**
   - Download Fritzing from [fritzing.org](https://fritzing.org/download/). The Windows installer already ships `ngspice.dll` alongside `Fritzing.exe`.
2. **Building from Source on Windows:**
   - Install **Qt 6.8.x (MSVC 2022 64-bit)** via the Qt Online Installer or `aqtinstall` (`win64_msvc2022_64`).
   - Download the **ngspice shared library (`ngspice-XX_dll_64.zip`)** from SourceForge, place headers/import lib where `pri/spicedetect.pri` expects them, and copy `ngspice.dll` into the same folder as `Fritzing.exe` (since `NgSpiceSimulator::init()` looks for `ngspice.dll` in `QCoreApplication::libraryPaths()`).

---

## 4. Modeling LEDs & Pushbuttons in SPICE (KiCad / ngspice)

SPICE solves an entire time window at once rather than reacting to live mouse clicks:

- **LED Model:** Modeled as a diode (`D`) with forward voltage $V_f \approx 1.8\text{–}2.2\text{ V}$ (red/yellow) or $\sim 3.0\text{–}3.3\text{ V}$ (blue/white). Check encendido via current **`I(D1)`** ($\sim 10\text{–}20\text{ mA}$):
  ```spice
  .model LED_RED D(Is=1e-20 N=1.8 Rs=5 Bv=5 Ibv=10u)
  ```
- **Pushbutton / Switch Model:** Modeled as a voltage-controlled switch (`S`) driven by a **`VPULSE`** source representing when the button is pressed:
  ```spice
  .model SW_PUSH SW(Vt=2.5 Vh=0.1 Ron=0.1 Roff=10Meg)
  ```

---

## 5. MCU ↔ `libngspice.so` Co-Simulation (Renode / QEMU / Python)

Neither Fritzing nor KiCad runs microcontroller firmware (`.elf`/`.hex`) inside `ngspice` out of the box. However, `ngspice` exposes its shared library API (`libngspice.so` / `sharedspice.h`), enabling real-time **bidirectional co-simulation** with **Renode** or **QEMU**:

1. Declare the MCU output pin in your SPICE netlist as an `external` voltage source:
   ```spice
   Vgpio pin_gpio 0 DC 0 external
   ```
2. Register `ngSpice_Init_Sync` with a **`GetVSRCData`** callback: at every analog time step $\Delta t$, `ngspice` asks your emulator/bridge for the current pin voltage (`0 V` / `3.3 V`).
3. Register **`SendData`** in `ngSpice_Init`: at every solved step, `ngspice` returns node voltages and branch currents so you can feed them back into your emulated MCU's **ADC** or comparator pins.

See [examples/mcu_ngspice_cosim/cosim_demo.py](examples/mcu_ngspice_cosim/cosim_demo.py) for a working `ctypes` prototype driving an RC filter + Red LED circuit.

---

## 6. Included Examples

- **`examples/kicad_rc_filter/`**: Ready-to-run KiCad 9 RC Low-Pass Filter ($R = 1\text{ k}\Omega$, $C = 100\text{ nF}$, $f_c \approx 1.59\text{ kHz}$) with `.tran` and commented `.ac` directives, plus exported `.cir` netlist.
- **`examples/spice_led_button/`**: Standalone `ngspice` netlist (`led_button_demo.cir`) modeling a pushbutton (`SW` + `VPULSE`) and Red LED (`D` with $V_f \approx 2.01\text{ V}$).
- **`examples/mcu_ngspice_cosim/`**: Python ↔ `libngspice.so` bidirectional co-simulation demo (`cosim_demo.py`).
- **`examples/fritzing_scripts/rebuild_ubuntu_qt68.sh`**: Out-of-source rebuild script for Fritzing + Qt 6.8.3 + `libngspice` on Ubuntu.
