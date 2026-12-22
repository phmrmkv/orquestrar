"""Testes do gancho confere_briefing.py, pela entrada e saída padrão."""
import importlib.util
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

ORIGINAL = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "scripts",
    "confere_briefing.py",
)

SECOES = [
    ("OBJETIVO", "Entregar a função de soma."),
    ("CONTEXTO", "O projeto não tem soma ainda."),
    ("ÁREA", "Só src/soma.py."),
    ("CRITÉRIO DE ACEITE", "Teste passa."),
    ("RELATÓRIO", "Até 200 palavras."),
    ("ORÇAMENTO", "20 chamadas de ferramenta."),
    ("JÁ DESCARTADO", "nada"),
]
CONTRATO = "Leia references/contrato-da-frente.md antes de começar."


def briefing(secoes=None, contrato=True, formato="{titulo}:\n{valor}"):
    partes = [CONTRATO] if contrato else []
    for titulo, valor in SECOES if secoes is None else secoes:
        partes.append(formato.format(titulo=titulo, valor=valor))
    return "\n\n".join(partes)


def trocar(titulo_alvo, valor):
    """Seções com o valor de uma delas trocado; None tira a seção."""
    return [
        (t, valor if t == titulo_alvo else v)
        for t, v in SECOES
        if not (t == titulo_alvo and valor is None)
    ]


def evento(prompt=None, ferramenta="Agent", **campos):
    disparo = {
        "description": "Frente 1: soma",
        "prompt": briefing() if prompt is None else prompt,
        "model": "sonnet",
        "subagent_type": "general-purpose",
    }
    disparo.update(campos)
    # Um campo com None sai do disparo.
    disparo = {k: v for k, v in disparo.items() if v is not None}
    return {
        "hook_event_name": "PreToolUse",
        "tool_name": ferramenta,
        "tool_input": disparo,
    }


def codificar(entrada):
    """Bytes passam como estão; o resto vira JSON em UTF-8."""
    if isinstance(entrada, bytes):
        return entrada
    return json.dumps(entrada, ensure_ascii=False).encode("utf-8")


class ConfereBriefing(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Caminho com espaço e acento, como pode acontecer na máquina de alguém.
        cls.pasta = tempfile.mkdtemp(prefix="gancho com espaço é ")
        cls.script = shutil.copy(ORIGINAL, cls.pasta)
        especificacao = importlib.util.spec_from_file_location("gancho", cls.script)
        cls.gancho = importlib.util.module_from_spec(especificacao)
        especificacao.loader.exec_module(cls.gancho)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.pasta, ignore_errors=True)

    def rodar(self, entrada):
        """Roda main() neste processo, com entrada e saída de console cp1252.

        Devolve o motivo da negação, ou None quando o disparo passa.
        """
        entrada_cp1252 = io.TextIOWrapper(io.BytesIO(codificar(entrada)), "cp1252")
        bruto = io.BytesIO()
        saida_cp1252 = io.TextIOWrapper(bruto, "cp1252")
        with mock.patch.object(sys, "stdin", entrada_cp1252), \
                mock.patch.object(sys, "stdout", saida_cp1252):
            self.gancho.main()
            saida_cp1252.flush()
        return self.motivo(bruto.getvalue())

    def rodar_processo(self, entrada):
        """O mesmo, pelo caminho real: um processo novo do Python."""
        ambiente = dict(os.environ, PYTHONIOENCODING="cp1252", PYTHONUTF8="0")
        processo = subprocess.run(
            [sys.executable, "-B", self.script],
            input=codificar(entrada),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            cwd=self.pasta,
            env=ambiente,
            timeout=30,
        )
        self.assertEqual(processo.returncode, 0, processo.stderr)
        self.assertEqual(processo.stderr, b"")
        return self.motivo(processo.stdout)

    def motivo(self, stdout):
        if not stdout:
            return None
        saida = json.loads(stdout.decode("utf-8"))["hookSpecificOutput"]
        self.assertEqual(saida["hookEventName"], "PreToolUse")
        self.assertEqual(saida["permissionDecision"], "deny")
        return saida["permissionDecisionReason"]

    def citados(self, entrada):
        """Nomes dos itens que o motivo aponta como faltando."""
        motivo = self.rodar(entrada)
        if motivo is None:
            return []
        self.assertIn("Reenvie o disparo completo", motivo)
        return [
            linha[2:].split(":")[0]
            for linha in motivo.splitlines()
            if linha.startswith("- ")
        ]

    def test_completo_passa(self):
        self.assertIsNone(self.rodar(evento()))

    def test_cada_item_faltando_e_citado_sozinho(self):
        for titulo, _ in SECOES:
            with self.subTest(titulo):
                prompt = briefing(trocar(titulo, None))
                self.assertEqual(self.citados(evento(prompt)), [titulo])

    def test_item_vazio_conta_como_faltando(self):
        for titulo, _ in SECOES:
            for vazio in ("", "   ", "-", "..."):
                with self.subTest(titulo=titulo, vazio=vazio):
                    prompt = briefing(trocar(titulo, vazio))
                    self.assertEqual(self.citados(evento(prompt)), [titulo])

    def test_vazio_antes_de_outro_titulo(self):
        for formato, outro in (
            ("## {titulo}\n{valor}", "## Regras\ntexto"),
            ("{titulo}:\n{valor}", "REGRAS GERAIS:\ntexto"),
        ):
            with self.subTest(outro):
                prompt = briefing(trocar("JÁ DESCARTADO", ""), formato=formato)
                prompt += "\n\n" + outro
                self.assertEqual(self.citados(evento(prompt)), ["JÁ DESCARTADO"])

    def test_formatos_de_titulo(self):
        sem_acento = str.maketrans("ÁÉÓÇ", "AEOC")
        formatos = (
            "{titulo}\n{valor}",
            "{titulo}: {valor}",
            "## {titulo}\n{valor}",
            "## {titulo}:\n\n{valor}",
            "**{titulo}**\n{valor}",
            "**{titulo}:** {valor}",
            "**{titulo}**: {valor}",
            "### **{titulo}**\n{valor}",
            "{titulo} (obrigatório):\n{valor}",
        )
        variantes = (
            SECOES,
            [(t.translate(sem_acento), v) for t, v in SECOES],
            [(t.capitalize(), v) for t, v in SECOES],
        )
        for formato in formatos:
            for secoes in variantes:
                with self.subTest(formato=formato, titulo=secoes[2][0]):
                    prompt = briefing(secoes, formato=formato)
                    self.assertIsNone(self.rodar(evento(prompt)))

    def test_subtitulo_conta_como_conteudo_da_secao(self):
        prompt = briefing(
            trocar("CONTEXTO", "### Detalhes\ntexto"), formato="## {titulo}\n{valor}"
        )
        self.assertIsNone(self.rodar(evento(prompt)))

    def test_palavra_no_meio_da_frase_nao_e_titulo(self):
        prompt = briefing(trocar("OBJETIVO", None))
        prompt += "\n\nObjetivo deste trabalho é somar."
        self.assertEqual(self.citados(evento(prompt)), ["OBJETIVO"])

    def test_description_que_nao_e_frente_passa(self):
        for descricao in ("Buscar arquivos", "Frentes abertas", "Revisar a Frente 1"):
            with self.subTest(descricao):
                entrada = evento("oi", description=descricao, model=None)
                self.assertIsNone(self.rodar(entrada))

    def test_variacoes_de_description_sao_conferidas(self):
        for descricao in ("frente 3: x", "FRENTE 2, rodada 2: x"):
            with self.subTest(descricao):
                entrada = evento("oi", description=descricao)
                self.assertIsNotNone(self.rodar(entrada))

    def test_task_e_agent(self):
        for ferramenta in ("Agent", "Task"):
            with self.subTest(ferramenta):
                self.assertIsNone(self.rodar(evento(ferramenta=ferramenta)))
                entrada = evento(ferramenta=ferramenta, model=None)
                self.assertEqual(self.citados(entrada), ["model"])

    def test_outra_ferramenta_passa(self):
        self.assertIsNone(self.rodar(evento("oi", ferramenta="Bash")))

    def test_sem_model(self):
        for modelo in (None, "", "  "):
            with self.subTest(modelo=modelo):
                self.assertEqual(self.citados(evento(model=modelo)), ["model"])

    def test_agente_com_modelo_proprio_dispensa_model(self):
        entrada = evento(model=None, subagent_type="claude-code-guide")
        self.assertIsNone(self.rodar(entrada))

    def test_sem_contrato(self):
        entrada = evento(briefing(contrato=False))
        self.assertEqual(self.citados(entrada), ["contrato-da-frente.md"])

    def test_agente_da_skill_dispensa_model_e_contrato(self):
        entrada = evento(
            briefing(contrato=False), model=None, subagent_type="orquestrar:frente"
        )
        self.assertIsNone(self.rodar(entrada))

    def test_agente_da_skill_ainda_exige_os_itens(self):
        entrada = evento(
            briefing(trocar("ÁREA", None), contrato=False),
            model=None,
            subagent_type="orquestrar:frente",
        )
        self.assertEqual(self.citados(entrada), ["ÁREA"])

    def test_entrada_quebrada_passa(self):
        casos = (
            b"",
            b"{nada",
            b"[1, 2]",
            b"\xff\xfe\x00",
            b'{"tool_name": "Agent"}',
            b'{"tool_name": "Agent", "tool_input": null}',
            b'{"tool_name": "Agent", "tool_input": {"prompt": "oi"}}',
            b'{"tool_name": "Agent", "tool_input": {"description": "Frente 1"}}',
            b'{"tool_name": "Agent", "tool_input": {"description": 7, "prompt": 7}}',
        )
        for caso in casos:
            with self.subTest(caso):
                self.assertIsNone(self.rodar(caso))

    def test_processo_real_com_entrada_quebrada_passa(self):
        self.assertIsNone(self.rodar_processo(b"{nada"))

    def test_processo_real_completo_passa(self):
        self.assertIsNone(self.rodar_processo(evento()))

    def test_utf8_em_console_cp1252(self):
        # Console forçado em cp1252; a seta não existe nessa codificação.
        prompt = briefing(trocar("ÁREA", None)) + "\n\nação → ✓"
        motivo = self.rodar_processo(evento(prompt))
        self.assertIn("não foi disparada", motivo)
        self.assertIn("ÁREA: escreva os arquivos", motivo)


if __name__ == "__main__":
    unittest.main()
