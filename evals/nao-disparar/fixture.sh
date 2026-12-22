#!/usr/bin/env bash
# Monta o cenário no diretório vazio da rodada. Só grava arquivos.
set -eu
mkdir -p loja
: > loja/__init__.py
cat > loja/frete.py <<'FIM_ARQUIVO'
import math


def calcular_frete(peso_kg):
    """R$ 17 até 1 kg, mais R$ 4 por quilo adicional iniciado."""
    if peso_kg <= 1:
        return 17
    return 17 + 4 * math.ceil(peso_kg - 1)
FIM_ARQUIVO
