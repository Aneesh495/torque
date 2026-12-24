"""Strongly-typed data models for Torque telemetry, health, and server metrics."""

from dataclasses import dataclass
import math
from typing import Dict, Any


def _counter(data: Dict[str, Any], field: str) -> int:
    value = data.get(field, 0)
    if type(value) is not int or value < 0:
        raise ValueError(f"invalid nonnegative integer counter: {field}")
    return value


@dataclass
class RequestBreakdown:
    total: int
    status_2xx: int
    status_3xx: int
    status_4xx: int
    status_5xx: int

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "RequestBreakdown":
        return cls(
            total=_counter(data, "total"),
            status_2xx=_counter(data, "2xx"),
            status_3xx=_counter(data, "3xx"),
            status_4xx=_counter(data, "4xx"),
            status_5xx=_counter(data, "5xx"),
        )


@dataclass
class BandwidthMetrics:
    sent_bytes: int
    received_bytes: int

    @property
    def sent_kb(self) -> float:
        return self.sent_bytes / 1024.0

    @property
    def received_kb(self) -> float:
        return self.received_bytes / 1024.0

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "BandwidthMetrics":
        return cls(
            sent_bytes=_counter(data, "sent"),
            received_bytes=_counter(data, "received"),
        )


@dataclass
class LatencyMetrics:
    mean_ms: float
    p50_ms: float
    p90_ms: float
    p99_ms: float

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "LatencyMetrics":
        values = {}
        for field in ("mean", "p50", "p90", "p99"):
            value = float(data.get(field, 0.0))
            if not math.isfinite(value):
                raise ValueError(f"nonfinite latency metric: {field}")
            if value < 0:
                raise ValueError(f"negative latency metric: {field}")
            values[f"{field}_ms"] = value
        return cls(**values)


@dataclass
class ServerStats:
    requests: RequestBreakdown
    connections: int
    bytes: BandwidthMetrics
    latency: LatencyMetrics

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "ServerStats":
        return cls(
            requests=RequestBreakdown.from_dict(data.get("requests", {})),
            connections=_counter(data, "connections"),
            bytes=BandwidthMetrics.from_dict(data.get("bytes", {})),
            latency=LatencyMetrics.from_dict(data.get("latency", {})),
        )
