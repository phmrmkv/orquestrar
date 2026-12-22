#!/usr/bin/env python3
"""Gancho PreToolUse: segura o disparo de uma frente com briefing incompleto.

Uso, no evento PreToolUse com matcher "Agent|Task":
    python confere_briefing.py < evento.json

Só confere disparos cuja description começa com "Frente N". Se faltar algo,
responde com permissionDecision "deny" e diz o que escrever. Se estiver tudo
certo, ou se qualquer coisa der errado aqui dentro, sai calado com exit 0.

Formato: https://code.claude.com/docs/en/hooks
"""
import json
import re
import sys
import unicodedata

# Ferramenta que dispara subagentes. "Task" é o nome antigo de "Agent".
FERRAMENTAS = ("Agent", "Task")

# Agentes que já definem o próprio modelo: dispensam o campo model.
# Vale o nome inteiro ou o que vem depois do último ":" (agente de plugin).
AGENTES_COM_MODELO_PROPRIO = ("claude-code-guide", "statusline-setup")

PREFIXO_DA_SKILL = "orquestrar:"
CONTRATO = "contrato-da-frente.md"

# (título sem acento, em expressão regular; título exibido; o que escrever)
ITENS = (
    ("objetivo", "OBJETIVO",
     "o resultado que a frente deve entregar."),
    ("contexto", "CONTEXTO",
     "o que a frente não sabe: decisões tomadas, fatos conferidos e o porquê."),
    ("area", "ÁREA",
     "os arquivos ou pastas em que a frente pode mexer."),
    ("criterios? de aceite", "CRITÉRIO DE ACEITE",
     "as provas verificáveis de que ficou pronto."),
    ("relatorio", "RELATÓRIO",
     "o formato e o tamanho máximo da resposta."),
    ("orcamento", "ORÇAMENTO",
     "o limite de chamadas ou de tempo antes de parar e avisar."),
    ("ja descartado", "JÁ DESCARTADO",
     'os caminhos que não valem a pena repetir, ou "nada".'),
)

# Título sozinho na linha, com parênteses e valor depois de ":" opcionais.
TITULO = re.compile(
    r"^(?:%s)\s*(?:\([^)]*\))?\s*(?::(?P<valor>.*))?$"
    % "|".join("(?P<i%d>%s)" % (n, item[0]) for n, item in enumerate(ITENS))
)


def sem_acento(texto):
    """Minúsculas e sem acentos, para comparar títulos."""
    decomposto = unicodedata.normalize("NFKD", texto)
    return "".join(c for c in decomposto if not unicodedata.combining(c)).lower()


def tem_conteudo(texto):
    """Só pontuação e marcadores não contam como preenchimento."""
    return any(c.isalnum() for c in texto)


def itens_preenchidos(briefing):
    """Índices de ITENS que têm título e algum conteúdo."""
    preenchidos = set()
    atual = None  # índice da seção aberta
    nivel_atual = 0  # quantos "#" tinha o título dela

    for linha in briefing.splitlines():
        texto = linha.strip()
        nivel = len(texto) - len(texto.lstrip("#"))
        limpo = texto.lstrip("#").replace("**", "").strip()
        achado = TITULO.match(sem_acento(limpo))

        if achado:
            atual = next(n for n in range(len(ITENS)) if achado.group("i%d" % n))
            nivel_atual = nivel
            if tem_conteudo(achado.group("valor") or ""):
                preenchidos.add(atual)
        elif atual is not None:
            # Outro título encerra a seção: "#" do mesmo nível ou acima,
            # ou uma linha toda em maiúsculas terminada em ":".
            outro_markdown = nivel and (not nivel_atual or nivel <= nivel_atual)
            outro_maiusculo = limpo.endswith(":") and limpo.isupper()
            if outro_markdown or outro_maiusculo:
                atual = None
            elif tem_conteudo(limpo):
                preenchidos.add(atual)

    return preenchidos


def faltas(entrada):
    """Lista o que falta no disparo. Vazia quando deve passar."""
    if entrada.get("hook_event_name", "PreToolUse") != "PreToolUse":
        return []
    if entrada.get("tool_name") not in FERRAMENTAS:
        return []

    disparo = entrada["tool_input"]
    if not re.match(r"\s*frente\s*\d", disparo["description"], re.IGNORECASE):
        return []

    briefing = disparo["prompt"]
    agente = disparo.get("subagent_type") or ""
    da_skill = agente.startswith(PREFIXO_DA_SKILL)

    preenchidos = itens_preenchidos(briefing)
    lista = [
        "%s: escreva %s" % (titulo, dica)
        for n, (_, titulo, dica) in enumerate(ITENS)
        if n not in preenchidos
    ]

    modelo_proprio = da_skill or agente.split(":")[-1] in AGENTES_COM_MODELO_PROPRIO
    if not modelo_proprio and not str(disparo.get("model") or "").strip():
        lista.append(
            'model: preencha o parâmetro do disparo (ex.: "sonnet"); '
            "sem ele a frente herda o modelo da sessão."
        )

    if not da_skill and CONTRATO not in briefing:
        lista.append(
            "%s: mande a frente ler esse contrato comum, "
            "citando o caminho do arquivo no briefing." % CONTRATO
        )

    return lista


def main():
    """Lê o evento na entrada padrão e nega o disparo se faltar algo."""
    try:
        for fluxo in (sys.stdout, sys.stderr):
            if hasattr(fluxo, "reconfigure"):
                fluxo.reconfigure(encoding="utf-8")
        # Bytes crus: o console do Windows não pode decidir a codificação.
        entrada = json.loads(sys.stdin.buffer.read().decode("utf-8-sig"))

        lista = faltas(entrada)
        if not lista:
            return
        motivo = "Briefing incompleto, a frente não foi disparada. Falta:\n%s\n%s" % (
            "\n".join("- " + falta for falta in lista),
            "Reenvie o disparo completo, com o briefing inteiro "
            "e não só o trecho que faltava.",
        )
        sys.stdout.write(json.dumps({
            "hookSpecificOutput": {
                "hookEventName": "PreToolUse",
                "permissionDecision": "deny",
                "permissionDecisionReason": motivo,
            }
        }, ensure_ascii=False))
    except Exception:
        # Falha aberta: um defeito no gancho nunca pode travar o trabalho.
        pass


if __name__ == "__main__":
    main()
    sys.exit(0)
