"""Bounded readers for approved public numeric archives. No extraction or code execution.

The host supplies an already collected file. Model choices are limited to names
in the archive and declarative column transforms. Inventory never includes records.
"""
import csv
from contextlib import ExitStack, contextmanager
from datetime import datetime
import gzip
from itertools import chain
import math
from pathlib import Path, PurePosixPath
import re
import stat
import struct
from zipfile import BadZipFile, ZipFile, ZIP_DEFLATED, ZIP_STORED
import zlib

from .common import Stop, check, nonempty


MISSING = -1e30
MAX_ARCHIVE = 512_000_000
MAX_MEMBER = 256_000_000
MAX_BYTES = 1_200_000_000
MAX_LINE = 262144
MAX_ROWS = 250000
MAX_CELLS = 2_000_000
MAX_WIDTH = 8192
MAX_FILES = 128
STATS = ("mean", "std", "min", "max", "first", "last", "range", "rms")
FORMATS = ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%d/%m/%Y", "%Y-%m-%d",
           "%H.%M.%S", "%H:%M:%S", "%Y-%m-%dT%H:%M:%S", "%m/%d/%Y")
FIELDS = {"name","delimiter","decimal","header","columns","stats","timestamps","categories","missing"}
ERRORS = (OSError, BadZipFile, EOFError, UnicodeError, csv.Error, ValueError, OverflowError, zlib.error)


def _name(name):
    check(nonempty(name) and len(name) <= 180 and
          not re.search(r"[:\\\x00-\x1f\x7f]", name) and
          not set(name.split("/")) & {"",".",".."}, "Unsafe archive member")
    return name


@contextmanager
def _archive(path):
    path = Path(path)
    check(path.is_file() and not path.is_symlink() and 0 < path.stat().st_size <= MAX_ARCHIVE,
          "Missing, linked or oversized archive")
    with ExitStack() as stack:
        source = stack.enter_context(path.open("rb"))
        magic = source.read(4)
        source.seek(0)
        if magic not in (b"PK\x03\x04",b"PK\x05\x06"):
            yield None, {"data.gz" if magic.startswith(b"\x1f\x8b") else "data": source}
            return
        # zipfile reads the whole central directory before exposing filelist.
        # Bound it first and reject multi-volume or ZIP64 archives.
        size = path.stat().st_size
        source.seek(max(0,size-65557))
        tail = source.read(65557)
        pos = tail.rfind(b"PK\x05\x06")
        check(pos>=0 and len(tail)-pos>=22, "Malformed archive directory")
        disk, start, local, count, length, offset, comment = struct.unpack_from("<4H2IH",tail,pos+4)
        check(disk==start==0 and 0<local==count<=MAX_FILES and length<=1_000_000 and
              offset+length+22+comment==size and len(tail)-pos==22+comment,
              "Invalid, unsupported or oversized archive directory")
        source.seek(0)
        z = stack.enter_context(ZipFile(source))
        check(0 < len(z.filelist) <= MAX_FILES, "Too many archive entries")
        files = {}
        seen = set()
        for info in z.filelist:
            name = _name(info.orig_filename.removesuffix("/") if info.is_dir() else info.orig_filename)
            check(name.casefold() not in seen, "Duplicate archive member")
            seen.add(name.casefold())
            mode = stat.S_IFMT(info.external_attr >> 16)
            check(mode in (0,stat.S_IFREG,stat.S_IFDIR) and not info.flag_bits & 1,
                  "Unsupported link, device or encrypted member")
            # AppleDouble metadata often has the same extension as the CSV.
            if "__MACOSX" in PurePosixPath(name).parts or PurePosixPath(name).name.startswith("._"):
                continue
            if info.is_dir() or not name.lower().endswith((".txt",".csv",".tsv",".data",".gz")):
                continue
            check(info.compress_type in (ZIP_DEFLATED,ZIP_STORED) and
                  info.file_size <= MAX_MEMBER, "Unsupported compression or oversized member")
            files[name] = info
        yield z, files


@contextmanager
def _member(archive, name):
    z, files = archive
    check(_name(name) in files, "Unknown table member")
    with ExitStack() as stack:
        stream = stack.enter_context(z.open(files[name])) if z else files[name]
        if name.lower().endswith(".gz"):
            stream = stack.enter_context(gzip.GzipFile(fileobj=stream, mode="rb"))
        yield stream


def _lines(stream, budget):
    size = 0
    while True:
        line = stream.readline(MAX_LINE + 1)
        if not line:
            return
        size += len(line)
        budget[0] -= len(line)
        check(size <= MAX_MEMBER and budget[0] >= 0 and len(line) <= MAX_LINE,
              "Member, decompressed total or record exceeds limit")
        check(b"\x00" not in line, "Binary input is not a delimited table")
        yield line.decode("utf-8-sig").rstrip("\r\n")


def _cells(line, sep):
    row = next(csv.reader([line], delimiter=sep, strict=True))
    check(len(row) <= MAX_WIDTH, "Too many fields")
    return [v.strip() for v in row]


def _numeric(token, decimal):
    try:
        return math.isfinite(float(token.replace(decimal, ".")))
    except ValueError:
        return False


def _time(value, fmt):
    stamp = datetime.strptime(value, fmt)
    if fmt.startswith("%H"):
        stamp = stamp.replace(year=1970)
    return int((stamp - datetime(1970,1,1)).total_seconds())


def _infer(first, second, opts):
    sep = opts.get("delimiter",max(("\t",";",",","|"), key=first.count))
    check(sep in ("\t",";",",","|"), "Unsupported delimiter")
    cells = _cells(first,sep)
    sample = _cells(second,sep) if second else cells
    decimal = opts.get("decimal", "," if sep != "," and any(
        re.fullmatch(r"[+-]?\d+,\d+", v) for v in sample) else ".")
    check(decimal in (".",",") and decimal != sep, "Invalid decimal separator")
    # A headerless mixture of categorical values and numbers cannot safely
    # be shown as field names. Guess headers conservatively or use c0, c1...
    header = opts.get("header",bool(cells) and all(
        not v or (re.match(r"[A-Za-z_]",v) and not _numeric(v,decimal)
                  and v not in ("NA","NaN","N/A")) for v in cells))
    check(type(header) is bool, "Specify a boolean header flag")
    if header:
        while cells and not cells[-1]:
            cells.pop()
        check(cells and len(set(cells)) == len(cells) and
              all(nonempty(v) and len(v)<=80 and not re.search(r"[\x00-\x1f]",v) for v in cells),
              "Invalid or ambiguous header")
        names = cells
    else:
        names = [f"c{i}" for i in range(len(cells))]
    # Some CSV exports omit the row-number header. Require a named date
    # immediately after a quoted integer, then validate the entire sequence.
    index = None
    if (header and len(sample)==len(names)+1 and names[0].lower() in ("date","datetime","timestamp")
            and second and second.startswith('"') and re.fullmatch(r"[0-9]{1,12}",sample[0])):
        try:
            _time(sample[1], "%Y-%m-%d %H:%M:%S")
        except ValueError:
            pass
        else:
            index = int(sample[0])
            sample = sample[1:]
    check(names and len(sample)>=len(names) and not any(sample[len(names):]), "Ambiguous record width")
    return names,header,sep,decimal,sample,index


def _inspect(name, stream, budget):
    lines = _lines(stream,budget)
    first = next(lines,"")
    second = next(lines,"")
    if not first or not second:
        return None
    names,header,sep,decimal,sample,_ = _infer(first,second,{})
    if len(names) == 1 and not _numeric(sample[0],decimal):
        return None
    options = dict(name=name,header=header,delimiter=sep,decimal=decimal)
    if len(names)>32:
        options["stats"] = ["mean","std","min","max"]
    else:
        selected, timestamps = [], {}
        for col,val in zip(names,sample):
            if val and not _numeric(val,decimal):
                for fmt in FORMATS:
                    try:
                        _time(val,fmt)
                    except ValueError:
                        continue
                    timestamps[col] = fmt
                    break
                else:
                    continue
            selected.append(col)
        if not selected:
            return None
        if timestamps:
            options["timestamps"] = timestamps
        if len(selected)<len(names):
            options["columns"] = selected
    return dict(name=name, width=len(names),columns=names[:32],delimiter=sep,header=header,
                decimal=decimal,suggested=options)


def inventory(path):
    """Inspect at most two records per member and return schema-only hints."""
    out = []
    try:
        with _archive(path) as archive:
            budget = [MAX_LINE*2*MAX_FILES]
            for name in archive[1]:
                if PurePosixPath(name).stem.casefold() in ("description","documentation","readme","license"):
                    continue
                with _member(archive,name) as stream:
                    item = _inspect(name,stream,budget)
                if item:
                    out.append(item)
    except ERRORS as exc:
        raise Stop("Invalid public table archive") from exc
    check(out, "No supported delimited tables")
    return out


def _selection(names, spec):
    cols = spec.get("columns",names)
    check(isinstance(cols,list) and 0 < len(cols) <= MAX_WIDTH, "Invalid column selection")
    positions = {v:i for i,v in enumerate(names)}
    idx = [positions.get(c,-1) if isinstance(c,str) else c for c in cols]
    check(all(type(i) is int and 0<=i<len(names) for i in idx)
          and len(set(idx))==len(idx), "Unknown or repeated column")
    labels = [names[i] for i in idx]
    times = spec.get("timestamps",{})
    categories = spec.get("categories",{})
    check(isinstance(times,dict) and isinstance(categories,dict) and
          not times.keys() & categories.keys() and (times.keys() | categories.keys()) <= set(names)
          and all(f in FORMATS for f in times.values()), "Invalid timestamp or category column")
    missing = spec.get("missing",[])
    check(isinstance(missing,list) and len(missing)<=32 and all(
          type(v) in (str,int,float) and len(str(v)) <= 100 for v in missing), "Invalid missing tokens")
    tokens = {"","?","NA","N/A","NaN","nan","null"} | {str(v) for v in missing}
    codebooks = {}
    for col,values in categories.items():
        check(isinstance(values,list) and 0 < len(values) <= 512 and
              all(nonempty(v) and len(v)<=128 for v in values) and
              len(set(values))==len(values) and not set(values)&tokens, "Invalid categorical codebook")
        codebooks[col] = {v:i for i,v in enumerate(values)}
    stats = spec.get("stats",[])
    check(isinstance(stats,list) and all(k in STATS for k in stats) and
          len(set(stats))==len(stats), "Unrecognized or repeated row statistic")
    return idx, labels, times, codebooks, tokens, stats


def _statistics(values, stats):
    if MISSING in values:
        return [MISSING]*len(stats)
    out = {}
    if "mean" in stats or "std" in stats:
        out["mean"] = math.fsum(values)/len(values)
    if "std" in stats:
        out["std"] = math.sqrt(math.fsum((v-out["mean"])**2 for v in values)/len(values))
    if "rms" in stats:
        out["rms"] = math.sqrt(math.fsum(v*v for v in values)/len(values))
    if "min" in stats or "range" in stats:
        out["min"] = min(values)
    if "max" in stats or "range" in stats:
        out["max"] = max(values)
    if "range" in stats:
        out["range"] = out["max"]-out["min"]
    out["first"],out["last"] = values[0],values[-1]
    return [out[k] for k in stats]


def _read(stream, spec, budget, merged, rows, previous_width):
    lines = _lines(stream,budget)
    first,second = next(lines,""), next(lines,None)
    check(nonempty(first), "Empty table")
    names,header,sep,decimal,_,index = _infer(first,second,spec)
    idx,labels,times,categories,tokens,stats = _selection(names,spec)
    outputs = stats or labels
    width = previous_width+len(outputs)
    check(width<=MAX_WIDTH,"Too many output columns")
    n = 0
    start = ([first] if not header else []) + ([second] if second is not None else [])
    for line in chain(start,lines):
        cells = _cells(line,sep)
        if not any(cells):
            check(not merged,"Empty record in row-aligned table")
            continue
        if index is not None:
            check(len(cells)==len(names)+1 and cells[0]==str(index+n),"Inconsistent CSV row index")
            _time(cells[1], "%Y-%m-%d %H:%M:%S")
            cells = cells[1:]
        check(len(cells)>=len(names) and not any(cells[len(names):]), "Ragged table")
        check(n<MAX_ROWS and (n+1)*width <= MAX_CELLS, "Table exceeds output budget")
        values = []
        for i,label in zip(idx,labels):
            value = cells[i]
            if value in tokens:
                v = MISSING
            elif label in categories:
                check(value in categories[label],"Value absent from category codebook")
                v = categories[label][value]
            elif label in times:
                v = _time(value,times[label])
            else:
                v = float(value.replace(decimal,"."))
                check(-1e80 < v < 1e80 and v != MISSING,"Nonfinite, excessive or reserved value")
            values.append(v)
        if stats:
            values = _statistics(values,stats)
        if previous_width:
            check(n < len(rows),"Row counts differ across members")
            rows[n].extend(values)
        else:
            rows.append(values)
        n += 1
    check(n>0 and n==len(rows),"Empty table or row counts differ across members")
    return outputs


def read_table(path, spec):
    """Read finite rows from an explicit list of member specifications.

    Multi-file inputs must already have aligned row order. Statistic selection
    reduces one signal row to features before concatenation. Empty values use
    MISSING. Timestamps are naive seconds after 1970 or seconds since midnight.
    Categorical columns require explicit lists of values in code order.
    """
    check(isinstance(spec,dict), "Expected table specification")
    if "members" not in spec:
        spec = dict(members=[spec])
    members = spec["members"]
    check(set(spec)=={"members"} and isinstance(members,list) and 1<=len(members)<=32,
          "Specify one to 32 members")
    columns,rows = [],[]
    used = set()
    budget = [MAX_BYTES]
    try:
        with _archive(path) as archive:
            for choice in members:
                check(isinstance(choice,dict) and set(choice)<=FIELDS and nonempty(choice.get("name")),
                      "Unknown table option or absent member")
                name = choice["name"]
                check(name not in used, "Duplicate table member")
                used.add(name)
                with _member(archive,name) as stream:
                    labels = _read(stream,choice,budget,len(members)>1,rows,len(columns))
                prefix = PurePosixPath(name.removesuffix(".gz")).stem+"." if len(members)>1 else ""
                columns.extend(prefix+c for c in labels)
    except ERRORS as exc:
        raise Stop("Malformed table, timestamp or numeric field") from exc
    check(len(set(columns))==len(columns), "Duplicate output column")
    return columns,rows
