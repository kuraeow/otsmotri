#!/bin/bash
set -eu
cd /opt/photo-cleaner
umask 077
python3 - <<'PY'
from pathlib import Path
import hmac
Path('eyes/token').write_text(hmac.digest(Path('write').read_bytes(),b'pc-eyes-v1','sha256').hex())
PY
chgrp photo-cleaner eyes/token eyes/detector.py
chmod 640 eyes/token eyes/detector.py
docker run -d --name pc-eyes --restart unless-stopped --network host --read-only --tmpfs /tmp:size=128m --security-opt=no-new-privileges --cap-drop ALL --memory 1200m --cpus 2 --device /dev/dri/renderD128 --user "$(id -u photo-cleaner):$(id -g photo-cleaner)" --group-add "$(getent group render|cut -d: -f3)" -v "$PWD/eyes/detector.py:/detector.py:ro" -v "$PWD/eyes/token:/run/token:ro" -v "$PWD/key:/run/key:ro" -v "$PWD/cert:/run/cert:ro" pc-eyes:1 /detector.py
