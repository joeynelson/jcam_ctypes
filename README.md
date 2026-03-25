# Python `ctypes` Wrapper for `jcam_dll.dll`

This repository now includes a direct Python wrapper for the JoeScan DLL:

- [jcam_ctypes.py](C:/Users/joey/Documents/jcam_dll/jcam_ctypes.py)

It uses Python's built-in `ctypes` module and does not require SWIG, a Python C extension build, or a `.pyd`.

## What You Need

1. Download latest JCam DLL Devkit 3864 at https://api.joescan.com/downloads/ 
2. Use a Python interpreter whose architecture matches the DLL:
   - `x64` Python with `x64` DLL
   - `Win32` Python with `Win32` DLL
3. Put `jcam_ctypes.py` somewhere on your Python import path.
4. Put `jcam_dll.dll` either:
   - in the same directory as `jcam_ctypes.py`, or
   - pass the full DLL path explicitly when creating `JcamDLL`

The generated DLL is typically placed under the `build` folder configured by the project.

## Basic Usage

```python
from jcam_ctypes import JcamDLL

js = JcamDLL(r"C:\path\to\jcam_dll.dll")

print(js.jsGetJcamDllMajorVersionNumber())
print(js.jsGetJcamDllMinorVersionNumber())
```

If the DLL is next to `jcam_ctypes.py`, you can also do:

```python
from jcam_ctypes import JcamDLL

js = JcamDLL()
```

## Discover Scanners

```python
from jcam_ctypes import JcamDLL

js = JcamDLL(r"C:\path\to\jcam_dll.dll")
responses = js.find_all_scanners()

for r in responses:
    print("serial:", r.serialNumber, "cable:", r.cableId, "ip:", r.ipAddress)
```

Notes:

- `ipAddress` is returned as a 32-bit integer in network byte order, matching the C API.
- If you want a dotted IPv4 string, convert it in Python with `socket` and `struct`.

Example:

```python
import socket
import struct
from jcam_ctypes import JcamDLL

js = JcamDLL(r"C:\path\to\jcam_dll.dll")

for r in js.find_all_scanners():
    ip_text = socket.inet_ntoa(struct.pack("!I", r.ipAddress))
    print(r.serialNumber, ip_text)
```

## Open a Connection

### By hostname or dotted IP

```python
from jcam_ctypes import JcamDLL

js = JcamDLL(r"C:\path\to\jcam_dll.dll")

with js.open_connection("192.168.1.10") as conn:
    print("connected")
```

### By base IP plus cable ID

```python
from jcam_ctypes import JcamDLL

js = JcamDLL(r"C:\path\to\jcam_dll.dll")

with js.open_connection_base("192.168.1.100", 3) as conn:
    print("connected")
```

The `Connection` object is a context manager, so it closes automatically when leaving the `with` block.

## Read a Profile

```python
from jcam_ctypes import JcamDLL, LASER0, profile_points

js = JcamDLL(r"C:\path\to\jcam_dll.dll")

with js.open_connection("192.168.1.10") as conn:
    profile = conn.get_profile_n(LASER0)
    points = profile_points(profile)
    print("points:", len(points))
    if points:
        p = points[0]
        print(p.x, p.y, p.brightness)
```

Useful helpers:

- `profile_points(profile)` returns only the valid points from `profile.data`
- `scan_points(scan)` returns only the valid points from `scan.data`
- `image_pixels(image)` returns the active image region as a flat Python list

## Read an Image

```python
from jcam_ctypes import JcamDLL, image_pixels

js = JcamDLL(r"C:\path\to\jcam_dll.dll")

with js.open_connection("192.168.1.10") as conn:
    image = conn.get_image()
    pixels = image_pixels(image)
    print(image.numberHorizontal, image.numberVertical, len(pixels))
```

## Read an Image and Scan Together

```python
from jcam_ctypes import JcamDLL

js = JcamDLL(r"C:\path\to\jcam_dll.dll")

with js.open_connection("192.168.1.10") as conn:
    image, scan = conn.get_image_scan()
    print(image.numberHorizontal, image.numberVertical)
    print(scan.numberPoints)
```

## Read Multiple Profiles

```python
from jcam_ctypes import JcamDLL

js = JcamDLL(r"C:\path\to\jcam_dll.dll")

with js.open_connection("192.168.1.10") as conn:
    profiles = conn.read_multiple_profiles(10)
    print("received:", len(profiles))
```

If you want a custom timeout:

```python
profiles = conn.read_multiple_profiles(10, timeout_ms=2000)
```

## Send Parameters

### Send a parameter string

```python
from jcam_ctypes import JcamDLL

js = JcamDLL(r"C:\path\to\jcam_dll.dll")

with js.open_connection("192.168.1.10") as conn:
    conn.send_parameters("Units=Metric\n")
```

### Send a parameter file

```python
from pathlib import Path
from jcam_ctypes import JcamDLL

js = JcamDLL(r"C:\path\to\jcam_dll.dll")

with js.open_connection("192.168.1.10") as conn:
    conn.send_parameter_file(Path(r"C:\path\to\param.dat"))
```

### Read DLL-reported error messages

```python
from jcam_ctypes import JcamDLL, JcamError

js = JcamDLL(r"C:\path\to\jcam_dll.dll")

with js.open_connection("192.168.1.10") as conn:
    try:
        conn.send_parameters("bad parameter text")
    except JcamError:
        print(conn.get_error_messages())
```

## Read Status Description Text

```python
from jcam_ctypes import JcamDLL

js = JcamDLL(r"C:\path\to\jcam_dll.dll")

with js.open_connection("192.168.1.10") as conn:
    conn.api.jsGetScannerStatusFromScanner(conn.handle)
    print(conn.get_status_description(0))
```

## Error Handling

The wrapper raises `JcamError` when a wrapped call returns a negative status code.

Example:

```python
from jcam_ctypes import JcamDLL, JcamError

js = JcamDLL(r"C:\path\to\jcam_dll.dll")

try:
    with js.open_connection("192.168.1.10") as conn:
        profile = conn.get_profile()
except JcamError as exc:
    print(exc.func_name, exc.status)
```

Common DLL status codes:

- `SCANNER_FAILURE = -1`
- `INVALID_PARAMETER = -2`
- `PROFILE_UNAVAILABLE = -3`
- `SOCKET_TIMEOUT = -4`

## Important ABI Notes

This wrapper is Windows-specific and assumes the DLL exports use:

- `__stdcall`
- packed C structs with `#pragma pack(1)`

Those assumptions were taken directly from:

- [jcam_dll.h](C:/Users/joey/Documents/jcam_dll/jcam_dll.h)

That is why the wrapper uses:

- `ctypes.WinDLL(...)`
- `_pack_ = 1` on the structure classes

Do not change those unless you also change the native DLL ABI.

## Current Scope

The wrapper includes:

- the core packed structs
- direct bindings for the exported scanner API in the header
- convenience methods for common operations

It does not currently include:

- automatic conversion of every integer IP field to dotted strings
- NumPy integration
- high-level object models beyond a thin `Connection` wrapper

## Suggested File Layout

One simple arrangement is:

```text
your_app/
  jcam_ctypes.py
  jcam_dll.dll
  app.py
```

Then in `app.py`:

```python
from jcam_ctypes import JcamDLL

js = JcamDLL()
```

## Troubleshooting

### `FileNotFoundError: jcam_dll.dll not found`

Either:

- copy the DLL next to `jcam_ctypes.py`, or
- pass the full path to `JcamDLL(...)`

### `OSError` while loading the DLL

Usually one of:

- Python architecture does not match the DLL architecture
- required Visual C++ runtime is missing
- dependent DLLs are not available

### Calls fail immediately

Check:

- you built the correct `Win32` vs `x64` target
- the scanner is reachable on the network
- the IP/cable ID is correct
- the function is valid for the scanner's current sync mode

## Minimal End-to-End Example

```python
from jcam_ctypes import JcamDLL, LASER0, profile_points

js = JcamDLL(r"C:\path\to\jcam_dll.dll")

for scanner in js.find_all_scanners():
    print("found serial", scanner.serialNumber)

with js.open_connection("192.168.1.10") as conn:
    profile = conn.get_profile_n(LASER0)
    points = profile_points(profile)
    print("first 5 points:")
    for p in points[:5]:
        print(p.x, p.y, p.brightness)
```
