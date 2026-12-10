"""Write and read the small IFC4 subset SeamPlan uses for a weld schedule.

The files are not coordinated fabrication models. They carry a project, the
members, one property set per weld, and a relationship back to those members.
"""
from __future__ import annotations

import re
from pathlib import Path

WELD_PROPS = (
    "WeldId",
    "WeldType",
    "LengthMm",
    "LegMm",
    "DesignGapMm",
    "MemberA",
    "MemberB",
    "ExecutionClass",
    "WpsId",
)


def _gid(n: int) -> str:
    return f"{n:022d}"


def _split_args(body: str) -> list[str]:
    args: list[str] = []
    buf: list[str] = []
    quoted = False
    depth = 0
    for ch in body:
        if ch == "'":
            quoted = not quoted
            buf.append(ch)
        elif ch == "(" and not quoted:
            depth += 1
            buf.append(ch)
        elif ch == ")" and not quoted:
            depth -= 1
            buf.append(ch)
        elif ch == "," and not quoted and depth == 0:
            args.append("".join(buf).strip())
            buf = []
        else:
            buf.append(ch)
    if buf:
        args.append("".join(buf).strip())
    return args


def _unquote(token: str) -> str:
    token = token.strip()
    number = re.search(r"IFCREAL\(([-\d.]+)\)", token)
    if number:
        return number.group(1)
    if token.startswith("'") and token.endswith("'"):
        return token[1:-1]
    match = re.search(r"\('([^']*)'\)", token)
    if match:
        return match.group(1)
    return token


def write_ifc(package: dict, path: Path) -> None:
    """package keys: id, title, members[{id, kind, name}], welds[{...}]."""
    lines = [
        "ISO-10303-21;",
        "HEADER;",
        "FILE_DESCRIPTION(('SeamPlan synthetic fabrication package'),'2;1');",
        f"FILE_NAME('{package['id']}.ifc','2026-12-10T12:00:00',('Waqas Ahmad'),('SeamPlan'),'SeamPlan','SeamPlan','');",
        "FILE_SCHEMA(('IFC4'));",
        "ENDSEC;",
        "DATA;",
    ]
    eid = 1

    def add(entity: str) -> int:
        nonlocal eid
        lines.append(f"#{eid}={entity};")
        eid += 1
        return eid - 1

    add(
        f"IFCPROJECT('{_gid(1)}',$,'{package['id']}','{package['title']}',$,$,$,(),$)"
    )
    member_ids: dict[str, int] = {}
    for i, member in enumerate(package["members"], start=1):
        kind = "IFCBEAM" if member["kind"] == "beam" else "IFCPLATE"
        member_ids[member["id"]] = add(
            f"{kind}('{_gid(100 + i)}',$,'{member['id']}','{member['name']}',$,$,$,$)"
        )
    for i, weld in enumerate(package["welds"], start=1):
        prop_ids = []
        values = {
            "WeldId": weld["weld_id"],
            "WeldType": weld["weld_type"],
            "LengthMm": f"{float(weld['length_mm']):.1f}",
            "LegMm": f"{float(weld['leg_mm']):.1f}",
            "DesignGapMm": f"{float(weld['design_gap_mm']):.2f}",
            "MemberA": weld["member_a"],
            "MemberB": weld["member_b"],
            "ExecutionClass": weld["execution_class"],
            "WpsId": weld["wps_id"],
        }
        for key in WELD_PROPS:
            raw = values[key]
            if key in ("LengthMm", "LegMm", "DesignGapMm"):
                wrapped = f"IFCREAL({raw})"
            else:
                wrapped = f"IFCLABEL('{raw}')"
            prop_ids.append(add(f"IFCPROPERTYSINGLEVALUE('{key}',$,{wrapped},$)"))
        pset = add(
            "IFCPROPERTYSET('{gid}',$,'WeldSchedule',$,({ids}))".format(
                gid=_gid(500 + i),
                ids=",".join(f"#{n}" for n in prop_ids),
            )
        )
        related = []
        for mid in (weld["member_a"], weld["member_b"]):
            if mid in member_ids:
                related.append(f"#{member_ids[mid]}")
        if related:
            add(
                "IFCRELDEFINESBYPROPERTIES('{gid}',$,$,$,({rels}),#{pset})".format(
                    gid=_gid(800 + i),
                    rels=",".join(related),
                    pset=pset,
                )
            )
    lines.append("ENDSEC;")
    lines.append("END-ISO-10303-21;")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def read_ifc(path: Path) -> dict:
    ents: dict[int, tuple[str, str]] = {}
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line.startswith("#") or "=" not in line:
            continue
        num, rest = line.split("=", 1)
        name, _, body = rest.partition("(")
        if body.endswith(");"):
            body = body[:-2]
        elif body.endswith(")"):
            body = body[:-1]
        ents[int(num[1:])] = (name, body)

    project_id, title = "", ""
    members = []
    for num, (name, body) in ents.items():
        if name == "IFCPROJECT":
            args = _split_args(body)
            project_id = _unquote(args[2])
            title = _unquote(args[3])
        elif name in ("IFCBEAM", "IFCPLATE"):
            args = _split_args(body)
            members.append(
                {
                    "id": _unquote(args[2]),
                    "name": _unquote(args[3]),
                    "kind": "beam" if name == "IFCBEAM" else "plate",
                }
            )

    welds = []
    for num, (name, body) in ents.items():
        if name != "IFCPROPERTYSET":
            continue
        args = _split_args(body)
        if _unquote(args[2]) != "WeldSchedule":
            continue
        ids = [int(n) for n in re.findall(r"#(\d+)", args[4])]
        props: dict[str, str] = {}
        for pid in ids:
            pname, pbody = ents[pid]
            if pname != "IFCPROPERTYSINGLEVALUE":
                continue
            pargs = _split_args(pbody)
            props[_unquote(pargs[0])] = _unquote(pargs[2])
        welds.append(
            {
                "weld_id": props["WeldId"],
                "weld_type": props["WeldType"],
                "length_mm": float(props["LengthMm"]),
                "leg_mm": float(props["LegMm"]),
                "design_gap_mm": float(props["DesignGapMm"]),
                "member_a": props["MemberA"],
                "member_b": props["MemberB"],
                "execution_class": props["ExecutionClass"],
                "wps_id": props["WpsId"],
            }
        )
    welds.sort(key=lambda w: w["weld_id"])
    return {"id": project_id, "title": title, "members": members, "welds": welds}
