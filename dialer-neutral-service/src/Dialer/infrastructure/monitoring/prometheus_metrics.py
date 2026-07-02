"""Prometheus metrics for the dialer engine."""

from __future__ import annotations

from prometheus_client import Counter, Gauge, Histogram

calls_initiated_total = Counter(
    "dialer_calls_initiated_total",
    "Total number of calls initiated",
    ["campaign_id"],
)

calls_answered_total = Counter(
    "dialer_calls_answered_total",
    "Total number of calls answered",
    ["campaign_id"],
)

calls_failed_total = Counter(
    "dialer_calls_failed_total",
    "Total number of calls failed",
    ["campaign_id", "reason"],
)

active_calls_gauge = Gauge(
    "dialer_active_calls",
    "Number of currently active calls",
)

current_cps_gauge = Gauge(
    "dialer_current_cps",
    "Current calls per second",
)

call_duration_histogram = Histogram(
    "dialer_call_duration_seconds",
    "Distribution of call durations",
    buckets=[5, 10, 30, 60, 120, 300, 600],
)

queue_depth_gauge = Gauge(
    "dialer_queue_depth",
    "Number of contacts waiting in queue",
)

circuit_breaker_state = Gauge(
    "dialer_circuit_breaker_open",
    "1 if circuit breaker is open, 0 otherwise",
)
