from django.db import models


class FAQ(models.Model):
	question = models.CharField('Pergunta', max_length=255)
	answer = models.TextField('Resposta')

	class Meta:
		verbose_name = 'pergunta frequente'
		verbose_name_plural = 'perguntas frequentes'
		ordering = ['question']

	def __str__(self):
		return self.question
