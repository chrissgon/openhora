#!/bin/sh
# The prosody entry of the transcriber image: openhora-transcribe (transcribe.sh) hands over to it when its first argument is `prosody`.
# The provider starts the container with no network, a read-only root file system and these mounts:
#   /in/input            the recording (audio or video), read-only
#   /in/transcript.json  the transcript of that recording (transcript.schema.json), read-only
#   /out                 the one folder this script writes: prosody.json, input_duration.txt
#   /scratch, /tmp       memory-backed scratch (tmpfs), gone with the container
# Usage: openhora-prosody <max audio seconds> <run seconds>
# <run seconds> bounds each of ffmpeg and the analysis with timeout(1) (exit 124). Exit codes as transcribe.sh: 0 done; 20 the input is longer
# than the limit; 21 its duration is unknown; 22 usage; anything else is the failing program's own code. Nothing of the speech is printed: the
# analysis prints no word, and a refusal is a closed code (_prosody.py).
set -eu
[ "$#" -eq 2 ] || { echo "usage: openhora-prosody <max audio seconds> <run seconds>" >&2; exit 22; }
max_seconds=$1; run_seconds=$2

duration=$(timeout -k 5 "$run_seconds" ffprobe -v error -protocol_whitelist file,pipe -show_entries format=duration -of csv=p=0 /in/input 2>/dev/null | head -n 1 || true)
case "$duration" in
  ""|N/A) echo "the input's duration is unknown" >&2; exit 21 ;;
esac
printf '%s\n' "$duration" > /out/input_duration.txt
if awk -v d="$duration" -v m="$max_seconds" 'BEGIN { exit !(d + 0 > m + 0) }'; then
  echo "the input is longer than the limit of $max_seconds seconds" >&2
  exit 20
fi

# 16 kHz, mono, signed 16-bit PCM: the one input _prosody.py reads.
timeout -k 5 "$run_seconds" ffmpeg -nostdin -hide_banner -loglevel error -y -protocol_whitelist file,pipe -t "$max_seconds" -i /in/input \
  -vn -sn -dn -map 0:a:0 -ar 16000 -ac 1 -c:a pcm_s16le -f wav /scratch/audio.wav

# The root file system is read-only and no HOME is set: numba's cache (the build's copy, so that pyin's functions are not compiled again) and librosa's data folder go to the scratch folder.
export HOME=/scratch NUMBA_CACHE_DIR=/scratch/numba-cache LIBROSA_DATA_DIR=/scratch/librosa-data OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
mkdir -p "$LIBROSA_DATA_DIR"
cp -R /opt/openhora/numba-cache "$NUMBA_CACHE_DIR"
timeout -k 5 "$run_seconds" python3 -I /opt/openhora/_prosody.py --audio /scratch/audio.wav --transcript /in/transcript.json \
  --out /out/prosody.json --thresholds /opt/openhora/prosody-thresholds.json
