"""ctypes wrapper for JoeScan's jcam_dll on Windows.

This module binds directly to the exported stdcall API in ``jcam_dll.dll``.
Build the DLL with Visual Studio first, then load it from Python with:

    from jcam_ctypes import JcamDLL
    js = JcamDLL(r"C:\path\to\jcam_dll.dll")

The wrapper intentionally stays close to the C API. Packed structures and
calling conventions match ``jcam_dll.h``.
"""

from __future__ import annotations

import ctypes
from ctypes import POINTER, WinDLL
from pathlib import Path
from typing import Iterable, Optional, Union


INT8 = ctypes.c_int8
INT16 = ctypes.c_int16
INT32 = ctypes.c_int32
UINT8 = ctypes.c_uint8
UINT16 = ctypes.c_uint16
UINT32 = ctypes.c_uint32
BOOL = ctypes.c_bool
SIZE_T = ctypes.c_size_t
JCONNECTION = ctypes.c_void_p

MAX_HORIZONTAL = 324
MAX_VERTICAL = 243
OPTIONS_SIZE = 512
DATE_LENGTH = 32

OPERATION_FAILURE = 21
SCANNER_FAILURE = -1
INVALID_PARAMETER = -2
PROFILE_UNAVAILABLE = -3
SOCKET_TIMEOUT = -4

SYNC_MODE_OVERRUN = 0x00000001

IPS_STATIC = 0
IPS_BY_ID = 1
IPS_BY_DHCP = 2

STATUS_NORMAL = 0
STATUS_ACTIVE = 1

LASER0 = 0
LASER1 = 1
LASER2 = 2
LASER3 = 3
LASER4 = 4


class ProfileDataPoint(ctypes.Structure):
    _pack_ = 1
    _fields_ = [
        ("x", INT32),
        ("y", INT32),
        ("brightness", INT32),
    ]


class ScanDataPoint(ctypes.Structure):
    _pack_ = 1
    _fields_ = [
        ("data", INT32),
        ("status", INT32),
        ("brightness", INT32),
    ]


class jsProfile(ctypes.Structure):
    _pack_ = 1
    _fields_ = [
        ("sequenceNumber", INT32),
        ("location", INT32),
        ("sendLocation", INT32),
        ("laserOnTime", INT32),
        ("timeInHead", INT32),
        ("inputs", INT32),
        ("flags", INT32),
        ("laserIndex", INT32),
        ("reserved2", INT32),
        ("numberPoints", INT32),
        ("data", ProfileDataPoint * MAX_VERTICAL),
    ]


class jsImage(ctypes.Structure):
    _pack_ = 1
    _fields_ = [
        ("exposureTime", INT32),
        ("reserved1", INT32),
        ("reserved2", INT32),
        ("numberHorizontal", INT32),
        ("numberVertical", INT32),
        ("image", UINT8 * (MAX_HORIZONTAL * MAX_VERTICAL)),
    ]


class jsScan(ctypes.Structure):
    _pack_ = 1
    _fields_ = [
        ("location", INT32),
        ("sendLocation", INT32),
        ("laserOnTime", INT32),
        ("timeInHead", INT32),
        ("inputs", INT32),
        ("flags", INT32),
        ("reserved1", INT32),
        ("reserved2", INT32),
        ("numberPoints", INT32),
        ("data", ScanDataPoint * MAX_VERTICAL),
    ]


class jsResponsePacket(ctypes.Structure):
    _pack_ = 1
    _fields_ = [
        ("macAddress", UINT8 * 6),
        ("currentIpSetup", UINT8),
        ("ipAddress", UINT32),
        ("serialNumber", UINT32),
        ("cableId", UINT8),
        ("status", UINT8),
        ("build", UINT32),
        ("options", INT8 * OPTIONS_SIZE),
    ]


class jsOldCalibrationValue(ctypes.Structure):
    _pack_ = 1
    _fields_ = [
        ("x", ctypes.c_double),
        ("y", ctypes.c_double),
        ("roll", ctypes.c_double),
        ("date", ctypes.c_char * DATE_LENGTH),
    ]


def _default_dll_path() -> Path:
    return Path(__file__).with_name("jcam_dll.dll")


def _coerce_path(path: Optional[Union[str, Path]]) -> Path:
    return Path(path) if path is not None else _default_dll_path()


def _bytes_arg(value: Union[str, bytes, Path]) -> bytes:
    if isinstance(value, bytes):
        return value
    if isinstance(value, Path):
        return str(value).encode("ascii")
    return value.encode("ascii")


class JcamError(RuntimeError):
    """Raised when the DLL reports a negative status code."""

    def __init__(self, func_name: str, status: int):
        super().__init__(f"{func_name} failed with status {status}")
        self.func_name = func_name
        self.status = status


class JcamDLL:
    """Thin wrapper over the exported jcam_dll API."""

    def __init__(self, dll_path: Optional[Union[str, Path]] = None):
        path = _coerce_path(dll_path)
        if not path.exists():
            raise FileNotFoundError(f"jcam_dll.dll not found: {path}")
        self.path = path
        self.dll = WinDLL(str(path))
        self._bind_functions()

    def _bind(self, name: str, restype, *argtypes) -> None:
        func = getattr(self.dll, name)
        func.restype = restype
        func.argtypes = list(argtypes)
        setattr(self, name, func)

    def _bind_functions(self) -> None:
        self._bind("jsGetJcamDllMajorVersionNumber", INT32)
        self._bind("jsGetJcamDllMinorVersionNumber", INT32)
        self._bind("jsOpenConnection", JCONNECTION, ctypes.c_char_p)
        self._bind("jsOpenConnectionInt", JCONNECTION, INT32)
        self._bind("jsOpenConnectionBase", JCONNECTION, ctypes.c_char_p, UINT32)
        self._bind("jsCloseConnection", INT32, JCONNECTION)
        self._bind("jsSendProfileRequestN", INT32, JCONNECTION, INT32)
        self._bind("jsReadProfileN", INT32, JCONNECTION, POINTER(jsProfile))
        self._bind("jsGetProfileN", INT32, JCONNECTION, INT32, POINTER(jsProfile))
        self._bind("jsGetProfileFromAllLasers", INT32, JCONNECTION, POINTER(jsProfile), SIZE_T)
        self._bind("jsGetImage", INT32, JCONNECTION, POINTER(jsImage))
        self._bind("jsGetImageN", INT32, JCONNECTION, INT32, POINTER(jsImage))
        self._bind("jsGetScan", INT32, JCONNECTION, POINTER(jsScan))
        self._bind("jsGetScanN", INT32, JCONNECTION, INT32, POINTER(jsScan))
        self._bind("jsGetImageScan", INT32, JCONNECTION, POINTER(jsImage), POINTER(jsScan))
        self._bind("jsGetImageScanN", INT32, JCONNECTION, INT32, POINTER(jsImage), POINTER(jsScan))
        self._bind("jsGetDiagnosticScan", INT32, JCONNECTION, INT32, INT32, INT32, POINTER(jsScan))
        self._bind(
            "jsGetDiagnosticImageScan",
            INT32,
            JCONNECTION,
            INT32,
            INT32,
            INT32,
            POINTER(jsImage),
            POINTER(jsScan),
        )
        self._bind("jsEnterPulseSyncMode", INT32, JCONNECTION)
        self._bind("jsEnterEncoderSyncMode", INT32, JCONNECTION)
        self._bind("jsEnterTimeSyncMode", INT32, JCONNECTION)
        self._bind("jsStartPulseMaster", INT32, JCONNECTION, INT32, INT32)
        self._bind("jsStopPulses", INT32, JCONNECTION)
        self._bind("jsSetAlternatingExposure", INT32, JCONNECTION, BOOL, INT32, INT32)
        self._bind("jsHaltSyncMode", INT32, JCONNECTION)
        self._bind("jsExitSyncMode", INT32, JCONNECTION)
        self._bind("jsSendMultipleProfileRequest", INT32, JCONNECTION, UINT32)
        self._bind("jsReadMultipleProfiles", INT32, JCONNECTION, POINTER(jsProfile), UINT32)
        self._bind("jsReadMultipleProfilesTimeout", INT32, JCONNECTION, POINTER(jsProfile), UINT32, ctypes.c_long)
        self._bind("jsGetMultipleProfiles", INT32, JCONNECTION, POINTER(jsProfile), UINT32)
        self._bind("jsSendProfileRequest", INT32, JCONNECTION)
        self._bind("jsReadProfile", INT32, JCONNECTION, POINTER(jsProfile))
        self._bind("jsGetProfile", INT32, JCONNECTION, POINTER(jsProfile))
        self._bind("jsGetNumberOfOutstandingRequests", SIZE_T, JCONNECTION)
        self._bind("jsCleanUpOutstandingRequests", INT32, JCONNECTION)
        self._bind("jsSetEncoderValue", INT32, JCONNECTION, UINT16)
        self._bind("jsSetEncoderValue32", INT32, JCONNECTION, UINT32)
        self._bind("jsBeginSendParameterFileToScanner", INT32, JCONNECTION, ctypes.c_char_p)
        self._bind("jsEndSendParametersToScanner", INT32, JCONNECTION)
        self._bind("jsSendParameterFileToScanner", INT32, JCONNECTION, ctypes.c_char_p)
        self._bind("jsSendParametersToScanner", INT32, JCONNECTION, ctypes.c_char_p)
        self._bind("jsBeginSendParametersToScanner", INT32, JCONNECTION, ctypes.c_char_p)
        self._bind("jsGetParameterFileFromScanner", INT32, JCONNECTION, ctypes.c_char_p)
        self._bind("jsGetNumberOfErrorMessages", SIZE_T, JCONNECTION)
        self._bind("jsGetErrorMessage", ctypes.c_char_p, JCONNECTION, SIZE_T)
        self._bind("jsReadOldPositionCalibrationsN", INT32, JCONNECTION, INT32, POINTER(jsOldCalibrationValue), UINT32)
        self._bind(
            "jsOverrideLaserAutoexposure",
            INT32,
            JCONNECTION,
            ctypes.c_double,
            ctypes.c_double,
            ctypes.c_double,
            INT32,
            INT32,
            INT32,
            BOOL,
        )
        self._bind(
            "jsOverrideScanWindow",
            INT32,
            JCONNECTION,
            ctypes.c_double,
            ctypes.c_double,
            ctypes.c_double,
            ctypes.c_double,
        )
        self._bind(
            "jsOverrideSyncSettings",
            INT32,
            JCONNECTION,
            ctypes.c_double,
            ctypes.c_double,
            ctypes.c_double,
            INT32,
            BOOL,
            ctypes.c_double,
            ctypes.c_double,
            ctypes.c_double,
            ctypes.c_double,
            ctypes.c_double,
            BOOL,
            BOOL,
        )
        self._bind(
            "jsReadScanWindowN",
            INT32,
            JCONNECTION,
            INT32,
            POINTER(INT32),
            POINTER(INT32),
            POINTER(INT32),
            POINTER(INT32),
        )
        self._bind(
            "jsReadPositionCalibrationN",
            INT32,
            JCONNECTION,
            INT32,
            POINTER(ctypes.c_double),
            POINTER(ctypes.c_double),
            POINTER(ctypes.c_double),
        )
        self._bind("jsSendPositionCalibrationN", INT32, JCONNECTION, INT32, ctypes.c_double, ctypes.c_double, ctypes.c_double)
        self._bind("jsGetScannerStatusFromScanner", INT32, JCONNECTION)
        self._bind("jsGetScannerStatusValue", INT32, JCONNECTION, SIZE_T, POINTER(INT32))
        self._bind("jsGetStatusDescriptionFromScanner", INT32, JCONNECTION, UINT32, POINTER(ctypes.c_char), UINT32)
        self._bind("jsGetImagePixel", INT32, POINTER(jsImage), SIZE_T, SIZE_T)
        self._bind("jsFindAllScanners", INT32, POINTER(jsResponsePacket), SIZE_T)
        self._bind("jsFindScannerByCableId", INT32, INT32, POINTER(jsResponsePacket), SIZE_T)
        self._bind("jsFindScannerBySerialNumber", INT32, INT32, POINTER(jsResponsePacket), SIZE_T)
        self._bind("jsSetStaticIpInt", INT32, UINT32, UINT32, UINT32)
        self._bind("jsSetStaticIpChar", INT32, UINT32, ctypes.c_char_p, ctypes.c_char_p)
        self._bind("jsSetBaseIpInt", INT32, UINT32, UINT32, UINT32)
        self._bind("jsSetBaseIpChar", INT32, UINT32, ctypes.c_char_p, ctypes.c_char_p)
        self._bind("jsSetCableId", INT32, UINT32, UINT32)
        self._bind("jsClearCableId", INT32, UINT32)
        self._bind("jsIsInSyncMode", INT32, JCONNECTION)

    @staticmethod
    def check_status(func_name: str, status: int) -> int:
        if status < 0:
            raise JcamError(func_name, status)
        return status

    def open_connection(self, host: Union[str, bytes]) -> "Connection":
        raw = self.jsOpenConnection(_bytes_arg(host))
        if not raw:
            raise JcamError("jsOpenConnection", SCANNER_FAILURE)
        return Connection(self, raw)

    def open_connection_base(self, host: Union[str, bytes], cable_id: int) -> "Connection":
        raw = self.jsOpenConnectionBase(_bytes_arg(host), cable_id)
        if not raw:
            raise JcamError("jsOpenConnectionBase", SCANNER_FAILURE)
        return Connection(self, raw)

    def find_all_scanners(self, limit: int = 32) -> list[jsResponsePacket]:
        responses = (jsResponsePacket * limit)()
        count = self.check_status("jsFindAllScanners", self.jsFindAllScanners(responses, limit))
        return list(responses[:count])

    def find_scanner_by_cable_id(self, cable_id: int, limit: int = 32) -> list[jsResponsePacket]:
        responses = (jsResponsePacket * limit)()
        count = self.check_status(
            "jsFindScannerByCableId",
            self.jsFindScannerByCableId(cable_id, responses, limit),
        )
        return list(responses[:count])

    def find_scanner_by_serial_number(self, serial_number: int, limit: int = 4) -> list[jsResponsePacket]:
        responses = (jsResponsePacket * limit)()
        count = self.check_status(
            "jsFindScannerBySerialNumber",
            self.jsFindScannerBySerialNumber(serial_number, responses, limit),
        )
        return list(responses[:count])


class Connection:
    """Context-manageable scanner connection."""

    def __init__(self, api: JcamDLL, handle: JCONNECTION):
        self.api = api
        self.handle = handle

    def close(self) -> int:
        if not self.handle:
            return 0
        status = self.api.jsCloseConnection(self.handle)
        self.handle = None
        return status

    def __enter__(self) -> "Connection":
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        self.close()

    def get_profile(self) -> jsProfile:
        profile = jsProfile()
        self.api.check_status("jsGetProfile", self.api.jsGetProfile(self.handle, ctypes.byref(profile)))
        return profile

    def get_profile_n(self, laser_index: int) -> jsProfile:
        profile = jsProfile()
        self.api.check_status("jsGetProfileN", self.api.jsGetProfileN(self.handle, laser_index, ctypes.byref(profile)))
        return profile

    def get_profiles_from_all_lasers(self, count: int) -> list[jsProfile]:
        profiles = (jsProfile * count)()
        self.api.check_status(
            "jsGetProfileFromAllLasers",
            self.api.jsGetProfileFromAllLasers(self.handle, profiles, count),
        )
        return list(profiles)

    def get_image(self) -> jsImage:
        image = jsImage()
        self.api.check_status("jsGetImage", self.api.jsGetImage(self.handle, ctypes.byref(image)))
        return image

    def get_scan(self) -> jsScan:
        scan = jsScan()
        self.api.check_status("jsGetScan", self.api.jsGetScan(self.handle, ctypes.byref(scan)))
        return scan

    def get_image_scan(self) -> tuple[jsImage, jsScan]:
        image = jsImage()
        scan = jsScan()
        self.api.check_status(
            "jsGetImageScan",
            self.api.jsGetImageScan(self.handle, ctypes.byref(image), ctypes.byref(scan)),
        )
        return image, scan

    def send_parameters(self, parameters: Union[str, bytes]) -> int:
        return self.api.check_status(
            "jsSendParametersToScanner",
            self.api.jsSendParametersToScanner(self.handle, _bytes_arg(parameters)),
        )

    def send_parameter_file(self, filename: Union[str, bytes, Path]) -> int:
        return self.api.check_status(
            "jsSendParameterFileToScanner",
            self.api.jsSendParameterFileToScanner(self.handle, _bytes_arg(filename)),
        )

    def get_error_messages(self) -> list[str]:
        count = self.api.jsGetNumberOfErrorMessages(self.handle)
        messages = []
        for index in range(count):
            raw = self.api.jsGetErrorMessage(self.handle, index)
            messages.append(raw.decode("ascii", errors="replace") if raw else "")
        return messages

    def read_multiple_profiles(self, count: int, timeout_ms: Optional[int] = None) -> list[jsProfile]:
        profiles = (jsProfile * count)()
        if timeout_ms is None:
            result = self.api.jsGetMultipleProfiles(self.handle, profiles, count)
            used = self.api.check_status("jsGetMultipleProfiles", result)
        else:
            result = self.api.jsReadMultipleProfilesTimeout(self.handle, profiles, count, timeout_ms)
            used = self.api.check_status("jsReadMultipleProfilesTimeout", result)
        return list(profiles[:used])

    def read_scan_window(self, laser_index: int) -> tuple[int, int, int, int]:
        top = INT32()
        bottom = INT32()
        left = INT32()
        right = INT32()
        self.api.check_status(
            "jsReadScanWindowN",
            self.api.jsReadScanWindowN(
                self.handle,
                laser_index,
                ctypes.byref(top),
                ctypes.byref(bottom),
                ctypes.byref(left),
                ctypes.byref(right),
            ),
        )
        return top.value, bottom.value, left.value, right.value

    def read_position_calibration(self, laser_index: int) -> tuple[float, float, float]:
        x_offset = ctypes.c_double()
        y_offset = ctypes.c_double()
        roll = ctypes.c_double()
        self.api.check_status(
            "jsReadPositionCalibrationN",
            self.api.jsReadPositionCalibrationN(
                self.handle,
                laser_index,
                ctypes.byref(x_offset),
                ctypes.byref(y_offset),
                ctypes.byref(roll),
            ),
        )
        return x_offset.value, y_offset.value, roll.value

    def get_status_description(self, index: int, buffer_size: int = 128) -> str:
        buffer = ctypes.create_string_buffer(buffer_size)
        self.api.check_status(
            "jsGetStatusDescriptionFromScanner",
            self.api.jsGetStatusDescriptionFromScanner(self.handle, index, buffer, buffer_size),
        )
        return decode_c_string_buffer(buffer)


def image_pixels(image: jsImage) -> list[int]:
    """Return the active image region as a flat Python list."""
    width = max(0, min(image.numberHorizontal, MAX_HORIZONTAL))
    height = max(0, min(image.numberVertical, MAX_VERTICAL))
    total = width * height
    return list(image.image[:total])


def profile_points(profile: jsProfile) -> list[ProfileDataPoint]:
    """Return only the valid points in a profile."""
    count = max(0, min(profile.numberPoints, MAX_VERTICAL))
    return list(profile.data[:count])


def scan_points(scan: jsScan) -> list[ScanDataPoint]:
    """Return only the valid points in a scan."""
    count = max(0, min(scan.numberPoints, MAX_VERTICAL))
    return list(scan.data[:count])


def decode_c_string_buffer(buffer: Union[bytes, ctypes.Array[ctypes.c_char]]) -> str:
    raw = bytes(buffer)
    return raw.split(b"\0", 1)[0].decode("ascii", errors="replace")


__all__ = [
    "BOOL",
    "Connection",
    "DATE_LENGTH",
    "INVALID_PARAMETER",
    "IPS_BY_DHCP",
    "IPS_BY_ID",
    "IPS_STATIC",
    "INT8",
    "INT16",
    "INT32",
    "JCONNECTION",
    "JcamDLL",
    "JcamError",
    "LASER0",
    "LASER1",
    "LASER2",
    "LASER3",
    "LASER4",
    "MAX_HORIZONTAL",
    "MAX_VERTICAL",
    "OPERATION_FAILURE",
    "OPTIONS_SIZE",
    "PROFILE_UNAVAILABLE",
    "ProfileDataPoint",
    "SCANNER_FAILURE",
    "SIZE_T",
    "SOCKET_TIMEOUT",
    "STATUS_ACTIVE",
    "STATUS_NORMAL",
    "SYNC_MODE_OVERRUN",
    "ScanDataPoint",
    "UINT8",
    "UINT16",
    "UINT32",
    "decode_c_string_buffer",
    "image_pixels",
    "jsImage",
    "jsOldCalibrationValue",
    "jsProfile",
    "jsResponsePacket",
    "jsScan",
    "profile_points",
    "scan_points",
]
