"""Run a real cuBLAS vector update using the verified Windows Ollama distribution."""

import ctypes as c
import os
from contextlib import ExitStack

from sense.brain import PORTABLE


def check(status, operation):
    if status != 0:
        raise RuntimeError(f"{operation} failed with status {status}")


def run():
    lib = PORTABLE.parent / "lib" / "ollama" / "cuda_v12"
    with ExitStack() as stack:
        stack.enter_context(os.add_dll_directory(str(lib)))
        rt = c.WinDLL(str(lib / "cudart64_12.dll"))
        blas = c.WinDLL(str(lib / "cublas64_12.dll"))
        n = 4096
        vector = c.c_float * n
        x = vector(*range(n))
        y = vector(*[10] * n)
        count = c.c_int()
        check(rt.cudaGetDeviceCount(c.byref(count)), "cudaGetDeviceCount")
        if count.value < 1:
            raise RuntimeError("No compatible CUDA device")
        handle = c.c_void_p()
        check(blas.cublasCreate_v2(c.byref(handle)), "cublasCreate")
        stack.callback(blas.cublasDestroy_v2, handle)

        def upload(host):
            memory = c.c_void_p()
            size = c.c_size_t(c.sizeof(host))
            check(rt.cudaMalloc(c.byref(memory), size), "cudaMalloc")
            stack.callback(rt.cudaFree, memory)
            check(rt.cudaMemcpy(memory, host, size, 1), "CPU to GPU")
            return memory

        dx, dy = upload(x), upload(y)
        scale = c.c_float(2)
        check(blas.cublasSaxpy_v2(handle, n, c.byref(scale), dx, 1, dy, 1), "cublasSaxpy")
        check(rt.cudaDeviceSynchronize(), "cudaDeviceSynchronize")
        check(rt.cudaMemcpy(y, dy, c.c_size_t(c.sizeof(y)), 2), "GPU to CPU")
        if any(value != 2 * i + 10 for i, value in enumerate(y)):
            raise AssertionError("Unexpected GPU output")
        print(f"cuBLAS SAXPY verified {n} elements, CUDA devices {count.value}")


if __name__ == "__main__":
    run()
