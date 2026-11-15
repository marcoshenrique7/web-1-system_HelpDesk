from django.http import HttpResponse
from django.shortcuts import render


def index(request):
    return render(request, "index.html")


def add(request):
    return render(request, "add.html")


def update(request):
    return render(request, "update.html")


def delete(request):
    return render(request, "delete.html")


def visualizar(request):
    return render(request, "visualizar.html")


def detail(request, id):
    return HttpResponse("Detalhes da Pessoa !!! id: " + str(id))