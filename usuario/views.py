
from . models import Usuario
from django.http import HttpResponse
from .forms import UsuarioForm
from django.template import loader
from django.shortcuts import render, redirect

def index(request):
    template = loader.get_template("index.html")
    return HttpResponse(template.render({}, request))


def add(request):
    if request.method == "POST":
        form = UsuarioForm(request.POST)
        if form.is_valid():
            form.save()
            return redirect("usuario:visualizar")
    else:
        form = UsuarioForm()

    return render(request, "usuario/form.html", {"form": form})



def update(request,id):

    usuario = Usuario.objects.get(id=id)

    if request.method == "POST":
            form = UsuarioForm(instance=usuario, data=request.POST)
            if form.is_valid():
                form.save()
                return redirect("usuario:visualizar")
    else:
            form = UsuarioForm(instance=usuario)
    return render(request, "usuario/form.html", {"form": form})


def delete(request,id):
    usuario = Usuario.objects.get(id=id)
    usuario.delete()
    return redirect("usuario:visualizar")

def visualizar(request):
    usuarios = Usuario.objects.prefetch_related("setores")
    return render(request, "usuario/visualizar.html", {"usuarios": usuarios})


def detail(request, id):
    usuario = Usuario.objects.get(id=id)
    return render(request, "usuario/detail.html", {"usuario": usuario})