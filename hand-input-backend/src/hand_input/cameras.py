"""List the cameras this machine offers, each with the settings that open it.

Windows: DirectShow video inputs, in the order OpenCV's CAP_DSHOW numbers them
(a name's position is its index). Uses only ctypes, so the launcher can import
it without the vision packages.
Linux: the V4L2 capture nodes (/sys/class/video4linux, index 0 = the main node
of a device; metadata nodes are skipped). Opened by node, not by count.
Elsewhere: indexes 0-3 without names, opened by OpenCV's default backend.

Listing never opens a camera, so it is safe while one is running.

The camera chosen in the web page is saved by name and backend (not by index,
which changes when cameras are plugged in) in CHOICE_FILE, a local file that is
not committed. launcher/start.py opens the saved camera when it is connected, and
so does the hand-input server started on its own (apply_choice).
"""

import ctypes
import json
from pathlib import Path
import sys

FALLBACK_COUNT = 4
# hand-input-backend/camera_choice.json; listed in .gitignore.
CHOICE_FILE = Path(__file__).resolve().parents[2] / "camera_choice.json"
# Backends whose cameras have stable names; auto/msmf numbers are not saved.
SAVED_BACKENDS = ("dshow", "v4l2")

CLSID_SYSTEM_DEVICE_ENUM = "{62BE5D10-60EB-11D0-BD3B-00A0C911CE86}"
IID_ICREATE_DEV_ENUM = "{29840822-5B84-11D0-BD3B-00A0C911CE86}"
CLSID_VIDEO_INPUT_DEVICE_CATEGORY = "{860BB310-5D01-11D0-BD3B-00A0C911CE86}"
IID_IPROPERTY_BAG = "{55272A00-42CB-11CE-8135-00AA004BB851}"


class GUID(ctypes.Structure):
    _fields_ = [
        ("Data1", ctypes.c_ulong),
        ("Data2", ctypes.c_ushort),
        ("Data3", ctypes.c_ushort),
        ("Data4", ctypes.c_ubyte * 8),
    ]


class VARIANT(ctypes.Structure):
    # vt, three reserved words, then the 16-byte value union (a BSTR pointer here).
    _fields_ = [
        ("vt", ctypes.c_ushort),
        ("reserved1", ctypes.c_ushort),
        ("reserved2", ctypes.c_ushort),
        ("reserved3", ctypes.c_ushort),
        ("value", ctypes.c_void_p),
        ("padding", ctypes.c_void_p),
    ]


def _guid(text):
    guid = GUID()
    if ctypes.windll.ole32.CLSIDFromString(ctypes.c_wchar_p(text), ctypes.byref(guid)) != 0:
        raise OSError(f"Bad GUID {text}")
    return guid


def _method(obj, index, *argtypes):
    """Call slot `index` of a COM object's vtable; returns the HRESULT."""
    table = ctypes.cast(obj, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
    function = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, *argtypes)(table[index])
    return lambda *args: function(obj, *args)


def _release(obj):
    if obj:
        _method(obj, 2)()


def video_devices():
    """Friendly names of the DirectShow video inputs, in index order (Windows only)."""
    from ctypes import POINTER, byref, c_ulong, c_void_p, c_wchar_p

    ole32, oleaut32 = ctypes.windll.ole32, ctypes.windll.oleaut32
    initialized = ole32.CoInitializeEx(None, 2) in (0, 1)  # S_OK or S_FALSE
    names = []
    enum = monikers = None
    try:
        enum = c_void_p()
        hr = ole32.CoCreateInstance(
            byref(_guid(CLSID_SYSTEM_DEVICE_ENUM)),
            None,
            1,  # CLSCTX_INPROC_SERVER
            byref(_guid(IID_ICREATE_DEV_ENUM)),
            byref(enum),
        )
        if hr != 0:
            raise OSError(f"CoCreateInstance(SystemDeviceEnum) failed: {hr:#x}")
        monikers = c_void_p()
        # ICreateDevEnum::CreateClassEnumerator; S_FALSE (1) means no devices.
        hr = _method(enum, 3, POINTER(GUID), POINTER(c_void_p), c_ulong)(
            byref(_guid(CLSID_VIDEO_INPUT_DEVICE_CATEGORY)), byref(monikers), 0
        )
        if hr != 0 or not monikers:
            return names
        bag_iid = _guid(IID_IPROPERTY_BAG)
        while True:
            moniker, fetched = c_void_p(), c_ulong()
            # IEnumMoniker::Next
            if _method(monikers, 3, c_ulong, POINTER(c_void_p), POINTER(c_ulong))(
                1, byref(moniker), byref(fetched)
            ) != 0 or not fetched.value:
                break
            bag = c_void_p()
            try:
                # IMoniker::BindToStorage
                hr = _method(moniker, 9, c_void_p, c_void_p, POINTER(GUID), POINTER(c_void_p))(
                    None, None, byref(bag_iid), byref(bag)
                )
                name = ""
                if hr == 0:
                    value = VARIANT()
                    # IPropertyBag::Read
                    if _method(bag, 3, c_wchar_p, POINTER(VARIANT), c_void_p)(
                        "FriendlyName", byref(value), None
                    ) == 0 and value.vt == 8 and value.value:  # VT_BSTR
                        name = ctypes.wstring_at(value.value)
                    oleaut32.VariantClear(byref(value))
                names.append(name)
            finally:
                _release(bag)
                _release(moniker)
        return names
    finally:
        _release(monikers)
        _release(enum)
        if initialized:
            ole32.CoUninitialize()


def v4l2_devices(root=Path("/sys/class/video4linux")):
    """(node, name) of each V4L2 capture node, in node order (Linux only)."""
    found = []
    for entry in root.glob("video*"):
        number = entry.name[5:]
        if not number.isdigit():
            continue
        try:
            # A device's metadata node has index 1; its capture node has index 0.
            if (entry / "index").read_text().strip() not in ("", "0"):
                continue
        except OSError:
            pass
        try:
            name = (entry / "name").read_text().strip()
        except OSError:
            name = ""
        found.append((int(number), f"/dev/video{number}", name))
    return [(node, name) for _, node, name in sorted(found)]


def list_cameras(platform=sys.platform):
    """Every camera, as {id, name, device_name, index, backend, device}.

    name is what the page shows; device_name is the bare device name the choice is
    saved by ("" when the system gives none).
    """
    if platform == "win32":
        return [
            {
                "id": f"dshow:{index}",
                "name": name or f"Camera {index}",
                "device_name": name,
                "index": index,
                "backend": "dshow",
                "device": "",
            }
            for index, name in enumerate(video_devices())
        ]
    if platform.startswith("linux"):
        return [
            {
                "id": node,
                "name": f"{name} ({node})" if name else node,
                "device_name": name,
                "index": 0,
                "backend": "v4l2",
                "device": node,
            }
            for node, name in v4l2_devices()
        ]
    return [
        {
            "id": f"auto:{index}",
            "name": f"Camera {index}",
            "device_name": "",
            "index": index,
            "backend": "auto",
            "device": "",
        }
        for index in range(FALLBACK_COUNT)
    ]


def selected_id(camera):
    """The list id of the camera these CameraSettings open, or None if it has none."""
    if camera.backend == "v4l2":
        return camera.device or None
    if sys.platform == "win32":
        # auto and msmf may number cameras differently; dshow matches the list.
        return f"dshow:{camera.index}" if camera.backend == "dshow" else None
    return f"auto:{camera.index}" if camera.backend == "auto" else None


def load_choice(path=CHOICE_FILE):
    """The saved camera as {name, backend}, or None (no file, unreadable or incomplete)."""
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if (
        isinstance(data, dict)
        and isinstance(data.get("name"), str)
        and data["name"]
        and data.get("backend") in SAVED_BACKENDS
    ):
        return {"name": data["name"], "backend": data["backend"]}
    return None


def save_choice(camera, path=CHOICE_FILE):
    """Save camera (a list_cameras entry) by name; None if it has no name to save it by."""
    if not camera.get("device_name") or camera.get("backend") not in SAVED_BACKENDS:
        return None
    choice = {"name": camera["device_name"], "backend": camera["backend"]}
    Path(path).write_text(json.dumps(choice, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return choice


def clear_choice(path=CHOICE_FILE):
    """Forget the saved camera: the launcher picks one automatically again."""
    Path(path).unlink(missing_ok=True)


def find_choice(cameras, choice):
    """The first listed camera with the saved name and backend, or None."""
    if not choice:
        return None
    return next(
        (
            c
            for c in cameras
            if c["backend"] == choice["backend"] and c.get("device_name") == choice["name"]
        ),
        None,
    )


def apply_choice(camera, path=CHOICE_FILE, log=print):
    """Point CameraSettings camera at the saved camera if it is connected.

    For the server started without the launcher (which decides itself and passes
    --ignore-saved-camera). Returns True when the saved camera is used; otherwise
    camera keeps the config file's settings, and a missing saved camera is logged.
    """
    choice = load_choice(path)
    if not choice:
        return False
    try:
        listed = list_cameras()
    except OSError as error:
        log(f"Could not list cameras ({error}).")
        listed = []
    found = find_choice(listed, choice)
    if found is None:
        log(
            f'Saved camera "{choice["name"]}" ({choice["backend"]}) is not connected: '
            "using the camera in the config file."
        )
        return False
    camera.index, camera.backend, camera.device = found["index"], found["backend"], found["device"]
    log(f"Hand tracking uses the saved camera: {found['name']}")
    return True


if __name__ == "__main__":
    for camera in list_cameras():
        print(camera["id"], camera["name"])
