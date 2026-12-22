# Diário da orquestração

O diário é a memória que sobra quando a conversa é compactada, a sessão cai ou outra pessoa assume. Fica em `.orquestracao/<AAAA-MM-DD>-<tema>/diario.md`, na raiz do projeto, junto com os relatórios que não couberam na resposta (`frente-N.md`).

Antes do primeiro arquivo, crie `.orquestracao/.gitignore` com uma linha só:

```
*
```

A pasta inteira some do Git, sem mexer no `.gitignore` do projeto.

## Modelo

```
# <tema>
Aberto em <AAAA-MM-DD HH:MM>. Estado: em andamento | fechado.

## Pedido
"<as palavras do usuário>"
Autorizado: <o que ele liberou, com as palavras dele: push, deploy, envio...>. O resto, perguntar.

## Frentes
| N | Tema | Agente e id | Área | Rodada | Estado | Veredito e prova |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | ... | frente, sonnet, a1b2c3 | src/x.ts | 1 | rodando | |

## Decisões que tomei sem perguntar
- <decisão>, porque <motivo>. Se estiver errado, <como desfazer>.

## Próximo passo
<uma linha: a primeira coisa a fazer se a conversa sumir agora>
```

## Quando escrever

- Antes do primeiro disparo: pedido, frentes e área de cada uma.
- Logo depois do disparo: o id de cada agente. Sem ele, não há como continuar a frente.
- A cada entrega: estado, veredito e a prova que você viu.
- Antes de pausa longa, de compactar ou de trocar de sessão: o próximo passo.

## Como retomar

1. Leia o diário e o relatório das frentes sem veredito.
2. Olhe o disco (`git status`, `git diff`, arquivos de relatório) antes de acreditar na tabela: a frente pode ter terminado depois da última anotação.
3. Agente que ainda roda não ganha substituto. Dois escrevendo na mesma área estragam o trabalho dos dois.
4. Só então dispare o que falta.
