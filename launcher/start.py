"""Install if needed, prepare the connected camera, then run tracking and the game.

Everything runs as children of this one window: Ctrl+C, closing the window, or
the tracker or game stopping ends all of them. OBS and iVCam are outside apps
and stay open.
"""

import os
from pathlib import Path
import signal
import subprocess
import sys
import threading
import time

import dshow_cameras
import phone_iphone
import phone_usb

ROOT = Path(__file__).resolve().parents[1]
GAME = ROOT
BACKEND = GAME / "hand-input-backend"
WINDOWS = sys.platform == "win32"
BIN = "Scripts/python.exe" if WINDOWS else "bin/python"
GAME_PORT = 8003
# Apple's USB vendor ID; iPhones use product IDs 0x12xx (keyboards and mice do not).
IPHONE_PATTERN = r"USB\\VID_05AC&PID_12"


def venv_python(root, names=(".venv",)):
    for name in names:
        python = root / name / BIN
        if python.is_file():
            return python
    return None


def installed():
    # Check what setup.py installs, not only that the folders exist, so opening
    # the launcher again repairs an interrupted or damaged install.
    backend, game = venv_python(BACKEND), venv_python(GAME, (".venv", "venv"))
    if backend is None or game is None:
        return False
    environment = {**os.environ, "PYTHONUTF8": "1"}
    environment.pop("PYTHONPATH", None)
    quiet = {"env": environment, "stdout": subprocess.DEVNULL, "stderr": subprocess.DEVNULL}
    return (
        subprocess.call([str(backend), "-c", "import cv2, mediapipe, websockets"], cwd=BACKEND, **quiet) == 0
        and subprocess.call([str(game), "engine/launcher/launch_game.py", "--check"], cwd=GAME, **quiet) == 0
    )


def find_adb():
    try:
        scrcpy = phone_usb.find_or_install_scrcpy(phone_usb.load_config())
        return phone_usb.find_adb(scrcpy)
    except (OSError, RuntimeError, ValueError) as error:
        print(f"Android phones cannot be detected: {error}", flush=True)
        return None


def parse_android(output):
    # An unauthorized phone is still an Android phone; phone_usb.py explains the fix.
    return [
        line.split()[0]
        for line in output.splitlines()
        if len(line.split()) >= 2
        and line.split()[1] in ("device", "unauthorized")
        and ":" not in line.split()[0]
        and not line.split()[0].startswith("emulator-")
    ]


def android_connected():
    adb = find_adb()
    if adb is None:
        return False
    try:
        result = subprocess.run(
            [str(adb), "devices"], capture_output=True, text=True, timeout=15
        )
    except (OSError, subprocess.SubprocessError):
        return False
    return bool(parse_android(result.stdout))


def iphone_connected():
    if not WINDOWS:
        for device in Path("/sys/bus/usb/devices").glob("*"):
            try:
                vendor = (device / "idVendor").read_text().strip()
                product = (device / "idProduct").read_text().strip()
            except OSError:
                continue
            if vendor == "05ac" and product.startswith("12"):
                return True
        return False
    command = (
        "@(Get-PnpDevice -PresentOnly | Where-Object { $_.InstanceId -match '"
        + IPHONE_PATTERN
        + "' }).Count"
    )
    try:
        result = subprocess.run(
            ["powershell", "-NoProfile", "-Command", command],
            capture_output=True,
            text=True,
            timeout=20,
        )
    except (OSError, subprocess.SubprocessError):
        return False
    count = result.stdout.strip()
    return count.isdigit() and int(count) > 0


# The camera each phone source arrives as (by Windows name; Android on Linux by node).
PHONE_CAMERAS = {"android": "obs virtual camera", "iphone": "ivcam"}


def is_phone_camera(source, name, device=""):
    """True if the camera named name (at v4l2 node device) is source's phone camera."""
    if source == "android" and device and device == phone_usb.V4L2_DEVICE:
        return True
    return source in PHONE_CAMERAS and PHONE_CAMERAS[source] in name.lower()


def saved_camera_arguments(choice_file=None, source="webcam"):
    """windows_runner.py arguments for the camera saved in the web page's camera list.

    None when nothing is saved, when a connected phone (source android or iphone)
    is not the saved camera, or when the saved camera is not connected (the last
    two said in the log): the caller then picks one automatically.
    """
    choice = dshow_cameras.load_choice(choice_file or dshow_cameras.CHOICE_FILE)
    if not choice:
        return None
    try:
        cameras = dshow_cameras.list_cameras()
    except OSError as error:
        print(f"Could not list cameras ({error}).", flush=True)
        cameras = []
    camera = dshow_cameras.find_choice(cameras, choice)
    if source in PHONE_CAMERAS and not is_phone_camera(
        source, choice["name"], camera["device"] if camera else ""
    ):
        print(f'Phone connected: ignoring saved camera "{choice["name"]}".', flush=True)
        return None
    if camera is None:
        print(
            f'Saved camera "{choice["name"]}" ({choice["backend"]}) is not connected: '
            "choosing automatically.",
            flush=True,
        )
        return None
    print(f"Hand tracking uses the saved camera: {camera['name']}", flush=True)
    if camera["backend"] == "v4l2":
        return ["--camera-backend", "v4l2", "--camera-device", camera["device"]]
    return ["--camera-index", camera["index"], "--camera-backend", camera["backend"]]


def camera_arguments(source, choice_file=None):
    """windows_runner.py arguments that open the camera for source: android, iphone or webcam.

    The camera saved in the web page comes first, if it is connected, unless a
    connected phone is another camera: the phone wins.
    """
    saved = saved_camera_arguments(choice_file, source)
    if saved is not None:
        return saved
    if not WINDOWS:
        # scrcpy writes to the loopback node; otherwise the config's index 0 is the webcam.
        return ["--camera-device", phone_usb.V4L2_DEVICE] if source == "android" else []
    try:
        names = dshow_cameras.video_devices()
    except OSError as error:
        print(f"Could not list cameras ({error}): using camera 0.", flush=True)
        return []
    print("Cameras: " + (", ".join(f"{i} {n}" for i, n in enumerate(names)) or "none"), flush=True)
    virtual = ("obs virtual camera", "ivcam")
    wanted = {
        "android": lambda name: "obs virtual camera" in name,
        "iphone": lambda name: "ivcam" in name,
        "webcam": lambda name: not any(v in name for v in virtual),
    }[source]
    for index, name in enumerate(names):
        if wanted(name.lower()):
            print(f"Hand tracking uses camera {index}: {name}", flush=True)
            return ["--camera-index", index, "--camera-backend", "dshow"]
    print(f"No {source} camera in the list: using camera 0.", flush=True)
    return []


def kill_children_on_exit():
    """Windows: put this process in a job whose children die when it closes.

    This also covers closing the console window, which skips Python cleanup.
    Linux children get their own process groups and are stopped in stop_all().
    """
    if not WINDOWS:
        return None
    import ctypes
    from ctypes import wintypes

    class Basic(ctypes.Structure):
        _fields_ = [
            ("PerProcessUserTimeLimit", ctypes.c_int64),
            ("PerJobUserTimeLimit", ctypes.c_int64),
            ("LimitFlags", wintypes.DWORD),
            ("MinimumWorkingSetSize", ctypes.c_size_t),
            ("MaximumWorkingSetSize", ctypes.c_size_t),
            ("ActiveProcessLimit", wintypes.DWORD),
            ("Affinity", ctypes.c_size_t),
            ("PriorityClass", wintypes.DWORD),
            ("SchedulingClass", wintypes.DWORD),
        ]

    class Extended(ctypes.Structure):
        _fields_ = [
            ("BasicLimitInformation", Basic),
            ("IoInfo", ctypes.c_ulonglong * 6),
            ("ProcessMemoryLimit", ctypes.c_size_t),
            ("JobMemoryLimit", ctypes.c_size_t),
            ("PeakProcessMemoryUsed", ctypes.c_size_t),
            ("PeakJobMemoryUsed", ctypes.c_size_t),
        ]

    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.CreateJobObjectW.restype = wintypes.HANDLE
    kernel32.GetCurrentProcess.restype = wintypes.HANDLE
    kernel32.SetInformationJobObject.argtypes = [
        wintypes.HANDLE,
        ctypes.c_int,
        ctypes.c_void_p,
        wintypes.DWORD,
    ]
    kernel32.AssignProcessToJobObject.argtypes = [wintypes.HANDLE, wintypes.HANDLE]
    job = kernel32.CreateJobObjectW(None, None)
    info = Extended()
    # KILL_ON_JOB_CLOSE, plus BREAKAWAY_OK so OBS and iVCam can stay open.
    info.BasicLimitInformation.LimitFlags = 0x2000 | 0x800
    if not (
        job
        and kernel32.SetInformationJobObject(
            job, 9, ctypes.byref(info), ctypes.sizeof(info)
        )
        and kernel32.AssignProcessToJobObject(job, kernel32.GetCurrentProcess())
    ):
        print(
            "Warning: closing this window may leave servers running; use Ctrl+C.",
            flush=True,
        )
    return job  # The handle closes when this process exits.


def start_child(name, command, cwd, children):
    environment = {**os.environ, "PYTHONUNBUFFERED": "1", "PYTHONUTF8": "1"}
    # A sourced ROS (or other) PYTHONPATH would leak into the environments.
    environment.pop("PYTHONPATH", None)
    process = subprocess.Popen(
        [str(x) for x in command],
        cwd=cwd,
        env=environment,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
        start_new_session=not WINDOWS,
    )

    def relay():
        for line in process.stdout:
            print(f"[{name}] {line}", end="", flush=True)
        print(f"[{name}] stopped (exit {process.wait()})", flush=True)

    threading.Thread(target=relay, daemon=True).start()
    children.append((name, process))
    return process


def signal_group(process, sig):
    try:
        os.killpg(process.pid, sig)
    except (ProcessLookupError, PermissionError):
        pass


def stop_all(children):
    for _, process in children:
        if WINDOWS:
            if process.poll() is None:
                process.terminate()
        else:
            # Also reaches grandchildren such as scrcpy under phone_usb.py.
            signal_group(process, signal.SIGTERM)
    deadline = time.monotonic() + 5
    for _, process in children:
        try:
            process.wait(timeout=max(0.1, deadline - time.monotonic()))
        except subprocess.TimeoutExpired:
            if WINDOWS:
                process.kill()
            else:
                signal_group(process, signal.SIGKILL)
            process.wait()


def interrupt(*_):
    raise KeyboardInterrupt


def main():
    if not (WINDOWS or sys.platform.startswith("linux")):
        raise RuntimeError("This launcher supports Windows and Linux.")
    if not installed():
        print("Installing or repairing the camera and game environments.", flush=True)
        code = subprocess.call([sys.executable, str(ROOT / "launcher/setup.py")], cwd=ROOT)
        if code or not installed():
            raise RuntimeError("Setup failed. Read the error above and retry.")
    job = kill_children_on_exit()  # noqa: F841 (kept open for this process's lifetime)
    if not WINDOWS:
        signal.signal(signal.SIGTERM, interrupt)
        signal.signal(signal.SIGHUP, interrupt)  # the terminal window was closed
    children = []
    try:
        # The connected source decides which camera tracking opens (camera_arguments).
        source = "webcam"
        if android_connected():
            print("Android phone found: starting scrcpy.", flush=True)
            try:
                # Linux asks for sudo here, before the children share this window.
                phone_usb.ensure_loopback()
                if WINDOWS:
                    print(
                        "In OBS, capture the HCI-PhoneCam window and click Start Virtual Camera.",
                        flush=True,
                    )
                start_child(
                    "phone",
                    [sys.executable, ROOT / "launcher/phone_usb.py"],
                    ROOT,
                    children,
                )
                source = "android"
            except RuntimeError as error:
                print(f"Phone camera skipped: {error}", flush=True)
        elif iphone_connected():
            if WINDOWS:
                print("iPhone found: starting the iVCam client.", flush=True)
                client = phone_iphone.find_client()
                if client is None:
                    print(
                        f"iVCam client not found. Install it: {phone_iphone.DOWNLOAD_URL}"
                    )
                else:
                    phone_usb.start_detached([str(client)], client.parent)
                    print(
                        "Start iVCam on the iPhone too and confirm live video.",
                        flush=True,
                    )
                    source = "iphone"
            else:
                print(
                    "iPhone found, but iVCam has no Linux client: using the webcam.",
                    flush=True,
                )
        else:
            print("No phone found: using the webcam.", flush=True)

        config = "config.windows.toml" if WINDOWS else "config.linux.toml"
        tracking = start_child(
            "tracking",
            # camera_arguments already weighed the saved camera against the phone.
            [venv_python(BACKEND), "windows_runner.py", "--config", config, "--ignore-saved-camera"]
            + camera_arguments(source),
            BACKEND,
            children,
        )
        game = start_child(
            "game",
            [
                venv_python(GAME, (".venv", "venv")),
                "engine/launcher/launch_game.py",
                "--port",
                GAME_PORT,
                "--prepare-demo",
            ],
            GAME,
            children,
        )
        print("Camera: http://127.0.0.1:8766")
        print(f"Game:   http://127.0.0.1:{GAME_PORT}")
        print("Game hand-tracking address: ws://127.0.0.1:8765")
        print("The camera retries every 3 seconds until it delivers frames.")
        print("Ctrl+C or closing this window stops everything.", flush=True)
        while tracking.poll() is None and game.poll() is None:
            time.sleep(0.5)
        print("The tracker or the game stopped; stopping everything.", flush=True)
        return 1
    except KeyboardInterrupt:
        print("\nStopping everything...", flush=True)
        return 0
    finally:
        signal.signal(signal.SIGINT, signal.SIG_IGN)
        stop_all(children)


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, RuntimeError, ValueError) as error:
        print(f"Start failed: {error}", file=sys.stderr)
        raise SystemExit(1)
