"""Seguimiento temporal y conteo por cruce de línea; un logo visible = una detección."""
from __future__ import annotations
from dataclasses import dataclass
import math
import time


@dataclass
class Track:
    identity: int
    logo_id: str
    x: float
    y: float
    first_side: int = 0
    last_side: int = 0
    hits: int = 1
    counted: bool = False
    seen_at: float = 0.0


class LineCounter:
    def __init__(self, orientation='vertical', position=.62, direction='positivo',
                 min_hits=2, deadband=.018, ttl=1.5):
        self.orientation = orientation
        self.position = position
        self.direction = direction
        self.min_hits = min_hits
        self.deadband = deadband
        self.ttl = ttl
        self.tracks = {}
        self.next_id = 1
        self.total = 0

    def update(self, matches: list[dict], width: int, height: int, now: float | None = None) -> list[str]:
        """Devuelve lista de logo_id que cruzaron la línea en dirección solicitada."""
        now = time.monotonic() if now is None else now
        self.tracks = {i:t for i,t in self.tracks.items() if now - t.seen_at <= self.ttl}
        detections = []
        for m in matches:
            bx, by, bw, bh = m['bbox']
            detections.append((str(m['brand_id']), (bx + bw/2)/max(1,width), (by + bh/2)/max(1,height)))
        assigned = set()
        results = []
        for logo_id, x, y in detections:
            nearest = None
            min_distance = .14
            for t in self.tracks.values():
                if t.identity in assigned or t.logo_id != logo_id:
                    continue
                d = math.hypot(x-t.x, y-t.y)
                if d < min_distance:
                    nearest, min_distance = t, d
            if nearest is None:
                nearest = Track(self.next_id, logo_id, x, y, seen_at=now)
                self.tracks[self.next_id] = nearest
                self.next_id += 1
            else:
                nearest.x, nearest.y = x, y
                nearest.hits += 1
                nearest.seen_at = now
            assigned.add(nearest.identity)
            axis = x if self.orientation == 'vertical' else y
            side = -1 if axis < self.position - self.deadband else (1 if axis > self.position + self.deadband else 0)
            if nearest.hits >= self.min_hits and side:
                if not nearest.first_side:
                    nearest.first_side = side
                if not nearest.counted and nearest.first_side != side:
                    wanted = nearest.first_side == -1 if self.direction == 'positivo' else nearest.first_side == 1
                    if wanted:
                        nearest.counted = True
                        self.total += 1
                        results.append(nearest.logo_id)
                nearest.last_side = side
        return results

    def reset_tracks(self):
        self.tracks.clear()

