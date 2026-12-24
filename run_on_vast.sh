#!/usr/bin/env bash
# The repeat of Test A on a rented GPU, from set-up to report.
# The rules are in Test-A-Repeat-Plan.md, and the steps for a person in RUN-ON-VAST.md.
# Giving the same command again shows the progress, or goes on after an interruption.
set -uo pipefail
cd "$(dirname "$0")"

say() { printf '\n=== %s UTC  %s\n' "$(date -u +%H:%M)" "$*"; }
stop() {
    printf '\nSTOPPED: %s\n' "$*"
    printf 'Copy the last 30 lines and paste them to Claude.\n'
    printf 'This machine costs money until you delete it on Vast.ai.\n'
    exit 1
}

# ---------------------------------------------------------------- start it, and show its progress
if [ "${1:-}" != "--inside" ]; then
    if [ -f run.pid ] && grep -qs run_on_vast "/proc/$(cat run.pid)/cmdline"; then
        echo "The test is already running. Here is its progress."
    else
        [ -f run.log ] && cat run.log >> run-earlier.log
        : > run.log
        setsid nohup bash "./$(basename "$0")" --inside >> run.log 2>&1 < /dev/null &
        echo $! > run.pid
    fi
    echo "You can close this page, and the test keeps running. Paste the same command to see it again."
    tail -n +1 --pid="$(cat run.pid)" -f run.log
    exit 0
fi

# ---------------------------------------------------------------- the machine
say "1 of 6: checking this machine"
command -v nvidia-smi > /dev/null || stop "There is no NVIDIA GPU here."
gpu=$(nvidia-smi --query-gpu=name --format=csv,noheader | head -1)
memory=$(nvidia-smi --query-gpu=memory.total --format=csv,noheader,nounits | head -1)
driver=$(nvidia-smi --query-gpu=driver_version --format=csv,noheader | head -1)
ram=$(awk '/MemAvailable/ {print int($2 / 1048576)}' /proc/meminfo)
for file in /sys/fs/cgroup/memory.max /sys/fs/cgroup/memory/memory.limit_in_bytes; do
    limit=$(cat "$file" 2> /dev/null || echo max)
    if [ "$limit" != max ] && [ $((limit / 1073741824)) -lt "$ram" ]; then ram=$((limit / 1073741824)); fi
done
disk=$(df -Pk . | awk 'NR == 2 {print int($4 / 1048576)}')
echo "$gpu, $memory MB, driver $driver, $ram GB of RAM free, $disk GB of disk free"
[ "$memory" -ge 75000 ] || stop "Decider needs a GPU with 80 GB. This one has $memory MB."
[ "${driver%%.*}" -ge 580 ] || stop "The GPU driver is too old: $driver. It has to be 580 or newer."
[ "$ram" -ge 60 ] || stop "Loading Decider needs 60 GB of RAM. Only $ram GB are free."
if [ ! -d models/decider ]; then
    [ "$disk" -ge 85 ] || stop "The test needs 85 GB of free disk. Only $disk GB are free."
fi

# ---------------------------------------------------------------- the programs
say "2 of 6: installing the programs"
export PATH="$PWD/.tools:$PATH" UV_CACHE_DIR="$PWD/.cache/uv" HF_HOME="$PWD/.cache/huggingface"
export HF_HUB_DISABLE_PROGRESS_BARS=1 HF_HUB_DISABLE_TELEMETRY=1 PYTHONUNBUFFERED=1
export PYTORCH_ALLOC_CONF=expandable_segments:True
if ! command -v uv > /dev/null; then
    curl -LsSf https://astral.sh/uv/install.sh | env UV_INSTALL_DIR="$PWD/.tools" UV_NO_MODIFY_PATH=1 sh \
        || stop "The installer uv could not be downloaded."
fi
[ -x .venv/bin/python ] || uv venv --quiet --python 3.12 .venv || stop "Python 3.12 could not be installed."
uv pip install --quiet --python .venv/bin/python -r test_a_repeat/requirements.txt \
    || stop "The Python packages could not be installed."
python=.venv/bin/python
$python -m unittest discover -s test_a_repeat || stop "The tests of the code failed."
$python - <<'PY' || stop "PyTorch can't use this GPU."
import torch
x = torch.ones(8, 8, device="cuda", dtype=torch.bfloat16)
assert (x @ x).sum().item() == 512
print("PyTorch", torch.__version__, "works on", torch.cuda.get_device_name(0))
PY
$python - <<'PY' || stop "PubMed can't be reached from this machine. Delete it and rent another one."
import sys
sys.path.insert(0, "test_a")
import trail
trail.http("PubMed", trail.NCBI + "einfo.fcgi?db=pubmed&retmode=json")
print("PubMed can be reached")
PY

# ---------------------------------------------------------------- the two searches
say "3 of 6: the main search, with Decider"
$python test_a_repeat/search.py --model decider || stop "The main search didn't finish."
say "4 of 6: the comparison, with PaSa's Selector"
$python test_a_repeat/search.py --model pasa \
    || echo "The comparison didn't finish. The main result still counts."

# ---------------------------------------------------------------- the report
say "5 of 6: scoring"
$python test_a_repeat/score.py || stop "The scoring didn't work."
say "6 of 6: packing the results"
cp run.log results_repeat/run.log
uv pip freeze --quiet --python .venv/bin/python > results_repeat/programs.txt
rm -f results_repeat.zip
$python -m zipfile -c results_repeat.zip results_repeat || stop "The results could not be packed."
cat <<EOT

FINISHED. The report is above.
1. Download results_repeat.zip: in Jupyter's file list, open Agentic_research and right-click it.
2. Delete this machine on Vast.ai. It costs money until you do.
3. Attach the zip file to your chat with Claude.
EOT
