# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
from xml.etree import ElementTree as ET

from ._core import bounded, codec, collection, feature, require, validate


def _points(nodes):
    coords, times = [], []
    for node in nodes:
        p = [float(node.get(k)) for k in ("lon", "lat")]
        ele = node.findtext("{*}ele")
        if ele and ele.strip():
            p.append(float(ele))
        coords.append(p)
        times.append(node.findtext("{*}time") or None)
    return coords, times


@codec
def read_gpx(data: bytes) -> dict:
    from defusedxml.ElementTree import fromstring

    root = fromstring(bounded(data), forbid_dtd=True)
    require(root.tag.rsplit("}", 1)[-1] == "gpx", "Expected GPX")
    features = []
    for node in root:
        kind = node.tag.rsplit("}", 1)[-1]
        props = {"kind": kind}
        if name := node.findtext("{*}name"):
            props["name"] = name
        if kind == "trk":
            coords, times = [], []
            for seg in node.findall("{*}trkseg"):
                line, stamps = _points(seg.findall("{*}trkpt"))
                coords.append(line)
                times.append(stamps)
            geometry = "MultiLineString"
        elif kind == "rte":
            coords, times = _points(node.findall("{*}rtept"))
            geometry = "LineString"
        elif kind == "wpt":
            [coords], [times] = _points([node])
            geometry = "Point"
        else:
            continue
        props["times"] = times
        features.append(feature(geometry, coords, props))
    return validate(collection(features))


def _text(node, key, value):
    if value is not None:
        require(
            isinstance(value, str)
            and all(ord(c) >= 32 or c in "\t\r\n" for c in value)
            and "\ufffe" not in value
            and "\uffff" not in value,
            "Invalid XML text",
        )
        value.encode()
        ET.SubElement(node, key).text = value


def _point(node, p, time):
    node.set("lon", str(p[0]))
    node.set("lat", str(p[1]))
    if len(p) == 3:
        _text(node, "ele", str(p[2]))
    _text(node, "time", time)


def _pairs(coords, times):
    if times is None:
        times = [None] * len(coords)
    require(isinstance(times, list) and len(coords) == len(times), "Invalid times")
    return zip(coords, times, strict=True)


@codec
def write_gpx(collection: dict) -> bytes:
    root = ET.Element(
        "gpx", version="1.1", creator="kortravelcommon", xmlns="http://www.topografix.com/GPX/1/1"
    )
    kinds = {"Point": "wpt", "LineString": "rte", "MultiLineString": "trk"}

    def kind(item):
        return item["properties"].get("kind", kinds[item["geometry"]["type"]])

    for item in sorted(
        validate(collection)["features"], key=lambda f: ("wpt", "rte", "trk").index(kind(f))
    ):
        geom, props = item["geometry"], item["properties"]
        tag = kind(item)
        c, t = geom["coordinates"], props.get("times")
        node = ET.SubElement(root, tag)
        if tag == "wpt":
            require(geom["type"] == "Point", "Expected waypoint")
            _point(node, c, t)
        _text(node, "name", props.get("name"))
        if tag == "rte":
            require(geom["type"] == "LineString", "Expected route")
            for p, stamp in _pairs(c, t):
                _point(ET.SubElement(node, "rtept"), p, stamp)
        if tag == "trk":
            if geom["type"] == "LineString":
                c, t = [c], [t]
            require(geom["type"] in ("LineString", "MultiLineString"), "Expected track")
            for line, times in _pairs(c, t):
                seg = ET.SubElement(node, "trkseg")
                for p, stamp in _pairs(line, times):
                    _point(ET.SubElement(seg, "trkpt"), p, stamp)
    return bounded(ET.tostring(root, encoding="utf-8", xml_declaration=True))
