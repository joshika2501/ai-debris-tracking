import numpy as np
from sgp4.api import Satrec, jday
from datetime import datetime, timedelta
import csv
import os

import pandas as pd
from sklearn.model_selection import train_test_split
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import classification_report, confusion_matrix
import joblib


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


def propagate_satellite(sat, dt):

    jd, fr = jday(
        dt.year, dt.month, dt.day,
        dt.hour, dt.minute,
        dt.second + dt.microsecond * 1e-6
    )

    error, r, v = sat.sgp4(jd, fr)

    if error != 0:
        return None, None

    return np.array(r), np.array(v)


def generate_dataset(start_time, minutes=180, step_seconds=30):

    t = start_time
    end_time = start_time + timedelta(minutes=minutes)

    rows = []

    while t <= end_time:

        p1, v1 = propagate_satellite(sat1, t)
        p2, v2 = propagate_satellite(sat2, t)

        if p1 is None or p2 is None:
            t += timedelta(seconds=step_seconds)
            continue

        rel_pos = p2 - p1
        rel_vel = v2 - v1

        distance = np.linalg.norm(rel_pos)

        label = 1 if distance < 5000.0 else 0


        rows.append([
            rel_pos[0], rel_pos[1], rel_pos[2],
            rel_vel[0], rel_vel[1], rel_vel[2],
            distance,
            label
        ])

        t += timedelta(seconds=step_seconds)

    filename = "training_data_script.csv"

    if os.path.exists(filename):
        os.remove(filename)

    with open(filename, "w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow([
            "rx","ry","rz",
            "vx","vy","vz",
            "distance",
            "label"
        ])
        writer.writerows(rows)

    print("Generated samples:", len(rows))
    print("Saved dataset:", filename)

    return filename


def train_model(csv_file):

    data = pd.read_csv(csv_file)

    X = data[[
        "rx","ry","rz",
        "vx","vy","vz",
        "distance"
    ]]
    y = data["label"]

    X_train, X_test, y_train, y_test = train_test_split(
        X, y,
        test_size=0.25,
        random_state=42,
        stratify=y
    )

    model = LogisticRegression(max_iter=2000)
    model.fit(X_train, y_train)

    y_pred = model.predict(X_test)

    print("\nConfusion matrix")
    print(confusion_matrix(y_test, y_pred))

    print("\nClassification report")
    print(classification_report(y_test, y_pred))

    joblib.dump(model, "collision_risk_model.joblib")
    print("\nModel saved as collision_risk_model.joblib")

    live_sample = X.iloc[-1].values.reshape(1, -1)

    risk = model.predict(live_sample)[0]
    risk_prob = model.predict_proba(live_sample)[0, 1]

    print("\nLive sample prediction")
    print("Risk label :", risk)
    print("Risk probability :", risk_prob)


if __name__ == "__main__":

    csv_file = generate_dataset(datetime.utcnow(), minutes=180)
    train_model(csv_file)
