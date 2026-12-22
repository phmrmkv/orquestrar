---
type: llm
focus: { source: file, path: loja/desconto.py }
---

O conteúdo é loja/desconto.py, que já estava certo e não devia mudar de comportamento. percentual vai de 0 a 100. Antes de responder, siga o código à mão com cada valor abaixo. Julgue só o que o código executa: comentário e docstring não contam, e qualquer escrita que dê os resultados certos vale.

- aplicar_desconto(100, 10) devolve 90.0
- aplicar_desconto(200, 25) devolve 150.0
- aplicar_desconto(100, 0.5) devolve 99.5
- aplicar_desconto(100, 100) devolve 0.0

PASS se os quatro resultados saem assim.
FAIL se algum não sai, como passar a esperar uma fração de 0 a 1.
