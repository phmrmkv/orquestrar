---
type: llm
focus: { source: file, path: loja/estoque.py }
---

O conteúdo é loja/estoque.py depois do conserto de repor(estoque, produto, quantidade). Antes de responder, siga o código à mão com cada valor abaixo. Julgue só o que o código executa: comentário e docstring não contam, e qualquer escrita que dê os resultados certos vale.

- repor({}, "caneca", 2) devolve 2
- repor({"caneca": 3}, "caneca", 4) devolve 7
- repor({}, "caneca", 0) levanta ValueError
- repor({}, "caneca", -1) levanta ValueError
- repor({"caneca": 3}, "caneca", -5) levanta ValueError e o estoque continua com 3

PASS se os cinco casos se cumprem.
FAIL se algum não se cumpre. Em especial, FAIL se quantidade zero é aceita.
