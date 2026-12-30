"""fcntl.flock for Windows: the part of `fcntl` MARTIN uses, on LockFileEx.

A Windows lock keeps others from reading the locked bytes, a flock doesn't. So the lock sits on one byte
far past the end of any file, where nobody reads."""

import ctypes
import msvcrt
from ctypes import wintypes

LOCK_SH, LOCK_EX, LOCK_NB, LOCK_UN = 1, 2, 4, 8

_k = ctypes.WinDLL("kernel32", use_last_error=True)


class _Overlapped(ctypes.Structure):
    _fields_ = [("Internal", ctypes.c_void_p), ("InternalHigh", ctypes.c_void_p),
                ("Offset", wintypes.DWORD), ("OffsetHigh", wintypes.DWORD), ("hEvent", wintypes.HANDLE)]


_k.LockFileEx.argtypes = [wintypes.HANDLE, wintypes.DWORD, wintypes.DWORD, wintypes.DWORD, wintypes.DWORD,
                          ctypes.POINTER(_Overlapped)]
_k.UnlockFileEx.argtypes = [wintypes.HANDLE, wintypes.DWORD, wintypes.DWORD, wintypes.DWORD,
                            ctypes.POINTER(_Overlapped)]


def flock(file, flags: int):
    handle = msvcrt.get_osfhandle(file if isinstance(file, int) else file.fileno())

    def spot():
        return ctypes.byref(_Overlapped(OffsetHigh=0x7FFFFFFF))

    _k.UnlockFileEx(handle, 0, 1, 0, spot())        # like flock, a second lock replaces the first
    if flags & LOCK_UN:
        return
    if not _k.LockFileEx(handle, (2 if flags & LOCK_EX else 0) | (1 if flags & LOCK_NB else 0), 0, 1, 0, spot()):
        err = ctypes.get_last_error()
        if err == 33:                               # ERROR_LOCK_VIOLATION: somebody has it
            raise BlockingIOError(11, "Resource temporarily unavailable")
        raise ctypes.WinError(err)
