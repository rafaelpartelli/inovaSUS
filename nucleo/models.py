"""Cadastros base (Fase 0): pessoa, estabelecimento, equipe, profissional,
território, usuário, acesso e trilha de auditoria."""

import unicodedata
from datetime import timedelta

from django.contrib.auth.models import AbstractUser
from django.core.exceptions import ValidationError
from django.core.validators import RegexValidator
from django.db import models
from django.db.models import Q
from django.utils import timezone

from .cripto import CampoCifrado, indice
from .validadores import normalizar_cnpj, so_digitos, validar_cnpj, validar_cns, validar_cpf


def digitos(tamanho, nome):
    return RegexValidator(rf"^[0-9]{{{tamanho}}}$", f"{nome} precisa ter {tamanho} números.")


def nome_para_busca(nome):
    sem_acento = unicodedata.normalize("NFKD", nome or "").encode("ascii", "ignore").decode()
    return " ".join(sem_acento.lower().split())


class Municipio(models.Model):
    ibge = models.CharField("código IBGE", max_length=7, unique=True, validators=[digitos(7, "O código IBGE")])
    nome = models.CharField(max_length=120)
    uf = models.CharField("UF", max_length=2)

    def __str__(self):
        return f"{self.nome}/{self.uf}"


class DoMunicipio(models.Model):
    """Toda tabela com dado do município. O PostgreSQL filtra por esta coluna (RLS)."""

    municipio = models.ForeignKey(Municipio, on_delete=models.PROTECT, editable=False, related_name="+")
    criado_em = models.DateTimeField(auto_now_add=True)
    atualizado_em = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class Identificado(DoMunicipio):
    """CPF e CNS cifrados, com índice cego para busca e unicidade."""

    cpf = CampoCifrado("CPF", blank=True, validators=[validar_cpf])
    cns = CampoCifrado("Cartão SUS (CNS)", blank=True, validators=[validar_cns])
    cpf_indice = models.CharField(max_length=64, null=True, editable=False)
    cns_indice = models.CharField(max_length=64, null=True, editable=False)

    class Meta:
        abstract = True

    def normalizar_documentos(self):
        self.cpf = so_digitos(self.cpf)
        self.cns = so_digitos(self.cns)
        self.cpf_indice = indice(self.cpf, self.municipio_id, "cpf")
        self.cns_indice = indice(self.cns, self.municipio_id, "cns")

    def validar_documentos_unicos(self):
        erros = {}
        self.normalizar_documentos()
        outros = type(self).objects.filter(municipio_id=self.municipio_id).exclude(pk=self.pk)
        for campo in ("cpf", "cns"):
            chave = getattr(self, f"{campo}_indice")
            if chave and outros.filter(**{f"{campo}_indice": chave}).exists():
                erros[campo] = f"Já existe cadastro com este {campo.upper()}. Busque antes de criar outro."
        if erros:
            raise ValidationError(erros)

    def save(self, *args, **kwargs):
        self.normalizar_documentos()
        super().save(*args, **kwargs)


class Estabelecimento(DoMunicipio):
    class Tipo(models.TextChoices):
        UBS = "ubs", "Unidade Básica de Saúde"
        HOSPITAL = "hospital", "Hospital"
        URGENCIA = "urgencia", "Pronto atendimento ou UPA"
        CAPS = "caps", "CAPS"
        ESPECIALIZADA = "especializada", "Ambulatório especializado"
        FARMACIA = "farmacia", "Farmácia"
        LABORATORIO = "laboratorio", "Laboratório"
        VIGILANCIA = "vigilancia", "Vigilância em saúde"
        GESTAO = "gestao", "Secretaria ou unidade de gestão"
        CAF = "caf", "Central de Abastecimento Farmacêutico"
        OUTRO = "outro", "Outro"

    cnes = models.CharField("CNES", max_length=7, validators=[digitos(7, "O CNES")])
    nome = models.CharField(max_length=160)
    tipo = models.CharField(max_length=20, choices=Tipo)
    cnpj = models.CharField("CNPJ", max_length=18, blank=True, validators=[validar_cnpj])
    # Saem no cabeçalho dos documentos; a receita de controle especial exige os dois.
    endereco = models.CharField("endereço completo", max_length=200, blank=True)
    telefone = models.CharField(max_length=20, blank=True)
    ativo = models.BooleanField(default=True)

    class Meta:
        ordering = ["nome"]
        constraints = [models.UniqueConstraint(fields=["municipio", "cnes"], name="estab_cnes_unico")]

    def __str__(self):
        return f"{self.nome} (CNES {self.cnes})"

    def clean_fields(self, exclude=None):
        self.cnpj = normalizar_cnpj(self.cnpj)
        super().clean_fields(exclude=exclude)


class Equipe(DoMunicipio):
    class Tipo(models.TextChoices):
        ESF = "esf", "Saúde da Família (eSF)"
        EAP = "eap", "Atenção Primária (eAP)"
        ESB = "esb", "Saúde Bucal (eSB)"
        EMULTI = "emulti", "Multiprofissional (eMulti)"
        ECR = "ecr", "Consultório na Rua"
        EAPP = "eapp", "Atenção Primária Prisional"
        EMAD = "emad", "Atenção Domiciliar (EMAD ou EMAP)"
        OUTRA = "outra", "Outra"

    estabelecimento = models.ForeignKey(Estabelecimento, on_delete=models.PROTECT)
    ine = models.CharField("INE", max_length=10, validators=[digitos(10, "O INE")])
    nome = models.CharField(max_length=120)
    tipo = models.CharField(max_length=10, choices=Tipo)
    ativa = models.BooleanField(default=True)

    class Meta:
        ordering = ["nome"]
        constraints = [models.UniqueConstraint(fields=["municipio", "ine"], name="equipe_ine_unico")]

    def __str__(self):
        return f"{self.nome} (INE {self.ine})"


class Profissional(Identificado):
    nome = models.CharField("nome completo", max_length=160)
    conselho = models.CharField("registro no conselho", max_length=40, blank=True)
    ativo = models.BooleanField(default=True)

    class Meta:
        ordering = ["nome"]
        constraints = [
            models.UniqueConstraint(fields=["municipio", "cpf_indice"], name="prof_cpf_unico"),
            models.UniqueConstraint(fields=["municipio", "cns_indice"], name="prof_cns_unico"),
        ]

    def __str__(self):
        return self.nome

    def clean(self):
        self.validar_documentos_unicos()
        if not self.cpf:
            raise ValidationError({"cpf": "Informe o CPF do profissional."})


class Lotacao(DoMunicipio):
    """Onde o profissional trabalha, em qual equipe, com qual CBO e carga horária."""

    profissional = models.ForeignKey(Profissional, on_delete=models.PROTECT, related_name="lotacoes")
    estabelecimento = models.ForeignKey(Estabelecimento, on_delete=models.PROTECT)
    equipe = models.ForeignKey(Equipe, on_delete=models.PROTECT, null=True, blank=True)
    cbo = models.CharField("CBO", max_length=6, validators=[digitos(6, "O CBO")])
    # O XML do CNES para o e-SUS não traz a carga horária.
    carga_horaria = models.PositiveSmallIntegerField("horas por semana", null=True, blank=True)
    inicio = models.DateField("início", default=timezone.localdate)
    fim = models.DateField(null=True, blank=True)

    class Meta:
        verbose_name = "lotação"
        ordering = ["profissional__nome", "-inicio"]
        constraints = [
            models.CheckConstraint(condition=Q(carga_horaria__gte=1, carga_horaria__lte=60), name="lotacao_carga"),
            models.CheckConstraint(
                condition=Q(fim__isnull=True) | Q(fim__gte=models.F("inicio")), name="lotacao_datas"
            ),
        ]

    def __str__(self):
        return f"{self.profissional} em {self.estabelecimento.nome}"

    def clean(self):
        if self.equipe_id and self.equipe.estabelecimento_id != self.estabelecimento_id:
            raise ValidationError({"equipe": "Esta equipe é de outro estabelecimento."})


class Microarea(DoMunicipio):
    equipe = models.ForeignKey(Equipe, on_delete=models.PROTECT)
    codigo = models.CharField("código", max_length=2, validators=[digitos(2, "O código da microárea")])
    agente = models.ForeignKey(
        Profissional, on_delete=models.PROTECT, null=True, blank=True, verbose_name="agente comunitário"
    )

    class Meta:
        verbose_name = "microárea"
        ordering = ["equipe__nome", "codigo"]
        constraints = [models.UniqueConstraint(fields=["equipe", "codigo"], name="microarea_unica")]

    def __str__(self):
        return f"Microárea {self.codigo}, {self.equipe.nome}"


class Domicilio(DoMunicipio):
    microarea = models.ForeignKey(Microarea, on_delete=models.PROTECT, verbose_name="microárea")
    logradouro = models.CharField(max_length=160)
    numero = models.CharField("número", max_length=12, blank=True)
    complemento = models.CharField(max_length=60, blank=True)
    bairro = models.CharField(max_length=80, blank=True)
    zona = models.CharField(max_length=6, choices=[("urbana", "Urbana"), ("rural", "Rural")], default="urbana")

    class Meta:
        verbose_name = "domicílio"
        ordering = ["logradouro", "numero"]

    def __str__(self):
        return f"{self.logradouro}, {self.numero or 's/n'} {self.bairro}".strip()


class Pessoa(Identificado):
    class Sexo(models.TextChoices):
        FEMININO = "F", "Feminino"
        MASCULINO = "M", "Masculino"
        INDETERMINADO = "I", "Intersexo ou indeterminado"

    class RacaCor(models.TextChoices):
        BRANCA = "branca", "Branca"
        PRETA = "preta", "Preta"
        PARDA = "parda", "Parda"
        AMARELA = "amarela", "Amarela"
        INDIGENA = "indigena", "Indígena"
        SEM_INFORMACAO = "sem_informacao", "Sem informação"

    class SemDocumento(models.TextChoices):
        URGENCIA = "urgencia", "Atendimento de urgência"
        NAO_POSSUI = "nao_possui", "Não possui documento"
        NAO_TROUXE = "nao_trouxe", "Não trouxe no momento"
        ESTRANGEIRO = "estrangeiro", "Estrangeiro sem CPF"
        POVOS = "povos", "Indígena ou ribeirinho sem CPF"
        RECEM_NASCIDO = "recem_nascido", "Recém-nascido"
        DESACORDADO = "desacordado", "Desacordado, sem documentos"
        RUA = "rua", "Em situação de rua sem documentos"
        RECUSA = "recusa", "Recusa cultural ou religiosa"
        TURISTA = "turista", "Estrangeiro em trânsito"
        CRIANCA = "crianca", "Criança sem documentação emitida"
        COMPULSORIA = "compulsoria", "Internação compulsória"
        MIGRANTE = "migrante", "Migrante ou refugiado em regularização"
        CALAMIDADE = "calamidade", "Calamidade ou desastre"

    nome = models.CharField("nome civil", max_length=160)
    nome_social = models.CharField(max_length=160, blank=True)
    nome_busca = models.CharField(max_length=330, editable=False)
    nascimento = models.DateField("data de nascimento", null=True, blank=True)
    sexo = models.CharField(max_length=1, choices=Sexo)
    raca_cor = models.CharField("raça/cor (autodeclarada)", max_length=15, choices=RacaCor)
    etnia = models.CharField("povo ou etnia indígena", max_length=80, blank=True)
    nome_mae = models.CharField("nome da mãe", max_length=160, blank=True)
    telefone = models.CharField(max_length=20, blank=True)
    pessoa_com_deficiencia = models.BooleanField(default=False)
    situacao_de_rua = models.BooleanField("em situação de rua", default=False)
    sem_documento_motivo = models.CharField("motivo de não haver CPF", max_length=15, choices=SemDocumento, blank=True)
    regularizar_ate = models.DateField(null=True, blank=True, editable=False)
    domicilio = models.ForeignKey(Domicilio, on_delete=models.PROTECT, null=True, blank=True, verbose_name="domicílio")

    class Meta:
        ordering = ["nome"]
        indexes = [models.Index(fields=["municipio", "nome_busca"], name="pessoa_nome_idx")]
        constraints = [
            models.UniqueConstraint(fields=["municipio", "cpf_indice"], name="pessoa_cpf_unico"),
            models.UniqueConstraint(fields=["municipio", "cns_indice"], name="pessoa_cns_unico"),
        ]

    def __str__(self):
        return self.nome_social or self.nome

    def clean(self):
        self.validar_documentos_unicos()
        erros = {}
        if not self.cpf and not self.sem_documento_motivo:
            erros["sem_documento_motivo"] = "Sem CPF, informe o motivo. O atendimento não é negado."
        if self.nascimento and self.nascimento > timezone.localdate():
            erros["nascimento"] = "A data de nascimento não pode estar no futuro."
        if self.etnia and self.raca_cor != self.RacaCor.INDIGENA:
            erros["etnia"] = "Preencha etnia somente para pessoa indígena."
        if erros:
            raise ValidationError(erros)

    @property
    def idade(self):
        if not self.nascimento:
            return None
        hoje = timezone.localdate()
        return (
            hoje.year - self.nascimento.year - ((hoje.month, hoje.day) < (self.nascimento.month, self.nascimento.day))
        )

    def possiveis_duplicados(self):
        if not (self.nome and self.nascimento):
            return Pessoa.objects.none()
        return Pessoa.objects.filter(
            municipio_id=self.municipio_id,
            nascimento=self.nascimento,
            nome_busca__startswith=nome_para_busca(self.nome),
        ).exclude(pk=self.pk)

    def save(self, *args, **kwargs):
        self.nome_busca = " | ".join(filter(None, map(nome_para_busca, [self.nome, self.nome_social])))
        if self.cpf:
            self.sem_documento_motivo, self.regularizar_ate = "", None
        elif not self.regularizar_ate:
            # Cadastro temporário com prazo de um ano para regularizar.
            self.regularizar_ate = timezone.localdate() + timedelta(days=365)
        super().save(*args, **kwargs)


class Usuario(AbstractUser):
    """Conta de acesso. Fica fora do RLS porque é lida antes do login."""

    municipio = models.ForeignKey(Municipio, on_delete=models.PROTECT, null=True)
    profissional_id_ref = models.BigIntegerField("profissional", null=True, blank=True)
    totp_segredo = CampoCifrado(blank=True, editable=False)
    totp_ultimo_passo = models.BigIntegerField(default=0, editable=False)
    falhas_de_acesso = models.PositiveSmallIntegerField(default=0, editable=False)
    bloqueado_ate = models.DateTimeField(null=True, blank=True, editable=False)


class Atribuicao(DoMunicipio):
    """Perfil de um usuário, limitado a um estabelecimento quando couber."""

    usuario = models.ForeignKey(Usuario, on_delete=models.PROTECT, related_name="atribuicoes")
    perfil = models.CharField(max_length=20)
    estabelecimento = models.ForeignKey(Estabelecimento, on_delete=models.PROTECT, null=True, blank=True)
    # Sem unidade fixa, a pessoa escolhe ao entrar uma unidade deste local de trabalho.
    area = models.CharField(
        "local de trabalho",
        max_length=10,
        blank=True,
        choices=[("aps", "APS"), ("hospital", "PS/Hospital"), ("caf", "CAF")],
    )
    cbo = models.CharField("CBO", max_length=6, blank=True, validators=[digitos(6, "O CBO")])
    inicio = models.DateField("início", default=timezone.localdate)
    fim = models.DateField(null=True, blank=True)

    class Meta:
        verbose_name = "atribuição de perfil"
        ordering = ["usuario__username"]

    def clean(self):
        from .acesso import PERFIS

        perfil = PERFIS.get(self.perfil)
        if perfil and perfil.exige_estabelecimento and not (self.estabelecimento_id or self.area):
            raise ValidationError({"estabelecimento": "Informe o estabelecimento ou o local de trabalho."})


class RegistroAuditoria(models.Model):
    """Trilha que só aceita inclusão. O hash encadeado é calculado no banco."""

    municipio = models.ForeignKey(Municipio, on_delete=models.PROTECT, related_name="+")
    quando = models.DateTimeField(default=timezone.now)
    usuario_id_ref = models.BigIntegerField()
    usuario_login = models.CharField(max_length=150)
    acao = models.CharField("ação", max_length=30)
    objeto_tipo = models.CharField(max_length=30, blank=True)
    objeto_id = models.BigIntegerField(null=True)
    justificativa = models.CharField(max_length=300, blank=True)
    ip = models.GenericIPAddressField(null=True)
    detalhe = models.CharField(max_length=300, blank=True)
    hash_anterior = models.CharField(max_length=64, blank=True, editable=False)
    hash = models.CharField(max_length=64, blank=True, editable=False)

    class Meta:
        ordering = ["-id"]
