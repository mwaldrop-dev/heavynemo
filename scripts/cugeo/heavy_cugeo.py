"""Bridge between HeavyDB and cuGeo.

HeavyDB (Ubuntu-22.04, CUDA 12) and cuGeo (Ubuntu-24.04, CUDA 13) are separate processes. WSL distros share one
network, so cuGeo's side reaches HeavyDB at localhost:6274.

HeavyDB -> cuGeo: SELECT ... ST_AsBinary(g) as an Arrow stream, hex WKB to binary WKB, upload to the GPU.
cuGeo -> HeavyDB: result to host Arrow, geometry to hex WKB, load_table_binary_arrow.
Every step is timed, because this transfer is part of the real cost of using cuGeo with HeavyDB.
"""
import os
import sys
import time
from contextlib import contextmanager

import numpy as np
import pyarrow as pa

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "heavy_client"))
from heavydb.thrift import Heavy                        # noqa: E402
from heavydb.thrift.ttypes import TArrowTransport       # noqa: E402
from heavydb.common.ttypes import TDeviceType           # noqa: E402
from thrift.protocol import TBinaryProtocol             # noqa: E402
from thrift.transport import TSocket, TTransport        # noqa: E402


class Timer:
    """Wall-clock seconds per named step."""

    def __init__(self):
        self.steps = {}

    @contextmanager
    def __call__(self, name):
        t = time.perf_counter()
        yield
        self.steps[name] = self.steps.get(name, 0.0) + time.perf_counter() - t

    @property
    def total(self):
        return sum(self.steps.values())


class HeavyDB:
    def __init__(self, host="localhost", port=6274, db="heavyai", user="admin"):
        # HeavyDB's published default password unless HEAVY_PASSWORD is set.
        password = os.environ.get("HEAVY_PASSWORD", "HyperInteractive")
        sock = TSocket.TSocket(host, port)
        self.transport = TTransport.TBufferedTransport(sock, 1 << 20)
        self.client = Heavy.Client(TBinaryProtocol.TBinaryProtocolAccelerated(self.transport))
        self.transport.open()
        self.session = self.client.connect(user, password, db)

    def close(self):
        self.client.disconnect(self.session)
        self.transport.close()

    def sql(self, text):
        """Run one statement; rows as lists of columns are not needed here, so return the raw result."""
        return self.client.sql_execute(self.session, text, True, "", -1, -1)

    def scalar(self, text):
        col = self.sql(text).row_set.columns[0]
        return (col.data.int_col or col.data.real_col or col.data.str_col)[0]

    def set_device(self, gpu):
        from heavydb.thrift.ttypes import TExecuteMode
        self.client.set_execution_mode(self.session, TExecuteMode.GPU if gpu else TExecuteMode.CPU)

    def arrow(self, text):
        """Run a SELECT and return a pyarrow Table (Arrow stream over the socket)."""
        df = self.client.sql_execute_df(self.session, text, TDeviceType.CPU, 0, -1, TArrowTransport.WIRE)
        return pa.ipc.open_stream(df.df_buffer).read_all()

    def load_arrow(self, table_name, table, by_name=True):
        """Append a pyarrow Table to an existing HeavyDB table. Geometry columns: hex WKB or WKT strings."""
        sink = pa.BufferOutputStream()
        with pa.ipc.new_stream(sink, table.schema) as w:
            w.write_table(table)
        self.client.load_table_binary_arrow(self.session, table_name, sink.getvalue().to_pybytes(), by_name)


_HEX = np.full(256, 255, np.uint8)
for _i, _c in enumerate(b"0123456789abcdef"):
    _HEX[_c] = _i
for _i, _c in enumerate(b"ABCDEF"):
    _HEX[_c] = 10 + _i
_DIGITS = np.frombuffer(b"0123456789abcdef", np.uint8)


def hex_to_binary(col):
    """Arrow string column of hex digits -> large_binary column of the bytes. NULLs are kept."""
    col = pa.chunked_array([col]) if isinstance(col, pa.Array) else col
    out = []
    for c in col.chunks:
        c = pa.concat_arrays([c.cast(pa.large_string())])
        off = np.frombuffer(c.buffers()[1], np.int64, len(c) + 1, c.offset * 8)
        raw = np.frombuffer(c.buffers()[2], np.uint8)[off[0]:off[-1]]
        if ((off - off[0]) % 2).any():
            raise ValueError("odd number of hex digits")
        d = _HEX[raw]
        if d.size and d.max() > 15:
            raise ValueError("not hex")
        data = (d[0::2] << 4) | d[1::2]
        mask = None
        if c.null_count:
            mask = pa.array(np.asarray(c.is_valid()), pa.bool_()).buffers()[1]
        out.append(pa.Array.from_buffers(pa.large_binary(), len(c),
                                         [mask, pa.py_buffer((off - off[0]) // 2), pa.py_buffer(data)]))
    return pa.chunked_array(out, pa.large_binary())


def binary_to_hex(col):
    """Arrow binary column -> string column of hex digits, which HeavyDB's importer reads as WKB."""
    out = []
    for c in (col.chunks if isinstance(col, pa.ChunkedArray) else [col]):
        c = c.cast(pa.large_binary())
        off = np.frombuffer(c.buffers()[1], np.int64, len(c) + 1, c.offset * 8)
        raw = np.frombuffer(c.buffers()[2], np.uint8)[off[0]:off[-1]]
        h = np.empty(raw.size * 2, np.uint8)
        h[0::2], h[1::2] = _DIGITS[raw >> 4], _DIGITS[raw & 15]
        mask = None
        if c.null_count:
            mask = pa.array(np.asarray(c.is_valid()), pa.bool_()).buffers()[1]
        big = pa.Array.from_buffers(pa.large_string(), len(c),
                                    [mask, pa.py_buffer((off - off[0]) * 2), pa.py_buffer(h)])
        out.append(big.cast(pa.string()))
    return pa.chunked_array(out, pa.string())


def fetch_layer(db, session, table, geom, columns=("id",), where="", timer=None):
    """Copy a HeavyDB table into cuGeo. Returns a table whose geometry is the WKB binary column `g`."""
    timer = timer or Timer()
    cols = ", ".join([*columns, f"ST_AsBinary({geom}) AS g"])
    with timer("heavydb_export"):
        t = db.arrow(f"SELECT {cols} FROM {table} {where}")
    with timer("convert_in"):
        t = t.set_column(t.schema.get_field_index("g"), "g", hex_to_binary(t["g"]))
    with timer("upload"):
        reg = session.table_from_arrow(t, geometry="g")
    return reg
