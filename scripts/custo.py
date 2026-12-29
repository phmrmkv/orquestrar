#!/usr/bin/env python3
"""Mostra quanto cada frente e o coordenador gastaram numa sessão do Claude Code.

Uso:
  python custo.py [--sessao ID|arquivo.jsonl] [--desde AAAA-MM-DDTHH:MM] [--json]
"""
import argparse
import json
import os
import re
import sys
from collections import Counter
from datetime import datetime

# Peso de cada tipo de token em relação a um token de entrada nova.
PESOS = {
    "entrada": 1.0,
    "escrita_cache_5m": 1.25,
    "escrita_cache_1h": 2.0,
    "leitura_cache": 0.1,
    "saida": 5.0,
}
FORMULA = ("peso = entrada x 1 + escrita de cache x 1,25 (5 min) ou 2 (1 h) "
           "+ leitura de cache x 0,1 + saída x 5")
AVISO = "O peso compara frentes do mesmo modelo e não é preço em dinheiro."
CAMPOS = ("entrada", "escrita_cache", "escrita_cache_5m", "escrita_cache_1h",
          "leitura_cache", "saida")


class SemTranscript(Exception):
    pass


def caminho_longo(caminho):
    """No Windows, sem este prefixo, caminho com mais de 260 caracteres some sem aviso."""
    if os.name != "nt" or caminho.startswith("\\\\?\\"):
        return caminho
    caminho = os.path.abspath(caminho)
    if caminho.startswith("\\\\"):
        return "\\\\?\\UNC\\" + caminho[2:]
    return "\\\\?\\" + caminho


def pasta_projetos():
    base = os.environ.get("CLAUDE_CONFIG_DIR") or os.path.join(os.path.expanduser("~"), ".claude")
    return os.path.join(base, "projects")


def nome_do_projeto(pasta):
    """O Claude Code troca tudo que não é letra ou número ASCII por hífen."""
    # Um caractere fora do plano básico vale dois hifens (unidades UTF-16).
    return re.sub(r"[^a-zA-Z0-9]", lambda m: "--" if ord(m.group()) > 0xFFFF else "-", pasta)


def _subpastas(caminho):
    try:
        return [e for e in os.scandir(caminho) if e.is_dir()]
    except OSError:
        return []


def _transcripts(pasta):
    try:
        return [e.path for e in os.scandir(pasta)
                if e.is_file() and e.name.endswith(".jsonl") and not e.name.startswith("agent-")]
    except OSError:
        return []


def _mesma_pasta(a, b):
    """No Windows não liga para caixa nem para o sentido da barra."""
    return os.path.normcase(os.path.normpath(a)) == os.path.normcase(os.path.normpath(b))


def _pasta_inicial(transcript):
    """O "cwd" da primeira linha que o traz: a pasta em que a sessão começou."""
    for obj in linhas_json(transcript, [0]):
        if isinstance(obj.get("cwd"), str):
            return obj["cwd"]
    return None


def _e_do_projeto(pasta, atual):
    for transcript in _transcripts(pasta):
        try:
            inicial = _pasta_inicial(transcript)
        except OSError:
            continue
        if inicial and _mesma_pasta(inicial, atual):
            return True
    return False


def achar_sessao(sessao=None):
    """Devolve o caminho do transcript do coordenador."""
    visivel = pasta_projetos()
    raiz = caminho_longo(visivel)
    pedido = sessao or os.environ.get("CLAUDE_CODE_SESSION_ID")
    if pedido:
        if pedido.endswith(".jsonl"):
            completo = caminho_longo(os.path.abspath(os.path.expanduser(pedido)))
            if os.path.isfile(completo):
                return completo
            raise SemTranscript("Arquivo de transcript não encontrado: %s" % pedido)
        achados = [os.path.join(p.path, pedido + ".jsonl") for p in _subpastas(raiz)]
        achados = [a for a in achados if os.path.isfile(a)]
        if not achados:
            raise SemTranscript("Sessão %s sem transcript em %s" % (pedido, visivel))
        return max(achados, key=os.path.getmtime)

    atual = nome_do_projeto(os.getcwd())
    pastas = _subpastas(raiz)
    escolhidas = [p for p in pastas if p.name == atual]
    if not escolhidas:  # a letra da unidade no Windows pode mudar de caixa
        escolhidas = [p for p in pastas if p.name.lower() == atual.lower()]
    if not escolhidas and len(atual) > 200:  # nomes longos são cortados e ganham um sufixo
        # O começo igual não basta: outro projeto pode ter os mesmos 200 caracteres.
        candidatas = [p for p in pastas if p.name.startswith(atual[:200])]
        escolhidas = [p for p in candidatas if _e_do_projeto(p.path, os.getcwd())]
        if candidatas and len(escolhidas) != 1:
            raise SemTranscript("Não dá para saber qual transcript em %s é o da pasta atual "
                                "(caminho longo). Use --sessao com o ID ou o caminho do .jsonl."
                                % visivel)
    arquivos = [a for p in escolhidas for a in _transcripts(p.path)]
    if not arquivos:
        raise SemTranscript("Nenhum transcript do projeto da pasta atual em %s. "
                            "Use --sessao com o ID ou o caminho do .jsonl." % visivel)
    return max(arquivos, key=os.path.getmtime)


def linhas_json(caminho, quebradas):
    """Lê linha a linha; linha inválida é contada e ignorada."""
    with open(caminho, encoding="utf-8-sig", errors="replace") as arquivo:
        for linha in arquivo:
            if not linha.strip():
                continue
            try:
                obj = json.loads(linha)
            except (ValueError, RecursionError):
                quebradas[0] += 1
                continue
            if isinstance(obj, dict):
                yield obj


def instante(texto):
    if not isinstance(texto, str):
        return None
    try:
        return datetime.fromisoformat(texto.replace("Z", "+00:00")).timestamp()
    except (ValueError, OverflowError, OSError):
        return None


def _identificador(valor):
    # Em Python, True, 1 e 1.0 são a mesma chave. Aceite só IDs de texto ou inteiros.
    return valor if type(valor) in (str, int) and valor else None


def _texto(valor):
    return valor if isinstance(valor, str) and valor else None


def _numero(valor, invalidas):
    if valor is None:
        return 0
    # Inteiros interoperáveis em JSON (RFC 8259, seção 6), sem aceitar booleanos.
    if type(valor) is int or (isinstance(valor, float) and valor.is_integer()):
        if 0 <= valor <= 2**53 - 1:
            return int(valor)
    if invalidas is not None:
        invalidas[0] += 1
    return 0


# Tipos de usage.iterations que a API cobra fora do total do topo.
FORA_DO_TOPO = ("advisor_message", "compaction")


def _valores(uso, invalidas):
    """Os números de um bloco de usage, na ordem de CAMPOS."""
    detalhe = uso.get("cache_creation")
    detalhe = detalhe if isinstance(detalhe, dict) else {}
    return [_numero(uso.get("input_tokens"), invalidas),
            _numero(uso.get("cache_creation_input_tokens"), invalidas),
            _numero(detalhe.get("ephemeral_5m_input_tokens"), invalidas),
            _numero(detalhe.get("ephemeral_1h_input_tokens"), invalidas),
            _numero(uso.get("cache_read_input_tokens"), invalidas),
            _numero(uso.get("output_tokens"), invalidas)]


def _maiores(a, b):
    return [max(x, y) for x, y in zip(a, b)]


def ler_transcript(caminho, desde, quebradas, descricoes=None, *,
                   referencias_da_sessao=None, invalidas=None, sem_data=None):
    """Devolve ({id da resposta ou referência provisória: (modelo, usage, extras)}, duração em segundos).

    `extras` é {posição em usage.iterations: (modelo, usage)} do que o topo não inclui.

    A mesma resposta aparece em várias linhas: fica o maior valor de cada campo.
    Se `descricoes` vier, recolhe nela {agentId: descrição} das chamadas de agente.
    Com `referencias_da_sessao`, registra os IDs e adia a conciliação para o conjunto.
    """
    respostas = {}
    ids_por_referencia, refs_parciais = ({}, {}) if referencias_da_sessao is None else referencias_da_sessao
    primeiro = ultimo = None
    for obj in linhas_json(caminho, quebradas):
        if descricoes is not None:
            retorno = obj.get("toolUseResult")
            if isinstance(retorno, dict) and _texto(retorno.get("agentId")) and _texto(retorno.get("description")):
                descricoes[retorno["agentId"]] = retorno["description"]
        quando = instante(obj.get("timestamp"))
        no_recorte = desde is None or (quando is not None and quando >= desde)
        if no_recorte and quando is not None:
            primeiro = quando if primeiro is None else min(primeiro, quando)
            ultimo = quando if ultimo is None else max(ultimo, quando)
        msg = obj.get("message")
        if obj.get("type") != "assistant" or not isinstance(msg, dict):
            continue
        uso = msg.get("usage")
        modelo = _texto(msg.get("model"))
        if not isinstance(uso, dict) or modelo == "<synthetic>":
            continue
        # Uma referência provisória não é um message.id, mesmo que o texto coincida.
        mid = _identificador(msg.get("id"))
        referencias = [(campo, obj[campo]) for campo in ("requestId", "uuid")
                       if _identificador(obj.get(campo))]
        if mid:
            for referencia in referencias:
                ids_por_referencia.setdefault(referencia, set()).add(mid)
        elif referencias:
            # Cópias da mesma parcial podem trazer referências adicionais.
            refs_parciais.setdefault(referencias[0], set()).update(referencias)
        if not no_recorte:
            # A cópia fora do recorte só identifica vínculos. Não traz uso ou duração.
            if quando is None and sem_data is not None:
                sem_data[0] += 1
            continue
        novo = _valores(uso, invalidas)
        # Sem nenhuma referência, não há como ligar a linha a outra resposta.
        chave = mid or (referencias[0] if referencias else ("linha", object()))
        extras = {}
        if chave in respostas:
            modelo_anterior, anterior, extras = respostas[chave]
            modelo = modelo or modelo_anterior
            novo = _maiores(novo, anterior)
        iteracoes = uso.get("iterations")
        for posicao, item in enumerate(iteracoes if isinstance(iteracoes, list) else []):
            if not isinstance(item, dict) or item.get("type") not in FORA_DO_TOPO:
                continue
            valores = _valores(item, invalidas)
            modelo_extra = _texto(item.get("model"))
            if posicao in extras:
                anterior_extra, numeros = extras[posicao]
                valores = _maiores(valores, numeros)
                if anterior_extra != "?":
                    modelo_extra = modelo_extra or anterior_extra
            extras[posicao] = (modelo_extra or "?", valores)
        respostas[chave] = (modelo or "?", novo, extras)
    if referencias_da_sessao is None:
        _conciliar_referencias({chave: (0, respostas) for chave in respostas}, ids_por_referencia, refs_parciais)
    duracao = ultimo - primeiro if primeiro is not None else 0
    return respostas, duracao


def somar(respostas, duracao):
    total = dict.fromkeys(CAMPOS, 0)
    modelos = Counter()
    conselheiros = []
    for modelo, valores, extras in respostas:
        for outro, numeros in [(modelo, valores)] + list(extras.values()):
            entrada, escrita, e5m, e1h, leitura, saida = numeros
            # Sem detalhe (ou com detalhe incompleto), o resto conta como 5 min.
            escrita = max(escrita, e5m + e1h)
            for campo, valor in zip(CAMPOS, (entrada, escrita, escrita - e1h, e1h, leitura, saida)):
                total[campo] += valor
        modelos[modelo] += 1
        # Só use o modelo principal depois de conciliar todas as cópias.
        conselheiros.extend(modelo if m == "?" else m for m, _ in extras.values())
    total["respostas"] = sum(modelos.values())
    nomes = [m for m, _ in modelos.most_common()]
    nomes += sorted(set(conselheiros) - set(nomes))
    total["modelo"] = "+".join(m.replace("claude-", "", 1) for m in nomes)
    total["peso"] = round(sum(total[c] * p for c, p in PESOS.items()), 2)
    total["duracao_s"] = int(round(duracao))
    return total


def arquivos_de_agentes(pasta_sessao):
    for raiz, _, nomes in os.walk(pasta_sessao):
        for nome in nomes:
            if nome.startswith("agent-") and nome.endswith(".jsonl"):
                yield os.path.join(raiz, nome)


def descricoes_em_disco(pasta_sessao, arquivos, quebradas):
    """Descrição de cada agente: agent-*.meta.json e, na falta, journal.jsonl do workflow."""
    achadas = {}
    for raiz, _, nomes in os.walk(pasta_sessao):
        if "journal.jsonl" in nomes:
            for obj in linhas_json(os.path.join(raiz, "journal.jsonl"), quebradas):
                if _texto(obj.get("agentId")) and _texto(obj.get("label")):
                    achadas[obj["agentId"]] = obj["label"]
    for caminho in arquivos:
        try:
            with open(caminho[:-len(".jsonl")] + ".meta.json", encoding="utf-8-sig") as arquivo:
                descricao = json.load(arquivo).get("description")
        except (OSError, ValueError, AttributeError):
            continue
        if _texto(descricao):
            achadas[os.path.basename(caminho)[len("agent-"):-len(".jsonl")]] = descricao
    return achadas


def _mesclar_respostas(anterior, nova):
    modelo, valores, extras = anterior
    novo_modelo, novos_valores, novos_extras = nova
    for posicao, (modelo_extra, valor_extra) in novos_extras.items():
        if posicao in extras:
            modelo_anterior, valor_anterior = extras[posicao]
            if modelo_anterior != "?":
                modelo_extra = modelo_anterior
            valor_extra = _maiores(valor_anterior, valor_extra)
        extras[posicao] = (modelo_extra, valor_extra)
    return (modelo if modelo != "?" else novo_modelo, _maiores(valores, novos_valores), extras)


def _agrupar_parciais(donos, refs_parciais):
    # Uma cópia tardia pode ligar duas parciais antes separadas por requestId e uuid.
    vizinhos = {}
    for chave, refs in refs_parciais.items():
        vizinhos.setdefault(chave, set()).update(refs)
        for ref in refs:
            vizinhos.setdefault(ref, set()).add(chave)

    # A primeira ocorrência continua dona do grupo, independentemente da busca.
    grupos = {}
    primeira = {}
    # Vínculos fora do recorte podem unir grupos, mas só uma linha nele pode ser dona.
    for chave in donos:
        if chave not in refs_parciais:
            continue
        if chave in primeira:
            destino = primeira[chave]
            _, anteriores = donos[destino]
            _, atuais = donos[chave]
            anteriores[destino] = _mesclar_respostas(anteriores[destino], atuais.pop(chave))
            continue
        grupo = grupos[chave] = set()
        pilha = [chave]
        while pilha:
            ref = pilha.pop()
            if ref not in grupo:
                grupo.add(ref)
                primeira[ref] = chave
                pilha.extend(vizinhos[ref])
    return grupos


def _conciliar_referencias(donos, ids_por_referencia, refs_parciais):
    # Só depois de ler todos os arquivos sabemos se as referências concordam.
    ambiguos = 0
    for referencia, grupo in _agrupar_parciais(donos, refs_parciais).items():
        ids = {mid for ref in grupo for mid in ids_por_referencia.get(ref, ())}
        if len(ids) > 1:
            ambiguos += 1
            continue
        if not ids:
            continue
        mid, = ids
        ordem_ref, parciais = donos[referencia]
        if mid not in donos:
            # O ID só apareceu fora do recorte. A primeira parcial incluída o representa.
            parciais[mid] = parciais.pop(referencia)
            donos[mid] = donos[referencia]
            continue
        ordem_id, finais = donos[mid]
        resposta = _mesclar_respostas(finais[mid], parciais.pop(referencia))
        # Outra referência (uuid ou requestId) pode completar a mesma resposta.
        if ordem_ref < ordem_id:
            del finais[mid]
            donos[mid] = donos[referencia]
            parciais[mid] = resposta
        else:
            finais[mid] = resposta
    return ambiguos


def analisar(caminho, desde=None):
    quebradas = [0]
    invalidas = [0]
    sem_data = [0]
    pasta_sessao = caminho[:-len(".jsonl")]
    do_coordenador = {}
    referencias = ({}, {})
    respostas_coord, duracao_coord = ler_transcript(
        caminho, desde, quebradas, do_coordenador, referencias_da_sessao=referencias,
        invalidas=invalidas, sem_data=sem_data)
    donos = {chave: (0, respostas_coord) for chave in respostas_coord}

    arquivos = sorted(arquivos_de_agentes(pasta_sessao))
    nomes = dict(do_coordenador)
    nomes.update(descricoes_em_disco(pasta_sessao, arquivos, quebradas))
    por_agente = []
    for ordem, arquivo in enumerate(arquivos, 1):
        agente = os.path.basename(arquivo)[len("agent-"):-len(".jsonl")]
        respostas, duracao = ler_transcript(
            arquivo, desde, quebradas, referencias_da_sessao=referencias,
            invalidas=invalidas, sem_data=sem_data)
        novas = {}
        for chave, resposta in respostas.items():
            # Cópias posteriores completam os valores no transcript que registrou a resposta primeiro.
            if chave in donos:
                _, dono = donos[chave]
                dono[chave] = _mesclar_respostas(dono[chave], resposta)
            else:
                novas[chave] = resposta
                donos[chave] = (ordem, novas)
        if novas:
            por_agente.append((agente, novas, duracao))

    ambiguos = _conciliar_referencias(donos, *referencias)
    coordenador = somar(respostas_coord.values(), duracao_coord)
    coordenador.update(frente="coordenador", id=None)
    frentes = []
    for agente, respostas, duracao in por_agente:
        if not respostas:
            continue
        linha = somar(respostas.values(), duracao)
        texto = " ".join(str(nomes.get(agente) or agente).split())
        linha.update(frente="".join(c for c in texto if c.isprintable()), id=agente)
        frentes.append(linha)
    frentes.sort(key=lambda f: (-f["peso"], f["id"]))

    total = {c: sum(l[c] for l in frentes + [coordenador])
             for c in CAMPOS + ("respostas", "peso")}
    total["peso"] = round(total["peso"], 2)
    parte = round(100.0 * coordenador["peso"] / total["peso"], 1) if total["peso"] else 0.0
    return {
        "sessao": os.path.basename(pasta_sessao),
        "frentes": frentes,
        "coordenador": coordenador,
        "total": total,
        "parte_coordenador_pct": parte,
        "linhas_quebradas": quebradas[0],
        "contagens_invalidas": invalidas[0],
        "linhas_sem_data_ignoradas": sem_data[0],
        "grupos_ambiguos": ambiguos,
        "linhas_sem_identificador": sum(isinstance(k, tuple) and k[0] == "linha" for k in donos),
        "formula": FORMULA,
    }


def milhar(valor):
    return "{:,}".format(int(round(valor))).replace(",", ".")


def tempo(segundos):
    if segundos is None:
        return ""
    horas, resto = divmod(int(segundos), 3600)
    minutos, segundos = divmod(resto, 60)
    if horas:
        return "%dh%02dm" % (horas, minutos)
    return "%dm%02ds" % (minutos, segundos) if minutos else "%ds" % segundos


def tabela(dados):
    cabecalho = ("frente", "modelo", "respostas", "entrada nova", "escrita cache",
                 "leitura cache", "saída", "peso", "duração")

    def celulas(linha, nome):
        # Sem os códigos que mandam no terminal: o nome vem do transcript.
        nome, modelo = (re.sub(r"[\x00-\x1f\x7f-\x9f]", "", t) for t in (nome, linha.get("modelo", "")))
        nome = nome if len(nome) <= 48 else nome[:45] + "..."
        return [nome, modelo, milhar(linha["respostas"]),
                milhar(linha["entrada"]), milhar(linha["escrita_cache"]),
                milhar(linha["leitura_cache"]), milhar(linha["saida"]),
                milhar(linha["peso"]), tempo(linha.get("duracao_s"))]

    corpo = [celulas(f, f["frente"]) for f in dados["frentes"]]
    corpo.append(celulas(dados["coordenador"], "coordenador"))
    fim = celulas(dados["total"], "total")
    larguras = [max(len(l[i]) for l in [list(cabecalho), fim] + corpo) for i in range(len(cabecalho))]

    def formatar(linha):
        partes = [c.ljust(w) if i < 2 else c.rjust(w) for i, (c, w) in enumerate(zip(linha, larguras))]
        return "  ".join(partes).rstrip()

    regua = "-" * len(formatar(list(cabecalho)))
    saida = [formatar(cabecalho), regua] + [formatar(l) for l in corpo] + [regua, formatar(fim), ""]
    saida.append("Coordenador: %s%% do peso total. Frentes: %d."
                 % (str(dados["parte_coordenador_pct"]).replace(".", ","), len(dados["frentes"])))
    saida.append("Fórmula: %s." % FORMULA)
    saida.append(AVISO)
    saida.append("Duração: da primeira à última linha do transcript, com as esperas.")
    ambiguos = dados["grupos_ambiguos"]
    if ambiguos:
        quantidade = "1 grupo de registros" if ambiguos == 1 else "%d grupos de registros" % ambiguos
        saida.append("A estimativa conta à parte %s com referências a mais de uma resposta. "
                     "O total pode contar o mesmo uso duas vezes ou deixar parte dele de fora." % quantidade)
    sem_id = dados["linhas_sem_identificador"]
    if sem_id:
        quantidade = "1 linha sem identificador" if sem_id == 1 else "%d linhas sem identificador" % sem_id
        saida.append("A estimativa conta separadamente %s. Cópias podem inflar o total." % quantidade)
    if dados["contagens_invalidas"]:
        saida.append("Contagens de tokens inválidas ignoradas: %d. O total pode estar incompleto."
                     % dados["contagens_invalidas"])
    if dados["linhas_sem_data_ignoradas"]:
        saida.append("Linhas de uso sem data válida ignoradas por --desde: %d. O total pode estar incompleto."
                     % dados["linhas_sem_data_ignoradas"])
    if dados["linhas_quebradas"]:
        saida.append("Linhas inválidas ignoradas: %d." % dados["linhas_quebradas"])
    return "\n".join(saida)


def data_local(texto):
    for formato in ("%Y-%m-%dT%H:%M", "%Y-%m-%dT%H:%M:%S"):
        try:
            return datetime.strptime(texto, formato).timestamp()
        except (ValueError, OverflowError, OSError):
            pass
    raise argparse.ArgumentTypeError("use o formato AAAA-MM-DDTHH:MM (hora local)")


def main(argv=None):
    for fluxo in (sys.stdin, sys.stdout, sys.stderr):
        if hasattr(fluxo, "reconfigure"):
            fluxo.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(
        description="Quanto cada frente e o coordenador gastaram numa sessão do Claude Code.",
        epilog=FORMULA + ". " + AVISO)
    parser.add_argument("--sessao", help="ID da sessão ou caminho do .jsonl "
                        "(padrão: CLAUDE_CODE_SESSION_ID ou a mais recente do projeto atual)")
    parser.add_argument("--desde", type=data_local, metavar="AAAA-MM-DDTHH:MM",
                        help="conta só o que aconteceu a partir deste momento (hora local)")
    parser.add_argument("--json", action="store_true", help="saída em JSON")
    args = parser.parse_args(argv)
    try:
        dados = analisar(achar_sessao(args.sessao), args.desde)
    except SemTranscript as erro:
        print(erro, file=sys.stderr)
        return 1
    except OSError as erro:
        print("Não consegui ler o transcript: %s" % erro, file=sys.stderr)
        return 1
    print(json.dumps(dados, ensure_ascii=False, indent=2) if args.json else tabela(dados))
    return 0


if __name__ == "__main__":
    sys.exit(main())
