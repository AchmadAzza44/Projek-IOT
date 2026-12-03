import math
from datetime import datetime, timedelta, timezone
from typing import Any
from app.config import settings
from app.schemas import (
    AnalyticsSummary,
    HourlyMotionBucket,
    MetricStats,
    RiskLevel,
    SensorRange,
)
from app.storage import StorageBackend


def evaluate_telemetry_alerts(
    store: StorageBackend,
    *,
    temperature_c: float | None,
    humidity_percent: float | None,
    pir_motion: bool,
    recent_motion_count: int,
) -> list[dict[str, Any]]:
    triggered: list[dict[str, Any]] = []

    if temperature_c is not None and temperature_c >= settings.temp_alert_threshold_c:
        triggered.append(
            store.upsert_alert(
                category="TEMPERATURE",
                severity="warning",
                title="High Ambient Temperature",
                message=(
                    f"DHT11 measured {temperature_c:.1f}°C "
                    f"(threshold {settings.temp_alert_threshold_c:.1f}°C)."
                ),
            )
        )

    if (
        humidity_percent is not None
        and humidity_percent >= settings.humidity_alert_threshold_pct
    ):
        triggered.append(
            store.upsert_alert(
                category="HUMIDITY",
                severity="warning",
                title="High Humidity — Elevated Mosquito Activity Risk",
                message=(
                    f"Humidity reached {humidity_percent:.1f}% "
                    f"(threshold {settings.humidity_alert_threshold_pct:.1f}%)."
                ),
            )
        )

    if pir_motion and recent_motion_count >= 5:
        triggered.append(
            store.upsert_alert(
                category="MOTION",
                severity="info",
                title="Frequent PIR Motion Burst",
                message=(
                    f"{recent_motion_count} motion events detected in the last hour. "
                    "Consider verifying evening repellent schedules."
                ),
            )
        )

    return triggered


def _calc_stats(values: list[float]) -> MetricStats:
    if not values:
        return MetricStats(min=0.0, max=0.0, avg=0.0, stdDev=0.0)
    mean = sum(values) / len(values)
    variance = sum((v - mean) ** 2 for v in values) / len(values)
    return MetricStats(
        min=round(min(values), 1),
        max=round(max(values), 1),
        avg=round(mean, 1),
        stdDev=round(math.sqrt(variance), 2),
    )


def _mosquito_risk_score(avg_temp: float, avg_hum: float, motion_rate: float) -> int:
    # Optimal Aedes/Culex activity: 25-32°C and 65-85% RH
    temp_factor = max(0.0, 1.0 - abs(avg_temp - 28.5) / 10.0)
    hum_factor = max(0.0, min(1.0, (avg_hum - 45.0) / 35.0))
    motion_factor = min(1.0, motion_rate / 4.0)
    score = (temp_factor * 40.0) + (hum_factor * 40.0) + (motion_factor * 20.0)
    return int(max(0, min(100, round(score))))


def _risk_level(score: int) -> RiskLevel:
    if score >= 80:
        return "critical"
    if score >= 60:
        return "high"
    if score >= 35:
        return "moderate"
    return "low"


def compute_analytics(store: StorageBackend, range_name: SensorRange) -> AnalyticsSummary:
    now = datetime.now(timezone.utc)
    if range_name == "day":
        since = now - timedelta(hours=24)
    elif range_name == "week":
        since = now - timedelta(days=7)
    else:
        since = now - timedelta(days=30)

    readings = store.query_sensor_readings(since)
    if not readings:
        empty_stats = MetricStats(min=0.0, max=0.0, avg=0.0, stdDev=0.0)
        return AnalyticsSummary(
            range=range_name,
            sampleCount=0,
            mosquitoRiskIndex=0,
            mosquitoRiskLevel="low",
            temperatureStats=empty_stats,
            humidityStats=empty_stats,
            peakMotionHour="18:00",
            recommendedScheduleWindow="18:00–18:30",
            insightSummary="Waiting for ESP32 telemetry samples to compute environmental analytics.",
            hourlyProfile=[],
            isDemo=False,
        )

    temps = [r["temperature_c"] for r in readings]
    hums = [r["humidity_percent"] for r in readings]
    temp_stats = _calc_stats(temps)
    hum_stats = _calc_stats(hums)

    hourly_motions: dict[int, int] = {h: 0 for h in range(24)}
    hourly_temps: dict[int, list[float]] = {h: [] for h in range(24)}
    hourly_hums: dict[int, list[float]] = {h: [] for h in range(24)}

    for r in readings:
        local_dt = r["recorded_at"].astimezone()
        hr = local_dt.hour
        hourly_temps[hr].append(r["temperature_c"])
        hourly_hums[hr].append(r["humidity_percent"])
        if r["pir_motion"]:
            hourly_motions[hr] += 1

    peak_hr = max(hourly_motions, key=lambda h: hourly_motions[h])
    peak_label = f"{peak_hr:02d}:00"
    end_hr = (peak_hr + 1) % 24
    recommended_window = f"{peak_hr:02d}:00–{end_hr:02d}:00"

    total_motions = sum(hourly_motions.values())
    motion_rate = total_motions / max(1, len(readings) / 12.0)
    overall_score = _mosquito_risk_score(temp_stats.avg, hum_stats.avg, motion_rate)
    risk_lvl = _risk_level(overall_score)

    profile: list[HourlyMotionBucket] = []
    for h in range(24):
        t_avg = (
            sum(hourly_temps[h]) / len(hourly_temps[h])
            if hourly_temps[h]
            else temp_stats.avg
        )
        h_avg = (
            sum(hourly_hums[h]) / len(hourly_hums[h])
            if hourly_hums[h]
            else hum_stats.avg
        )
        score = _mosquito_risk_score(t_avg, h_avg, float(hourly_motions[h]))
        profile.append(
            HourlyMotionBucket(
                hour=f"{h:02d}:00",
                motionEvents=hourly_motions[h],
                riskScore=score,
            )
        )

    insight = (
        f"Average climate is {temp_stats.avg:.1f}°C / {hum_stats.avg:.1f}% RH "
        f"(Mosquito Risk Index {overall_score}/100 - {risk_lvl.upper()}). "
        f"Peak PIR activity occurred around {peak_label}; optimal AUTO window is {recommended_window}."
    )

    return AnalyticsSummary(
        range=range_name,
        sampleCount=len(readings),
        mosquitoRiskIndex=overall_score,
        mosquitoRiskLevel=risk_lvl,
        temperatureStats=temp_stats,
        humidityStats=hum_stats,
        peakMotionHour=peak_label,
        recommendedScheduleWindow=recommended_window,
        insightSummary=insight,
        hourlyProfile=profile,
        isDemo=False,
    )

