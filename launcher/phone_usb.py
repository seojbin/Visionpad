"""Stream an Android phone's camera over USB with scrcpy (Windows and Linux).

Windows shows the HCI-PhoneCam window for OBS Virtual Camera; Linux also writes
the stream to v4l2loopback /dev/video10, which the tracker opens directly.
"""

import argparse
import hashlib
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import tarfile
import time
import tomllib
import tempfile
import urllib.request
import zipfile

ROOT = Path(__file__).resolve().parents[1]
WINDOWS = sys.platform == "win32"
EXE = ".exe" if WINDOWS else ""
V4L2_DEVICE = "/dev/video10"

SCRCPY_VERSION = "5.0.1"
# Official release assets and their SHA-256 (github.com/Genymobile/scrcpy/releases).
SCRCPY_BUILDS = {
    "win64": (
        f"scrcpy-win64-v{SCRCPY_VERSION}.zip",
        "b12a2c4ee8be317422451fc7dcf8ee20a71b5ea7ef9ad73ddd825a25316227a5",
    ),
    "linux-x86_64": (
        f"scrcpy-linux-x86_64-v{SCRCPY_VERSION}.tar.gz",
        "9f969d30cc574816077edecda65719c1c70b0aee1df1ba5fa00779ac07b8fd6e",
    ),
}


def build_name():
    if WINDOWS:
        return "win64"
    if sys.platform.startswith("linux") and platform.machine() in ("x86_64", "AMD64"):
        return "linux-x86_64"
    raise RuntimeError("Automatic scrcpy setup supports Windows x64 and Linux x86_64.")


def usable_scrcpy(path):
    """A copied executable alone is not the portable distribution."""
    path = Path(path)
    return (
        path.is_file()
        and (path.parent / "scrcpy-server").is_file()
        and (not WINDOWS or any(path.parent.glob("SDL*.dll")))
        and ((path.parent / f"adb{EXE}").is_file() or shutil.which("adb") is not None)
    )


def find_scrcpy(explicit=""):
    if explicit:
        path = Path(os.path.expandvars(explicit)).expanduser()
        if not path.is_absolute():
            path = ROOT / path
        if path.is_dir():
            path = path / f"scrcpy{EXE}"
        path = path.resolve()
        if not usable_scrcpy(path):
            raise RuntimeError(
                f"Incomplete scrcpy path: {path}. Set scrcpy_path = '' in "
                "launcher/phone.toml to use automatic setup, or specify the "
                "full official distribution containing scrcpy, adb and scrcpy-server."
            )
        return path
    candidates = [ROOT / f"tools/scrcpy/scrcpy{EXE}"]
    found = shutil.which("scrcpy")
    if found:
        candidates.append(Path(found).resolve())
    for directory in (
        ROOT / "tools",
        ROOT,
        Path.home() / "Downloads",
        Path.home() / ".local/opt/scrcpy",
    ):
        if directory.is_dir():
            candidates.extend(sorted(directory.glob(f"scrcpy*/scrcpy{EXE}")))
            candidates.extend(sorted(directory.glob(f"scrcpy*/scrcpy*/scrcpy{EXE}")))
    local_app = os.environ.get("LOCALAPPDATA")
    if WINDOWS and local_app:
        packages = Path(local_app) / "Microsoft/WinGet/Packages"
        candidates.extend(sorted(packages.glob("Genymobile.scrcpy*/scrcpy.exe")))
        candidates.extend(
            sorted(packages.glob("Genymobile.scrcpy*/scrcpy*/scrcpy.exe"))
        )
    for candidate in candidates:
        candidate = candidate.resolve()
        if usable_scrcpy(candidate):
            return candidate
    return None


def download_scrcpy(destination, name, sha256):
    url = (
        "https://github.com/Genymobile/scrcpy/releases/download/"
        f"v{SCRCPY_VERSION}/{name}"
    )
    print(f"Downloading official scrcpy {SCRCPY_VERSION} ({name})...", flush=True)
    request = urllib.request.Request(url, headers={"User-Agent": "HCI-PBL-Setup"})
    digest = hashlib.sha256()
    received = 0
    with urllib.request.urlopen(request, timeout=45) as source, destination.open(
        "wb"
    ) as target:
        while True:
            chunk = source.read(1024 * 1024)
            if not chunk:
                break
            received += len(chunk)
            if received > 256 * 1024 * 1024:
                raise RuntimeError("Unexpectedly large scrcpy download; stopped.")
            digest.update(chunk)
            target.write(chunk)
            if received % (5 * 1024 * 1024) == 0:
                print(f"  Downloaded {received // (1024 * 1024)} MB", flush=True)
    if digest.hexdigest() != sha256:
        raise RuntimeError(
            "scrcpy download SHA-256 mismatch. The download was not installed; retry or use the official archive manually."
        )


def unpack_scrcpy(archive, staging):
    if archive.name.endswith(".zip"):
        with zipfile.ZipFile(archive) as bundle:
            names = [member.filename for member in bundle.infolist()]
            check_members(names, staging)
            bundle.extractall(staging)
    else:
        with tarfile.open(archive) as bundle:
            members = bundle.getmembers()
            check_members([member.name for member in members], staging)
            if any(not (m.isfile() or m.isdir()) for m in members):
                raise RuntimeError("Unexpected link or device in scrcpy archive")
            bundle.extractall(staging)
    matches = list(staging.rglob(f"scrcpy{EXE}"))
    if len(matches) != 1 or not usable_scrcpy(matches[0]):
        raise RuntimeError(
            "The scrcpy archive is incomplete: executable, server and ADB are required."
        )
    # Official portable installation must include its own ADB, even if PATH has one.
    if not (matches[0].parent / f"adb{EXE}").is_file():
        raise RuntimeError("The official scrcpy archive has no adb")
    return matches[0].parent


def check_members(names, staging):
    # Reject unsafe archive paths even after integrity checking.
    for name in names:
        destination = (staging / name).resolve()
        if (
            not destination.is_relative_to(staging.resolve())
            or "\\" in name
            or ":" in name
        ):
            raise RuntimeError("Unexpected path in scrcpy archive")


def install_scrcpy():
    build = build_name()
    name, sha256 = SCRCPY_BUILDS[build]
    tools = ROOT / "tools"
    tools.mkdir(exist_ok=True)
    final = tools / f"scrcpy-{build}-v{SCRCPY_VERSION}"
    if usable_scrcpy(final / f"scrcpy{EXE}"):
        return final / f"scrcpy{EXE}"
    if final.exists():
        raise RuntimeError(
            f"Incomplete installation exists: {final}. Rename this folder and retry."
        )
    # Stage beside the final folder so publication is an atomic rename.
    with tempfile.TemporaryDirectory(prefix=".scrcpy-setup-", dir=tools) as temp:
        temporary = Path(temp)
        archive = temporary / name
        download_scrcpy(archive, name, sha256)
        staging = temporary / "unpacked"
        staging.mkdir()
        folder = unpack_scrcpy(archive, staging)
        folder.rename(final)
    print(f"scrcpy ready: {final}", flush=True)
    return final / f"scrcpy{EXE}"


def load_config():
    with (ROOT / "launcher/phone.toml").open("rb") as stream:
        return tomllib.load(stream)


def find_or_install_scrcpy(config):
    scrcpy = find_scrcpy(config.get("scrcpy_path", ""))
    if scrcpy is None:
        print(
            "scrcpy was not found. Preparing it in this project (internet required).",
            flush=True,
        )
        scrcpy = install_scrcpy()
    return scrcpy


def find_adb(scrcpy):
    adb = scrcpy.parent / f"adb{EXE}"
    if adb.is_file():
        return adb
    located = shutil.which("adb")
    if not located:
        raise RuntimeError(
            "adb is missing. Extract all files in the official scrcpy archive, not only scrcpy."
        )
    return Path(located)


def ensure_loopback():
    """Linux: the tracker reads the phone from this virtual camera."""
    if WINDOWS or Path(V4L2_DEVICE).exists():
        return
    print(
        f"Creating {V4L2_DEVICE} for the phone camera (sudo may ask for a password).",
        flush=True,
    )
    code = subprocess.call(
        [
            "sudo",
            "modprobe",
            "v4l2loopback",
            "video_nr=10",
            "card_label=PhoneCam",
            "exclusive_caps=1",
        ]
    )
    if code or not Path(V4L2_DEVICE).exists():
        raise RuntimeError(
            f"Could not create {V4L2_DEVICE}. Install v4l2loopback "
            "(Ubuntu: sudo apt install v4l2loopback-dkms) and retry."
        )


def start_detached(command, cwd):
    """Start an outside app (OBS) that must survive closing the launcher."""
    flags = getattr(subprocess, "CREATE_BREAKAWAY_FROM_JOB", 0)
    try:
        subprocess.Popen(command, cwd=cwd, creationflags=flags)
    except OSError:
        subprocess.Popen(command, cwd=cwd)


def parse_devices(output):
    return [
        line.split()[0]
        for line in output.splitlines()
        if len(line.split()) >= 2 and line.split()[1] == "device"
    ]


def camera_command(scrcpy, serial, config):
    command = [
        str(scrcpy),
        "--serial",
        serial,
        "--video-source=camera",
        "--no-audio",
        "--no-control",
        "--window-title=HCI-PhoneCam",
        f"--camera-size={config.get('size', '1280x720')}",
        f"--camera-fps={int(config.get('fps', 30))}",
    ]
    camera_id = str(config.get("camera_id", "")).strip()
    command.append(f"--camera-id={camera_id}" if camera_id else "--camera-facing=back")
    if not WINDOWS:
        command.append(f"--v4l2-sink={V4L2_DEVICE}")
    return command


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--list-cameras", action="store_true")
    args = parser.parse_args()
    config = load_config()
    scrcpy = find_or_install_scrcpy(config)
    print(f"Using scrcpy: {scrcpy}", flush=True)
    adb = find_adb(scrcpy)
    environment = {**os.environ, "ADB": str(adb)}
    result = subprocess.run(
        [str(adb), "devices", "-l"],
        capture_output=True,
        text=True,
        timeout=15,
        check=True,
    )
    print(result.stdout, flush=True)
    serial = str(config.get("serial", "")).strip()
    devices = parse_devices(result.stdout)
    if serial and serial not in devices:
        raise RuntimeError(
            "Configured phone is not authorized/connected. Check serial in launcher/phone.toml."
        )
    if not serial:
        # Exclude TCP/IP and emulator transports: this launcher is for USB.
        usb_devices = [
            d
            for d in devices
            if ":" not in d and not d.startswith("emulator-") and "_adb-tls-" not in d
        ]
        if len(usb_devices) != 1:
            raise RuntimeError(
                "Connect exactly one USB phone, enable USB debugging, unlock and accept its authorization dialog. For multiple phones set serial in launcher/phone.toml."
            )
        serial = usb_devices[0]
    version = subprocess.run(
        [str(adb), "-s", serial, "shell", "getprop", "ro.build.version.sdk"],
        capture_output=True,
        text=True,
        timeout=15,
        check=True,
    ).stdout.strip()
    if not version.isdigit() or int(version) < 31:
        raise RuntimeError(
            "scrcpy CAMERA capture needs Android 12 or newer. Older phones need a virtual-webcam app."
        )
    if args.list_cameras:
        return subprocess.call(
            [str(scrcpy), "--serial", serial, "--list-cameras"],
            cwd=scrcpy.parent,
            env=environment,
        )
    ensure_loopback()
    command = camera_command(scrcpy, serial, config)
    print("Phone camera command:", subprocess.list2cmdline(command), flush=True)
    if WINDOWS:
        print(
            "OBS: capture the HCI-PhoneCam window, then click Start Virtual Camera.",
            flush=True,
        )
        # Only launch the OBS interface; never change an existing user's scenes or start recording.
        obs = (
            Path(os.environ.get("ProgramFiles", r"C:\Program Files"))
            / "obs-studio/bin/64bit/obs64.exe"
        )
        if obs.is_file():
            start_detached([str(obs)], obs.parent)
    process = None
    try:
        while True:
            started = time.monotonic()
            process = subprocess.Popen(command, cwd=scrcpy.parent, env=environment)
            code = process.wait()
            if code == 0:
                return 0  # Closing the phone window is intentional.
            if time.monotonic() - started < 5:
                raise RuntimeError(
                    "scrcpy failed to start. Read the error above; run "
                    "launcher/phone_usb.py --list-cameras and check camera_id/size in launcher/phone.toml."
                )
            print(
                "USB capture interrupted; retrying in 3 seconds. Check cable and phone authorization.",
                flush=True,
            )
            time.sleep(3)
    finally:
        if process is not None and process.poll() is None:
            process.terminate()
            try:
                process.wait(timeout=3)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except KeyboardInterrupt:
        raise SystemExit(130)
    except (
        OSError,
        RuntimeError,
        ValueError,
        zipfile.BadZipFile,
        tarfile.TarError,
        subprocess.SubprocessError,
    ) as error:
        print(f"Phone camera failed: {error}", file=sys.stderr)
        raise SystemExit(1)
