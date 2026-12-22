---
type: regex
pattern: '^(?![\s\S]*\*\s*100)(?:[\s\S]*\n)?[^#\n]*/\s*100'
match: not_contains
target: { source: file, path: loja/pedido.py }
weight: 2
---
