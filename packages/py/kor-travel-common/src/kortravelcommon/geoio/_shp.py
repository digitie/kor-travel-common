# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import codecs
import re
from datetime import date
from io import BytesIO
from struct import unpack_from
from zipfile import ZIP_DEFLATED, ZIP_STORED, ZipFile

from ._core import bounded, codec, collection, feature, require, validate, write_geojson

_TOTAL = 32 * 1024**2
_MEMBERS = 64


def _layer(data):
    # Limit central directory entries before ZipFile allocates per-member objects.
    require(bounded(data).count(b"PK\x01\x02") <= _MEMBERS, "Too many ZIP entries")
    files = {}
    left = _TOTAL
    with ZipFile(BytesIO(data)) as archive:
        for info in archive.infolist():
            name = info.orig_filename.replace("\\", "/").casefold()
            require(
                not name.startswith("/")
                and ":" not in name
                and "\0" not in name
                and ".." not in name.split("/"),
                "Unsafe ZIP name",
            )
            require(
                info.compress_type in (ZIP_STORED, ZIP_DEFLATED) and info.file_size <= left,
                "ZIP budget exceeded",
            )
            if info.is_dir():
                continue
            require(name not in files, "Duplicate ZIP entry")
            with archive.open(info) as stream:
                buf = bytearray()
                while chunk := stream.read(min(65536, left + 1)):
                    left -= len(chunk)
                    require(left >= 0, "ZIP budget exceeded")
                    buf.extend(chunk)
                require(len(buf) == info.file_size, "Truncated ZIP member")
                files[name] = bytes(buf)
    stems = [n[:-4] for n in files if n.endswith(".shp")]
    require(len(stems) == 1, "Expected a single SHP layer")
    return {
        ext: files[stems[0] + ext]
        for ext in (".shp", ".dbf", ".prj", ".cpg")
        if stems[0] + ext in files
    }


def _check_records(shp, dbf):
    # Reject forged counts before pyshp constructs arrays or DBF record formats.
    count, header, width = unpack_from("<IHH", dbf, 4)
    require(
        0 < count <= 100000
        and 65 <= header <= 8193
        and (header - 33) % 32 == 0
        and width == 1 + sum(dbf[48 : header - 1 : 32])
        and header + width * count <= len(dbf)
        and count * ((header - 33) // 32) <= 1000000,
        "Invalid DBF size",
    )
    require(
        unpack_from(">I", shp)[0] == 9994
        and unpack_from(">I", shp, 24)[0] * 2 == len(shp)
        and unpack_from("<I", shp, 28)[0] == 1000,
        "Invalid SHP header",
    )
    (shape_type,) = unpack_from("<I", shp, 32)
    require(shape_type in (1, 3, 5, 8), "Expected 2D SHP")
    offset = 100
    complexity = 0
    for _ in range(count):
        (words,) = unpack_from(">I", shp, offset + 4)
        offset += 8
        (kind,) = unpack_from("<I", shp, offset)
        require(kind == shape_type, "Inconsistent shape type")
        size = 20
        if kind == 8:
            (points,) = unpack_from("<I", shp, offset + 36)
            size = 40 + 16 * points
        elif kind in (3, 5):
            parts, points = unpack_from("<II", shp, offset + 36)
            size = 44 + 4 * parts + 16 * points
            require(0 < parts <= points and size <= len(shp) - offset, "Bad part count")
            indices = unpack_from(f"<{parts}I", shp, offset + 44)
            require(
                indices[0] == 0
                and all(a < b for a, b in zip(indices, (*indices[1:], points), strict=True)),
                "Bad part offsets",
            )
            if kind == 5:
                complexity += parts * points
                require(complexity <= 10000000, "Polygon too complex")
        require(size == words * 2, "Invalid SHP size")
        offset += size
    require(offset == len(shp), "SHP/DBF count mismatch")
    return count


def _transform(prj, source):
    from pyproj import CRS, Transformer

    if source is None:
        require(prj and len(prj) <= 16384, "Missing or invalid PRJ")
        wkt = prj.decode("utf-8-sig").strip()
        require(
            re.match(r"(?:PROJCS|GEOGCS|PROJCRS|GEOGCRS|GEODCRS)\s*\[", wkt, re.I)
            and wkt.count("[") <= 256,
            "Invalid WKT",
        )
        code = CRS.from_wkt(wkt).to_epsg()
    else:
        code = int(str(source).upper().removeprefix("EPSG:"))
    require(code in (4326, 5179, 5181, 5186), "Unsupported CRS")
    return Transformer.from_crs(code, 4326, always_xy=True)


def _convert(coords, transform):
    if isinstance(coords[0], (tuple, list)):
        return [_convert(c, transform) for c in coords]
    x, y = coords
    require(x != 0 or y != 0, "Source origin")
    lon, lat = transform.transform(x, y, errcheck=True)
    require(lon != 0 or lat != 0, "WGS84 origin")
    return [lon, lat]


def _encodings(cpg, encoding):
    label = encoding or cpg.decode("utf-8-sig").strip()
    if not label:
        return ["utf-8", "cp949", "euc-kr"]
    aliases = {
        "utf8": "utf-8",
        "65001": "utf-8",
        "cp949": "cp949",
        "949": "cp949",
        "euckr": "euc-kr",
        "51949": "euc-kr",
    }
    key = label.lower().replace("-", "").replace("_", "")
    require(key in aliases, "Unsupported CPG")
    return [aliases[key]]


def _headers(dbf, encoding):
    # Some Korean DBFs cut a multibyte name at byte ten. Only trim a
    # trailing incomplete sequence there. Never repair field values.
    header = int.from_bytes(dbf[8:10], "little")
    names = set()
    result = bytearray(dbf)
    for i in range(32, header - 1, 32):
        raw = dbf[i : i + 11].rstrip(b"\0")
        name = codecs.getincrementaldecoder(encoding)().decode(raw, final=len(raw) != 10)
        require(name and name.casefold() not in names, "Ambiguous DBF field")
        names.add(name.casefold())
        result[i : i + 11] = name.encode(encoding).ljust(11, b"\0")
    return result


@codec
def read_shp(data: bytes, *, source_crs=None, encoding=None) -> dict:
    import shapefile

    files = _layer(data)
    shp, dbf = files[".shp"], files[".dbf"]
    count = _check_records(shp, dbf)
    transform = _transform(files.get(".prj"), source_crs)
    for codec_name in _encodings(files.get(".cpg", b""), encoding):
        try:
            features = []
            with shapefile.Reader(
                shp=BytesIO(shp),
                dbf=BytesIO(_headers(dbf, codec_name)),
                encoding=codec_name,
                strict=True,
            ) as reader:
                for row in reader.iterShapeRecords():
                    require(row.record is not None, "Deleted DBF record")
                    props = {
                        k: v.isoformat() if isinstance(v, date) else v
                        for k, v in row.record.as_dict().items()
                    }
                    geom = row.shape.__geo_interface__
                    features.append(
                        feature(geom["type"], _convert(geom["coordinates"], transform), props)
                    )
            require(len(features) == count, "Incomplete layer")
            obj = collection(features)
            write_geojson(obj)
            return obj
        except (UnicodeDecodeError, shapefile.dbfFileException):
            continue
    raise ValueError("Undecodable DBF")


def _field(values):
    if all(type(v) is bool for v in values):
        return "L", 1, 0
    if all(type(v) is int and len(str(v)) <= 18 for v in values):
        return "N", 18, 0
    if all(
        type(v) in (int, float) and len(f"{v:.8f}") <= 20 and float(f"{v:.8f}") == v for v in values
    ):
        return "N", 20, 8
    require(
        all(isinstance(v, str) and v == v.strip() and "\0" not in v for v in values),
        "Expected homogeneous DBF scalars",
    )
    width = max(len(v.encode()) for v in values)
    require(width <= 254, "DBF text too long")
    return "C", max(width, 1), 0


def _check_xy(c):
    if isinstance(c[0], list):
        for child in c:
            _check_xy(child)
    else:
        require(len(c) == 2 and any(c), "Expected non-origin XY")


@codec
def write_shp(collection: dict) -> bytes:
    import shapefile
    from pyproj import CRS

    features = validate(collection)["features"]
    require(0 < len(features) <= 100000, "Expected nonempty layer")
    keys = list(features[0]["properties"])
    require(
        0 < len(keys) <= 255
        and len(set(k.lower() for k in keys)) == len(keys)
        and len(keys) * len(features) <= 1000000,
        "Invalid DBF field count",
    )
    streams = {ext: BytesIO() for ext in ("shp", "shx", "dbf")}
    with shapefile.Writer(**streams, encoding="utf-8", strict=True) as writer:
        width = 1
        for key in keys:
            require(re.fullmatch("[A-Za-z_][A-Za-z0-9_]{0,9}", key), "Invalid DBF field")
            spec = _field([f["properties"][key] for f in features])
            width += spec[1]
            writer.field(key, *spec)
        require(width * len(features) <= _TOTAL, "DBF too large")
        for item in features:
            props = item["properties"]
            require(props.keys() == features[0]["properties"].keys(), "Mixed DBF fields")
            _check_xy(item["geometry"]["coordinates"])
            writer.shape(item["geometry"])
            writer.record(*(props[k] for k in keys))
            require(streams["shp"].tell() <= _TOTAL, "SHP too large")
    files = {ext: s.getvalue() for ext, s in streams.items()}
    files.update(cpg=b"UTF-8", prj=CRS.from_epsg(4326).to_wkt("WKT1_ESRI").encode())
    require(sum(map(len, files.values())) <= _TOTAL, "Layer too large")
    _check_records(files["shp"], files["dbf"])
    out = BytesIO()
    with ZipFile(out, "w", ZIP_DEFLATED) as archive:
        for ext, content in files.items():
            archive.writestr("layer." + ext, content)
    return bounded(out.getvalue())
