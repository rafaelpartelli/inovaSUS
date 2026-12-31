from django.contrib import messages
from django.contrib.auth import authenticate, login, logout, update_session_auth_hash
from django.contrib.auth.forms import PasswordChangeForm
from django.core.paginator import Paginator
from django.db import transaction
from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_GET, require_POST

from aps.regras import lotacoes_vigentes
from integracoes import config, govbr

from . import forms, indicadores, models, seguranca
from .acesso import (
    PERFIS,
    atribuicoes_vigentes,
    estabelecimentos_permitidos,
    exige_segundo_fator,
    pessoas_visiveis,
    pode,
    rotulo,
    so_a_propria_microarea,
)
from .auditoria import registrar
from .cripto import indice
from .decoradores import com_permissao, conectado, negar
from .tenant import definir_municipio
from .validadores import so_digitos


def entrar(request):
    form = forms.EntrarForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        conta = models.Usuario.objects.select_for_update().filter(username=form.cleaned_data["usuario"]).first()
        bloqueada = conta is not None and seguranca.esta_bloqueado(conta)
        usuario = None
        if not bloqueada:
            usuario = authenticate(request, username=form.cleaned_data["usuario"], password=form.cleaned_data["senha"])
        if usuario is not None and usuario.municipio_id:
            seguranca.zerar_falhas(usuario)
            login(request, usuario)
            definir_municipio(usuario.municipio_id)
            registrar(request, "entrou")
            destino = request.GET.get("next", "")
            if not url_has_allowed_host_and_scheme(destino, {request.get_host()}, request.is_secure()):
                destino = "inicio"
            return redirect("segundo_fator" if exige_segundo_fator(usuario) else destino)
        if conta is not None and conta.municipio_id:
            definir_municipio(conta.municipio_id)
            if not bloqueada:
                seguranca.contar_falha(conta)
            registrar(request, "entrada_recusada", usuario=conta)
        # Mesma mensagem para usuário inexistente, senha errada e conta bloqueada.
        messages.error(request, "Usuário ou senha inválidos, ou acesso bloqueado por alguns minutos.")
    return render(request, "nucleo/entrar.html", {"form": form})


@require_POST
def sair(request):
    if request.user.is_authenticated:
        registrar(request, "saiu")
    volta = request.session.get("govbr_saida")
    cfg = config.carregar(request.user.municipio_id) if volta else None
    logout(request)
    if volta:
        # Página intermediária: o CSP (form-action) barra redirecionar o formulário para fora.
        return render(request, "nucleo/saiu_govbr.html", {"saida": govbr.endereco_saida(cfg, volta)})
    return redirect("entrar")


def segundo_fator(request):
    usuario = request.user
    if not usuario.is_authenticated:
        return redirect("entrar")
    if request.session.get("segundo_fator"):
        return redirect("inicio")
    cadastrando = not usuario.totp_segredo
    if cadastrando:
        segredo = request.session.setdefault("totp_novo", seguranca.novo_segredo())
    else:
        segredo = usuario.totp_segredo
    form = forms.CodigoForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        conta = models.Usuario.objects.select_for_update().get(pk=usuario.pk)
        if not seguranca.esta_bloqueado(conta) and seguranca.conferir_codigo(
            conta, segredo, form.cleaned_data["codigo"]
        ):
            if cadastrando:
                conta.totp_segredo = segredo
                conta.save(update_fields=["totp_segredo"])
                request.session.pop("totp_novo", None)
                registrar(request, "cadastrou_2o_fator")
            seguranca.zerar_falhas(conta)
            request.session.cycle_key()
            request.session["segundo_fator"] = True
            return redirect("inicio")
        seguranca.contar_falha(conta)
        registrar(request, "2o_fator_recusado")
        messages.error(request, "Código inválido. Espere o próximo código e tente de novo.")
    return render(request, "nucleo/segundo_fator.html", {"form": form, "segredo": segredo if cadastrando else ""})


@require_GET
def qr_code(request):
    segredo = request.session.get("totp_novo")
    if not (request.user.is_authenticated and segredo and not request.user.totp_segredo):
        raise Http404
    return HttpResponse(seguranca.qr_code(request.user, segredo), content_type="image/svg+xml")


def _lotacao_provisoria(request, acesso):
    """Sem o vínculo do CNES, cria a lotação na unidade escolhida para o registro poder ser assinado."""
    usuario = request.user
    if not (acesso.livre and acesso.cbo and usuario.profissional_id_ref):
        return
    local = acesso.estabelecimento
    if lotacoes_vigentes(usuario.municipio_id, local).filter(profissional_id=usuario.profissional_id_ref).exists():
        return
    lotacao = models.Lotacao.objects.create(
        municipio_id=usuario.municipio_id,
        profissional_id=usuario.profissional_id_ref,
        estabelecimento=local,
        cbo=acesso.cbo,
    )
    registrar(request, "lotacao_provisoria", lotacao)


def escolher_acesso(request):
    """Escolha da lotação, depois do login, como nas telas que a equipe já usa."""
    if not request.user.is_authenticated:
        return redirect("entrar")
    if exige_segundo_fator(request.user) and not request.session.get("segundo_fator"):
        return redirect("segundo_fator")
    opcoes = atribuicoes_vigentes(request.user)
    if request.method == "POST":
        escolhida = next((a for a in opcoes if a.chave == request.POST.get("acesso")), None)
        if escolhida:
            request.session["acesso"] = escolhida.chave
            # Exceções de acesso valem só para a lotação em que foram justificadas.
            request.session.pop("excecoes", None)
            request.session.pop("excecoes_prontuario", None)
            _lotacao_provisoria(request, escolhida)
            registrar(request, "escolheu_lotacao", escolhida)
            return redirect("inicio")
    linhas = [(a, rotulo(a)) for a in opcoes]
    return render(request, "nucleo/acesso.html", {"linhas": linhas})


@conectado
def inicio(request):
    """Menu rápido do perfil e, para a gestão, a qualidade do cadastro."""
    linhas = indicadores.qualidade_do_cadastro(request.user.municipio_id) if pode(request.user, "painel.ver") else []
    contexto = {"indicadores": linhas}
    if linhas:
        from aps.indicadores import acesso_e_fluxo

        contexto["fluxo"], contexto["espera"] = acesso_e_fluxo(request.user.municipio_id)
    return render(request, "nucleo/inicio.html", contexto)


@conectado
def alterar_senha(request):
    form = PasswordChangeForm(request.user, request.POST or None)
    if request.method == "POST" and form.is_valid():
        usuario = form.save()
        update_session_auth_hash(request, usuario)
        registrar(request, "alterou_senha")
        messages.success(request, "Senha alterada.")
        return redirect("inicio")
    return render(request, "nucleo/formulario.html", {"form": form, "titulo": "Alterar senha"})


@conectado
def sobre(request):
    return render(request, "nucleo/sobre.html")


# Cidadãos


def _buscar(queryset, termo, municipio_id):
    numero = so_digitos(termo)
    if len(numero) == 11 and not any(c.isalpha() for c in termo):
        return queryset.filter(cpf_indice=indice(numero, municipio_id, "cpf"))
    if len(numero) == 15:
        return queryset.filter(cns_indice=indice(numero, municipio_id, "cns"))
    return queryset.filter(nome_busca__contains=models.nome_para_busca(termo))


@com_permissao("pessoa.ver", "pessoa.ver_microarea", "pessoa.excecao")
def pessoas(request):
    """Não há lista aberta de cidadãos. É preciso buscar."""
    form = forms.BuscaForm(request.POST or None)
    resultado, fora = None, []
    if request.method == "POST" and form.is_valid():
        termo, municipio = form.cleaned_data["q"], request.user.municipio_id
        visiveis = pessoas_visiveis(request.user)
        resultado = list(_buscar(visiveis, termo, municipio)[:30])
        # Fora do alcance só aparece por documento exato, para abrir com justificativa.
        if not resultado and pode(request.user, "pessoa.excecao") and len(so_digitos(termo)) in (11, 15):
            todas = models.Pessoa.objects.filter(municipio_id=municipio)
            fora = list(_buscar(todas, termo, municipio)[:1])
        registrar(request, "buscou_cidadao", detalhe=f"resultados={len(resultado) + len(fora)}")
    return render(
        request,
        "nucleo/pessoas.html",
        {"form": form, "resultado": resultado, "fora": fora, "pode_criar": pode(request.user, "pessoa.editar")},
    )


def _abrir_pessoa(request, pk):
    """Devolve (pessoa, resposta). A resposta vem quando o acesso precisa parar."""
    pessoa = get_object_or_404(models.Pessoa, pk=pk, municipio_id=request.user.municipio_id)
    if pessoas_visiveis(request.user).filter(pk=pk).exists() or pk in request.session.get("excecoes", []):
        return pessoa, None
    if not pode(request.user, "pessoa.excecao"):
        return None, negar(request, f"pessoa {pk}")
    form = forms.JustificativaForm(request.POST if "justificativa" in request.POST else None)
    if form.is_valid():
        registrar(request, "acesso_excepcional", pessoa, justificativa=form.cleaned_data["justificativa"])
        request.session["excecoes"] = [*request.session.get("excecoes", []), pk]
        return None, redirect("pessoa", pk=pk)
    return None, render(request, "nucleo/justificar.html", {"form": form})


@com_permissao("pessoa.ver", "pessoa.ver_microarea", "pessoa.excecao")
def pessoa(request, pk):
    cidadao, resposta = _abrir_pessoa(request, pk)
    if resposta:
        return resposta
    registrar(request, "leu", cidadao)
    return render(request, "nucleo/pessoa.html", {"p": cidadao, "pode_editar": pode(request.user, "pessoa.editar")})


@com_permissao("pessoa.editar")
def pessoa_editar(request, pk=None):
    instancia = None
    if pk:
        instancia, resposta = _abrir_pessoa(request, pk)
        if resposta:
            return resposta
    # Dados trazidos do CadSUS ficam na sessão, nunca no endereço da página.
    inicial = request.session.pop("cadsus", None) if not pk and request.method == "GET" else None
    form = forms.PessoaForm(
        request.POST or None, instance=instancia, initial=inicial, municipio_id=request.user.municipio_id
    )
    if instancia and not pessoas_visiveis(request.user).filter(pk=instancia.pk).exists():
        # Acesso por justificativa não muda o cidadão de território.
        del form.fields["domicilio"]
    elif so_a_propria_microarea(request.user):
        campo = form.fields["domicilio"]
        campo.queryset = campo.queryset.filter(microarea__agente_id=request.user.profissional_id_ref)
        # Sem domicílio na própria microárea o agente perderia o acesso ao cadastro.
        campo.required = True
    if request.method == "POST" and form.is_valid():
        salvo = form.save()
        campos = ", ".join(c for c in form.changed_data if c != "outra_pessoa")
        registrar(request, "alterou" if pk else "criou", salvo, detalhe=f"campos: {campos}")
        messages.success(request, "Cadastro salvo.")
        return redirect("pessoa", pk=salvo.pk)
    if not pk and "outra_pessoa" in form.fields:
        form.order_fields([*forms.CAMPOS_PESSOA, "outra_pessoa"])
    titulo = "Atualizar cidadão" if pk else "Novo cidadão"
    return render(request, "nucleo/formulario.html", {"form": form, "titulo": titulo})


# Demais cadastros

CADASTROS = {
    "estabelecimento": (models.Estabelecimento, ["cnes", "nome", "tipo", "cnpj", "endereco", "telefone", "ativo"]),
    "equipe": (models.Equipe, ["estabelecimento", "ine", "nome", "tipo", "ativa"]),
    "profissional": (models.Profissional, ["nome", "cpf", "cns", "conselho", "ativo"]),
    "lotacao": (
        models.Lotacao,
        ["profissional", "estabelecimento", "equipe", "cbo", "carga_horaria", "inicio", "fim"],
    ),
    "microarea": (models.Microarea, ["equipe", "codigo", "agente"]),
    "domicilio": (models.Domicilio, ["microarea", "logradouro", "numero", "complemento", "bairro", "zona"]),
}

# Caminho de cada cadastro até o estabelecimento, para limitar quem é de uma unidade.
UNIDADE = {
    "lotacao": "estabelecimento_id",
    "microarea": "equipe__estabelecimento_id",
    "domicilio": "microarea__equipe__estabelecimento_id",
}


def _no_alcance(usuario, nome, permissao):
    modelo = CADASTROS[nome][0]
    queryset = modelo.objects.filter(municipio_id=usuario.municipio_id)
    unidades = estabelecimentos_permitidos(usuario, permissao)
    if unidades is not None and nome in UNIDADE:
        queryset = queryset.filter(**{f"{UNIDADE[nome]}__in": unidades})
    # O agente comunitário só vê e altera domicílios da própria microárea.
    if nome == "domicilio" and so_a_propria_microarea(usuario):
        queryset = queryset.filter(microarea__agente_id=usuario.profissional_id_ref)
    return queryset


@conectado
def lista(request, nome):
    if not pode(request.user, f"{nome}.ver"):
        return negar(request, request.path)
    modelo, campos = CADASTROS[nome]
    queryset = _no_alcance(request.user, nome, f"{nome}.ver")
    # Documento não aparece em lista.
    colunas = [c for c in campos if c not in ("cpf", "cns")]
    pagina = Paginator(queryset, 50).get_page(request.GET.get("pagina"))
    linhas = []
    for objeto in pagina:
        valores = []
        for coluna in colunas:
            exibir = getattr(objeto, f"get_{coluna}_display", None)
            valor = exibir() if exibir else getattr(objeto, coluna)
            if isinstance(valor, bool):
                valor = "Sim" if valor else "Não"
            valores.append("" if valor is None else valor)
        linhas.append((objeto.pk, valores))
    return render(
        request,
        "nucleo/lista.html",
        {
            "nome": nome,
            "titulo": modelo._meta.verbose_name_plural.capitalize(),
            "colunas": [modelo._meta.get_field(c).verbose_name for c in colunas],
            "linhas": linhas,
            "pagina": pagina,
            "pode_editar": pode(request.user, f"{nome}.editar"),
        },
    )


@conectado
def editar(request, nome, pk=None):
    permissao = f"{nome}.editar"
    if not pode(request.user, permissao):
        return negar(request, request.path)
    modelo, campos = CADASTROS[nome]
    instancia = get_object_or_404(_no_alcance(request.user, nome, permissao), pk=pk) if pk else None
    form = forms.formulario(modelo, campos)(
        request.POST or None, instance=instancia, municipio_id=request.user.municipio_id
    )
    unidades = estabelecimentos_permitidos(request.user, permissao)
    if unidades is not None:
        # Quem é de uma unidade só escolhe opções dela.
        caminhos = {"estabelecimento": "pk", "equipe": "estabelecimento_id", "microarea": "equipe__estabelecimento_id"}
        for campo, caminho in caminhos.items():
            if campo in form.fields:
                form.fields[campo].queryset = form.fields[campo].queryset.filter(**{f"{caminho}__in": unidades})
    if "microarea" in form.fields and so_a_propria_microarea(request.user):
        campo = form.fields["microarea"]
        campo.queryset = campo.queryset.filter(agente_id=request.user.profissional_id_ref)
    if request.method == "POST" and form.is_valid():
        salvo = form.save()
        detalhe = f"campos: {', '.join(form.changed_data)}"
        registrar(request, "alterou" if pk else "criou", salvo, detalhe=detalhe)
        messages.success(request, "Cadastro salvo.")
        return redirect(nome)
    titulo = f"{'Atualizar' if pk else 'Incluir'} {modelo._meta.verbose_name}"
    return render(request, "nucleo/formulario.html", {"form": form, "titulo": titulo})


# Acesso e auditoria


@com_permissao("usuario.ver")
def usuarios(request):
    atribuicoes = models.Atribuicao.objects.filter(
        municipio_id=request.user.municipio_id, usuario__is_active=True
    ).select_related("usuario", "estabelecimento")
    linhas = [(a, rotulo(a) if a.perfil in PERFIS else a.perfil) for a in atribuicoes]
    return render(
        request, "nucleo/usuarios.html", {"linhas": linhas, "pode_editar": pode(request.user, "usuario.editar")}
    )


@com_permissao("usuario.editar")
def usuario_novo(request):
    form = forms.UsuarioForm(request.POST or None, municipio_id=request.user.municipio_id)
    if request.method == "POST" and form.is_valid():
        d = form.cleaned_data
        with transaction.atomic():
            conta = models.Usuario.objects.create_user(
                username=d["usuario"],
                password=d["senha"],
                first_name=d["nome"],
                municipio_id=request.user.municipio_id,
                profissional_id_ref=d["profissional"].pk if d["profissional"] else None,
            )
            atribuicao = models.Atribuicao.objects.create(
                municipio_id=request.user.municipio_id,
                usuario=conta,
                perfil=d["perfil"],
                estabelecimento=d["estabelecimento"],
                area="" if d["estabelecimento"] else d["area"],
                cbo=d["cbo"],
            )
        registrar(request, "criou_usuario", atribuicao, detalhe=f"perfil: {d['perfil']}")
        messages.success(request, "Usuário criado.")
        return redirect("usuarios")
    return render(request, "nucleo/formulario.html", {"form": form, "titulo": "Novo usuário"})


@com_permissao("usuario.editar")
@require_POST
def encerrar_acesso(request, pk):
    atribuicao = get_object_or_404(models.Atribuicao, pk=pk, municipio_id=request.user.municipio_id)
    if atribuicao.usuario_id == request.user.pk:
        messages.error(request, "Peça a outra pessoa para encerrar o seu próprio acesso.")
    else:
        from datetime import timedelta

        from django.utils import timezone

        atribuicao.fim = timezone.localdate() - timedelta(days=1)
        atribuicao.save(update_fields=["fim", "atualizado_em"])
        registrar(request, "encerrou_acesso", atribuicao)
        messages.success(request, "Acesso encerrado. Vale a partir de agora.")
    return redirect("usuarios")


@com_permissao("trilha.ver")
def trilha(request):
    registros = models.RegistroAuditoria.objects.filter(municipio_id=request.user.municipio_id)
    pagina = Paginator(registros, 100).get_page(request.GET.get("pagina"))
    from .integridade import falhas_na_trilha

    return render(
        request,
        "nucleo/trilha.html",
        {"pagina": pagina, "falhas": falhas_na_trilha(request.user.municipio_id)},
    )
