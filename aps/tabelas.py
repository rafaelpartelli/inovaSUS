"""Tabelas do leiaute LEDI APS (versão 8.7.5 da documentação, consultada em 31/12/2026).

Ficha de Atendimento Individual e dicionário de referências, em
integracao.esusaps.bridge.ufsc.tech. Os códigos são os do leiaute, para o envio
futuro ao Siaps não exigir conversão. O momento da glicemia e o risco do
encaminhamento guardam o rótulo: o código oficial deles não foi confirmado.
"""

TIPO_ATENDIMENTO = [
    ("1", "Consulta agendada programada / cuidado continuado"),
    ("2", "Consulta agendada"),
    ("4", "Escuta inicial / orientação"),
    ("5", "Consulta no dia"),
    ("6", "Atendimento de urgência"),
]
LOCAL = [
    ("1", "UBS"),
    ("2", "Unidade móvel"),
    ("3", "Rua"),
    ("4", "Domicílio"),
    ("5", "Escola / creche"),
    ("6", "Outros"),
    ("7", "Polo (academia da saúde)"),
    ("8", "Instituição / abrigo"),
    ("9", "Unidade prisional ou congênere"),
    ("10", "Unidade socioeducativa"),
    ("16", "UBSI"),
    ("17", "UBSI fluvial"),
    ("18", "Sede de polo base tipo I"),
    ("19", "CASAI"),
]
CONDUTA = [
    ("1", "Retorno para consulta agendada"),
    ("2", "Retorno para cuidado continuado / programado"),
    ("12", "Agendamento para grupos"),
    ("14", "Agendamento para eMulti"),
    ("9", "Alta do episódio"),
    ("11", "Encaminhamento interno no dia"),
    ("4", "Encaminhamento para serviço especializado"),
    ("5", "Encaminhamento para CAPS"),
    ("6", "Encaminhamento para internação hospitalar"),
    ("7", "Encaminhamento para urgência"),
    ("8", "Encaminhamento para atenção domiciliar"),
    ("10", "Encaminhamento intersetorial"),
]
ALEITAMENTO = [("1", "Exclusivo"), ("2", "Predominante"), ("3", "Complementado"), ("4", "Inexistente")]
MODALIDADE_AD = [("1", "AD1"), ("2", "AD2"), ("3", "AD3")]
PARTICIPACAO = [
    ("2", "Presencial"),
    ("3", "Chamada de vídeo"),
    ("4", "Chamada de voz"),
    ("5", "E-mail"),
    ("6", "Mensagem"),
    ("7", "Outros"),
    ("1", "Não participou"),
]
SITUACAO_PROBLEMA = [("0", "Ativo"), ("1", "Latente"), ("2", "Resolvido")]
GLICEMIA_MOMENTO = [
    ("nao_especificado", "Não especificado"),
    ("jejum", "Jejum"),
    ("pre_prandial", "Pré-prandial"),
    ("pos_prandial", "Pós-prandial"),
]
RISCO_ENCAMINHAMENTO = [
    ("eletiva", "Eletiva"),
    ("prioritaria", "Prioritária"),
    ("urgencia", "Urgência"),
    ("emergencia", "Emergência"),
]

_ESPECIALIDADES = (
    "Acupuntura;Alergia e imunologia;Anestesiologia;Angiologia;Cirurgia oncológica;Cardiologia;Cirurgia cardíaca;"
    "Cirurgia geral;Cirurgia reparadora;Cirurgia pediátrica;Cirurgia plástica;Cirurgia torácica;Dermatologia;"
    "Saúde do trabalhador;Cirurgia vascular;Endocrinologia;Fisiatria;Gastroenterologia;Clínica geral;"
    "Genética médica;Geriatria;Ginecologia e obstetrícia;Cirurgia ginecológica;Uroginecologia;Hematologia;"
    "Homeopatia;Infectologia;Mastologia;Nefrologia;Cirurgia neurológica;Neurologia;Neuropediatria;Nutrologia;"
    "Oftalmologia;Cirurgia oftalmológica;Oncologia;Ortopedia;Traumatologia;Cirurgia ortopédica;"
    "Otorrinolaringologia;Cirurgia otorrinolaringológica;Proctologia;Pediatria;Neonatologia;Pneumologia;"
    "Tisiologia;Psiquiatria;Reumatologia;Urologia;Andrologia;Cirurgia urológica;Postectomia;Hepatologia;"
    "Reabilitação física;Fisioterapia;Nutrição;Fonoaudiologia;Terapia ocupacional;Psicologia;Sexologia;"
    "Assistência social;Odontologia"
)
ESPECIALIDADE = [(str(n), nome) for n, nome in enumerate(_ESPECIALIDADES.split(";"), start=1)]

SINAIS_IVCF = [
    ("Idade", "Idade"),
    ("PercepcaoSaude", "Percepção da saúde"),
    ("AvdInstrumental", "Atividades instrumentais da vida diária"),
    ("AvdBasica", "Atividades básicas da vida diária"),
    ("Cognicao", "Cognição"),
    ("Humor", "Humor"),
    ("AlcancePreensaoPinca", "Alcance, preensão e pinça"),
    ("CapAerobicaMuscular", "Capacidade aeróbica e muscular"),
    ("Marcha", "Marcha"),
    ("Continencia", "Continência"),
    ("Visao", "Visão"),
    ("Audicao", "Audição"),
    ("Comorbidade", "Comorbidades múltiplas"),
]

# Códigos do leiaute para os valores que a tela guarda por nome.
RISCO_CODIGO = {"emergencia": 0, "urgencia": 1, "prioritaria": 2, "eletiva": 3}
GLICEMIA_CODIGO = {"jejum": 0, "pos_prandial": 1, "pre_prandial": 2, "nao_especificado": 3}
JUSTIFICATIVA_CPF_CODIGO = {
    "desacordado": 2,
    "recem_nascido": 3,
    "povos": 4,
    "rua": 5,
    "recusa": 6,
    "turista": 7,
    "nao_possui": 8,
    "crianca": 9,
    "estrangeiro": 10,
    "compulsoria": 11,
    "migrante": 12,
    "calamidade": 13,
}

EMULTI = [
    ("1", "Avaliação / diagnóstico"),
    ("2", "Procedimentos clínicos terapêuticos"),
    ("3", "Prescrição terapêutica"),
]
RACIONALIDADE = [
    ("1", "Medicina tradicional chinesa"),
    ("2", "Antroposofia aplicada à saúde"),
    ("3", "Homeopatia"),
    ("4", "Fitoterapia"),
    ("5", "Ayurveda"),
    ("6", "Outra"),
]

VIA = [
    (str(n), nome)
    for n, nome in enumerate(
        (
            "Oral;Parenteral;Local;Outros;Bucal;Capilar;Dermatológica;Epidural;Inalatória;Inalatória por via nasal;"
            "Inalatória por via oral;Intra-arterial;Intra-articular;Intradérmica;Intramuscular;Intratecal;"
            "Intrauterina;Intravenosa;Irrigação;Nasal;Oftálmica;Otológica;Retal;Subcutânea;Sublingual;"
            "Transdérmica;Uretral;Vaginal"
        ).split(";")
    )
]
FREQUENCIA_TIPO = [("1", "Turno"), ("2", "Vezes"), ("3", "Intervalo em horas"), ("4", "Fracionada por turno")]
UNIDADE_TEMPO = [("1", "Dia(s)"), ("2", "Semana(s)"), ("3", "Mês(es)")]
DURACAO_MEDIDA = [*UNIDADE_TEMPO, ("4", "Indeterminado")]
TURNO = [("1", "Manhã"), ("2", "Tarde"), ("3", "Noite")]

# Atendimento odontológico (FichaAtendimentoOdontologico).
CBO_ODONTO = ("2232", "3224")
# Técnicos e auxiliares em saúde bucal não registram encaminhamento.
CBO_SEM_ENCAMINHAMENTO = ("322415", "322430", "322405", "322425")
TIPO_ATENDIMENTO_ODONTO = [t for t in TIPO_ATENDIMENTO if t[0] in ("2", "4", "5", "6")]
CONSULTA_ODONTO = [
    ("1", "Primeira consulta odontológica programática"),
    ("2", "Consulta de retorno"),
    ("4", "Consulta de manutenção"),
]
CONDUTA_ODONTO = [
    ("16", "Retorno para consulta agendada"),
    ("12", "Agendamento para outros profissionais da APS"),
    ("18", "Agendamento para eMulti"),
    ("14", "Agendamento para grupos"),
    ("15", "Tratamento concluído"),
    ("17", "Alta do episódio"),
    ("1", "Encaminhamento: pessoas com necessidades especiais"),
    ("2", "Encaminhamento: cirurgia bucomaxilofacial"),
    ("3", "Encaminhamento: endodontia"),
    ("4", "Encaminhamento: estomatologia"),
    ("5", "Encaminhamento: implantodontia"),
    ("6", "Encaminhamento: odontopediatria"),
    ("7", "Encaminhamento: ortodontia / ortopedia"),
    ("8", "Encaminhamento: periodontia"),
    ("9", "Encaminhamento: prótese dentária"),
    ("10", "Encaminhamento: radiologia"),
    ("11", "Encaminhamento: outros"),
]
# código da especialidade, nome, conduta que o leiaute exige junto
_ENCAMINHAMENTOS_ODONTO = [
    ("63", "Endodontia", "3"),
    ("64", "Paciente com necessidade especial", "1"),
    ("65", "Cirurgia bucomaxilofacial", "2"),
    ("66", "Odontologia bucomaxilofacial", "2"),
    ("67", "Estomatologia", "4"),
    ("68", "Implantodontia", "5"),
    ("69", "Odontopediatria", "6"),
    ("70", "Ortodontia", "7"),
    ("71", "Periodontia", "8"),
    ("72", "Prótese dentária", "9"),
    ("73", "Radiologia", "10"),
    ("74", "Dentística", "11"),
    ("75", "Disfunção temporomandibular", "11"),
    ("76", "Dor orofacial", "11"),
]
ESPECIALIDADE_ODONTO = [(c, n) for c, n, _ in _ENCAMINHAMENTOS_ODONTO]
CONDUTA_DA_ESPECIALIDADE = {c: k for c, _, k in _ENCAMINHAMENTOS_ODONTO}
FORNECIMENTO_ODONTO = [("1", "Escova dental"), ("2", "Creme dental"), ("3", "Fio dental")]
VIGILANCIA_BUCAL = [
    ("1", "Abscesso dentoalveolar"),
    ("2", "Alteração em tecidos moles"),
    ("3", "Dor de dente"),
    ("4", "Fendas ou fissuras labiopalatais"),
    ("5", "Fluorose moderada ou severa"),
    ("6", "Traumatismo dentoalveolar"),
    ("99", "Não identificado"),
]
# Quantidade máxima por código SIGTAP; o que não está aqui aceita só 1.
_ARCADA = (
    "0204010160 0307040011 0307040127 0307040178 0414010361 0414010388 0414020049 0414020057 0414020294 "
    "0404020445 0404020615 0404020623 0701070064 0701070072 0701070080 0701070099 0701070102 0701070110 "
    "0701070129 0701070137 0701070013 0701070170 0701070021 0701070161 0701070030"
).split()
_DENTE = (
    "0101020058 0101020066 0101020090 0204010217 0204010225 0307010015 0307010031 0307010066 0307010074 "
    "0307010082 0307010090 0307010104 0307010112 0307010120 0307010139 0307020010 0307020029 0307020037 "
    "0307020045 0307020053 0307020061 0307020070 0307020088 0307020096 0307020100 0307020118 0307040070 "
    "0307040089 0307040135 0307040143 0307040151 0307040160 0414020022 0414020073 0414020120 0414020138 "
    "0414020219 0414020243 0414020278 0414020367 0414020383 0414020405 0701070056 0701070145 0701070048 "
    "0701070153"
).split()
_SEXTANTE = ("0307030024 0307030032 0307030059 0414020030 0414020154 0414020146 0414020162 0414020375").split()
MAXIMO_PROCEDIMENTO = dict.fromkeys(_ARCADA, 2) | dict.fromkeys(_DENTE, 32) | dict.fromkeys(_SEXTANTE, 6)
PROCEDIMENTOS_ORTESE = frozenset(c for c in MAXIMO_PROCEDIMENTO if c.startswith("07")) | {"0701070048"}
ESCUTA_SIGTAP = "0301040079"


def _imagem(primeiro):
    nomes = ("Normal", "Sugestivo de infecção congênita", "Outras alterações", "Indeterminado")
    return [(str(primeiro + n), nome) for n, nome in enumerate(nomes)]


# Exames com resultado estruturado: código, nome e valores possíveis (faixa ou lista).
_OUVIDO = [("5", "Passou"), ("6", "Falhou")]
EXAMES_RESULTADO = {
    "0202010503": ("Hemoglobina glicada (%)", (0, 100)),
    "0211070270": ("Potencial evocado auditivo (orelhinha)", _OUVIDO),
    "0211070149": ("Emissões otoacústicas (orelhinha)", _OUVIDO),
    "0205020178": ("Ultrassonografia transfontanela", _imagem(7)),
    "0206010079": ("Tomografia do crânio", _imagem(11)),
    "0207010064": ("Ressonância do crânio", _imagem(15)),
    "0211060100": ("Fundo de olho", [("3", "Normal"), ("4", "Alterado")]),
    "ABEX022": ("Teste do olhinho", [("1", "Presente bilateral"), ("2", "Duvidoso ou ausente")]),
    "0202020509": ("Prova do laço", [("19", "Positivo"), ("20", "Negativo"), ("21", "Inconclusivo")]),
    "0202010295": ("Colesterol total (mg/dL)", (1, 10000)),
    "0202010279": ("Colesterol HDL (mg/dL)", (1, 10000)),
    "0202010287": ("Colesterol LDL (mg/dL)", (1, 10000)),
    "0202010678": ("Triglicerídeos (mg/dL)", (1, 10000)),
    "0202010317": ("Creatinina (mg/dL)", (0.1, 500)),
    "0202050025": ("Clearance de creatinina", (0.001, 1000)),
    "0205020143": ("Ultrassonografia obstétrica (idade gestacional)", "obstetrico"),
    "0205020151": ("Ultrassonografia obstétrica com doppler", "obstetrico"),
    "0205010059": ("Doppler de fluxo obstétrico", "obstetrico"),
}
