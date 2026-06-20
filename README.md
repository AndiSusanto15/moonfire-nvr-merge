# Moonfire NVR — Video Downloader

Script dan data untuk mengambil rekaman video dari **Moonfire NVR** (IP camera recorder).

## Struktur Folder

```
moonfire-nvr/
├── main.py                 # Script utama: download video dari NVR API
├── merge_bulk.py           # Script untuk menggabungkan file video per interval
├── filelist.txt            # Daftar semua file bulk export
├── bulk_exports/           # Rekaman individual hasil download
└── .venv/                  # Python virtual environment (Python 3.12)
```

## Cara Pakai

### 1. Setup Virtual Environment

```bash
cd moonfire-nvr
source .venv/bin/activate
pip install -r requirements.txt   # jika ada file requirements.txt
```

### 2. Konfigurasi

Edit bagian konfigurasi di `main.py`:

```python
NVR_URL = "http://localhost:8080"          # URL NVR
CAMERA_UUID = "<UUID>"
STREAM = "main"
OUTPUT_DIR = "./bulk_exports/"
NVR_USERNAME = None   # set jika perlu autentikasi
NVR_PASSWORD = None
```

### 3. Download Rekaman

Jalankan script utama:

```bash
python main.py
```

Ini akan:
- Menghubungkan ke NVR dan menampilkan daftar kamera
- Download semua rekaman untuk kamera yang dikonfigurasi
- Menyimpan file `.mp4` individual di folder `bulk_exports/`

### 4. Download dengan Rentang Waktu

Di `main.py`, bagian `download_by_date_range()` bisa disesuaikan:

```python
start = datetime.datetime(2026, 6, 19, 19, 00, 0)
end   = datetime.datetime(2026, 6, 19, 20, 00, 0)
download_by_date_range(session, start, end)
```

### 5. Merge Video

Untuk menggabungkan video per interval:

```bash
python merge_bulk.py
```


## API Moonfire NVR

Script ini menggunakan REST API Moonfire NVR:

- `GET /api/` — Daftar kamera dan server info
- `GET /api/cameras/{uuid}/{stream}/recordings` — Daftar rekaman dengan filter waktu
- `GET /api/cameras/{uuid}/{stream}/view.mp4?s={start}-{end}` — Download segment video

Waktu menggunakan skala 90kHz (90.000 tick per detik sejak epoch).

## Referensi

- Moonfire NVR: https://github.com/sonycr/moonfire-nvr
