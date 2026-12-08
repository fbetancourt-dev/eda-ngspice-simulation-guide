#!/usr/bin/env python3
"""
Minimal MCU <-> libngspice.so Co-Simulation Prototype.

Demonstrates real-time bidirectional coupling using ngspice's `external`
voltage source (`GetVSRCData` callback) and `SendData` telemetry callback:
  - Simulated MCU drives a 3.3V GPIO pin (HIGH from t=1ms to t=6ms).
  - ngspice solves the analog RC + Red LED circuit step-by-step.
  - Analog node voltage (v_adc) is fed back to the MCU's virtual ADC.
"""

import ctypes
from ctypes import c_int, c_double, c_char_p, c_void_p, POINTER, Structure, CFUNCTYPE

LIBNGSPICE_PATH = "/usr/lib/x86_64-linux-gnu/libngspice.so"
lib = ctypes.CDLL(LIBNGSPICE_PATH)


class VecValues(Structure):
    _fields_ = [
        ("name", c_char_p),
        ("creal", c_double),
        ("cimag", c_double),
        ("is_scale", ctypes.c_bool),
        ("is_complex", ctypes.c_bool),
    ]


class VecValuesAll(Structure):
    _fields_ = [
        ("veccount", c_int),
        ("vecindex", c_int),
        ("vecsa", POINTER(POINTER(VecValues))),
    ]


# Callback types from sharedspice.h
SEND_CHAR = CFUNCTYPE(c_int, c_char_p, c_int, c_void_p)
SEND_STAT = CFUNCTYPE(c_int, c_char_p, c_int, c_void_p)
CONTROLLED_EXIT = CFUNCTYPE(c_int, c_int, ctypes.c_bool, ctypes.c_bool, c_int, c_void_p)
SEND_DATA = CFUNCTYPE(c_int, POINTER(VecValuesAll), c_int, c_int, c_void_p)
SEND_INIT_DATA = CFUNCTYPE(c_int, c_void_p, c_int, c_void_p)
BG_THREAD_RUNNING = CFUNCTYPE(c_int, ctypes.c_bool, c_int, c_void_p)
GET_VSRC_DATA = CFUNCTYPE(c_int, POINTER(c_double), c_double, c_char_p, c_int, c_void_p)


class McuAnalogBridge:
    """Bridges an emulated MCU GPIO/ADC state with libngspice.so."""

    def __init__(self) -> None:
        self.samples: list[tuple[float, float, float, float]] = []
        self.last_print_ms = -1

    def mcu_gpio_voltage(self, t_sec: float) -> float:
        """Simulates MCU firmware toggling GPIO HIGH (3.3V) between 1ms and 6ms."""
        return 3.3 if 0.001 <= t_sec < 0.006 else 0.0

    def on_get_vsrc(self, ret_val, t_sec: float, node_name: bytes, _ident: int, _ud) -> int:
        ret_val[0] = self.mcu_gpio_voltage(t_sec)
        return 0

    def on_send_data(self, vec_all_ptr, _count: int, _ident: int, _ud) -> int:
        va = vec_all_ptr.contents
        vals = {}
        for i in range(va.veccount):
            v = va.vecsa[i].contents
            vals[v.name.decode()] = v.creal

        t_sec = vals.get("time", 0.0)
        v_gpio = vals.get("V(pin_gpio)", vals.get("pin_gpio", 0.0))
        v_adc = vals.get("V(v_adc)", vals.get("v_adc", 0.0))
        i_sup = -vals.get("vgpio#branch", 0.0)

        t_ms = int(t_sec * 1000.0)
        if t_ms > self.last_print_ms:
            self.last_print_ms = t_ms
            adc_12bit = int(max(0.0, min(3.3, v_adc)) / 3.3 * 4095)
            print(
                f"t={t_sec*1e3:5.2f} ms | MCU_GPIO={v_gpio:4.2f} V | "
                f"V_ADC={v_adc:5.3f} V (ADC_12b={adc_12bit:4d}) | I_pin={i_sup*1e3:5.2f} mA"
            )
        self.samples.append((t_sec, v_gpio, v_adc, i_sup))
        return 0


def main() -> None:
    bridge = McuAnalogBridge()

    # Keep callback references alive for the duration of the simulation
    cb_char = SEND_CHAR(lambda msg, _id, _ud: 0)
    cb_stat = SEND_STAT(lambda msg, _id, _ud: 0)
    cb_exit = CONTROLLED_EXIT(lambda status, imm, quit_f, _id, _ud: 0)
    cb_data = SEND_DATA(bridge.on_send_data)
    cb_init = SEND_INIT_DATA(lambda data, _id, _ud: 0)
    cb_bg = BG_THREAD_RUNNING(lambda running, _id, _ud: 0)
    cb_vsrc = GET_VSRC_DATA(bridge.on_get_vsrc)

    lib.ngSpice_Init(cb_char, cb_stat, cb_exit, cb_data, cb_init, cb_bg, None)
    ident = c_int(0)
    lib.ngSpice_Init_Sync(cb_vsrc, None, None, ctypes.byref(ident), None)

    netlist = [
        b"* MCU GPIO -> RC Filter + Red LED Co-Simulation",
        b"Vgpio pin_gpio 0 DC 0 external",
        b"R1 pin_gpio v_adc 220",
        b"C1 v_adc 0 4.7u",
        b"D1 v_adc 0 LED_RED",
        b".model LED_RED D(Is=1e-20 N=1.8 Rs=5 Bv=5 Ibv=10u)",
        b".tran 100u 10m",
        b".end",
    ]
    arr = (c_char_p * (len(netlist) + 1))(*netlist, None)
    lib.ngSpice_Circ(arr)

    print("=== Starting MCU <-> libngspice.so Co-Simulation ===")
    lib.ngSpice_Command(b"run")
    print(f"=== Done ({len(bridge.samples)} analog time steps solved) ===")


if __name__ == "__main__":
    main()
