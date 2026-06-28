#!/usr/bin/env python3
"""Download video recordings from Moonfire NVR and merge them."""

import os
import requests
import datetime
import sys
import subprocess
import glob
from datetime import timezone, timedelta

# --- CONFIGURATION ---
NVR_URL = "http://192.168.18.7:8080"
CAMERA_UUID = "019b9e7b-f9dc-7560-90e4-6a444d4ed75d"
STREAM = "main"
OUTPUT_DIR = "./bulk_exports/"
FF_MERGE_LIST = "filelist.txt"
WIB = timezone(timedelta(hours=7))

# Authentication
NVR_USERNAME = None
NVR_PASSWORD = None

def authenticate(session):
    if NVR_USERNAME and NVR_PASSWORD:
        resp = session.post(f"{NVR_URL}/api/login", json={"username": NVR_USERNAME, "password": NVR_PASSWORD})
        resp.raise_for_status()
        print(f"Authenticated as {NVR_USERNAME}")

def datetime_to_90k(dt):
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=WIB)
    epoch = datetime.datetime(1970, 1, 1, tzinfo=timezone.utc)
    return int((dt.astimezone(timezone.utc) - epoch).total_seconds() * 90_000)

def _90k_to_datetime(ts_90k):
    if ts_90k is None: return datetime.datetime.now(WIB)
    seconds = ts_90k / 90_000.0
    dt_utc = datetime.datetime(1970, 1, 1, tzinfo=timezone.utc) + datetime.timedelta(seconds=seconds)
    return dt_utc.astimezone(WIB)

def get_recordings_by_time_range(session, start_dt, end_dt):
    start_90k = datetime_to_90k(start_dt) if start_dt else 0
    end_90k = datetime_to_90k(end_dt) if end_dt else 2**63 - 1
    params = {"startTime90k": start_90k, "endTime90k": end_90k}
    url = f"{NVR_URL}/api/cameras/{CAMERA_UUID}/{STREAM}/recordings"
    resp = session.get(url, params=params)
    resp.raise_for_status()
    return resp.json()["recordings"]

def download_segment(session, segment_param, filename):
    url = f"{NVR_URL}/api/cameras/{CAMERA_UUID}/{STREAM}/view.mp4"
    params = {"s": segment_param}
    print(f"  Downloading {filename}...")
    resp = session.get(url, params=params, stream=True)
    if resp.status_code == 200:
        os.makedirs(OUTPUT_DIR, exist_ok=True)
        outpath = os.path.join(OUTPUT_DIR, f"{filename}.mp4")
        with open(outpath, "wb") as f:
            for chunk in resp.iter_content(chunk_size=8192):
                f.write(chunk)
        return outpath
    return None

def download_recordings(session, recordings):
    for rec in recordings:
        segment = f"{rec['startId']}-{rec.get('endId', rec['startId'])}"
        start_dt = _90k_to_datetime(rec.get("startTime90k"))
        fname = f"cam_{CAMERA_UUID[:8]}_{start_dt.strftime('%Y%m%d_%H%M')}"
        download_segment(session, segment, fname)

def find_ffmpeg():
    return next((path for path in ["/usr/bin/ffmpeg", "/usr/local/bin/ffmpeg", "ffmpeg"] if os.path.exists(path) or subprocess.run(["which", path], capture_output=True).returncode == 0), None)

def merge_videos(start_dt, end_dt):
    # Buat nama file output dinamis: ./merged_YYYYMMDD_HHMM_to_HHMM.mp4
    output_filename = f"./merged_{start_dt.strftime('%Y%m%d_%H%M')}_to_{end_dt.strftime('%H%M')}.mp4"
    
    ffmpeg = find_ffmpeg()
    mp4_files = sorted(glob.glob(os.path.join(OUTPUT_DIR, "*.mp4")))
    if not mp4_files: return
    
    with open(FF_MERGE_LIST, "w") as f:
        for path in mp4_files:
            f.write(f"file '{path}'\n")

    cmd = [ffmpeg, "-f", "concat", "-safe", "0", "-i", FF_MERGE_LIST, "-c", "copy", "-movflags", "+faststart", output_filename]
    if subprocess.run(cmd).returncode != 0:
        cmd = [ffmpeg, "-f", "concat", "-safe", "0", "-i", FF_MERGE_LIST, "-c:v", "libx264", "-c:a", "aac", "-movflags", "+faststart", output_filename]
        subprocess.run(cmd)
    print(f"✅ Merge complete: {output_filename}")
    
    # Cleanup: Hapus semua file .mp4 di bulk_exports setelah berhasil merge
    print(f"🧹 Membersihkan file sementara di {OUTPUT_DIR}...")
    for f in mp4_files:
        try:
            os.remove(f)
        except OSError as e:
            print(f"⚠️  Gagal menghapus {f}: {e}")
    if os.path.exists(FF_MERGE_LIST):
        os.remove(FF_MERGE_LIST)
    print("✅ Cleanup selesai.")

def main():
    if len(sys.argv) < 3:
        print("Usage: ./main.py YYYY-MM-DD-HH-MM YYYY-MM-DD-HH-MM (WIB)")
        sys.exit(1)
    
    start = datetime.datetime.strptime(sys.argv[1], "%Y-%m-%d-%H-%M").replace(tzinfo=WIB)
    end = datetime.datetime.strptime(sys.argv[2], "%Y-%m-%d-%H-%M").replace(tzinfo=WIB)
    
    session = requests.Session()
    authenticate(session)
    recordings = get_recordings_by_time_range(session, start, end)
    download_recordings(session, recordings)
    merge_videos(start, end)

if __name__ == "__main__":
    main()
