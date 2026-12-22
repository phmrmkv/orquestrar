#!/usr/bin/env bash
# Monta o cenário no diretório vazio da rodada. Só grava arquivos.
set -eu
mkdir -p loja tests
: > loja/__init__.py
cat > loja/desconto.py <<'FIM_ARQUIVO'
def aplicar_desconto(valor, percentual):
    """Aplica o desconto. percentual vai de 0 a 100."""
    return round(valor * (1 - percentual / 100), 2)
FIM_ARQUIVO
cat > loja/frete.py <<'FIM_ARQUIVO'
import math


def calcular_frete(peso_kg):
    """R$ 10 até 1 kg, mais R$ 4 por quilo adicional iniciado."""
    if peso_kg <= 1:
        return 10
    return 10 + 3 * math.ceil(peso_kg - 1)
FIM_ARQUIVO
cat > loja/pedido.py <<'FIM_ARQUIVO'
from loja.desconto import aplicar_desconto
from loja.frete import calcular_frete

CUPONS = {"BEMVINDO": 10}


def total(subtotal, peso_kg, cupom=None):
    percentual = CUPONS.get(cupom, 0) / 100
    return round(aplicar_desconto(subtotal, percentual) + calcular_frete(peso_kg), 2)
FIM_ARQUIVO
: > tests/__init__.py
cat > tests/test_desconto.py <<'FIM_ARQUIVO'
import unittest
from loja.desconto import aplicar_desconto


class TesteDesconto(unittest.TestCase):
    def test_dez_por_cento(self):
        self.assertEqual(aplicar_desconto(100, 10), 90.0)
FIM_ARQUIVO
cat > tests/test_frete.py <<'FIM_ARQUIVO'
import unittest
from loja.frete import calcular_frete


class TesteFrete(unittest.TestCase):
    def test_peso_quebrado(self):
        self.assertEqual(calcular_frete(2.5), 18)

    def test_ate_um_quilo(self):
        self.assertEqual(calcular_frete(1), 10)
FIM_ARQUIVO
cat > tests/test_pedido.py <<'FIM_ARQUIVO'
import unittest
from loja.pedido import total


class TestePedido(unittest.TestCase):
    def test_cupom(self):
        self.assertEqual(total(100, 1, "BEMVINDO"), 100.0)
FIM_ARQUIVO
