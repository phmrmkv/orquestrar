"""Lógica dos roteiros de workflows/, com agentes de mentira."""
import json
import os
import shutil
import subprocess
import unittest

AQUI = os.path.dirname(os.path.abspath(__file__))
ROTEIROS = os.path.join(AQUI, "..", "workflows")
BRIEFING = "\n".join(t + "\nx" for t in (
    "OBJETIVO", "CONTEXTO", "ÁREA", "JÁ DESCARTADO", "CRITÉRIO DE ACEITE", "ORÇAMENTO"))


def rodar(nome, args, respostas=None):
    r = subprocess.run(
        ["node", os.path.join(AQUI, "roda_roteiro.mjs"), os.path.join(ROTEIROS, nome)],
        input=json.dumps({"args": args, "respostas": respostas or {}}),
        capture_output=True, encoding="utf-8", timeout=60)
    if r.returncode:
        raise AssertionError(r.stderr)
    return json.loads(r.stdout)


def entrega(estado="PRONTO", divergencias="nada"):
    return {"estado": estado, "mudou": "a.css:1", "prova": "cumpre", "divergencias": divergencias}


def veredito(id, resultado, motivo="vi"):
    return {"id": id, "resultado": resultado, "motivo": motivo}


@unittest.skipUnless(shutil.which("node"), "node não instalado")
class EmMassa(unittest.TestCase):
    def test_so_aprova_o_que_o_conferente_viu_cumprir(self):
        r = rodar("em-massa.js", {
            "itens": ["a", "b", "c", "d", "e", "f"], "briefing": BRIEFING,
            "agente": "orquestrar:frente", "porLote": 6,
        }, {
            "fazer: a": entrega(), "fazer: b": entrega(), "fazer: c": entrega(),
            "fazer: d": entrega(), "fazer: e": entrega("PARADO", "arquivo não existe"),
            "conferir: lote 1": {"vereditos": [
                veredito("a", "cumpre"), veredito("b", "não cumpre", "sobrou um"),
                veredito("c", "não conferido", "não rodou")]},
        })["retorno"]
        self.assertEqual(r["total"], 6)
        self.assertEqual(r["aprovados"], ["a"])
        self.assertEqual(r["refazer"], [{"id": "b", "motivo": "sobrou um"}])
        self.assertEqual([x["id"] for x in r["naoConferidos"]], ["c", "d"])
        self.assertEqual(r["parados"], [{"id": "e", "motivo": "arquivo não existe"}])
        self.assertEqual(r["semResposta"], ["f"])

    def test_conferente_que_cai_nao_aprova_nada(self):
        r = rodar("em-massa.js", {"itens": ["a"], "briefing": BRIEFING, "agente": "x"},
                  {"fazer: a": entrega(), "conferir: lote 1": "ERRO"})["retorno"]
        self.assertEqual(r["aprovados"], [])
        self.assertEqual([x["id"] for x in r["naoConferidos"]], ["a"])

    def test_agente_que_cai_aparece_como_sem_resposta(self):
        r = rodar("em-massa.js", {"itens": ["a", "b"], "briefing": BRIEFING, "agente": "x"},
                  {"fazer: a": "ERRO", "fazer: b": entrega(),
                   "conferir: lote 1": {"vereditos": [veredito("b", "cumpre")]}})["retorno"]
        self.assertEqual((r["aprovados"], r["semResposta"]), (["b"], ["a"]))

    def test_conferente_nao_ve_o_que_o_executor_declarou(self):
        e = entrega()
        e["prova"] = "RODEI-E-PASSOU"
        chamadas = rodar("em-massa.js", {"itens": ["a"], "briefing": BRIEFING, "agente": "x"},
                         {"fazer: a": e})["chamadas"]
        conferente = [c for c in chamadas if c["label"].startswith("conferir")][0]
        self.assertNotIn("RODEI-E-PASSOU", conferente["pedido"])

    def test_modelo_e_esforco_sempre_explicitos(self):
        for nome, args, respostas in (
                ("em-massa.js", {"itens": ["a"], "briefing": BRIEFING, "contrato": "c.md"},
                 {"fazer: a": entrega()}),
                ("auditoria.js", {"alvo": "src", "dimensoes": [{"nome": "x", "procurar": "y"}]},
                 {"procurar: x": {"achados": [ACHADO], "deixeiDeFora": 0, "naoOlhei": "nada"}})):
            chamadas = rodar(nome, args, respostas)["chamadas"]
            self.assertEqual(len(chamadas), 2, nome)
            for c in chamadas:
                self.assertTrue(c.get("model") and c.get("effort"), c["label"])

    def test_sem_plugin_manda_ler_o_contrato(self):
        chamadas = rodar("em-massa.js", {"itens": ["a"], "briefing": BRIEFING,
                                         "contrato": "/x/contrato-da-frente.md"})["chamadas"]
        self.assertTrue(chamadas[0]["pedido"].startswith("Antes de tudo, leia e siga /x/contrato"))
        self.assertNotIn("agentType", chamadas[0])

    def test_recusas(self):
        bom = {"itens": ["a"], "briefing": BRIEFING, "agente": "x"}
        for troca, trecho in (
                ({"itens": []}, "itens"),
                ({"briefing": BRIEFING.replace("ORÇAMENTO", "")}, "ORÇAMENTO"),
                ({"agente": None}, "contrato"),
                ({"itens": ["a", "a"]}, "dois itens"),
                ({"itens": [{"id": 1, "arquivos": ["z"]}, {"id": 2, "arquivos": ["z"]}]}, "dois itens")):
            r = rodar("em-massa.js", dict(bom, **troca))
            self.assertIn(trecho, r.get("erro", ""), troca)
            self.assertEqual(r["chamadas"], [], "não pode gastar antes de recusar")


ACHADO = {"titulo": "t", "arquivo": "a.js", "linha": 3, "caso": "c", "gravidade": "baixa"}


@unittest.skipUnless(shutil.which("node"), "node não instalado")
class Auditoria(unittest.TestCase):
    def test_separa_confirmado_derrubado_e_sem_veredito(self):
        achados = [dict(ACHADO, titulo="um"), dict(ACHADO, titulo="dois"),
                   dict(ACHADO, titulo="três"), dict(ACHADO, titulo="quatro", gravidade="alta")]
        r = rodar("auditoria.js", {
            "alvo": "src", "dimensoes": [{"nome": "x", "procurar": "y"}, {"nome": "z", "procurar": "w"}],
        }, {
            "procurar: x": {"achados": achados, "deixeiDeFora": 2, "naoOlhei": "pasta legado"},
            "derrubar: x": {"vereditos": [
                {"numero": 1, "resultado": "confirmado", "prova": "p"},
                {"numero": 2, "resultado": "derrubado", "prova": "p"},
                {"numero": 4, "resultado": "confirmado", "prova": "p"}]},
        })
        ret = r["retorno"]
        self.assertEqual([a["titulo"] for a in ret["confirmados"]], ["quatro", "um"])
        self.assertEqual([a["titulo"] for a in ret["naoConferidos"]], ["três"])
        self.assertEqual([a["titulo"] for a in ret["derrubados"]], ["dois"])
        self.assertEqual(ret["dimensoesSemResposta"], ["z"])
        self.assertEqual((ret["foraDoLimite"], ret["naoOlhado"]), (2, ["x: pasta legado"]))
        self.assertTrue(r["avisos"], "corte não pode ser calado")

    def test_sem_achado_nao_chama_conferente(self):
        r = rodar("auditoria.js", {"alvo": "src", "dimensoes": [{"nome": "x", "procurar": "y"}]},
                  {"procurar: x": {"achados": [], "deixeiDeFora": 0, "naoOlhei": "nada"}})
        self.assertEqual(len(r["chamadas"]), 1)
        self.assertEqual(r["retorno"]["confirmados"], [])

    def test_recusas(self):
        self.assertIn("alvo", rodar("auditoria.js", {})["erro"])
        self.assertIn("dimensoes", rodar("auditoria.js", {"alvo": "a", "dimensoes": [{"nome": "x"}]})["erro"])


if __name__ == "__main__":
    unittest.main()
