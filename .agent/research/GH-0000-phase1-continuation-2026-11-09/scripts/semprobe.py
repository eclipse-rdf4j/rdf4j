"""Print how many POSIX named semaphores can still be created (capped at 2000); creates and removes them."""
import ctypes
import ctypes.util
import os

libc = ctypes.CDLL(ctypes.util.find_library("c"), use_errno=True)
libc.sem_open.restype = ctypes.c_void_p
libc.sem_open.argtypes = [ctypes.c_char_p, ctypes.c_int, ctypes.c_uint, ctypes.c_uint]
libc.sem_close.argtypes = [ctypes.c_void_p]
libc.sem_unlink.argtypes = [ctypes.c_char_p]
SEM_FAILED = ctypes.c_void_p(-1).value
CAP = 2000
opened = []
try:
    for i in range(CAP):
        name = ("/sp%d_%d" % (os.getpid() % 100000, i)).encode()
        handle = libc.sem_open(name, os.O_CREAT | os.O_EXCL, 0o600, 1)
        if handle is None or handle == SEM_FAILED:
            break
        opened.append((name, handle))
finally:
    for name, handle in opened:
        libc.sem_close(handle)
        libc.sem_unlink(name)
print(len(opened))
