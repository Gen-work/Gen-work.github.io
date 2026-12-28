"""Check Chrome session channels on Windows. Read-only unless explicitly requested.

Python 3.10+ (64-bit), no packages or elevation. Run with --help for usage.
See https://genn.work/chrome-volume/ for scope and limitations.
"""
import argparse
import contextlib
import ctypes as C
import hashlib
import json
import math
import os
from pathlib import Path
import subprocess
import sys
import time
from uuid import UUID


def require(test, message):
    if not test:
        raise RuntimeError(message)


def signature(values):
    """Recognize only uniform, positive gains close to common 18 dB steps."""
    if not values or not all(math.isfinite(v) and 0 < v <= 1 for v in values):
        return None
    if max(values) / min(values) > 1.00005:
        return None
    return next((db for db in (-18, -36, -54, -72)
                 if abs(20 * math.log10(values[0]) - db) < 0.001), None)


def same(a, b):
    return len(a) == len(b) and all(math.isclose(x, y, rel_tol=2e-6) for x, y in zip(a, b))


def check_target(row, expected):
    require(row["active"] and not row["muted"], "Target inactive or muted.")
    require(row["master"] >= 0.99999, "Check the Chrome mixer slider first.")
    require(same(row["channels"], expected), "Channel gains changed. Inspect again.")


P, U, F = C.c_void_p, C.c_uint32, C.c_float


def guid(value):
    return C.create_string_buffer(UUID(value).bytes_le)


def invoke(obj, slot, types, *args):
    """Call a Windows SDK COM method by vtable index and check HRESULT."""
    address = C.cast(obj, C.POINTER(C.POINTER(P)))[0][slot]
    method = C.WINFUNCTYPE(C.c_long, P, *types)(address)
    hr = method(obj, *args)
    require(hr >= 0, f"Core Audio call {slot} failed (0x{hr & 0xffffffff:08x}).")


def read(obj, slot, kind, *params):
    result = kind()
    invoke(obj, slot, [t for t, _ in params] + [C.POINTER(kind)],
           *(v for _, v in params), C.byref(result))
    return result.value


def release(ptr):
    address = C.cast(ptr, C.POINTER(C.POINTER(P)))[0][2]
    C.WINFUNCTYPE(U, P)(address)(ptr)


class Core(contextlib.ExitStack):
    def own(self, ptr):
        require(ptr, "Windows returned no interface.")
        self.callback(release, ptr)
        return ptr

    def connect(self):
        self.ole = C.OleDLL("ole32")
        self.ole.CoUninitialize.restype = self.ole.CoTaskMemFree.restype = None
        self.ole.CoInitializeEx(None, 0)
        self.callback(self.ole.CoUninitialize)
        devs = P()
        self.ole.CoCreateInstance(guid("BCDE0395-E52F-467C-8E3D-C4579291692E"), None, 1,
                                  guid("A95664D2-9614-4F35-A746-DE8DB63617E6"), C.byref(devs))
        self.devices = self.own(devs.value)
        self.kernel = C.WinDLL("kernel32")
        self.kernel.OpenProcess.restype = P
        self.kernel.QueryFullProcessImageNameW.argtypes = [P, U, C.c_wchar_p, C.POINTER(U)]
        self.kernel.CloseHandle.argtypes = [P]

    def process(self, pid):
        if not pid:
            return ""
        handle = self.kernel.OpenProcess(0x1000, 0, pid)  # QUERY_LIMITED_INFORMATION
        if not handle:
            return ""
        try:
            length = U(32768)
            buf = C.create_unicode_buffer(length.value)
            if self.kernel.QueryFullProcessImageNameW(handle, 0, buf, C.byref(length)):
                return os.path.basename(buf.value).lower()
            return ""
        finally:
            self.kernel.CloseHandle(handle)

    def string(self, obj, slot):
        value = read(obj, slot, P)
        require(value, "Missing device or session identifier.")
        try:
            return C.wstring_at(value)
        finally:
            self.ole.CoTaskMemFree(P(value))

    def query(self, obj, iid):
        return self.own(read(obj, 0, P, (P, guid(iid))))

    def sessions(self, flow):
        # IMMDeviceEnumerator, IMMDeviceCollection and IAudioSessionManager2.
        group = self.own(read(self.devices, 3, P, (U, flow), (U, 1)))
        for i in range(read(group, 3, U)):
            device = self.own(read(group, 4, P, (U, i)))
            manager = self.own(read(device, 3, P, (P, guid("77AA99A0-1BD6-484F-8BC7-2C654C9A9B6F")),
                                    (U, 23), (P, None)))
            sessions = self.own(read(manager, 5, P))
            for j in range(read(sessions, 3, U)):
                session = self.own(read(sessions, 4, P, (U, j)))
                yield device, session

    def chrome(self):
        for device, session in self.sessions(0):
            ctl = self.query(session, "BFB7FF88-7239-4FC9-8FA2-07C950BE9C6D")
            if self.process(read(ctl, 14, U)) != "chrome.exe":
                continue
            # Instance ID distinguishes parallel sessions sharing the same session ID.
            endpoint = self.string(device, 5)
            instance = self.string(ctl, 13)
            key = hashlib.sha256((endpoint + "\0" + instance).encode()).hexdigest()[:16]
            simple = self.query(session, "87CE5498-68D6-44E5-9215-6DA47EF883D8")
            channels = self.query(session, "1C158861-B533-4B30-B1CF-E853E51C59B8")
            meter = self.query(session, "C02216F6-8C67-4B5B-9D00-D008E73E0064")
            yield Session(key, session, simple, channels, meter)

    def capture_active(self):
        return any(read(session, 3, U) == 1 for _, session in self.sessions(1))


class Session:
    def __init__(self, key, control, simple, channels, meter):
        self.key, self.control = key, control
        self.simple, self.channels, self.meter = simple, channels, meter

    def state(self):
        count = read(self.channels, 3, U)
        require(1 <= count <= 64, "Unexpected channel count.")
        values = (F * count)()
        # IChannelAudioVolume::GetAllVolumes
        invoke(self.channels, 7, [U, C.POINTER(F)], count, values)
        return {"id": self.key, "active": read(self.control, 3, U) == 1,
                "master": read(self.simple, 4, F), "muted": bool(read(self.simple, 6, U)),
                "channels": list(values), "step_db": signature(list(values))}

    def write(self, values):
        # The sole write operation. No endpoint, master, registry or device changes.
        array = (F * len(values))(*values)
        invoke(self.channels, 6, [U, C.POINTER(F), P], len(values), array, None)


def guard():
    with Core() as core:
        core.connect()
        require(not core.capture_active(), "Capture active. Finish recording or calls first.")
        folder = C.create_unicode_buffer(32768)
        require(0 < core.kernel.GetSystemDirectoryW(folder, len(folder)) < len(folder),
                "Could not locate Windows system directory.")
        reply = subprocess.run([str(Path(folder.value) / "tasklist.exe"), "/fi",
                                "imagename eq dictation-ducking.exe", "/fo", "csv", "/nh"],
                               capture_output=True, timeout=5, check=True,
                               creationflags=subprocess.CREATE_NO_WINDOW)
        require(b"dictation-ducking.exe" not in reply.stdout.lower().replace(b"\0", b""),
                "Dictation helper running. Wait for it to exit.")


def inspect(sessions):
    peaks = [0.0] * len(sessions)
    if sessions:
        for _ in range(24):
            for i, session in enumerate(sessions):
                peaks[i] = max(peaks[i], read(session.meter, 3, F))
            time.sleep(0.04)
    print(json.dumps([dict(s.state(), peak=round(p, 7)) for s, p in zip(sessions, peaks)],
                     indent=2, allow_nan=False))


def one(sessions, key):
    matches = [s for s in sessions if s.key == key]
    require(len(matches) == 1, "No unique match. Run the read-only check again.")
    return matches[0]


def ramp(session, before, goal):
    """Fade in dB, monitoring for concurrent changes. Never chase an external edit."""
    distance = abs(20 * math.log10(goal[0] / before[0]))
    steps = max(30, math.ceil(distance * 5))
    last = before
    for i in range(1, steps + 1):
        if (i - 1) % 10 == 0:
            guard()
        check_target(session.state(), last)
        target = [a * (b / a) ** (i / steps) for a, b in zip(before, goal)]
        session.write(target)
        last = target
        time.sleep(0.1)
    check_target(session.state(), goal)


def change(sessions, args):
    if args.undo:
        backup = json.loads(args.undo.read_text(encoding="utf-8"))
        original = backup["channels"]
        require(signature(original), "Unrecognized backup.")
        session = one(sessions, backup["id"])
        before, goal = [1.0] * len(original), original
    else:
        session = one(sessions, args.restore)
        before = session.state()["channels"]
        require(signature(before), "No matching uniform ducking signature. No change.")
        goal = [1.0] * len(before)
    check_target(session.state(), before)
    print(json.dumps({"id": session.key, "from": before, "to": goal}))
    if not args.undo and not args.confirm_unity:
        print("Preview only. Confirm the intended baseline and reduce player volume first.")
        return
    for _ in range(4):
        guard()
        check_target(session.state(), before)
        time.sleep(0.75)
    if not args.undo:
        filename = f"chrome-before-{session.key}-{time.time_ns()}.json"
        with open(filename, "x", encoding="utf-8") as output:
            json.dump({"id": session.key, "channels": before}, output)
        print(f"Local backup: {filename}", flush=True)
    ramp(session, before, goal)
    with Core() as again:
        again.connect()
        verified = one(again.chrome(), session.key).state()
        check_target(verified, goal)
        print(json.dumps({"verified": verified}))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group()
    action.add_argument("--restore", metavar="ID", help="preview one Chrome session by ID")
    action.add_argument("--undo", type=Path, metavar="BACKUP", help="reapply saved gains to that same session")
    parser.add_argument("--confirm-unity", action="store_true",
                        help="with --restore, apply only if every original channel was 1.0")
    args = parser.parse_args()
    if args.confirm_unity and not args.restore:
        parser.error("--confirm-unity requires --restore ID")
    require(sys.platform == "win32" and C.sizeof(P) == 8, "Use 64-bit Python on Windows.")
    with Core() as core:
        core.connect()
        sessions = list(core.chrome())
        if args.restore or args.undo:
            change(sessions, args)
        else:
            inspect(sessions)


if __name__ == "__main__":
    try:
        main()
    except (OSError, RuntimeError, ValueError, KeyError, TypeError, subprocess.SubprocessError, KeyboardInterrupt) as exc:
        print(f"Stopped. {exc} Recheck current levels before any further action.", file=sys.stderr)
        sys.exit(1)
