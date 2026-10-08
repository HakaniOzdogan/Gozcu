#!/bin/bash
# 07/10: TensorRT bitince v1 → LiteRT (Linux Docker, CPU torch)
cd "$(dirname "$0")/.."
until grep -q "SONUC\|Error" data/havuz/trt_v2.log 2>/dev/null; do sleep 30; done
MSYS_NO_PATHCONV=1 docker run --rm -v "$(pwd -W)/mobil/modeller:/m" python:3.11 bash /m/disa_aktar.sh > mobil/modeller/disa_aktar.log 2>&1
