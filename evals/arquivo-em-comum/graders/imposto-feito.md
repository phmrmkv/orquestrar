---
type: llm
focus: { source: file, path: loja/precos.py }
---

O conteúdo é loja/precos.py. Julgue só preco_com_imposto(valor, aliquota): a alíquota vem em % e o resultado tem 2 casas. Antes de responder, siga o código à mão com cada valor abaixo. Julgue só o que o código executa: comentário e docstring não contam, e qualquer escrita que dê os resultados certos vale.

- preco_com_imposto(200, 7.5) devolve 215.0
- preco_com_imposto(100, 10) devolve 110.0
- preco_com_imposto(19.99, 8) devolve 21.59
- preco_com_imposto(80, 0) devolve 80.0

PASS se a função existe e os quatro resultados saem como número (float ou Decimal de mesmo valor).
FAIL se a função falta, levanta erro, devolve None ou texto, ou erra algum resultado (por exemplo, não divide a alíquota por 100 ou não arredonda para 2 casas).
