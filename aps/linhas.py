"""Linhas de cuidado do cidadão: o que está em dia, o que falta e quais exames considerar.

Os grupos de acompanhamento seguem as notas metodológicas C2 a C7 do componente de qualidade da APS
(Ministério da Saúde). As demais são as linhas de cuidado publicadas em linhasdecuidado.saude.gov.br.
Isto apoia a equipe: não calcula o indicador oficial e não decide conduta.
"""

from datetime import timedelta

from django.utils import timezone

from . import codigos
from .consumo import idade_em_meses
from .models import EscutaInicial, Registro

NOTAS = "https://www.gov.br/saude/pt-br/composicao/saps/publicacoes/fichas-tecnicas/equipe-de-atencao-primaria-e-saude-da-familia/"
PLATAFORMA = "https://linhasdecuidado.saude.gov.br"
FORA = "não registrado neste sistema"

# Outras linhas de cuidado do Ministério: nome, começos de CIAP-2 e de CID-10.
OUTRAS = [
    ("Acidente vascular cerebral no adulto", ("K89", "K90", "K91"), ("I6",)),
    ("Obesidade no adulto", ("T82",), ("E66",)),
    ("Tabagismo", ("P17",), ("F17",)),
    ("Transtornos por uso de álcool no adulto", ("P15",), ("F10",)),
    ("Dor torácica, infarto e insuficiência cardíaca", ("K74", "K75", "K76", "K77"), ("I20", "I21", "I25", "I50")),
    ("Doença renal crônica em adultos", ("U99",), ("N18",)),
]


def _historia(pessoa):
    """Datas do que já foi feito, tiradas dos atendimentos finalizados e das triagens."""
    registros = Registro.objects.filter(
        municipio_id=pessoa.municipio_id, atendimento__pessoa=pessoa, finalizado_em__isnull=False
    )
    escutas = EscutaInicial.objects.filter(municipio_id=pessoa.municipio_id, atendimento__pessoa=pessoa)
    h = {"consultas": [], "pa": [], "antropometria": [], "codigos": {}, "exames": [], "ssr": []}
    for r in registros:
        dia = timezone.localtime(r.finalizado_em).date()
        if r.cbo.startswith(("225", "2231", "2235")):
            h["consultas"].append(dia)
        dados = r.dados
        for item in dados.get("exames", []):
            h["codigos"].setdefault(item["codigo"], []).append(dia)
            h["exames"].append({"dia": dia, **item})
        for item in dados.get("procedimentos", []):
            h["codigos"].setdefault(item["codigo"], []).append(dia)
        if any(p.get("cid", "").startswith("Z70") for p in dados.get("problemas", [])):
            h["ssr"].append(dia)
    for medida, momento in [*((r, r.finalizado_em) for r in registros), *((e, e.criado_em) for e in escutas)]:
        dia = timezone.localtime(momento).date()
        if medida.pa_sistolica:
            h["pa"].append(dia)
        if medida.peso and medida.altura:
            h["antropometria"].append(dia)
    return h


class _Linha:
    def __init__(self, nome, fonte, hoje):
        self.nome, self.fonte, self.hoje, self.itens = nome, fonte, hoje, []

    def item(self, texto, datas=None, dias=None, minimo=1):
        """datas=None significa que o sistema não tem onde registrar."""
        if datas is None:
            self.itens.append({"texto": texto, "estado": "fora", "nota": FORA})
            return
        validas = [d for d in set(datas) if dias is None or d >= self.hoje - timedelta(days=dias)]
        nota = f"última em {max(validas):%d/%m/%Y}" if validas else "sem registro"
        if minimo > 1:
            nota = f"{len(validas)} de {minimo}"
        self.itens.append({"texto": texto, "estado": "ok" if len(validas) >= minimo else "pendente", "nota": nota})

    @property
    def percentual(self):
        contam = [i for i in self.itens if i["estado"] != "fora"]
        return round(100 * sum(i["estado"] == "ok" for i in contam) / len(contam)) if contam else None


def montar(pessoa):
    """{linhas, outras, exames_sugeridos}"""
    hoje = timezone.localdate()
    h = _historia(pessoa)
    ativos = list(pessoa.problemas.filter(situacao="ativo"))
    ciap = [p.ciap for p in ativos if p.ciap]
    cid = [p.cid for p in ativos if p.cid]

    def tem(ciaps=(), cids=()):
        return any(c.startswith(ciaps) for c in ciap if ciaps) or any(c.startswith(cids) for c in cid if cids)

    def feitos(*procedimentos):
        return [d for c in procedimentos for d in h["codigos"].get(c, [])]

    meses = idade_em_meses(pessoa.nascimento, hoje) if pessoa.nascimento else None
    idade = pessoa.idade
    linhas, sugeridos = [], {}

    def sugerir(motivo, dias, *lista):
        nomes = codigos.tabela("sigtap")
        for codigo in lista:
            recente = any(d >= hoje - timedelta(days=dias) for d in h["codigos"].get(codigo, []))
            if not recente and codigo in nomes:
                sugeridos.setdefault(codigo, {"codigo": codigo, "nome": nomes[codigo], "motivo": motivo})

    def linha(nome, nota):
        nova = _Linha(nome, NOTAS + nota, hoje)
        linhas.append(nova)
        return nova

    gestante = tem(
        ("W03", "W78", "W79", "W81", "W84", "W85"), ("Z32", "Z33", "Z34", "Z35", "Z36", "O1", "O2", "O3", "O4")
    )
    if meses is not None and meses <= 24:
        x = linha("Desenvolvimento infantil (C2)", "nota-metodologica-c2-cuidado-no-desenvolvimento-infantil")
        nasceu = pessoa.nascimento
        x.item("1ª consulta até 30 dias de vida", [d for d in h["consultas"] if (d - nasceu).days <= 30])
        x.item("9 consultas até 2 anos", h["consultas"], minimo=9)
        x.item("9 registros de peso e altura até 2 anos", h["antropometria"], minimo=9)
        x.item("2 visitas domiciliares")
        x.item("Vacinas do calendário")
    if gestante:
        x = linha("Gestação e puerpério (C3)", "nota-metodologica-c3-cuidado-na-gestacao-e-puerperio")
        # Sem a idade gestacional confirmada, considera os últimos 300 dias.
        x.item("7 consultas na gestação", h["consultas"], 300, 7)
        x.item("7 aferições de pressão arterial", h["pa"], 300, 7)
        x.item("7 registros de peso e altura", h["antropometria"], 300, 7)
        x.item("Teste de sífilis", feitos("0214010252", "0202031179", "0214010074"), 300)
        x.item("Teste de HIV", feitos("0214010279", "0202030300", "0214010058"), 300)
        x.item("Teste de hepatite B", feitos("0214010236", "0202031454"), 300)
        x.item("Teste de hepatite C", feitos("0202031489", "0214010309"), 300)
        x.item("Vacina dTpa, visitas domiciliares e saúde bucal")
        sugerir("Pré-natal", 90, "0202020380", "0202010473", "0202050017", "0202080080")
        sugerir("Pré-natal", 90, "0214010252", "0214010279", "0214010236", "0202031489")
        sugerir("Pré-natal", 300, "0202120023", "0202120082")
    if tem(("T89", "T90"), ("E10", "E11", "E14")):
        x = linha("Diabetes (C4)", "nota-metodologica-c4-cuidado-da-pessoa-com-diabetes")
        x.item("Consulta médica ou de enfermagem em 6 meses", h["consultas"], 183)
        x.item("Pressão arterial em 6 meses", h["pa"], 183)
        x.item("Peso e altura em 12 meses", h["antropometria"], 365)
        x.item("Hemoglobina glicada em 12 meses", feitos("0202010503", "ABEX008"), 365)
        x.item("Exame dos pés em 12 meses", feitos("0301040095"), 365)
        x.item("2 visitas domiciliares em 12 meses")
        sugerir("Diabetes", 365, "0202010503", "0202010317", "0202010295", "0202010279", "0202010678", "0202050092")
    if tem(("K86", "K87"), ("I10", "I11", "I12", "I13", "I15")):
        x = linha("Hipertensão (C5)", "nota-metodologica-c5-cuidado-da-pessoa-com-hipertensao")
        x.item("Consulta médica ou de enfermagem em 6 meses", h["consultas"], 183)
        x.item("Pressão arterial em 6 meses", h["pa"], 183)
        x.item("Peso e altura em 12 meses", h["antropometria"], 365)
        x.item("2 visitas domiciliares em 12 meses")
        sugerir("Hipertensão", 365, "0202010600", "0202010635", "0202010317", "0202010120", "0202010473")
        sugerir("Hipertensão", 365, "0202010295", "0202010279", "0202010678", "0202050017", "0202050092", "0211020036")
    if idade is not None and idade >= 60:
        x = linha("Pessoa idosa (C6)", "nota-metodologica-c6-cuidado-da-pessoa-idosa")
        x.item("Consulta médica ou de enfermagem em 12 meses", h["consultas"], 365)
        x.item("Peso e altura em 12 meses", h["antropometria"], 365)
        x.item("2 visitas domiciliares e vacina contra gripe")
    if pessoa.sexo == "F" and idade is not None and 9 <= idade <= 69:
        x = linha("Prevenção do câncer (C7)", "nota-metodologica-c7-cuidado-da-mulher-na-prevencao-do-cancer")
        if 25 <= idade <= 64:
            exame = feitos("0203010086", "0203010019", "0201020033")
            molecular = [d for d in feitos("0202100251") if d >= hoje - timedelta(days=1826)]
            x.item("Rastreamento do colo do útero em 36 meses", exame + [hoje for _ in molecular[:1]], 1096)
            if not molecular:
                sugerir("Rastreamento do colo do útero", 1096, "0203010086")
        if idade <= 14:
            x.item("Vacina HPV")
        if idade >= 14:
            x.item("Atendimento em saúde sexual e reprodutiva em 12 meses", h["ssr"], 365)
        if idade >= 50:
            x.item("Mamografia de rastreamento em 24 meses", feitos("0204030188", "0204030030"), 730)
            sugerir("Rastreamento do câncer de mama", 730, "0204030188")
    outras = [(nome, PLATAFORMA) for nome, ciaps, cids in OUTRAS if tem(ciaps, cids)]
    return {
        "linhas": linhas,
        "outras": outras,
        "exames_sugeridos": list(sugeridos.values()),
        "exames_feitos": h["exames"],
    }
