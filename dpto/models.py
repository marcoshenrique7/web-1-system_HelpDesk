from django.db import models


class Dpto(models.Model):
    nome = models.CharField('Nome', max_length=100)
    sigla = models.CharField('Sigla', max_length=20, unique=True)

    class Meta:
        verbose_name = 'Departamento'
        verbose_name_plural = 'Departamentos'
        ordering = ['nome']

    def __str__(self):
        return f'{self.sigla} — {self.nome}'


class Setor(models.Model):
    nome = models.CharField('Nome', max_length=100)
    dpto = models.ForeignKey(Dpto, on_delete=models.CASCADE, related_name='setores', verbose_name='Departamento')

    class Meta:
        verbose_name = 'Setor'
        verbose_name_plural = 'Setores'
        ordering = ['dpto__nome', 'nome']
        constraints = [models.UniqueConstraint(fields=['dpto', 'nome'], name='unique_setor_por_departamento')]

    def __str__(self):
        return f'{self.nome} ({self.dpto.sigla})'
