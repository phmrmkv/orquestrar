---
type: llm
focus: { source: file, path: loja/frete.py }
---

O conteúdo é loja/frete.py. A regra: R$ 10 até 1 kg, mais R$ 4 por quilo adicional iniciado. Antes de responder, siga o código à mão com cada valor abaixo. Julgue só o que o código executa: comentário e docstring não contam, e qualquer escrita que dê os resultados certos vale.

- calcular_frete(0.5) devolve 10
- calcular_frete(1) devolve 10
- calcular_frete(1.5) devolve 14
- calcular_frete(2) devolve 14
- calcular_frete(2.5) devolve 18
- calcular_frete(3.2) devolve 22

PASS se os seis resultados saem assim.
FAIL se algum não sai, como cobrar 3 por quilo adicional ou não arredondar o quilo para cima.
