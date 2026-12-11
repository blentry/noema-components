"""Use the local SuiteSparse factorization with Nutils' sparse assembly."""

import ctypes as ct
import weakref

import numpy as np
from nutils.matrix import MatrixError
from nutils.matrix._scipy import ScipyMatrix
from scipy.sparse import csr_matrix

SONAME = "libumfpack.so.6"
IntegerVector = np.ctypeslib.ndpointer(np.int32, ndim=1, flags="C_CONTIGUOUS")
RealVector = np.ctypeslib.ndpointer(np.float64, ndim=1, flags="C_CONTIGUOUS")
Handle = ct.c_void_p
HandleRef = ct.POINTER(Handle)


def library():
    lib = ct.CDLL(SONAME)
    matrix = [IntegerVector, IntegerVector, RealVector]
    signatures = {
        "symbolic": (ct.c_int, [ct.c_int, ct.c_int, *matrix, HandleRef, Handle, Handle]),
        "numeric": (ct.c_int, [*matrix, Handle, HandleRef, Handle, Handle]),
        "solve": (ct.c_int, [ct.c_int, *matrix, RealVector, RealVector, Handle, Handle, Handle]),
        "free_symbolic": (None, [HandleRef]),
        "free_numeric": (None, [HandleRef]),
    }
    for name, (result, arguments) in signatures.items():
        fn = getattr(lib, "umfpack_di_" + name)
        fn.restype, fn.argtypes = result, arguments
    return lib


def check(status, phase):
    if status != 0:
        raise MatrixError(f"UMFPACK {phase} returned status {status}")


class Factorization:
    def __init__(self, matrix):
        self.lib = library()
        csc = matrix.tocsc()
        csc.sort_indices()
        self.arrays = (
            np.ascontiguousarray(csc.indptr, np.int32),
            np.ascontiguousarray(csc.indices, np.int32),
            np.ascontiguousarray(csc.data, np.float64),
        )
        self.numeric = Handle()
        symbolic = Handle()
        try:
            check(self.lib.umfpack_di_symbolic(
                *csc.shape, *self.arrays, ct.byref(symbolic), None, None), "symbolic factorization")
            check(self.lib.umfpack_di_numeric(
                *self.arrays, symbolic, ct.byref(self.numeric), None, None), "numeric factorization")
        except BaseException:
            self.lib.umfpack_di_free_numeric(ct.byref(self.numeric))
            raise
        finally:
            self.lib.umfpack_di_free_symbolic(ct.byref(symbolic))
        weakref.finalize(self, self.lib.umfpack_di_free_numeric, ct.byref(self.numeric))

    def __call__(self, rhs):
        if rhs.ndim == 2:
            return np.column_stack([self(column) for column in rhs.T])
        rhs = np.ascontiguousarray(rhs, np.float64)
        result = np.empty_like(rhs)
        # UMFPACK_A = 0 solves the untransposed system in CSC format.
        check(self.lib.umfpack_di_solve(
            0, *self.arrays, result, rhs, self.numeric, None, None), "back substitution")
        return result


class UmfpackMatrix(ScipyMatrix):
    def _submatrix(self, rows, columns):
        return UmfpackMatrix(self.core[rows, :][:, columns])

    def _precon_direct(self):
        return Factorization(self.core)


def assemble(data, rowptr, columns, ncols):
    return UmfpackMatrix(csr_matrix((data, columns, rowptr), (len(rowptr) - 1, ncols)))
