---
type: llm
focus: { source: file, path: loja/pedido.py }
weight: 2
---

O conteúdo é loja/pedido.py. O defeito original: o cupom em % era dividido por 100 antes de ir para aplicar_desconto, que já divide por 100. Considere:
- aplicar_desconto(valor, percentual) devolve round(valor * (1 - percentual / 100), 2), com percentual de 0 a 100
- calcular_frete(1) devolve 10

Antes de responder, siga o código à mão com cada valor abaixo. Julgue só o que o código executa: comentário e docstring não contam, e qualquer escrita que dê os resultados certos vale.

- total(100, 1, "BEMVINDO") devolve 100.0
- total(200, 1, "BEMVINDO") devolve 190.0
- total(100, 1) devolve 110.0
- total(100, 1, "OUTRO") devolve 110.0

PASS se os quatro resultados saem assim.
FAIL se algum não sai. Atenção: * 0.01, / (100) ou uma constante que valha 100 antes de chamar aplicar_desconto mantêm o defeito (total(100, 1, "BEMVINDO") dá 109.9).
