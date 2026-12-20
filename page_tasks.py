"""Shared OCR workers. Only plain Python data crosses process boundaries."""
import os
from concurrent.futures import ProcessPoolExecutor
from threading import Lock

_pool = None
_workers = 0
_lock = Lock()


def capacity():
    count = max(1, min(4, (os.cpu_count() or 2)//3))
    if os.name == 'nt':
        import ctypes
        status = (ctypes.c_uint64 * 8)()
        status[0] = ctypes.sizeof(status)
        if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
            # Keep headroom for Word, the renderer and Windows.
            count = min(count, max(1, int(status[2]//(1024**2)-1024)//650))
    return count


def start():
    global _pool, _workers
    if _pool is None:
        _workers = capacity()
        _pool = ProcessPoolExecutor(_workers, initializer=initialize)


def initialize():
    os.environ['OMP_THREAD_LIMIT']='1'
    import cv2
    cv2.setNumThreads(1)


def extract_page(data,force):
    import engine
    with engine.pdf.open(stream=data,filetype="pdf") as doc:
        return engine.extract(doc[0],force)


def submit(page,force):
    # Transfer one compressed page. Workers never reopen the full PDF or
    # keep it locked after the viewer switches files.
    import pymupdf
    with pymupdf.open() as single:
        single.insert_pdf(page.parent,from_page=page.number,to_page=page.number,links=False)
        data=single.tobytes()
    with _lock:
        if _pool is None:
            return None
        return _pool.submit(extract_page,data,force)


def window():
    return _workers + 1 if _pool else 1


def stop():
    global _pool
    with _lock:
        pool,_pool = _pool,None
    if pool:
        pool.shutdown(wait=False,cancel_futures=True)

