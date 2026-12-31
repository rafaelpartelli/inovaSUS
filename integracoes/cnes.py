"""Leitura do XML do CNES (ImportarXMLCNES, versão 3.x, baixado no e-Gestor) e gravação dos cadastros.

O arquivo traz CPF e Cartão SUS de profissionais: nunca vai para log, trilha ou repositório.
"""

import io
import re
import xml.etree.ElementTree as ET
import zipfile

from django.core.exceptions import ValidationError
from django.utils import timezone

from nucleo.cripto import indice
from nucleo.models import Equipe, Estabelecimento, Lotacao, Microarea, Profissional
from nucleo.validadores import so_digitos, validar_cnpj, validar_cns, validar_cpf

TAMANHO_MAXIMO = 30 * 1024 * 1024
TIPO_UNIDADE = {
    "01": "ubs", "02": "ubs", "15": "ubs", "05": "hospital", "07": "hospital", "20": "urgencia", "21": "urgencia",
    "73": "urgencia", "70": "caps", "04": "especializada", "36": "especializada", "43": "farmacia",
    "39": "laboratorio", "50": "vigilancia", "68": "gestao",
}  # fmt: skip
TIPO_EQUIPE = {
    "70": "esf", "76": "eap", "71": "esb", "72": "emulti", "73": "ecr", "74": "eapp", "22": "emad", "23": "emad",
    "46": "emad",
}  # fmt: skip


def _xml_do_arquivo(conteudo):
    if not conteudo.startswith(b"PK"):
        return conteudo
    try:
        with zipfile.ZipFile(io.BytesIO(conteudo)) as z:
            itens = [i for i in z.infolist() if i.filename.lower().endswith(".xml")]
            if len(itens) != 1 or itens[0].file_size > TAMANHO_MAXIMO:
                raise ValueError("O .zip precisa ter um único XML de até 30 MB.")
            return z.read(itens[0])
    except zipfile.BadZipFile:
        raise ValueError("Arquivo .zip danificado.") from None


def ler(conteudo):
    """Devolve só o que o sistema usa. Levanta ValueError com mensagem para a tela."""
    xml = _xml_do_arquivo(conteudo)
    # Recusa definições internas (ataques de expansão de entidades).
    if b"<!DOCTYPE" in xml or b"<!ENTITY" in xml or b"\x00" in xml:
        raise ValueError("Arquivo recusado: não é um XML do CNES.")
    try:
        raiz = ET.fromstring(xml)
    except ET.ParseError:
        raise ValueError("O XML está incompleto ou danificado.") from None
    identificacao = raiz.find("IDENTIFICACAO")
    if raiz.tag != "ImportarXMLCNES" or identificacao is None:
        raise ValueError("Este não é o XML do CNES para o e-SUS (ImportarXMLCNES).")

    def limpo(e, nome, tamanho=160):
        return " ".join((e.get(nome) or "").split())[:tamanho]

    estabelecimentos = []
    for e in identificacao.iter("DADOS_GERAIS_ESTABELECIMENTOS"):
        estabelecimentos.append(
            {
                "cnes": so_digitos(e.get("CNES", "")),
                "nome": limpo(e, "NM_FANTA"),
                "tipo": TIPO_UNIDADE.get(e.get("TP_UNID_ID", ""), "outro"),
                "cnpj": limpo(e, "CNPJ", 18),
                "equipes": [
                    {
                        "ine": so_digitos(q.get("CO_INE", "")),
                        "nome": limpo(q, "NM_REFERENCIA", 120) or limpo(q, "DS_EQUIPE", 120),
                        "tipo": TIPO_EQUIPE.get(q.get("TP_EQUIPE", ""), "outra"),
                        "ativa": not limpo(q, "DT_DESATIVACAO"),
                    }
                    for q in e.iter("DADOS_EQUIPES")
                ],
            }
        )
    profissionais = []
    for p in identificacao.iter("DADOS_PROFISSIONAIS"):
        lotacoes = {
            (
                so_digitos(x.get("CNES", "")),
                so_digitos(x.get("CO_INE", "")),
                (x.get("CO_CBO") or "").strip(),
                so_digitos(x.get("MICROAREA", "")),
            )
            for x in p.iter("DADOS_LOTACOES")
        }
        profissionais.append(
            {
                "nome": limpo(p, "NM_PROF"),
                "cpf": so_digitos(p.get("CPF_PROF", "")),
                "cns": so_digitos(p.get("CO_CNS", "")),
                "conselho": " ".join(filter(None, [limpo(p, "NU_REGISTRO", 30), limpo(p, "SG_UF_EMIS", 2)])),
                "lotacoes": sorted(lotacoes),
            }
        )
    if not estabelecimentos:
        raise ValueError("O arquivo não traz estabelecimentos.")
    return {
        "ibge": so_digitos(identificacao.get("CO_IBGE_MUN", "")),
        "data": limpo(identificacao, "DATA", 10),
        "estabelecimentos": estabelecimentos,
        "profissionais": profissionais,
    }


def _valido(validador, valor):
    try:
        validador(valor)
    except ValidationError:
        return False
    return True


def aplicar(municipio, dados, encerrar_ausentes=False):
    """Cria ou atualiza. Nada é apagado. Devolve as contagens e o que foi ignorado."""
    if not dados["ibge"] or dados["ibge"][:6] != municipio.ibge[:6]:
        raise ValueError(
            f"O arquivo é do município {dados['ibge'] or 'sem código'} e este sistema é de {municipio.ibge}."
        )
    n = dict.fromkeys(
        ["unidades_novas", "unidades_atualizadas", "equipes_novas", "equipes_atualizadas", "profissionais_novos",
         "profissionais_existentes", "lotacoes_novas", "lotacoes_encerradas", "microareas_novas"], 0
    )  # fmt: skip
    ignorados = []
    base = {"municipio": municipio}
    unidades, equipes = {}, {}
    for e in dados["estabelecimentos"]:
        if len(e["cnes"]) != 7:
            ignorados.append(f"Estabelecimento sem CNES válido: {e['nome']}")
            continue
        item = Estabelecimento.objects.filter(cnes=e["cnes"], **base).first()
        n["unidades_atualizadas" if item else "unidades_novas"] += 1
        item = item or Estabelecimento(cnes=e["cnes"], **base)
        item.nome, item.tipo, item.ativo = e["nome"] or e["cnes"], e["tipo"], True
        item.cnpj = e["cnpj"] if _valido(validar_cnpj, e["cnpj"]) else item.cnpj
        item.save()
        unidades[e["cnes"]] = item
        for q in e["equipes"]:
            if len(q["ine"]) != 10:
                ignorados.append(f"Equipe sem INE válido em {item.nome}")
                continue
            equipe = Equipe.objects.filter(ine=q["ine"], **base).first()
            n["equipes_atualizadas" if equipe else "equipes_novas"] += 1
            equipe = equipe or Equipe(ine=q["ine"], **base)
            if q["ine"] in equipes:
                ignorados.append(f"INE {q['ine']} aparece em mais de uma unidade no arquivo; ficou a última.")
            equipe.estabelecimento, equipe.tipo, equipe.ativa = item, q["tipo"], q["ativa"]
            equipe.nome = q["nome"] or q["ine"]
            equipe.save()
            equipes[q["ine"]] = equipe

    novas, vigentes = [], set()
    for p in dados["profissionais"]:
        if not (p["nome"] and _valido(validar_cpf, p["cpf"])):
            ignorados.append(f"Profissional sem CPF válido: {p['nome'] or 'sem nome'}")
            continue
        profissional = Profissional.objects.filter(cpf_indice=indice(p["cpf"], municipio.pk, "cpf"), **base).first()
        n["profissionais_existentes" if profissional else "profissionais_novos"] += 1
        profissional = profissional or Profissional(cpf=p["cpf"], **base)
        profissional.nome, profissional.ativo = p["nome"], True
        profissional.conselho = p["conselho"] or profissional.conselho
        cns = p["cns"] if _valido(validar_cns, p["cns"]) else ""
        de_outro = Profissional.objects.filter(cns_indice=indice(cns, municipio.pk, "cns"), **base)
        if cns and not de_outro.exclude(pk=profissional.pk).exists():
            profissional.cns = cns
        profissional.save()

        atuais = {
            (x.estabelecimento_id, x.equipe_id, x.cbo): x.pk
            for x in Lotacao.objects.filter(profissional=profissional, fim__isnull=True, **base)
        }
        for cnes, ine, cbo, microarea in p["lotacoes"]:
            unidade, equipe = unidades.get(cnes), equipes.get(ine)
            if not (unidade and re.fullmatch(r"[0-9]{6}", cbo)):
                ignorados.append(f"Lotação sem unidade ou CBO válido: {profissional.nome}")
                continue
            if equipe and equipe.estabelecimento_id != unidade.pk:
                equipe = None
            chave = (unidade.pk, equipe.pk if equipe else None, cbo)
            if chave in atuais:
                vigentes.add(atuais[chave])
            else:
                atuais[chave] = None
                novas.append(
                    Lotacao(profissional=profissional, estabelecimento=unidade, equipe=equipe, cbo=cbo, **base)
                )
            if equipe and len(microarea) == 2:
                area, criada = Microarea.objects.get_or_create(equipe=equipe, codigo=microarea, defaults=base)
                n["microareas_novas"] += criada
                if cbo == "515105" and not area.agente_id:
                    area.agente = profissional
                    area.save()

    if encerrar_ausentes:
        hoje = timezone.localdate()
        antigas = Lotacao.objects.filter(
            fim__isnull=True, inicio__lte=hoje, estabelecimento__in=unidades.values(), **base
        )
        n["lotacoes_encerradas"] = antigas.exclude(pk__in=vigentes).update(fim=hoje)
    Lotacao.objects.bulk_create(novas, batch_size=500)
    n["lotacoes_novas"] = len(novas)
    return n, sorted(set(ignorados))[:50]
