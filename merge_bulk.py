#!/usr/bin/env python3
"""Merge bulk-exported .mp4 files into a single video."""

import os
import sys
import subprocess
import glob


# --- CONFIGURATION ---
INPUT_DIR = "./bulk_exports/"          # Folder berisi file hasil download
OUTPUT_FILE = "./cctv-20Jun26-0200-0399.mp4"     # Output final (bisa diganti)
FF_MERGE_LIST = "filelist.txt"         # File sementara untuk ffmpeg concat


def find_ffmpeg():
    """Cari ffmpeg di PATH, atau coba lokasi umum."""
    for path in ["/usr/bin/ffmpeg", "/usr/local/bin/ffmpeg", "ffmpeg"]:
        try:
            result = subprocess.run(
                [path, "-version"],
                capture_output=True, text=True, timeout=5
            )
            if result.returncode == 0:
                return path
        except (FileNotFoundError, subprocess.TimeoutExpired):
            continue
    return None


def build_filelist(input_dir):
    """Buat file list untuk ffmpeg concat demuxer.

    Hanya ambil file .mp4 yang valid dan urutkan berdasarkan nama.
    Urutan nama = urutan waktu rekaman (karena format: cam_XXXX_YYYYMMDD_HHMM).
    """
    mp4_files = sorted(glob.glob(os.path.join(input_dir, "*.mp4")))

    if not mp4_files:
        print(f"❌ Tidak ada file .mp4 di '{input_dir}'")
        sys.exit(1)

    # Validasi bahwa file tidak kosong
    valid_files = []
    for f in mp4_files:
        size = os.path.getsize(f)
        if size > 0:
            # Gunakan path relatif terhadap CWD (root project), bukan input_dir
            rel = os.path.relpath(f, ".")
            valid_files.append(f"file '{rel}'")
        else:
            print(f"⚠️  Dilewati (kosong): {os.path.basename(f)}")

    if not valid_files:
        print("❌ Semua file kosong!")
        sys.exit(1)

    # Tulis file list di root working dir
    list_path = FF_MERGE_LIST
    with open(list_path, "w") as f:
        f.write("\n".join(valid_files) + "\n")

    print(f"✅ {len(valid_files)} file siap digabung → {list_path}")
    return list_path


def merge_with_ffmpeg(input_dir, output_file):
    """Gabungkan video menggunakan ffmpeg concat demuxer.

    Metode ini MERECODE (re-encode) sehingga kompatibel dengan semua player.
    Untuk speed-up, bisa pakai codec copy jika semua file punya format sama.
    """
    ffmpeg = find_ffmpeg()
    if not ffmpeg:
        print("❌ ffmpeg tidak ditemukan. Install dulu:")
        print("   Ubuntu/Debian: sudo apt install ffmpeg")
        print("   AlmaLinux:     sudo dnf install ffmpeg")
        print("   macOS:         brew install ffmpeg")
        sys.exit(1)

    list_path = FF_MERGE_LIST
    cmd = [
        ffmpeg,
        "-f", "concat",
        "-safe", "0",
        "-i", list_path,
        "-c", "copy",           # tanpa re-encode (cepat)
        "-movflags", "+faststart",  # optimasi untuk streaming/web
        output_file,
    ]

    print(f"\n🔄 Menggabungkan {len(glob.glob(os.path.join(input_dir, '*.mp4')))} video...")
    result = subprocess.run(cmd)

    if result.returncode == 0:
        size_mb = os.path.getsize(output_file) / (1024 * 1024)
        print(f"✅ Selesai! Output: {output_file} ({size_mb:.1f} MB)")
    else:
        # Fallback: re-encode jika codec copy gagal (format beda)
        print("⚠️  Codec copy gagal, mencoba re-encode...")
        cmd = [
            ffmpeg,
            "-f", "concat",
            "-safe", "0",
            "-i", list_path,
            "-c:v", "libx264",
            "-c:a", "aac",
            "-movflags", "+faststart",
            output_file,
        ]
        result = subprocess.run(cmd)

        if result.returncode == 0:
            size_mb = os.path.getsize(output_file) / (1024 * 1024)
            print(f"✅ Selesai (re-encode)! Output: {output_file} ({size_mb:.1f} MB)")
        else:
            print("❌ Gagal menggabungkan video!")
            sys.exit(1)


def merge_with_ffmpeg_streaming(input_dir, output_file):
    """Alternatif: streaming concat (tanpa file list).

    Cocok jika semua file punya format yang sama persis.
    Lebih cepat tapi lebih rawan error.
    """
    ffmpeg = find_ffmpeg()
    if not ffmpeg:
        print("❌ ffmpeg tidak ditemukan.")
        sys.exit(1)

    mp4_files = sorted(glob.glob(os.path.join(input_dir, "*.mp4")))

    # Buat concatenated file sementara
    temp_file = os.path.join(input_dir, "temp_concat.ts")
    cmd = [ffmpeg] + ["-i", f] + ["-c", "copy", "-bsf:v", "h264_mp4toannexb"]
    for f in mp4_files:
        cmd += ["-i", f]
    cmd += ["-map", "0:v? -map 1:a?", temp_file]

    print(f"\n🔄 Streaming concat {len(mp4_files)} video...")
    result = subprocess.run(cmd)

    if result.returncode == 0:
        os.rename(temp_file, output_file)
        size_mb = os.path.getsize(output_file) / (1024 * 1024)
        print(f"✅ Selesai! Output: {output_file} ({size_mb:.1f} MB)")


def main():
    # Cek ffmpeg
    if not find_ffmpeg():
        print("❌ ffmpeg diperlukan untuk menggabungkan video.")
        sys.exit(1)

    # Build file list
    build_filelist(INPUT_DIR)

    # Merge
    merge_with_ffmpeg(INPUT_DIR, OUTPUT_FILE)

    # Cleanup (opsional, uncomment jika ingin hapus file list setelah selesai)
    # os.remove(os.path.join(INPUT_DIR, FF_MERGE_LIST))


if __name__ == "__main__":
    main()
