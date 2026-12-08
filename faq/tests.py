from django.test import TestCase

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from accounts.models import UserProfile

from .models import FAQ


class FAQCRUDTests(TestCase):
	def setUp(self):
		self.user = get_user_model().objects.create_user(username='faq-user', password='test-password')
		UserProfile.objects.create(user=self.user, role=UserProfile.Role.ADMIN)
		self.common_user = get_user_model().objects.create_user(
			username='faq-reader',
			password='test-password',
		)
		self.faq = FAQ.objects.create(question='Como abrir um chamado?', answer='Acesse a página de chamados.')

	def test_anonymous_user_is_redirected_to_login(self):
		response = self.client.get(reverse('faq:list'))

		self.assertRedirects(response, f'{reverse("accounts:login")}?next={reverse("faq:list")}')

	def test_list_displays_question_and_answer(self):
		self.client.force_login(self.user)

		response = self.client.get(reverse('faq:list'))

		self.assertEqual(response.status_code, 200)
		self.assertContains(response, self.faq.question)
		self.assertContains(response, self.faq.answer)

	def test_create_faq(self):
		self.client.force_login(self.user)

		response = self.client.post(reverse('faq:create'), {
			'question': 'Como acompanhar o chamado?',
			'answer': 'Consulte a lista de chamados.',
		})

		self.assertRedirects(response, reverse('faq:list'))
		self.assertTrue(FAQ.objects.filter(question='Como acompanhar o chamado?').exists())

	def test_update_faq(self):
		self.client.force_login(self.user)

		response = self.client.post(reverse('faq:update', args=[self.faq.pk]), {
			'question': 'Como atualizar o chamado?',
			'answer': 'Abra o chamado e selecione editar.',
		})

		self.assertRedirects(response, reverse('faq:list'))
		self.faq.refresh_from_db()
		self.assertEqual(self.faq.question, 'Como atualizar o chamado?')
		self.assertEqual(self.faq.answer, 'Abra o chamado e selecione editar.')

	def test_delete_faq(self):
		self.client.force_login(self.user)

		response = self.client.post(reverse('faq:delete', args=[self.faq.pk]))

		self.assertRedirects(response, reverse('faq:list'))
		self.assertFalse(FAQ.objects.filter(pk=self.faq.pk).exists())

	def test_common_users_can_read_but_not_manage_faq(self):
		self.client.force_login(self.common_user)

		self.assertEqual(self.client.get(reverse('faq:detail', args=[self.faq.pk])).status_code, 200)
		self.assertEqual(self.client.get(reverse('faq:create')).status_code, 403)
