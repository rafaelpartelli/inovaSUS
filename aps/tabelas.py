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
RISCO_ENCAMINHAMENTO = [("eletiva", "Eletiva"), ("prioritaria", "Prioritária"), ("urgencia", "Urgência")]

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

# Sugestões para digitação. Qualquer código SIGTAP (10 números) é aceito.
EXAMES_COMUNS = [
    ("0202010503", "Hemoglobina glicada"),
    ("ABEX008", "Hemoglobina glicada"),
    ("ABEX002", "Colesterol total"),
    ("ABEX020", "Teste da orelhinha"),
]
PROCEDIMENTOS_COMUNS = [
    ("0301040095", "Exame do pé diabético"),
    ("0301100039", "Aferição de pressão arterial"),
]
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
