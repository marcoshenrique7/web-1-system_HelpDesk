from django.db import models

class Usuario(models.Model):
    nome = models.CharField(max_length=100)
    data_nascimento = models.DateField()
    cpf = models.CharField(max_length=11, unique=True)
    setores = models.ManyToManyField(
        'dpto.Setor', through='UsuarioSetor', related_name='usuarios',
        blank=True, verbose_name='Setores',
    )

    def __str__(self):
        return self.nome 
    #Colocar como o campo de pesquisa no admin deve aparecer


class UsuarioSetor(models.Model):
    usuario = models.ForeignKey(Usuario, on_delete=models.CASCADE, related_name='vinculos_setor', verbose_name='Usuário')
    setor = models.ForeignKey('dpto.Setor', on_delete=models.CASCADE, related_name='vinculos_usuario', verbose_name='Setor')
    dt_vinculo = models.DateField('Data de vínculo')

    class Meta:
        verbose_name = 'Vínculo de usuário e setor'
        verbose_name_plural = 'Vínculos de usuários e setores'
        constraints = [models.UniqueConstraint(fields=['usuario', 'setor'], name='unique_usuario_setor')]

    def __str__(self):
        return f'{self.usuario} — {self.setor}'

  
