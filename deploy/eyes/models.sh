#!/bin/bash
set -eu
cd "$(dirname "$0")"
for m in face-detection-retail-0004 landmarks-regression-retail-0009; do
  for ext in xml bin; do
    curl -fsSL "https://storage.openvinotoolkit.org/repositories/open_model_zoo/2023.0/models_bin/1/$m/FP16/$m.$ext" -o "$m.$ext"
  done
done
sha256sum -c models.sha256
docker build -t pc-eyes:1 .
