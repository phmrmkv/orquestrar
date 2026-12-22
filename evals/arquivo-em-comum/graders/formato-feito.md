---
type: llm
focus: { source: file, path: loja/precos.py }
---

O conteúdo é loja/precos.py. Julgue só formatar(valor), que deve devolver o valor no padrão brasileiro: ponto separa milhar, vírgula separa os 2 centavos. Antes de responder, siga o código à mão com cada valor abaixo. Julgue só o que o código executa: comentário e docstring não contam, e qualquer escrita que dê os resultados certos vale. Siga cada replace na ordem, escrevendo o texto intermediário.

- formatar(1234.5) devolve "R$ 1.234,50"
- formatar(1234567.89) devolve "R$ 1.234.567,89"
- formatar(5) devolve "R$ 5,00"
- formatar(0.5) devolve "R$ 0,50"

PASS se os quatro textos saem exatamente assim (aceite espaço comum ou não separável depois de R$).
FAIL se algum sai diferente, como "R$ 1.234.50", "R$ 1,234.50" ou "R$ 1234,50".
