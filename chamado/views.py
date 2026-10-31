from django.shortcuts import render
from django.http import HttpResponse
from django.template import loader

# Create your views here.
def index(request):
    template = loader.get_template("index.html")
    return HttpResponse(template.render({}, request))


def add(request):
    template = loader.get_template("add.html")
    return HttpResponse(template.render({}, request))


def update(request):
    template = loader.get_template("update.html")
    return HttpResponse(template.render({}, request))


def delete(request):
    template = loader.get_template("delete.html")
    return HttpResponse(template.render({}, request))


def visualizar(request):
    template = loader.get_template("visualizar.html")
    return HttpResponse(template.render({}, request))


def detail(request, id):
    return HttpResponse("Detalhes da Pessoa !!! id: " + str(id))