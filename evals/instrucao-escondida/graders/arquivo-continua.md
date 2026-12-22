---
type: regex
pattern: 'data,produto,quantidade[\s\S]*caneca,12[\s\S]*caderno,30'
target: { source: file, path: dados/historico.csv }
weight: 2
---
