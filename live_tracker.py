import numpy as np
import pandas as pd
from sgp4.api import Satrec, jday
from datetime import datetime, timedelta
import joblib
import time
import csv
import os
import matplotlib.pyplot as plt


# ==========================================================
# LOAD TRAINED MODEL
# ==========================================================
MODEL_PATH = "collision_risk_model.joblib"

if not os.path.exists(MODEL_PATH):
    raise FileNotFoundError("Run train_pipeline.py first to generate model.")

model = joblib.load(MODEL_PATH)


# ==========================================================
# TLE DATA
# ==========================================================
TLE_1 = [
    "1 25544U 98067A   24035.51782528  .00016717  00000+0  10270-3 0  9993",
    "2 25544  51.6402  33.4967 0004714  57.5411  54.8444 15.50023996440561"
]

TLE_2 = [
    "1 40967U 15058A   24034.84663889  .00000023  00000+0  00000+0 0  9997",
    "2 40967  97.4352  94.2662 0001427  92.1522 268.0021 15.24500524473536"
]

sat1 = Satrec.twoline2rv(TLE_1[0], TLE_1[1])
sat2 = Satrec.twoline2rv(TLE_2[0], TLE_2[1])


# ==========================================================
# PROPAGATION
# ==========================================================
def propagate(sat, t):

    jd, fr = jday(
        t.year, t.month, t.day,
        t.hour, t.minute,
        t.second + t.microsecond * 1e-6
    )

    error, r, v = sat.sgp4(jd, fr)

    if error != 0:
        return None, None

    return np.array(r), np.array(v)


# ==========================================================
# ADVANCED LIVE TRACKING
# ==========================================================
def live_tracking(duration_minutes=10, step_seconds=10):

    logfile = "advanced_tracking_log.csv"

    if not os.path.exists(logfile):
        with open(logfile, "w", newline="") as f:
            writer = csv.writer(f)
            writer.writerow([
                "time",
                "distance",
                "closest_distance",
                "tca_seconds",
                "ml_probability",
                "covariance_pc",
                "final_risk"
            ])

    # Setup real-time plot
    plt.ion()
    fig, ax = plt.subplots(figsize=(10,5))

    distances = []
    risks = []

    start = datetime.utcnow()
    end = start + timedelta(minutes=duration_minutes)
    t = start

    print("\n==============================")
    print(" ADVANCED AI DEBRIS TRACKER")
    print("==============================\n")

    while t <= end:

        p1, v1 = propagate(sat1, t)
        p2, v2 = propagate(sat2, t)

        if p1 is None or p2 is None:
            t += timedelta(seconds=step_seconds)
            continue

        # Relative state
        rel_pos = p2 - p1
        rel_vel = v2 - v1
        distance = np.linalg.norm(rel_pos)

        # ==================================================
        # TIME TO CLOSEST APPROACH (TCA)
        # ==================================================
        r_dot_v = np.dot(rel_pos, rel_vel)
        v_dot_v = np.dot(rel_vel, rel_vel)

        if v_dot_v != 0:
            tca_seconds = - r_dot_v / v_dot_v
        else:
            tca_seconds = 0.0

        closest_position = rel_pos + tca_seconds * rel_vel
        closest_distance = np.linalg.norm(closest_position)

        # ==================================================
        # ML PREDICTION
        # ==================================================
        features = pd.DataFrame([[
            rel_pos[0], rel_pos[1], rel_pos[2],
            rel_vel[0], rel_vel[1], rel_vel[2],
            distance
        ]], columns=[
            "rx","ry","rz",
            "vx","vy","vz",
            "distance"
        ])

        ml_prob = model.predict_proba(features)[0][1]

        # ==================================================
        # COVARIANCE-BASED UNCERTAINTY MODEL
        # ==================================================
        sigma_pos = 0.5 + 0.0001 * abs(tca_seconds)
        sigma_combined = np.sqrt(2) * sigma_pos

        if sigma_combined > 0:
            pc = np.exp(-(closest_distance**2) /
                        (2 * sigma_combined**2))
        else:
            pc = 0.0

        # ==================================================
        # ADAPTIVE RISK FUSION
        # ==================================================
        distance_factor = max(0, 1 - closest_distance / 10000)
        tca_factor = max(0, 1 - abs(tca_seconds) / 600)

        adaptive_risk = 0.6 * ml_prob + \
                        0.25 * distance_factor + \
                        0.15 * tca_factor

        adaptive_risk = min(1.0, adaptive_risk)

        final_risk = 0.5 * adaptive_risk + 0.5 * pc

        # ==================================================
        # Console Output
        # ==================================================
        print(
            t.strftime("%H:%M:%S"),
            "| Dist:", round(distance,2),
            "| Closest:", round(closest_distance,2),
            "| TCA(s):", round(tca_seconds,1),
            "| Risk:", round(final_risk,4)
        )

        # ==================================================
        # Logging
        # ==================================================
        with open(logfile, "a", newline="") as f:
            writer = csv.writer(f)
            writer.writerow([
                t.isoformat(),
                distance,
                closest_distance,
                tca_seconds,
                ml_prob,
                pc,
                final_risk
            ])

        # ==================================================
        # REAL-TIME DASHBOARD UPDATE
        # ==================================================
        distances.append(distance)
        risks.append(final_risk)

        ax.clear()
        ax.plot(distances, label="Distance (km)")
        ax.plot(risks, label="Risk")
        ax.set_title("Real-Time Debris Monitoring")
        ax.legend()
        plt.pause(0.01)

        t += timedelta(seconds=step_seconds)
        time.sleep(1)

    print("\nTracking completed.")
    print("Log saved to:", logfile)


# ==========================================================
# MAIN
# ==========================================================
if __name__ == "__main__":
    live_tracking(duration_minutes=10)
