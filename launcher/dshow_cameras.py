"""List Windows DirectShow video inputs in the order OpenCV's CAP_DSHOW numbers them.

OpenCV's DirectShow backend opens camera N as the N-th device of
CLSID_VideoInputDeviceCategory, so a name's position here is its index.
Uses only ctypes (no extra packages).
"""

import ctypes
from ctypes import POINTER, byref, c_ubyte, c_ulong, c_ushort, c_void_p, c_wchar_p

CLSID_SYSTEM_DEVICE_ENUM = "{62BE5D10-60EB-11D0-BD3B-00A0C911CE86}"
IID_ICREATE_DEV_ENUM = "{29840822-5B84-11D0-BD3B-00A0C911CE86}"
CLSID_VIDEO_INPUT_DEVICE_CATEGORY = "{860BB310-5D01-11D0-BD3B-00A0C911CE86}"
IID_IPROPERTY_BAG = "{55272A00-42CB-11CE-8135-00AA004BB851}"


class GUID(ctypes.Structure):
    _fields_ = [
        ("Data1", c_ulong),
        ("Data2", c_ushort),
        ("Data3", c_ushort),
        ("Data4", c_ubyte * 8),
    ]


class VARIANT(ctypes.Structure):
    # vt, three reserved words, then the 16-byte value union (a BSTR pointer here).
    _fields_ = [
        ("vt", c_ushort),
        ("reserved1", c_ushort),
        ("reserved2", c_ushort),
        ("reserved3", c_ushort),
        ("value", c_void_p),
        ("padding", c_void_p),
    ]


def _guid(text):
    guid = GUID()
    if ctypes.windll.ole32.CLSIDFromString(c_wchar_p(text), byref(guid)) != 0:
        raise OSError(f"Bad GUID {text}")
    return guid


def _method(obj, index, *argtypes):
    """Call slot `index` of a COM object's vtable; returns the HRESULT."""
    table = ctypes.cast(obj, POINTER(POINTER(c_void_p))).contents
    function = ctypes.WINFUNCTYPE(ctypes.c_long, c_void_p, *argtypes)(table[index])
    return lambda *args: function(obj, *args)


def _release(obj):
    if obj:
        _method(obj, 2)()


def video_devices():
    """Friendly names of the DirectShow video inputs, in index order."""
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


if __name__ == "__main__":
    for index, name in enumerate(video_devices()):
        print(index, name)
