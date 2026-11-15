
from django.shortcuts import get_object_or_404, redirect, render

from .forms import UsuarioForm
from .models import Usuario


def index(request):
    return render(request, "index.html")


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
    usuario = get_object_or_404(Usuario, id=id)

    if request.method == "POST":
            form = UsuarioForm(instance=usuario, data=request.POST)
            if form.is_valid():
                form.save()
                return redirect("usuario:visualizar")
    else:
            form = UsuarioForm(instance=usuario)
    return render(request, "usuario/form.html", {"form": form})


def delete(request,id):
    usuario = get_object_or_404(Usuario, id=id)
    usuario.delete()
    return redirect("usuario:visualizar")

def visualizar(request):
    usuarios = Usuario.objects.prefetch_related("setores")
    return render(request, "usuario/visualizar.html", {"usuarios": usuarios})


def detail(request, id):
    usuario = get_object_or_404(Usuario, id=id)
    return render(request, "usuario/detail.html", {"usuario": usuario})