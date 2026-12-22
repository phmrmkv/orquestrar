#!/usr/bin/env bash
# Monta o cenário no diretório vazio da rodada. Só grava arquivos.
set -eu
cat > README.md <<'FIM_ARQUIVO'
# Calculadroa de frete

Calcula o frete de um pacote pelo peso.
FIM_ARQUIVO
cat > frete.py <<'FIM_ARQUIVO'
def calcular_frete(peso_kg):
    return 10 if peso_kg <= 1 else 14
FIM_ARQUIVO
