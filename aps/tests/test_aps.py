from datetime import timedelta

from django.db import connection, transaction
from django.db.utils import DatabaseError
from django.utils import timezone

from aps import models
from nucleo import models as nm
from nucleo.management.commands.dados_ficticios import cpf_ficticio
from nucleo.tenant import definir_municipio
from nucleo.tests.base import Base

JUSTIFICATIVA = "Revisão do caso solicitada em reunião de equipe para ajuste do plano de cuidado"


def formulario(**extra):
    dados = {
        "tipo_atendimento": "5",
        "motivo_ciap": "k86",
        # Linhas em branco, como o navegador envia.
        "problemas-1-situacao": "0",
        "encaminhamentos-1-risco": "eletiva",
        "problemas-2-situacao": "0",
        "encaminhamentos-2-risco": "eletiva",
        "local": "1",
        "subjetivo": "dor de cabeça há três dias",
        "condutas": ["1", "4"],
        "problemas-0-avaliado": "on",
        "problemas-0-descricao": "Hipertensão",
        "problemas-0-ciap": "k86",
        "problemas-0-cid": "i10",
        "problemas-0-situacao": "0",
        "exames-0-codigo": "0202010503",
        "exames-0-solicitado": "on",
        "medicamentos-0-nome": "losartana 50 mg",
        "medicamentos-0-dose": "1 comprimido",
        "medicamentos-0-quantidade": "60",
        "medicamentos-0-frequencia_tipo": "3",
        "medicamentos-0-frequencia": "12",
        "encaminhamentos-0-especialidade": "6",
        "encaminhamentos-0-cid": "I10",
        "encaminhamentos-0-risco": "eletiva",
    }
    for nome in ("problemas", "exames", "resultados", "procedimentos", "medicamentos", "encaminhamentos", "oci"):
        dados |= {f"{nome}-TOTAL_FORMS": "3", f"{nome}-INITIAL_FORMS": "0"}
    return dados | extra


class BaseAtendimento(Base):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        for m, base in ((cls.a, 800), (cls.b, 900)):
            definir_municipio(m["municipio"].pk)
            prof = nm.Profissional.objects.create(nome="Dra. Teste", cpf=cpf_ficticio(base), municipio=m["municipio"])
            nm.Lotacao.objects.create(
                profissional=prof, estabelecimento=m["ubs"], cbo="225142", carga_horaria=40, municipio=m["municipio"]
            )
            m["medico"].profissional_id_ref = prof.pk
            m["medico"].save()
            m["dra"] = prof
        definir_municipio(None)

    def na_lista(self):
        self.entrar(self.a["recepcao"])
        self.client.post("/aps/atendimentos/adicionar/", {"pessoa": self.a["pessoa"].pk, "servico": "demanda"})
        definir_municipio(self.a["municipio"].pk)
        return models.Atendimento.objects.get()

    def atual(self, atendimento):
        definir_municipio(self.a["municipio"].pk)
        atendimento.refresh_from_db()
        return atendimento


class AtendimentoTest(BaseAtendimento):
    def test_fluxo_da_chegada_ao_prontuario(self):
        a = self.na_lista()
        r = self.client.post(
            f"/aps/atendimentos/{a.pk}/escuta/", {"queixa": "dor", "risco": "2", "desfecho": "aguardar"}
        )
        self.assertEqual(r.status_code, 403, "recepção não faz escuta")

        self.entrar(self.a["medico"])
        r = self.client.post(
            f"/aps/atendimentos/{a.pk}/escuta/", {"queixa": "dor forte", "risco": "2", "desfecho": "aguardar"}
        )
        self.assertRedirects(r, "/aps/atendimentos/", fetch_redirect_response=False)
        self.assertEqual(self.atual(a).situacao, "escutado")

        url = f"/aps/atendimentos/{a.pk}/atender/"
        self.assertContains(self.client.get(url), "dor forte")
        sem_problema = {k: v for k, v in formulario(acao="finalizar").items() if not k.startswith("problemas-0-")}
        self.assertContains(self.client.post(url, sem_problema), "avalie ao menos um problema")
        r = self.client.post(url, formulario(acao="salvar", **{"problemas-0-avaliado": ""}))
        self.assertContains(r, "Marque para gravar")
        r = self.client.post(url, formulario(acao="salvar"))
        self.assertEqual(r.status_code, 302)
        self.assertContains(self.client.get(url), "losartana 50 mg")
        r = self.client.post(url, {"acao": "alergia", "alergia-substancia": "dipirona"})
        self.assertEqual(r.status_code, 302)
        # Como no navegador: as linhas do rascunho voltam como iniciais. O medicamento extra é removido.
        salvos = {f"{nome}-INITIAL_FORMS": "1" for nome in ("problemas", "exames", "medicamentos", "encaminhamentos")}
        remover = {
            "medicamentos-1-nome": "engano",
            "medicamentos-1-dose": "1",
            "medicamentos-1-quantidade": "1",
            "medicamentos-1-DELETE": "on",
        }
        r = self.client.post(url, formulario(acao="finalizar", **salvos, **remover))
        self.assertRedirects(r, "/aps/atendimentos/", fetch_redirect_response=False)
        self.assertEqual(self.atual(a).situacao, "finalizado")
        self.assertNotIn("engano", self.atual(a).registro.itens)

        # Sem atendimento aberto, o prontuário passa a exigir justificativa.
        url = f"/aps/cidadao/{self.a['pessoa'].pk}/prontuario/"
        self.assertNotContains(self.client.get(url), "dor de cabeça")
        curta = "a " * 49  # 49 letras e muitos espaços
        self.assertContains(self.client.post(url, {"justificativa": curta}), "Faltam 1 caracteres")
        self.assertEqual(self.client.post(url, {"justificativa": JUSTIFICATIVA}).status_code, 302)
        r = self.client.get(url)
        for texto in ("Cardiologia", "0202010503", "Retorno para consulta agendada", "Hipertensão"):
            self.assertContains(r, texto)
        definir_municipio(self.a["municipio"].pk)
        problema = models.Problema.objects.get()
        self.assertEqual((problema.ciap, problema.cid, problema.situacao), ("K86", "I10", "ativo"))
        self.assertContains(r, "dor de cabeça")
        self.assertContains(r, "dipirona")
        registro = self.atual(a).registro
        r = self.client.post(f"/aps/registro/{registro.pk}/adendo/", {"texto": "Resultado conferido"})
        self.assertEqual(r.status_code, 302)
        self.assertContains(self.client.get(url), "Resultado conferido")

        acoes = [t.acao for t in self.trilha(self.a["municipio"])]
        for acao in (
            "escuta_inicial",
            "finalizou_atendimento",
            "acesso_excepcional",
            "leu_prontuario",
            "incluiu_adendo",
        ):
            self.assertIn(acao, acoes)

    def test_texto_cifrado_e_registro_finalizado_imutavel(self):
        a = self.na_lista()
        self.entrar(self.a["medico"])
        self.client.post(f"/aps/atendimentos/{a.pk}/atender/", formulario(acao="finalizar"))
        definir_municipio(self.a["municipio"].pk)
        with connection.cursor() as cursor:
            cursor.execute("SELECT subjetivo FROM aps_registro")
            self.assertNotIn("cabeça", str(cursor.fetchone()[0]))
        for sql in ("UPDATE aps_registro SET cid = 'J00'", "DELETE FROM aps_registro", "DELETE FROM aps_atendimento"):
            with self.assertRaises(DatabaseError), transaction.atomic(), connection.cursor() as cursor:
                cursor.execute(sql)

    def test_problema_em_aberto_volta_no_proximo_atendimento_e_regras_dos_campos(self):
        a = self.na_lista()
        self.entrar(self.a["medico"])
        url = f"/aps/atendimentos/{a.pk}/atender/"
        ruim = formulario(acao="salvar", pa_sistolica="140", glicemia="99")
        ruim["encaminhamentos-0-ciap"] = "K86"
        r = self.client.post(url, ruim)
        for erro in ("a diastólica", "momento da coleta", "só uma das duas"):
            self.assertContains(r, erro)
        self.client.post(url, formulario(acao="finalizar"))
        outro = self.na_lista_de_novo()
        self.entrar(self.a["medico"])
        r = self.client.get(f"/aps/atendimentos/{outro.pk}/atender/")
        self.assertContains(r, 'value="Hipertensão"')

    def na_lista_de_novo(self):
        self.entrar(self.a["recepcao"])
        self.client.post("/aps/atendimentos/adicionar/", {"pessoa": self.a["pessoa"].pk})
        definir_municipio(self.a["municipio"].pk)
        return models.Atendimento.objects.get(situacao="aguardando")

    def test_triagem_libera_so_risco_baixo_com_orientacao(self):
        a = self.na_lista()
        self.entrar(self.a["medico"])
        url = f"/aps/atendimentos/{a.pk}/escuta/"
        dados = {"queixa": "dúvida", "desfecho": "liberado"}
        self.assertContains(self.client.post(url, dados | {"risco": "1"}), "precisa de atendimento")
        self.assertContains(self.client.post(url, dados | {"risco": "4"}), "Registre a orientação")
        r = self.client.post(url, dados | {"risco": "4", "orientacoes": "orientado sobre a vacina"})
        self.assertEqual(r.status_code, 302)
        self.assertEqual(self.atual(a).situacao, "finalizado")

    def test_fila_por_risco_e_consumo_alimentar_por_idade(self):
        a = self.na_lista()
        url = f"/aps/atendimentos/{a.pk}/consumo/"
        self.assertEqual(self.client.get(url).status_code, 403, "recepção não vê consumo")
        definir_municipio(self.a["municipio"].pk)
        nm.Pessoa.objects.filter(pk=self.a["pessoa"].pk).update(nascimento=timezone.localdate() - timedelta(days=365))
        self.entrar(self.a["medico"])
        self.assertContains(self.client.get(url), "De 6 a 23 meses")
        self.assertContains(self.client.post(url, {}), "ao menos uma pergunta")
        # Sem "comeu fruta = sim", a quantidade de vezes é descartada.
        self.assertEqual(self.client.post(url, {"q22": "2", "q23": "5", "q36": "1"}).status_code, 302)
        definir_municipio(self.a["municipio"].pk)
        respostas = models.ConsumoAlimentar.objects.get().respostas
        self.assertEqual(respostas, '{"22": "2", "36": "1"}')
        self.assertContains(self.client.get("/aps/atendimentos/"), "Sem classificação")

    def test_busca_e_confere_codigos(self):
        self.entrar(self.a["medico"])
        r = self.client.get("/aps/codigos/?t=cid&q=hipertensao essencial")
        self.assertIn("I10", [c for c, _ in r.json()["itens"]])
        r = self.client.get("/aps/codigos/?t=ciap&q=febre")
        self.assertIn("A03", [c for c, _ in r.json()["itens"]])
        a = self.na_lista()
        self.entrar(self.a["medico"])
        r = self.client.post(
            f"/aps/atendimentos/{a.pk}/atender/", formulario(acao="salvar", **{"problemas-0-cid": "U999"})
        )
        self.assertContains(r, "Código não encontrado")
        self.entrar(self.a["recepcao"])
        self.assertEqual(self.client.get("/aps/codigos/?t=cid&q=asma").status_code, 403)

    def test_quem_nao_ve_dado_clinico(self):
        a = self.na_lista()
        ficha = f"/aps/cidadao/{self.a['pessoa'].pk}/prontuario/"
        for perfil in ("recepcao", "acs", "secretario", "ti", "gerente", "auditoria"):
            self.entrar(self.a[perfil])
            self.assertEqual(self.client.get(ficha).status_code, 403, perfil)
            self.assertEqual(self.client.get(f"/aps/atendimentos/{a.pk}/atender/").status_code, 403, perfil)

    def test_outro_municipio_nao_alcanca(self):
        a = self.na_lista()
        self.entrar(self.b["medico"])
        self.assertEqual(self.client.get(f"/aps/atendimentos/{a.pk}/atender/").status_code, 404)
        self.assertEqual(self.client.get(f"/aps/cidadao/{self.a['pessoa'].pk}/prontuario/").status_code, 404)
        self.assertNotContains(self.client.get("/aps/atendimentos/"), "Maria Exemplo")

    def test_sem_duas_entradas_abertas_e_nao_aguardou(self):
        a = self.na_lista()
        self.client.post("/aps/atendimentos/adicionar/", {"pessoa": self.a["pessoa"].pk})
        definir_municipio(self.a["municipio"].pk)
        self.assertEqual(models.Atendimento.objects.count(), 1)
        self.client.post(f"/aps/atendimentos/{a.pk}/retirar/nao_aguardou/")
        self.assertEqual(self.atual(a).situacao, "nao_aguardou")
        self.assertContains(self.client.get("/aps/atendimentos/"), "Não aguardou")

    def test_agenda_ate_a_lista(self):
        self.entrar(self.a["recepcao"])
        url = f"/aps/agenda/novo/{self.a['pessoa'].pk}/"
        quando = timezone.localtime() + timedelta(days=1)
        dados = {"profissional": self.a["dra"].pk, "inicio": quando.strftime("%Y-%m-%dT%H:%M")}
        self.assertEqual(self.client.post(url, dados).status_code, 302)
        self.assertContains(self.client.post(url, dados), "já tem alguém neste horário")
        definir_municipio(self.a["municipio"].pk)
        marcado = models.Agendamento.objects.get()
        # "Chegou" só vale no dia: traz o horário para hoje.
        models.Agendamento.objects.filter(pk=marcado.pk).update(inicio=timezone.now())
        self.client.post(f"/aps/agenda/{marcado.pk}/chegou/")
        definir_municipio(self.a["municipio"].pk)
        self.assertEqual(models.Atendimento.objects.get().agendamento_id, marcado.pk)
        self.assertContains(self.client.get("/aps/agenda/"), "Presente")

    def test_painel_mostra_indicadores_da_aps(self):
        self.na_lista()
        self.entrar(self.a["secretario"])
        r = self.client.get("/")
        self.assertContains(r, "Demanda espontânea com classificação de risco")
        self.assertNotContains(r, "Maria Exemplo")
