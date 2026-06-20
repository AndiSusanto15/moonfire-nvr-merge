#!/usr/bin/env python3
"""Download video recordings from Moonfire NVR."""

import os
import requests
import datetime


# --- CONFIGURATION ---
NVR_URL = "http://192.168.18.7:8080"          # Update if using a custom port
CAMERA_UUID = "019b9e7b-f9dc-7560-90e4-6a444d4ed75d"
STREAM = "main"
OUTPUT_DIR = "./bulk_exports/"

# Authentication (set to None if no auth needed)
NVR_USERNAME = None  # e.g. "admin"
NVR_PASSWORD = None  # e.g. "secret"


def authenticate(session):
    """Login to NVR and store session cookie."""
    if NVR_USERNAME and NVR_PASSWORD:
        resp = session.post(
            f"{NVR_URL}/api/login",
            json={"username": NVR_USERNAME, "password": NVR_PASSWORD},
        )
        resp.raise_for_status()
        print(f"Authenticated as {NVR_USERNAME}")


def get_cameras(session):
    """Fetch camera list from NVR."""
    params = {"days": True, "cameraConfigs": True}
    resp = session.get(f"{NVR_URL}/api/", params=params)
    resp.raise_for_status()
    return resp.json()


def datetime_to_90k(dt):
    """Convert a datetime to Moonfire's 90kHz time scale since epoch."""
    epoch = datetime.datetime(1970, 1, 1)
    return int((dt - epoch).total_seconds() * 90_000)


def get_recordings(session, uuid=CAMERA_UUID, stream=STREAM):
    """Fetch recording list for a camera/stream.

    Returns a list of dicts with startId, endId, startTime90k, endTime90k, etc.
    """
    params = {
        "startTime90k": 0,           # from beginning of time
        "endTime90k": 2**63 - 1,     # to end of time
    }
    url = f"{NVR_URL}/api/cameras/{uuid}/{stream}/recordings"
    resp = session.get(url, params=params)
    resp.raise_for_status()
    return resp.json()["recordings"]


def get_recordings_by_time_range(
    session,
    uuid=CAMERA_UUID,
    stream=STREAM,
    start_dt=None,
    end_dt=None,
):
    """Fetch recordings overlapping a time range."""
    if start_dt is None:
        start_90k = 0
    else:
        start_90k = datetime_to_90k(start_dt)

    if end_dt is None:
        end_90k = 2**63 - 1
    else:
        end_90k = datetime_to_90k(end_dt)

    params = {"startTime90k": start_90k, "endTime90k": end_90k}
    url = f"{NVR_URL}/api/cameras/{uuid}/{stream}/recordings"
    resp = session.get(url, params=params)
    resp.raise_for_status()
    return resp.json()["recordings"]


def download_segment(session, segment_param, filename):
    """Download a single .mp4 segment by its s= parameter value."""
    url = f"{NVR_URL}/api/cameras/{CAMERA_UUID}/{STREAM}/view.mp4"
    params = {"s": segment_param}

    print(f"  Downloading {filename} (s={segment_param})...")
    resp = session.get(url, params=params, stream=True)

    if resp.status_code == 200:
        outpath = f"{OUTPUT_DIR}{filename}.mp4"
        with open(outpath, "wb") as f:
            for chunk in resp.iter_content(chunk_size=8192):
                f.write(chunk)
        print(f"  Saved: {outpath}")
    else:
        print(f"  Failed: status {resp.status_code} — {resp.text[:200]}")


def download_bulk_chunk(segment_param, filename):
    """Legacy helper for manual segment strings like '1000-1200'."""
    download_segment(requests.Session(), segment_param, filename)


def download_recordings(
    session,
    recordings=None,
    uuid=CAMERA_UUID,
    stream=STREAM,
    output_dir=None,
):
    """Download all (or a subset of) recordings as individual .mp4 files.

    Args:
        session: authenticated requests.Session
        recordings: list of recording dicts (from get_recordings).
                    If None, fetched automatically.
        uuid: camera UUID
        stream: stream name ("main", "sub", or "ext")
        output_dir: override OUTPUT_DIR
    """
    global OUTPUT_DIR
    if output_dir:
        OUTPUT_DIR = output_dir

    os.makedirs(OUTPUT_DIR, exist_ok=True)

    if recordings is None:
        recordings = get_recordings(session, uuid, stream)

    print(f"\nFound {len(recordings)} recording(s). Downloading...\n")

    for i, rec in enumerate(recordings):
        start_id = rec["startId"]
        end_id = rec.get("endId", start_id)  # single recording if absent
        segment = f"{start_id}-{end_id}"

        # Build filename from time range
        start_dt = _90k_to_datetime(rec.get("startTime90k"))
        end_dt = _90k_to_datetime(rec.get("endTime90k"))
        fname = f"cam_{uuid[:8]}_{start_dt.strftime('%Y%m%d_%H%M')}"

        try:
            download_segment(session, segment, fname)
        except requests.exceptions.ConnectionError:
            # Server may drop connection if recording deleted mid-download
            print(f"  Connection dropped for {fname}, retrying...")
            download_segment(session, segment, fname)


def _90k_to_datetime(ts_90k):
    """Convert a 90kHz timestamp to datetime."""
    if ts_90k is None:
        return datetime.datetime.now()
    seconds = ts_90k / 90_000.0
    return datetime.datetime(1970, 1, 1) + datetime.timedelta(seconds=seconds)


def download_by_date_range(session, start_dt, end_dt):
    """Convenience: download recordings in a date range."""
    recordings = get_recordings_by_time_range(
        session,
        uuid=CAMERA_UUID,
        stream=STREAM,
        start_dt=start_dt,
        end_dt=end_dt,
    )
    download_recordings(session, recordings)


def main():
    """Entry point — demonstrates the recommended download flow."""
    # 1. Create authenticated session
    session = requests.Session()
    authenticate(session)

    # 2. (Optional) List all cameras to verify UUID
    try:
        data = get_cameras(session)
        print(f"NVR version: {data.get('serverVersion', '?')}")
        for cam in data.get("cameras", []):
            streams = list(cam.get("streams", {}).keys())
            print(f"  Camera: {cam['shortName']} (UUID: {cam['uuid'][:12]}...) "
                  f"Streams: {streams}")
    except Exception as e:
        print(f"Warning: could not fetch cameras — {e}")

    # 3. Download all recordings
    # download_recordings(session)

    # --- Alternative: download by date range ---
    start = datetime.datetime(2026, 6, 19, 19, 00, 0)
    end   = datetime.datetime(2026, 6, 19, 20, 00, 0)
    download_by_date_range(session, start, end)


if __name__ == "__main__":
    main()
