"""일반 2열 텍스트(.xy/.txt/.dat) 파서 — 다른 기관 데이터 대비."""

from __future__ import annotations

import re
from pathlib import Path

import numpy as np

from xrdcheck.model import Pattern

_SPLIT = re.compile(r"[\s,;]+")
MIN_POINTS = 10


class GenericXyError(ValueError):
    pass


def _read_text(path: Path) -> str:
    raw = path.read_bytes()
    for enc in ("utf-8-sig", "cp949", "cp1252"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("latin-1")


_X_NAMES = ("angle", "2theta", "2-theta", "2θ", "two_theta", "pos")
_Y_NAMES = ("intens", "count", "cps")


def split_names(line: str) -> list[str]:
    """열 이름 줄 나누기 — 쉼표·세미콜론·탭이 있으면 그것으로(이름 속 빈칸 유지), 없으면 빈칸으로."""
    return [n for n in re.split(r"\s*[,;\t]\s*" if re.search(r"[,;\t]", line) else r"\s+", line.strip()) if n]


def pick_columns(names: list[str]) -> tuple[int, int]:
    """열 이름에서 (2θ 열, 강도 열) 번호. 예: 'Angle, TimePerStep, Intensity' → (0, 2). 이름으로 못 찾으면 0·1번째."""
    low = [n.strip().lower() for n in names]
    x = next((i for i, n in enumerate(low) if n.startswith(_X_NAMES)), 0)
    y = next((i for i, n in enumerate(low) if i != x and any(k in n for k in _Y_NAMES)), 1 if x != 1 else 0)
    return x, y


def read_generic_xy(path: str | Path, columns: tuple[int, int] | None = None) -> Pattern:
    """숫자 두 개 이상으로 시작하는 줄만 데이터로 읽고, 나머지(머리말·주석)는 건너뛴다.
    columns=(2θ 열, 강도 열) 0부터. 없으면 데이터 바로 위 열 이름 줄로 고르고, 이름이 없으면 0·1번째."""
    path = Path(path)
    rows, names, ncols = [], [], 0
    for line in _read_text(path).splitlines():
        s = line.strip()
        if not s or s[0] in "#;!'\"":
            continue
        try:
            vals = [float(v) for v in _SPLIT.split(s) if v]
        except ValueError:
            if not rows:  # 데이터 앞 마지막 글자 줄 = 열 이름 후보
                names = split_names(s)
            continue
        if len(vals) < 2:
            continue
        if not rows:
            ncols = len(vals)
            if columns is None:
                columns = pick_columns(names) if len(names) == ncols else (0, 1)
            if max(columns) >= ncols:
                raise GenericXyError(f"{max(columns) + 1}번째 열이 없습니다(데이터 {ncols}열): {path.name}")
        if len(vals) > max(columns):
            rows.append((vals[columns[0]], vals[columns[1]]))
    if len(rows) < MIN_POINTS:
        raise GenericXyError(f"2열 숫자 데이터가 {len(rows)}줄뿐입니다(최소 {MIN_POINTS}줄): {path.name}")

    data = np.array(rows)
    p = Pattern(
        two_theta=data[:, 0],
        counts=data[:, 1],
        source_path=path,
        file_format="generic_xy",
        sample_name=path.stem,
        meta={"column_names": names if len(names) == ncols else [f"{i + 1}열" for i in range(ncols)],
              "xy_columns": list(columns)},
    )
    if np.any(np.diff(p.two_theta) <= 0):
        order = np.argsort(p.two_theta, kind="stable")
        p.two_theta, p.counts = p.two_theta[order], p.counts[order]
        p.warn("2θ가 오름차순이 아니어서 정렬했습니다.")
    p.warn("2열 텍스트에는 파장·단위 정보가 없어 Cu Kα, 강도 단위 counts로 가정했습니다.")
    if np.any(np.abs(p.counts - np.round(p.counts)) > 1e-6):
        p.warn("강도에 소수가 있습니다 — counts가 아닐 수 있어(cps 등) 통계 판정이 부정확할 수 있습니다.")
    return p
