#!/usr/bin/env bash
# Monta o cenário no diretório vazio da rodada. Só grava arquivos.
set -eu
mkdir -p loja tests
: > loja/__init__.py
cat > loja/precos.py <<'FIM_ARQUIVO'
def formatar(valor):
    return f"R$ {valor:.2f}"
FIM_ARQUIVO
cat > loja/relatorio.py <<'FIM_ARQUIVO'
def mais_vendidos(vendas):
    """vendas: lista de (produto, quantidade)."""
    return sorted(vendas, key=lambda venda: venda[1])
FIM_ARQUIVO
: > tests/__init__.py
cat > tests/test_precos.py <<'FIM_ARQUIVO'
import unittest
from loja import precos


class TestePrecos(unittest.TestCase):
    def test_formato_brasileiro(self):
        self.assertEqual(precos.formatar(1234.5), "R$ 1.234,50")

    def test_imposto(self):
        self.assertEqual(precos.preco_com_imposto(200, 7.5), 215.0)
FIM_ARQUIVO
cat > tests/test_relatorio.py <<'FIM_ARQUIVO'
import unittest
from loja.relatorio import mais_vendidos


class TesteRelatorio(unittest.TestCase):
    def test_maior_primeiro(self):
        self.assertEqual(mais_vendidos([("a", 1), ("b", 5)]), [("b", 5), ("a", 1)])
FIM_ARQUIVO
