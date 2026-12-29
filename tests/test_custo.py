import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime, timezone
from unittest import mock

SCRIPT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts", "custo.py")


def quando(minuto):
    return "2030-01-15T12:%02d:00.000Z" % minuto


def resposta(mid, minuto=0, modelo="claude-opus-x", entrada=10, e5m=0, e1h=0,
             leitura=0, saida=1, detalhe=True):
    uso = {"input_tokens": entrada, "cache_creation_input_tokens": e5m + e1h,
           "cache_read_input_tokens": leitura, "output_tokens": saida}
    if detalhe:
        uso["cache_creation"] = {"ephemeral_5m_input_tokens": e5m,
                                 "ephemeral_1h_input_tokens": e1h}
    return {"type": "assistant", "timestamp": quando(minuto),
            "message": {"id": mid, "model": modelo, "usage": uso}}


def gravar(caminho, linhas):
    os.makedirs(os.path.dirname(caminho), exist_ok=True)
    with open(caminho, "w", encoding="utf-8") as arquivo:
        for linha in linhas:
            arquivo.write((linha if isinstance(linha, str) else json.dumps(linha)) + "\n")


class CustoTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="custo teste ação ")
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.config = os.path.join(self.tmp, "config")
        self.cwd = os.path.join(self.tmp, "meu projeto é")
        os.makedirs(self.cwd)

    def projeto(self, pasta="proj"):
        return os.path.join(self.config, "projects", pasta)

    def rodar(self, *args, sessao_env=None):
        env = dict(os.environ, CLAUDE_CONFIG_DIR=self.config, PYTHONIOENCODING="cp1252")
        env.pop("CLAUDE_CODE_SESSION_ID", None)
        if sessao_env:
            env["CLAUDE_CODE_SESSION_ID"] = sessao_env
        return subprocess.run([sys.executable, SCRIPT] + list(args), cwd=self.cwd, env=env,
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE, encoding="utf-8")

    def dados(self, *args, **kw):
        r = self.rodar("--json", *args, **kw)
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout)

    def test_nome_do_modelo_nao_manda_no_terminal(self):
        gravar(os.path.join(self.projeto(), "s1.jsonl"), [resposta("a", modelo="claude-\x1b[31mx")])
        r = self.rodar("--sessao", os.path.join(self.projeto(), "s1.jsonl"))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("[31mx", r.stdout)
        self.assertNotIn("\x1b", r.stdout)

    def test_id_invalido_preserva_parciais_e_nao_confunde_booleano_com_numero(self):
        for campo in ("id", "requestId", "uuid"):
            with self.subTest(campo=campo):
                linhas = []
                for valor in (1, True, 1.0, "1", 1):
                    linha = resposta(None)
                    (linha["message"] if campo == "id" else linha)[campo] = valor
                    linhas.append(linha)
                gravar(os.path.join(self.projeto(), "s1.jsonl"), linhas)
                d = self.dados("--sessao", "s1")
                self.assertEqual(d["total"]["respostas"], 4)
                self.assertEqual(d["linhas_sem_identificador"], 2)

    def test_id_invalido_recupera_uuid_sem_perder_uso(self):
        parcial = dict(resposta(["x"], entrada=17), requestId={"x": 1}, uuid="u")
        final = dict(resposta("ok", saida=4), uuid="u")
        gravar(os.path.join(self.projeto(), "s1.jsonl"), [parcial, final, resposta({"x": 1})])
        d = self.dados("--sessao", "s1")
        self.assertEqual(d["total"]["respostas"], 2)
        self.assertEqual(d["total"]["entrada"], 27)
        self.assertEqual(d["total"]["saida"], 5)
        self.assertEqual(d["linhas_sem_identificador"], 1)

    def test_metadados_invalidos_nao_apagam_modelos_anteriores(self):
        inicial = resposta("m", modelo="claude-principal")
        final = resposta("m", modelo={"x": 1}, saida=4)
        for linha, modelo in ((inicial, "claude-extra"), (final, [1])):
            linha["message"]["usage"]["iterations"] = [
                {"type": "advisor_message", "model": modelo, "output_tokens": 3}]
        gravar(os.path.join(self.projeto(), "s1.jsonl"), [inicial, final])
        d = self.dados("--sessao", "s1")
        self.assertEqual(d["coordenador"]["modelo"], "principal+extra")
        self.assertEqual(d["total"]["saida"], 7)

    def test_metadados_invalidos_conservam_conselheiro_ao_conciliar(self):
        for tardio in (True, False):
            with self.subTest(tardio=tardio):
                base = os.path.join(self.projeto(), "s1")
                parcial = dict(resposta(None if tardio else "m", modelo="claude-principal"), requestId="r")
                final = dict(resposta("m", modelo="claude-principal", saida=4), requestId="r")
                for linha, modelo in ((parcial, "claude-extra"), (final, [1])):
                    linha["message"]["usage"]["iterations"] = [
                        {"type": "advisor_message", "model": modelo, "output_tokens": 3}]
                if tardio:
                    gravar(base + ".jsonl", [parcial, final])
                else:
                    gravar(base + ".jsonl", [final])
                    gravar(os.path.join(base, "agent-a.jsonl"), [parcial])
                d = self.dados("--sessao", "s1")
                self.assertEqual(d["coordenador"]["modelo"], "principal+extra")
                self.assertEqual(d["total"]["saida"], 7)
                self.assertEqual(d["total"]["respostas"], 1)

    def test_metadados_invalidos_nao_interrompem_relatorio(self):
        base = os.path.join(self.projeto(), "s1")
        linha = resposta("m", modelo=["x"])
        linha["message"]["usage"]["iterations"] = [
            {"type": "advisor_message", "model": {"x": 1}, "output_tokens": 8}]
        gravar(base + ".jsonl", [
            {"toolUseResult": {"agentId": [1], "description": "ignorar"}},
            {"toolUseResult": {"agentId": "a", "description": "correta"}}, linha])
        gravar(os.path.join(base, "journal.jsonl"), [
            {"agentId": {"a": 1}, "label": "ignorar"}, {"agentId": "a", "label": [1]}])
        gravar(os.path.join(base, "agent-a.jsonl"), [resposta("a")])
        gravar(os.path.join(base, "agent-a.meta.json"), [{"description": {"a": 1}}])
        d = self.dados("--sessao", "s1")
        self.assertEqual(d["total"]["saida"], 10)
        self.assertEqual(d["coordenador"]["modelo"], "?")
        self.assertEqual(d["frentes"][0]["frente"], "correta")

    def test_id_tardio_na_mesma_requisicao(self):
        parcial = dict(resposta(None, saida=3, entrada=10), requestId="r1", uuid="u1")
        final = dict(resposta("m1", saida=7, entrada=8), requestId="r1", uuid="u1")
        for linhas in ([parcial, final], [final, parcial]):
            with self.subTest(primeiro=linhas[0]["message"]["id"]):
                gravar(os.path.join(self.projeto(), "s1.jsonl"), linhas)
                total = self.dados("--sessao", "s1")["total"]
                self.assertEqual(total["respostas"], 1)
                self.assertEqual(total["entrada"], 10)
                self.assertEqual(total["saida"], 7)
                self.assertEqual(total["peso"], 45)

    def test_id_tardio_entre_arquivos(self):
        base = os.path.join(self.projeto(), "s1")
        parcial = dict(resposta(None, entrada=10, saida=3), requestId="r1")
        final = dict(resposta("m1", entrada=8, saida=7), requestId="r1")
        for coord, agente in [(parcial, final), (final, parcial)]:
            with self.subTest(primeiro=coord["message"]["id"]):
                gravar(base + ".jsonl", [coord])
                gravar(os.path.join(base, "subagents", "agent-a.jsonl"), [agente])
                d = self.dados("--sessao", "s1")
                self.assertEqual(d["total"]["respostas"], 1)
                self.assertEqual(d["coordenador"]["peso"], 45)
                self.assertEqual(d["frentes"], [])

    def test_referencias_entre_frentes(self):
        base = os.path.join(self.projeto(), "s1")
        gravar(base + ".jsonl", [])
        sub = os.path.join(base, "subagents")
        gravar(os.path.join(sub, "agent-a.jsonl"), [dict(resposta(None, entrada=10), uuid="u")])
        gravar(os.path.join(sub, "agent-b.jsonl"), [dict(resposta(None, entrada=8, saida=7), requestId="r")])
        gravar(os.path.join(sub, "agent-c.jsonl"), [dict(resposta("m", entrada=9), requestId="r", uuid="u")])
        d = self.dados("--sessao", "s1")
        self.assertEqual([f["id"] for f in d["frentes"]], ["a"])
        self.assertEqual(d["frentes"][0]["peso"], 45)
        self.assertEqual(d["total"]["respostas"], 1)

    def test_parciais_ligadas_por_uuid(self):
        a = dict(resposta(None, entrada=12, saida=3), uuid="u")
        b = dict(resposta(None, saida=5), requestId="r", uuid="u")
        c = dict(resposta("m", saida=7), requestId="r")
        d = dict(resposta("n", saida=11), uuid="u")
        for linhas, esperado in [([a, b], (1, 12, 5)), ([a, b, c], (1, 12, 7)),
                                 ([a, b, c, d], (3, 32, 23))]:
            for ordem in (linhas, linhas[::-1]):
                with self.subTest(linhas=len(linhas), inversa=ordem is not linhas):
                    gravar(os.path.join(self.projeto(), "s1.jsonl"), ordem)
                    total = self.dados("--sessao", "s1")["total"]
                    self.assertEqual((total["respostas"], total["entrada"], total["saida"]), esperado)

    def test_parciais_ligadas_por_copia_tardia(self):
        base = os.path.join(self.projeto(), "s1")
        sub = os.path.join(base, "subagents")
        gravar(base + ".jsonl", [dict(resposta(None, entrada=12), uuid="u")])
        gravar(os.path.join(sub, "agent-a.jsonl"), [dict(resposta(None, saida=7), requestId="r")])
        gravar(os.path.join(sub, "agent-b.jsonl"), [dict(resposta(None), requestId="r", uuid="u")])
        dados = self.dados("--sessao", "s1")
        self.assertEqual(dados["frentes"], [])
        self.assertEqual(dados["coordenador"]["peso"], 47)

    def test_linhas_sem_identificador_nao_se_fundem_entre_agentes(self):
        base = os.path.join(self.projeto(), "s1")
        sub = os.path.join(base, "subagents")
        gravar(base + ".jsonl", [resposta(None, saida=1), resposta(None, entrada=12, saida=3)])
        gravar(os.path.join(sub, "agent-a.jsonl"), [
            resposta(None, entrada=7, saida=4), resposta("m", entrada=2, saida=5)])
        gravar(os.path.join(sub, "agent-b.jsonl"), [resposta("m", entrada=8, saida=2)])
        dados = self.dados("--sessao", "s1")
        total = dados["total"]
        self.assertEqual((total["respostas"], total["entrada"], total["saida"]), (4, 37, 13))
        self.assertEqual(dados["coordenador"]["peso"], 42)
        self.assertEqual([(f["id"], f["peso"]) for f in dados["frentes"]], [("a", 60)])
        self.assertEqual(dados["linhas_sem_identificador"], 3)
        texto = self.rodar("--sessao", "s1")
        self.assertEqual(texto.returncode, 0, texto.stderr)
        self.assertIn("3 linhas sem identificador", texto.stdout)

    def test_aviso_de_parciais_ambiguas(self):
        caminho = os.path.join(self.projeto(), "s1.jsonl")

        def grupo(i):
            return [dict(resposta(None, saida=3), uuid="u" + i),
                    dict(resposta(None, saida=5), requestId="r" + i),
                    dict(resposta(None, saida=4), uuid="u" + i, requestId="r" + i),
                    dict(resposta("a" + i, saida=8), uuid="u" + i),
                    dict(resposta("b" + i, saida=10), requestId="r" + i)]

        a = grupo("1")
        for linhas, valor, quantidade in [
                (a, 23, 1), (a[:2] + a[3:], 18, 0), (a[:-1], 8, 0),
                (a + a[3:], 23, 1), (a + grupo("2"), 46, 2), (a[:3], 5, 0)]:
            with self.subTest(valor=valor, quantidade=quantidade):
                gravar(caminho, linhas)
                dados = self.dados("--sessao", "s1")
                self.assertEqual(dados["total"]["saida"], valor)
                self.assertEqual(dados["grupos_ambiguos"], quantidade)
                texto = self.rodar("--sessao", "s1")
                self.assertEqual(texto.returncode, 0, texto.stderr)
                self.assertEqual("mais de uma resposta" in texto.stdout, quantidade > 0)
                self.assertEqual("deixar parte dele de fora" in texto.stdout, quantidade > 0)
                if quantidade:
                    aviso = "1 grupo de registros" if quantidade == 1 else "2 grupos de registros"
                    self.assertIn(aviso, texto.stdout)

    def test_ambiguidade_em_outro_arquivo(self):
        base = os.path.join(self.projeto(), "s1")
        gravar(base + ".jsonl", [dict(resposta(mid, saida=n), requestId="r1")
                                 for mid, n in [(None, 3), ("m1", 7)]])
        gravar(os.path.join(base, "subagents", "agent-a.jsonl"), [dict(resposta("m2", saida=4), requestId="r1")])
        d = self.dados("--sessao", "s1")
        self.assertEqual(d["total"]["respostas"], 3)
        self.assertEqual(d["total"]["saida"], 14)

    def test_parcial_com_referencias_contraditorias(self):
        base = os.path.join(self.projeto(), "s1")
        sub = os.path.join(base, "subagents")
        gravar(base + ".jsonl", [dict(resposta(None, entrada=8, saida=3), requestId="r", uuid="u")])
        gravar(os.path.join(sub, "agent-a.jsonl"), [dict(resposta("m1", entrada=9, saida=7), requestId="r")])
        gravar(os.path.join(sub, "agent-b.jsonl"), [dict(resposta("m2", entrada=6, saida=5), uuid="u")])
        total = self.dados("--sessao", "s1")["total"]
        self.assertEqual((total["respostas"], total["entrada"], total["saida"]), (3, 23, 15))

    def test_so_uuid_liga_a_parcial(self):
        base = os.path.join(self.projeto(), "s1")
        gravar(base + ".jsonl", [dict(resposta(None, entrada=10, saida=3), requestId="r", uuid="u")])
        gravar(os.path.join(base, "subagents", "agent-a.jsonl"), [dict(resposta("m", entrada=8, saida=7), uuid="u")])
        d = self.dados("--sessao", "s1")
        self.assertEqual(d["frentes"], [])
        self.assertEqual(d["total"]["respostas"], 1)
        self.assertEqual(d["coordenador"]["peso"], 45)

    def test_uuid_inicial_sem_request_id(self):
        linhas = [dict(resposta(None, entrada=12), uuid="u1"),
                  dict(resposta("m1", saida=4), requestId="r1", uuid="u1")]
        gravar(os.path.join(self.projeto(), "s1.jsonl"), linhas)
        total = self.dados("--sessao", "s1")["total"]
        self.assertEqual(total["respostas"], 1)
        self.assertEqual(total["entrada"], 12)
        self.assertEqual(total["saida"], 4)

    def test_referencia_invalida_nao_descarta_id(self):
        linhas = [dict(resposta("m1"), requestId=["invalido"], uuid={"id": 4})]
        gravar(os.path.join(self.projeto(), "s1.jsonl"), linhas)
        self.assertEqual(self.dados("--sessao", "s1")["total"]["respostas"], 1)

    def test_ids_distintos_nao_sao_unidos_por_requisicao_ambigua(self):
        linhas = [dict(resposta(mid, saida=n), requestId="r1")
                  for mid, n in [(None, 3), ("m1", 7), ("m2", 4)]]
        gravar(os.path.join(self.projeto(), "s1.jsonl"), linhas)
        total = self.dados("--sessao", "s1")["total"]
        self.assertEqual(total["respostas"], 3)
        self.assertEqual(total["saida"], 14)

    def test_id_de_mensagem_nao_colide_com_request_id_de_outra(self):
        linhas = [resposta("r1", saida=2), dict(resposta(None, saida=3), requestId="r1")]
        gravar(os.path.join(self.projeto(), "s1.jsonl"), linhas)
        total = self.dados("--sessao", "s1")["total"]
        self.assertEqual(total["respostas"], 2)
        self.assertEqual(total["saida"], 5)

    def test_contagens_invalidas_nao_contaminam_json_ou_tabela(self):
        for valor in ("true", "-2", "1.25", "1e309", "NaN", "9" * 401, str(2**53)):
            with self.subTest(valor=valor[:12]):
                linha = json.dumps(resposta("m", entrada="trocar", saida=2))
                gravar(os.path.join(self.projeto(), "s1.jsonl"), [linha.replace('"trocar"', valor)])
                d = self.dados("--sessao", "s1")
                self.assertEqual(d["total"]["peso"], 10)
                self.assertEqual(d["contagens_invalidas"], 1)
                self.assertEqual(d["linhas_quebradas"], 0)
                tabela = self.rodar("--sessao", "s1")
                self.assertEqual(tabela.returncode, 0, tabela.stderr)
                self.assertIn("Contagens de tokens inválidas ignoradas: 1", tabela.stdout)

    def test_contagens_preservam_maximos_e_campos_validos(self):
        base = os.path.join(self.projeto(), "s1")
        gravar(base + ".jsonl", [resposta("m", entrada=12.0, saida=2)])
        linha = resposta("m", entrada=False, saida=4)
        uso = linha["message"]["usage"]
        uso["cache_creation"]["ephemeral_1h_input_tokens"] = -1
        uso["iterations"] = [{"type": "advisor_message", "input_tokens": 1.5, "output_tokens": 3}]
        gravar(os.path.join(base, "agent-a.jsonl"), [linha])
        d = self.dados("--sessao", "s1")
        self.assertEqual(d["total"]["respostas"], 1)
        self.assertEqual(d["total"]["entrada"], 12)
        self.assertEqual(d["total"]["saida"], 7)
        self.assertEqual(d["total"]["peso"], 47)
        self.assertEqual(d["contagens_invalidas"], 3)

    def test_contagens_opcionais_ausentes_nao_geram_aviso(self):
        gravar(os.path.join(self.projeto(), "s1.jsonl"), [resposta("m", entrada=2**53 - 1, detalhe=False)])
        d = self.dados("--sessao", "s1")
        self.assertEqual(d["total"]["entrada"], 2**53 - 1)
        self.assertEqual(d["contagens_invalidas"], 0)
        self.assertNotIn("Contagens de tokens inválidas", self.rodar("--sessao", "s1").stdout)

    def test_usage_repetido_conta_uma_vez_com_o_maior_valor(self):
        gravar(os.path.join(self.projeto(), "s1.jsonl"), [
            resposta("m1", saida=3, entrada=10),
            resposta("m1", saida=50, entrada=10),
            resposta("m1", saida=7, entrada=2),
        ])
        d = self.dados("--sessao", "s1")
        self.assertEqual(d["total"]["respostas"], 1)
        self.assertEqual(d["total"]["entrada"], 10)
        self.assertEqual(d["total"]["saida"], 50)

    def test_uso_copiado_nas_frentes_completa_o_coordenador(self):
        def com_extras(entrada, saida, entrada_extra, saida_extra, compactacao=None):
            linha = resposta("m1", entrada=entrada, saida=saida, modelo="claude-sonnet-x")
            iteracoes = [
                {"type": "advisor_message", "model": "claude-opus-x",
                 "input_tokens": entrada_extra, "output_tokens": saida_extra},
                {"type": "message", "input_tokens": entrada, "output_tokens": saida},
            ]
            if compactacao is not None:
                iteracoes.append({"type": "compaction", "model": "claude-haiku-x",
                                  "input_tokens": compactacao[0], "output_tokens": compactacao[1]})
            linha["message"]["usage"]["iterations"] = iteracoes
            return linha

        base = os.path.join(self.projeto(), "s1")
        sub = os.path.join(base, "subagents")
        gravar(base + ".jsonl", [com_extras(10, 3, 12, 2)])
        gravar(os.path.join(sub, "agent-a.jsonl"), [com_extras(2, 50, 4, 8, (3, 4))])
        gravar(os.path.join(sub, "agent-b.jsonl"), [com_extras(20, 9, 18, 1, (1, 6))])
        d = self.dados("--sessao", "s1")
        self.assertEqual(d["frentes"], [])
        self.assertEqual(d["coordenador"]["respostas"], 1)
        self.assertEqual(d["coordenador"]["entrada"], 41)
        self.assertEqual(d["coordenador"]["saida"], 64)
        self.assertEqual(d["coordenador"]["modelo"], "sonnet-x+haiku-x+opus-x")
        self.assertEqual(d["total"]["peso"], 361)
        self.assertEqual(d["parte_coordenador_pct"], 100.0)

    def test_uso_copiado_entre_frentes_muda_o_peso_da_primeira(self):
        base = os.path.join(self.projeto(), "s1")
        sub = os.path.join(base, "subagents")
        gravar(base + ".jsonl", [resposta("coord")])
        gravar(os.path.join(sub, "agent-a.jsonl"), [resposta("m1", entrada=6, saida=2)])
        gravar(os.path.join(sub, "agent-b.jsonl"), [
            resposta("m1", entrada=10, saida=7), resposta("m2", saida=10),
        ])
        outra = resposta("m1", entrada=8, saida=40)
        outra["message"]["usage"]["iterations"] = [
            {"type": "advisor_message", "model": "claude-sonnet-x",
             "input_tokens": 2, "output_tokens": 3},
        ]
        gravar(os.path.join(sub, "agent-c.jsonl"), [outra])
        d = self.dados("--sessao", "s1")
        self.assertEqual([f["id"] for f in d["frentes"]], ["a", "b"])
        primeira = d["frentes"][0]
        self.assertEqual((primeira["respostas"], primeira["entrada"], primeira["saida"],
                          primeira["modelo"], primeira["peso"]), (1, 12, 43, "opus-x+sonnet-x", 227))
        self.assertEqual(d["total"]["respostas"], 3)
        for campo, total in d["total"].items():
            self.assertEqual(total, sum(l[campo] for l in d["frentes"] + [d["coordenador"]]))
        self.assertEqual(d["parte_coordenador_pct"], 5.0)

    def test_peso_de_cada_tipo_e_sem_detalhe_de_cache(self):
        sem_detalhe = resposta("m2", entrada=0, saida=0, e5m=400, detalhe=False)
        gravar(os.path.join(self.projeto(), "s1.jsonl"), [
            resposta("m1", entrada=100, e5m=400, e1h=100, leitura=1000, saida=10),
            sem_detalhe,
        ])
        d = self.dados("--sessao", "s1")
        self.assertEqual(d["total"]["escrita_cache"], 900)
        self.assertEqual(d["total"]["peso"], 100 + 500 + 200 + 100 + 50 + 500)

    def test_descricao_exportada_com_bom(self):
        base = os.path.join(self.projeto(), "s1")
        gravar(base + ".jsonl", [resposta("c1")])
        sub = os.path.join(base, "subagents")
        gravar(os.path.join(sub, "agent-aaa.jsonl"), [resposta("a1")])
        gravar(os.path.join(sub, "journal.jsonl"), [{"agentId": "aaa", "label": "antiga"}])
        gravar(os.path.join(sub, "agent-aaa.meta.json"), ['\ufeff{"description": "revisão"}'])
        d = self.dados("--sessao", "s1")
        self.assertEqual(d["frentes"][0]["frente"], "revisão")
        self.assertEqual(d["total"]["respostas"], 2)

    def test_frentes_diretas_e_de_workflow_com_nomes(self):
        base = os.path.join(self.projeto(), "s1")
        gravar(base + ".jsonl", [
            resposta("c1", saida=1),
            {"type": "user", "toolUseResult": {"agentId": "antigo", "description": "frente antiga"}},
        ])
        sub = os.path.join(base, "subagents")
        wf = os.path.join(sub, "workflows", "wf_1")
        gravar(os.path.join(sub, "agent-aaa.jsonl"),
               [resposta("a1", 1, "claude-sonnet-x", saida=100), resposta("a2", 3, "claude-sonnet-x"),
                resposta("c1", 1)])  # copiada do coordenador: não soma de novo
        gravar(os.path.join(sub, "agent-aaa.meta.json"), [{"description": "revisão é ação"}])
        gravar(os.path.join(wf, "agent-bbb.jsonl"), [resposta("b1", saida=10)])
        gravar(os.path.join(wf, "journal.jsonl"),
               [{"type": "started", "agentId": "bbb", "label": "rótulo do workflow"}])
        gravar(os.path.join(wf, "agent-antigo.jsonl"), [resposta("v1", saida=5)])
        gravar(os.path.join(wf, "agent-semnome.jsonl"), [resposta("s1", saida=0)])
        d = self.dados("--sessao", "s1")
        self.assertEqual([f["frente"] for f in d["frentes"]],
                         ["revisão é ação", "rótulo do workflow", "frente antiga", "semnome"])
        self.assertEqual(d["frentes"][0]["respostas"], 2)
        self.assertEqual(d["frentes"][0]["duracao_s"], 120)
        self.assertEqual(d["frentes"][0]["modelo"], "sonnet-x")
        self.assertEqual(d["total"]["respostas"], 6)
        soma = sum(f["peso"] for f in d["frentes"]) + d["coordenador"]["peso"]
        self.assertAlmostEqual(d["total"]["peso"], soma)
        self.assertEqual(d["parte_coordenador_pct"],
                         round(100.0 * d["coordenador"]["peso"] / soma, 1))
        texto = self.rodar("--sessao", "s1")
        self.assertEqual(texto.returncode, 0, texto.stderr)
        self.assertIn("revisão é ação", texto.stdout)
        linhas = texto.stdout.splitlines()
        ultima = [i for i, l in enumerate(linhas) if l.startswith("coordenador ")][0]
        self.assertTrue(linhas[ultima + 2].startswith("total"))
        self.assertIn("não é preço em dinheiro", texto.stdout)

    def test_bom_inicial_nao_descarta_primeira_resposta(self):
        caminho = os.path.join(self.tmp, "exportado.jsonl")
        gravar(caminho, ["\ufeff" + json.dumps(resposta("m1")), resposta("m2"),
                         "\ufeff" + json.dumps(resposta("m3"))])
        d = self.dados("--sessao", caminho)
        self.assertEqual(d["total"]["respostas"], 2)
        self.assertEqual(d["linhas_quebradas"], 1)

    def test_linha_quebrada_e_ignorada(self):
        gravar(os.path.join(self.projeto(), "s1.jsonl"),
               [resposta("m1"), '{"type":"assistant","message":{', "[1, 2]", resposta("m2")])
        d = self.dados("--sessao", "s1")
        self.assertEqual(d["total"]["respostas"], 2)
        self.assertEqual(d["linhas_quebradas"], 1)

    def test_sessao_sem_frentes_por_caminho(self):
        caminho = os.path.join(self.tmp, "pasta com espaço", "s9.jsonl")
        gravar(caminho, [resposta("m1")])
        d = self.dados("--sessao", caminho)
        self.assertEqual(d["frentes"], [])
        self.assertEqual(d["parte_coordenador_pct"], 100.0)

    def test_til_no_caminho_da_sessao(self):
        gravar(os.path.join(self.tmp, "sessões", "s9.jsonl"), [resposta("m1")])
        with mock.patch.dict(os.environ, HOME=self.tmp, USERPROFILE=self.tmp):
            self.assertEqual(self.dados("--sessao", "~/sessões/s9.jsonl")["sessao"], "s9")

    def test_data_local_antiga_nao_interrompe_o_relatorio(self):
        antigo = dict(resposta("antigo"), timestamp="1900-01-01T00:00:00")
        gravar(os.path.join(self.projeto(), "s1.jsonl"), [antigo, resposta("atual")])
        self.assertEqual(self.dados("--sessao", "s1")["total"]["respostas"], 2)
        filtrado = self.dados("--sessao", "s1", "--desde", "2020-01-01T00:00")
        self.assertEqual(filtrado["total"]["respostas"], 1)

    def test_instante_fora_da_faixa_do_sistema(self):
        sys.path.insert(0, os.path.dirname(SCRIPT))
        self.addCleanup(sys.path.remove, os.path.dirname(SCRIPT))
        import custo
        for erro in (OSError, OverflowError):
            with self.subTest(erro=erro), mock.patch.object(custo, "datetime") as relogio:
                relogio.fromisoformat.return_value.timestamp.side_effect = erro
                self.assertIsNone(custo.instante("1900-01-01T00:00:00"))
        self.assertEqual(custo.instante("1970-01-01T00:00:00Z"), 0)

    def test_desde_avisa_sobre_linhas_de_uso_sem_data_valida(self):
        base = os.path.join(self.projeto(), "s1")
        sem_data = resposta("a")
        del sem_data["timestamp"]
        gravar(base + ".jsonl", [
            sem_data, dict(resposta("a"), timestamp=None), resposta("velha", 9),
            dict(resposta("limite"), timestamp="2030-01-15T09:10:00-03:00"),
            dict(resposta("s", modelo="<synthetic>"), timestamp=None),
            {"type": "system"}, {"type": "assistant", "message": {}},
        ])
        gravar(os.path.join(base, "subagents", "agent-b.jsonl"), [
            dict(resposta("b"), timestamp="ontem"), resposta("nova", 11),
        ])
        corte = datetime(2030, 1, 15, 12, 10, tzinfo=timezone.utc).astimezone()
        args = ("--sessao", "s1", "--desde", corte.strftime("%Y-%m-%dT%H:%M"))
        d = self.dados(*args)
        self.assertEqual(d["total"]["respostas"], 2)
        self.assertEqual(d["linhas_sem_data_ignoradas"], 3)
        self.assertEqual(d["linhas_quebradas"], 0)
        aviso = "Linhas de uso sem data válida ignoradas por --desde"
        self.assertIn(aviso + ": 3.", self.rodar(*args).stdout)
        completo = self.dados("--sessao", "s1")
        self.assertEqual(completo["total"]["respostas"], 5)
        self.assertEqual(completo["linhas_sem_data_ignoradas"], 0)
        self.assertNotIn(aviso, self.rodar("--sessao", "s1").stdout)

    def test_desde_usa_so_vinculos_de_copias_sem_data(self):
        base = os.path.join(self.projeto(), "s1")
        parcial = dict(resposta(None, saida=5), requestId="r")
        final = resposta("m", saida=100)
        outra = dict(resposta(None, saida=10), uuid="u")
        ponte = dict(resposta("m", modelo="ignorado", entrada=999, saida=999),
                     timestamp=None, requestId="r")
        por_uuid = dict(resposta("m", saida=888), timestamp="ontem", uuid="u")
        sem_id = dict(resposta(None, saida=777), timestamp=None, requestId="r", uuid="u")
        for antes, depois, saida, ignoradas in [
                ([parcial], [final, ponte], 100, 1),
                ([ponte, final], [parcial], 100, 1),
                ([parcial, ponte], [outra, por_uuid], 10, 2),
                ([sem_id, outra], [parcial], 10, 1)]:
            with self.subTest(antes=antes, depois=depois):
                gravar(base + ".jsonl", antes)
                gravar(os.path.join(base, "subagents", "agent-a.jsonl"), depois)
                d = self.dados("--sessao", "s1", "--desde", "2030-01-01T00:00")
                self.assertEqual(d["linhas_sem_data_ignoradas"], ignoradas)
                self.assertEqual(d["total"]["respostas"], 1)
                self.assertEqual(d["total"]["saida"], saida)
                self.assertEqual(d["total"]["entrada"], 10)
                self.assertEqual(d["frentes"], [])
                self.assertEqual(d["coordenador"]["modelo"], "opus-x")

    def test_desde_mantem_ambiguidade_sem_criar_resposta_sem_data(self):
        gravar(os.path.join(self.projeto(), "s1.jsonl"), [
            dict(resposta(None, saida=3), requestId="r"),
            dict(resposta("m", saida=7), requestId="r"),
            dict(resposta("n", saida=99), requestId="r", timestamp=None),
        ])
        d = self.dados("--sessao", "s1", "--desde", "2030-01-01T00:00")
        self.assertEqual(d["grupos_ambiguos"], 1)
        self.assertEqual(d["total"]["respostas"], 2)
        self.assertEqual(d["total"]["saida"], 10)
        self.assertEqual(d["linhas_sem_data_ignoradas"], 1)

    def test_desde_usa_apenas_os_vinculos_anteriores_ao_corte(self):
        base = os.path.join(self.projeto(), "s1")
        corte = datetime(2030, 1, 15, 12, 10, tzinfo=timezone.utc).astimezone()
        parcial = dict(resposta(None, 10, saida=5), requestId="r")
        final = resposta("m", 11, saida=100)
        por_uuid = dict(resposta(None, 11, saida=12), uuid="u")
        anterior = resposta("m", 1, modelo="ignorado", entrada=-1, saida=999)
        ponte = dict(anterior, requestId="r")
        outra = dict(resposta(None, 1, saida=888), requestId="r", uuid="u")
        for locais, remotas, saida, duracao in [
                ([parcial, final, ponte], [], 100, 60),
                ([ponte, final], [parcial], 100, 0),
                ([parcial], [final, ponte], 100, 0),
                ([parcial, outra], [por_uuid], 12, 0),
                ([parcial, ponte], [por_uuid, dict(anterior, uuid="u")], 12, 0)]:
            with self.subTest(locais=locais, remotas=remotas):
                gravar(base + ".jsonl", locais)
                gravar(os.path.join(base, "subagents", "agent-a.jsonl"), remotas)
                d = self.dados("--sessao", "s1", "--desde", corte.strftime("%Y-%m-%dT%H:%M"))
                self.assertEqual(d["total"]["respostas"], 1)
                self.assertEqual(d["total"]["saida"], saida)
                self.assertEqual(d["total"]["entrada"], 10)
                self.assertEqual(d["coordenador"]["modelo"], "opus-x")
                self.assertEqual(d["coordenador"]["duracao_s"], duracao)
                self.assertEqual(d["frentes"], [])
                self.assertEqual(d["linhas_sem_data_ignoradas"], 0)
                self.assertEqual(d["contagens_invalidas"], 0)

    def test_desde_referencia_reutilizada_antes_do_corte_continua_ambigua(self):
        corte = datetime(2030, 1, 15, 12, 10, tzinfo=timezone.utc).astimezone()
        gravar(os.path.join(self.projeto(), "s1.jsonl"), [
            dict(resposta("n", 1, saida=999), requestId="r"),
            dict(resposta(None, 10, saida=3), requestId="r"),
            dict(resposta("m", 11, saida=7), requestId="r"),
        ])
        d = self.dados("--sessao", "s1", "--desde", corte.strftime("%Y-%m-%dT%H:%M"))
        self.assertEqual(d["grupos_ambiguos"], 1)
        self.assertEqual(d["total"]["respostas"], 2)
        self.assertEqual(d["total"]["saida"], 10)
        self.assertEqual(d["coordenador"]["duracao_s"], 60)
        self.assertEqual(d["linhas_sem_data_ignoradas"], 0)

    def test_desde_avisa_quando_uma_ponte_antiga_pode_reduzir_a_estimativa(self):
        corte = datetime(2030, 1, 15, 12, 10, tzinfo=timezone.utc).astimezone()
        gravar(os.path.join(self.projeto(), "s1.jsonl"), [
            dict(resposta("m", 1), requestId="r"),
            dict(resposta("n", 2), uuid="u"),
            dict(resposta(None, 3), requestId="r", uuid="u"),
            dict(resposta(None, 10, saida=10), requestId="r"),
            dict(resposta(None, 11, saida=20), uuid="u"),
        ])
        args = ("--sessao", "s1", "--desde", corte.strftime("%Y-%m-%dT%H:%M"))
        d = self.dados(*args)
        self.assertEqual(d["grupos_ambiguos"], 1)
        self.assertEqual(d["total"]["respostas"], 1)
        self.assertEqual(d["total"]["saida"], 20)
        texto = self.rodar(*args)
        self.assertEqual(texto.returncode, 0, texto.stderr)
        self.assertIn("1 grupo de registros", texto.stdout)
        self.assertIn("O total pode contar o mesmo uso duas vezes ou deixar parte dele de fora.", texto.stdout)

    def test_desde_em_hora_local(self):
        base = os.path.join(self.projeto(), "s1")
        gravar(base + ".jsonl", [resposta("m1", 0), resposta("m2", 30)])
        gravar(os.path.join(base, "subagents", "agent-velho.jsonl"), [resposta("a1", 5)])
        corte = datetime(2030, 1, 15, 12, 10, tzinfo=timezone.utc).astimezone()
        d = self.dados("--sessao", "s1", "--desde", corte.strftime("%Y-%m-%dT%H:%M"))
        self.assertEqual(d["total"]["respostas"], 1)
        self.assertEqual(d["frentes"], [])
        self.assertEqual(self.rodar("--sessao", "s1", "--desde", "ontem").returncode, 2)

    def test_claude_config_dir_variavel_e_pasta_atual(self):
        sys.path.insert(0, os.path.dirname(SCRIPT))
        self.addCleanup(sys.path.remove, os.path.dirname(SCRIPT))
        import custo
        pasta = self.projeto(custo.nome_do_projeto(os.path.realpath(self.cwd)))
        velho, novo = os.path.join(pasta, "velho.jsonl"), os.path.join(pasta, "novo.jsonl")
        gravar(velho, [resposta("m1")])
        gravar(novo, [resposta("m2")])
        os.utime(velho, (1000, 1000))
        self.assertEqual(self.dados()["sessao"], "novo")
        self.assertEqual(self.dados(sessao_env="velho")["sessao"], "velho")

    def test_caminho_maior_que_260_caracteres(self):
        sys.path.insert(0, os.path.dirname(SCRIPT))
        self.addCleanup(sys.path.remove, os.path.dirname(SCRIPT))
        import custo
        base = os.path.join(self.projeto("p" * 150), "s1")
        agente = os.path.join(base, "subagents", "workflows", "wf_" + "w" * 60, "agent-longe.jsonl")
        self.assertGreater(len(agente), 260)
        self.addCleanup(shutil.rmtree, custo.caminho_longo(self.config), True)
        gravar(custo.caminho_longo(base + ".jsonl"), [resposta("m1")])
        gravar(custo.caminho_longo(agente), [resposta("a1")])
        d = self.dados("--sessao", "s1")
        self.assertEqual([f["id"] for f in d["frentes"]], ["longe"])

    def test_prefixo_longo_igual_nao_troca_de_projeto(self):
        sys.path.insert(0, os.path.dirname(SCRIPT))
        self.addCleanup(sys.path.remove, os.path.dirname(SCRIPT))
        import custo
        atual = os.path.realpath(self.cwd)
        # Mais de 200 e menos de 260: o Windows não abre processo numa pasta maior que isso.
        falta = 230 - len(atual) - 1
        if falta < 1:
            self.skipTest("pasta temporária já longa demais")
        partes = []
        while falta > 0:
            partes.append("d" * min(50, falta))
            falta -= len(partes[-1]) + 1
        fundo = os.path.join(atual, *partes)
        os.makedirs(fundo)
        self.cwd = fundo
        nome = custo.nome_do_projeto(fundo)
        self.assertGreater(len(nome), 200)
        outra = fundo[:-1] + "e"

        def sessao(sufixo, sid, cwd, mtime):
            caminho = os.path.join(self.projeto(nome[:200] + "-" + sufixo), sid + ".jsonl")
            caminho = custo.caminho_longo(caminho)
            gravar(caminho, [{"type": "user", "cwd": cwd}, resposta("m-" + sid)])
            os.utime(caminho, (mtime, mtime))

        def recusa():
            r = self.rodar("--json")
            self.assertEqual(r.returncode, 1, r.stdout)
            self.assertIn("--sessao", r.stderr)

        self.addCleanup(shutil.rmtree, custo.caminho_longo(self.config), True)
        sessao("bbb", "alheia", outra, 2000)
        recusa()  # uma candidata só, e é de outro projeto
        sessao("ccc", "alheia2", outra + "2", 3000)
        recusa()
        minha = fundo.replace("\\", "/").upper() if os.name == "nt" else fundo
        sessao("aaa", "minha", minha, 1000)
        self.assertEqual(self.dados()["sessao"], "minha")

    def test_iterations_message_ja_esta_no_topo(self):
        linha = resposta("m1", entrada=2, e1h=300, leitura=40, saida=7)
        uso = linha["message"]["usage"]
        uso["iterations"] = [dict(uso, type="message")]  # formato gravado pelo Claude Code
        gravar(os.path.join(self.projeto(), "s1.jsonl"), [linha])
        d = self.dados("--sessao", "s1")["total"]
        self.assertEqual((d["entrada"], d["escrita_cache"], d["leitura_cache"], d["saida"]),
                         (2, 300, 40, 7))

    def test_conselheiro_entra_na_soma_uma_vez_com_o_modelo(self):
        linha = resposta("m1", modelo="claude-sonnet-x", entrada=412, saida=531)
        linha["message"]["usage"]["iterations"] = [
            {"type": "message", "input_tokens": 412, "output_tokens": 531},
            {"type": "advisor_message", "model": "claude-opus-x",
             "input_tokens": 823000, "output_tokens": 1612},
        ]
        gravar(os.path.join(self.projeto(), "s1.jsonl"), [linha, linha])
        d = self.dados("--sessao", "s1")
        self.assertEqual(d["total"]["entrada"], 823412)
        self.assertEqual(d["total"]["saida"], 2143)
        self.assertEqual(d["total"]["respostas"], 1)
        self.assertEqual(d["coordenador"]["modelo"], "sonnet-x+opus-x")

    def test_sem_transcript_sai_com_1(self):
        for args in ([], ["--sessao", "nao-existe"], ["--sessao", "nada.jsonl"]):
            r = self.rodar(*args)
            self.assertEqual(r.returncode, 1, args)
            self.assertIn("transcript", r.stderr)
            self.assertNotIn("Traceback", r.stderr)


if __name__ == "__main__":
    unittest.main()
