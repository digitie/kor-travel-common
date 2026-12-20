# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
from io import BytesIO
from zipfile import ZIP_DEFLATED, ZipFile

import pytest

from kortravelcommon.geoio import (
    GeoIOError,
    _shp,
    read_geojson,
    read_gpx,
    read_shp,
    write_geojson,
    write_gpx,
    write_shp,
)


def fc(kind="Point", coords=None, **properties):
    geom = {"type": kind, "coordinates": coords if coords is not None else [127, 37]}
    return {
        "type": "FeatureCollection",
        "features": [{"type": "Feature", "geometry": geom, "properties": properties}],
    }


def test_json():
    obj = fc("MultiPolygon", [[[[0, 0], [1, 0], [1, 1], [0, 0]]]], name="산")
    assert read_geojson(write_geojson(obj["features"][0])) == obj
    with pytest.raises(GeoIOError):
        read_geojson(write_geojson(obj).replace(b"[0,0]", b"[1,2]", 1))


@pytest.mark.parametrize("coords", [[181, 0], [127, -91], [True, 0], [0, 0, float("inf")], [0], []])
def test_invalid(coords):
    with pytest.raises(GeoIOError):
        write_geojson(fc(coords=coords))


def test_json_properties():
    with pytest.raises(GeoIOError):
        read_geojson(write_geojson(fc(height=123)).replace(b"123", b"NaN"))


def test_gpx():
    pytest.importorskip("defusedxml")
    xml = b"""<gpx xmlns="http://www.topografix.com/GPX/1/1">
    <wpt lat="37" lon="127"><name>A &amp; B</name></wpt>
    <rte><rtept lat="1" lon="2"/><rtept lat="3" lon="4"/></rte>
    <trk><trkseg><trkpt lat="1" lon="2"><ele>0</ele><time>2026-01-01T00:00:00Z</time>
    </trkpt><trkpt lat="3" lon="4"/></trkseg>
    <trkseg><trkpt lat="5" lon="6"/><trkpt lat="7" lon="8"/></trkseg></trk></gpx>"""
    obj = read_gpx(xml)
    waypoint, route, track = obj["features"]
    assert waypoint["properties"]["name"] == "A & B"
    assert route["geometry"]["type"] == "LineString"
    assert track["geometry"]["coordinates"] == [[[2, 1, 0], [4, 3]], [[6, 5], [8, 7]]]
    assert track["properties"]["times"] == [["2026-01-01T00:00:00Z", None], [None, None]]
    assert read_gpx(write_gpx(obj)) == obj
    track["properties"]["times"].pop()
    with pytest.raises(GeoIOError):
        write_gpx(obj)


@pytest.mark.parametrize(
    "bad",
    [
        "<!DOCTYPE gpx><gpx/>",
        '<!DOCTYPE gpx [<!ENTITY a SYSTEM "file:///nonexistent">]><gpx>&a;</gpx>',
        '<gpx><wpt lat="NaN" lon="0"/></gpx>',
        '<gpx><wpt lat="1" lon="0"><ele>inf</ele></wpt></gpx>',
        "<gpx><trk><trkseg/></trk></gpx>",
        "<x/>",
    ],
)
def test_bad_xml(bad):
    pytest.importorskip("defusedxml")
    with pytest.raises(GeoIOError):
        read_gpx(bad.encode("utf-16"))


@pytest.fixture
def shp():
    pytest.importorskip("pyproj")
    return pytest.importorskip("shapefile")


def archive(files):
    buf = BytesIO()
    with ZipFile(buf, "w", ZIP_DEFLATED) as z:
        for k, v in files.items():
            z.writestr(k, v)
    return buf.getvalue()


@pytest.mark.parametrize(
    ("kind", "coords"),
    [
        ("Point", [127, 37]),
        ("LineString", [[127, 37], [128, 38]]),
        ("Polygon", [[[127, 37], [127, 38], [128, 38], [127, 37]]]),
    ],
)
def test_layer(shp, kind, coords):
    obj = fc(kind, coords, name="서울", id=1, value=1.25, valid=True)
    assert read_shp(write_shp(obj)) == obj


@pytest.mark.parametrize(
    ("code", "encoding", "label"),
    [(5179, "cp949", b"949"), (5181, "cp949", b""), (5186, "euc-kr", b"EUC-KR")],
)
def test_projected(shp, code, encoding, label):
    import pyproj

    shape, dbf = BytesIO(), BytesIO()
    with shp.Writer(shp=shape, dbf=dbf, encoding=encoding) as w:
        w.field("name", "C", 20)
        w.point(*pyproj.Transformer.from_crs(4326, code, always_xy=True).transform(127, 37))
        w.record("서울")
    files = {"dir/A.SHP": shape.getvalue(), "dir/a.dbf": dbf.getvalue(), "dir/a.cpg": label}
    with pytest.raises(GeoIOError):
        read_shp(archive(files))
    files["dir/a.prj"] = pyproj.CRS.from_epsg(code).to_wkt().encode()
    row = read_shp(archive(files))["features"][0]
    assert row["properties"]["name"] == "서울"
    assert row["geometry"]["coordinates"] == pytest.approx([127, 37], abs=1e-6)


def test_zip_limits(shp, monkeypatch):
    obj = fc(name="서울")
    with ZipFile(BytesIO(write_shp(obj))) as z:
        files = {n: z.read(n) for n in z.namelist()}
    for extra in [
        {"../x": b""},
        {"C:\\x": b""},
        {"layer.cpg": b"utf-7"},
        {"b.shp": b""},
        {"LAYER.DBF": b""},
        {str(i): b"" for i in range(65)},
        {"layer.dbf": b"\0" * 4 + b"\xff" * 4 + files["layer.dbf"][8:]},
        {"layer.shp": files["layer.shp"][:-16] + bytes(16)},
    ]:
        with pytest.raises(GeoIOError):
            read_shp(archive(files | extra))
    monkeypatch.setattr(_shp, "_TOTAL", 1024)
    with pytest.raises(GeoIOError, match="budget"):
        read_shp(archive(files | {"pad": bytes(1024)}))


def test_truncated_header(shp):
    with ZipFile(BytesIO(write_shp(fc(name="산")))) as z:
        files = {n: z.read(n) for n in z.namelist()}
    dbf = bytearray(files["layer.dbf"])
    dbf[32:42] = "시설물명".encode()[:10]
    assert read_shp(archive(files | {"layer.dbf": dbf})) == fc(시설물="산")


def test_shp_preflight(shp):
    with ZipFile(BytesIO(write_shp(fc("LineString", [[127, 37], [128, 38]], name="산")))) as z:
        files = {n: z.read(n) for n in z.namelist()}
    for offset in (0, 24, 28, 104, 144, 148, 152):
        bad = bytearray(files["layer.shp"])
        bad[offset : offset + 4] = b"\xff" * 4
        with pytest.raises(GeoIOError):
            read_shp(archive(files | {"layer.shp": bad}))
    files.pop("layer.prj")
    assert read_shp(archive(files), source_crs="EPSG:4326")["features"]
    with pytest.raises(GeoIOError):
        read_shp(archive(files), source_crs=3857)


@pytest.mark.parametrize(
    "obj",
    [
        fc(name="산" * 85),
        fc(coords=[127, 37, 1], name="x"),
        fc(coords=[0, 0], name="x"),
        fc(verylongkey="x"),
    ],
)
def test_no_lossy_dbf(shp, obj):
    with pytest.raises(GeoIOError):
        write_shp(obj)
