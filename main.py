import numpy as np
from sgp4.api import Satrec, jday
from datetime import datetime, timedelta
import csv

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

    e, r, v = sat.sgp4(jd, fr)

    if e != 0:
        return None, None

    return np.array(r), np.array(v)

def run_and_generate(start_time, minutes=60, step_seconds=30):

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

        dist = np.linalg.norm(rel_pos)

        label = 1 if dist < 5.0 else 0   # collision-risk label

        rows.append([
            rel_pos[0], rel_pos[1], rel_pos[2],
            rel_vel[0], rel_vel[1], rel_vel[2],
            dist,
            label
        ])

        t += timedelta(seconds=step_seconds)

    with open("training_data.csv", "w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow([
            "rx","ry","rz",
            "vx","vy","vz",
            "distance",
            "label"
        ])
        writer.writerows(rows)

    print("Generated", len(rows), "samples")
    print("Saved to training_data.csv")

if __name__ == "__main__":
    run_and_generate(datetime.utcnow(), minutes=180)
