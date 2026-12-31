"""API do núcleo, documentada em OpenAPI (/api/v1/openapi.json).

Usa a mesma sessão, o mesmo segundo fator, as mesmas permissões e a mesma trilha das telas.
"""

from datetime import date

from ninja import NinjaAPI, Schema
from ninja.security import SessionAuth

from .acesso import exige_segundo_fator, pessoas_visiveis, pode, so_a_propria_microarea
from .auditoria import registrar
from .cripto import indice
from .forms import PessoaForm
from .models import Equipe, Estabelecimento
from .validadores import so_digitos


class Sessao(SessionAuth):
    def authenticate(self, request, key):
        usuario = super().authenticate(request, key)
        if usuario and exige_segundo_fator(usuario) and not request.session.get("segundo_fator"):
            return None
        return usuario


api = NinjaAPI(title="inovaSUS", version="0.1.0", auth=Sessao(), docs_url=None)


class Erro(Schema):
    erro: str | dict


class EstabelecimentoSaida(Schema):
    id: int
    cnes: str
    nome: str
    tipo: str
    ativo: bool


class EquipeSaida(Schema):
    id: int
    ine: str
    nome: str
    tipo: str
    estabelecimento_id: int
    ativa: bool


class Documento(Schema):
    cpf: str = ""
    cns: str = ""


class PessoaEntrada(Schema):
    nome: str
    sexo: str
    raca_cor: str
    nome_social: str = ""
    cpf: str = ""
    cns: str = ""
    sem_documento_motivo: str = ""
    nascimento: date | None = None
    etnia: str = ""
    nome_mae: str = ""
    telefone: str = ""
    domicilio: int | None = None
    pessoa_com_deficiencia: bool = False
    situacao_de_rua: bool = False
    outra_pessoa: bool = False


class PessoaSaida(Schema):
    id: int
    nome: str
    nome_social: str
    nascimento: date | None
    sexo: str


SEM_PERMISSAO = (403, {"erro": "Seu perfil não permite esta ação."})


@api.get("/estabelecimentos", response={200: list[EstabelecimentoSaida], 403: Erro})
def estabelecimentos(request):
    if not pode(request.auth, "estabelecimento.ver"):
        return SEM_PERMISSAO
    return 200, Estabelecimento.objects.filter(municipio_id=request.auth.municipio_id)


@api.get("/equipes", response={200: list[EquipeSaida], 403: Erro})
def equipes(request):
    if not pode(request.auth, "equipe.ver"):
        return SEM_PERMISSAO
    return 200, Equipe.objects.filter(municipio_id=request.auth.municipio_id)


@api.post("/pessoas/busca", response={200: list[PessoaSaida], 403: Erro})
def buscar_pessoa(request, documento: Documento):
    """Busca por documento exato. Usa POST para o documento não ficar em log de endereço."""
    usuario = request.auth
    if not (pode(usuario, "pessoa.ver") or pode(usuario, "pessoa.ver_microarea")):
        return SEM_PERMISSAO
    visiveis = pessoas_visiveis(usuario)
    encontradas = []
    for campo, valor in (("cpf", so_digitos(documento.cpf)), ("cns", so_digitos(documento.cns))):
        if valor:
            encontradas = list(visiveis.filter(**{f"{campo}_indice": indice(valor, usuario.municipio_id, campo)}))
            break
    for pessoa in encontradas:
        registrar(request, "leu", pessoa, detalhe="api")
    return 200, encontradas


@api.post("/pessoas", response={201: PessoaSaida, 403: Erro, 422: Erro})
def criar_pessoa(request, entrada: PessoaEntrada):
    usuario = request.auth
    if not pode(usuario, "pessoa.editar"):
        return SEM_PERMISSAO
    form = PessoaForm(entrada.dict(), municipio_id=usuario.municipio_id)
    if so_a_propria_microarea(usuario):
        campo = form.fields["domicilio"]
        campo.queryset = campo.queryset.filter(microarea__agente_id=usuario.profissional_id_ref)
        campo.required = True
    if not form.is_valid():
        return 422, {"erro": form.errors.get_json_data()}
    pessoa = form.save()
    registrar(request, "criou", pessoa, detalhe="api")
    return 201, pessoa
