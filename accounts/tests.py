from django.contrib.auth import get_user_model
from django.urls import reverse
from django.test import TestCase

from organization.models import Sector

from .models import UserProfile

User = get_user_model()


class UserManagementTests(TestCase):
    def setUp(self):
        self.sector = Sector.objects.create(name="Suporte")
        self.admin = User.objects.create_user(
            username="admin@example.com",
            email="admin@example.com",
            password="Admin-password-987!",
        )
        self.admin_profile = UserProfile.objects.create(
            user=self.admin,
            role=UserProfile.Role.ADMIN,
        )
        self.admin_profile.sectors.add(self.sector)
        self.client.force_login(self.admin)

    def test_create_user_hashes_password_and_assigns_sector(self):
        response = self.client.post(
            reverse("accounts:user-create"),
            {
                "first_name": "Ana",
                "last_name": "Silva",
                "email": "ANA@example.com",
                "role": "admin",
                "password": "Secure-password-826!",
                "confirm_password": "Secure-password-826!",
                "is_active": "on",
                "sectors": [self.sector.pk],
            },
        )

        created_user = User.objects.get(email="ana@example.com")
        self.assertRedirects(
            response,
            reverse("accounts:user-detail", kwargs={"pk": created_user.pk}),
        )
        self.assertEqual(created_user.username, "ana@example.com")
        self.assertTrue(created_user.check_password("Secure-password-826!"))
        self.assertFalse(created_user.is_staff)
        self.assertEqual(
            UserProfile.objects.get(user=created_user).role,
            UserProfile.Role.COMMON,
        )
        self.assertQuerySetEqual(
            UserProfile.objects.get(user=created_user).sectors.all(),
            [self.sector],
        )

    def test_creation_requires_at_least_one_sector_and_matching_passwords(self):
        response = self.client.post(
            reverse("accounts:user-create"),
            {
                "first_name": "João",
                "email": "joao@example.com",
                "role": "user",
                "password": "Secure-password-826!",
                "confirm_password": "Different-password-826!",
                "is_active": "on",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertFalse(User.objects.filter(email="joao@example.com").exists())
        self.assertContains(response, "As senhas informadas não coincidem.")
        self.assertContains(response, "Selecione pelo menos um setor.")

    def test_staff_can_view_and_update_user_details(self):
        managed_user = User.objects.create_user(
            username="user@example.com",
            email="user@example.com",
            password="Old-password-826!",
            first_name="Usuário",
        )
        profile = UserProfile.objects.create(user=managed_user)
        profile.sectors.add(self.sector)

        list_response = self.client.get(reverse("accounts:user-list"))
        self.assertEqual(list_response.status_code, 200)
        self.assertContains(list_response, "user@example.com")
        self.assertContains(list_response, "Suporte")

        detail_response = self.client.get(
            reverse("accounts:user-detail", kwargs={"pk": managed_user.pk})
        )
        self.assertEqual(detail_response.status_code, 200)
        self.assertContains(detail_response, "Suporte")

        response = self.client.post(
            reverse("accounts:user-edit", kwargs={"pk": managed_user.pk}),
            {
                "first_name": "Pessoa",
                "last_name": "Atualizada",
                "email": "user@example.com",
                "role": "admin",
                "is_active": "on",
                "sectors": [self.sector.pk],
            },
        )

        self.assertRedirects(
            response,
            reverse("accounts:user-detail", kwargs={"pk": managed_user.pk}),
        )
        managed_user.refresh_from_db()
        self.assertEqual(managed_user.first_name, "Pessoa")
        self.assertFalse(managed_user.is_staff)
        self.assertTrue(managed_user.check_password("Old-password-826!"))
        self.assertEqual(
            managed_user.profile.role,
            UserProfile.Role.COMMON,
        )

    def test_only_staff_can_manage_users_and_status_changes_require_post(self):
        ordinary_user = User.objects.create_user(
            username="ordinary@example.com",
            email="ordinary@example.com",
            password="Ordinary-password-826!",
        )
        self.client.force_login(ordinary_user)
        self.assertEqual(
            self.client.get(reverse("accounts:user-list")).status_code,
            403,
        )
        self.assertEqual(
            self.client.get(reverse("organization:sector-list")).status_code,
            403,
        )

        self.client.force_login(self.admin)
        response = self.client.get(
            reverse("accounts:user-status", kwargs={"pk": ordinary_user.pk})
        )
        self.assertEqual(response.status_code, 405)

        response = self.client.post(
            reverse("accounts:user-status", kwargs={"pk": ordinary_user.pk})
        )
        ordinary_user.refresh_from_db()
        self.assertRedirects(
            response,
            reverse("accounts:user-detail", kwargs={"pk": ordinary_user.pk}),
        )
        self.assertFalse(ordinary_user.is_active)

    def test_login_accepts_email_case_insensitively_and_protects_dashboard(self):
        self.client.logout()
        self.assertRedirects(
            self.client.get(reverse("dashboard")),
            f"{reverse('accounts:login')}?next=/",
        )

        response = self.client.post(
            reverse("accounts:login"),
            {
                "username": "ADMIN@EXAMPLE.COM",
                "password": "Admin-password-987!",
            },
        )

        self.assertRedirects(response, reverse("tickets:list"))
        self.assertEqual(self.client.get(reverse("dashboard")).status_code, 200)

    def test_superuser_can_create_app_admin_who_manages_sectors(self):
        superuser = User.objects.create_superuser(
            username="root",
            email="root@example.com",
            password="Root-password-826!",
        )
        self.client.force_login(superuser)
        response = self.client.post(
            reverse("accounts:user-create"),
            {
                "first_name": "Gestor",
                "email": "gestor@example.com",
                "role": UserProfile.Role.ADMIN,
                "password": "Manager-password-826!",
                "confirm_password": "Manager-password-826!",
                "is_active": "on",
                "sectors": [self.sector.pk],
            },
        )

        app_admin = User.objects.get(email="gestor@example.com")
        self.assertRedirects(
            response,
            reverse("accounts:user-detail", kwargs={"pk": app_admin.pk}),
        )
        self.assertFalse(app_admin.is_staff)
        self.assertEqual(app_admin.profile.role, UserProfile.Role.ADMIN)

        self.client.force_login(app_admin)
        self.assertEqual(
            self.client.get(reverse("accounts:user-list")).status_code,
            200,
        )
        self.assertEqual(
            self.client.get(reverse("organization:sector-list")).status_code,
            200,
        )
        self.assertEqual(self.client.get("/admin/").status_code, 302)

        response = self.client.post(
            reverse("organization:sector-create"),
            {"name": "Financeiro", "is_active": "on"},
        )
        self.assertRedirects(response, reverse("organization:sector-list"))
        sector = Sector.objects.get(name="Financeiro")

        response = self.client.post(
            reverse("organization:sector-edit", kwargs={"pk": sector.pk}),
            {"name": "Financeiro atualizado", "is_active": "on"},
        )
        self.assertRedirects(response, reverse("organization:sector-list"))
        sector.refresh_from_db()
        self.assertEqual(sector.name, "Financeiro atualizado")

        response = self.client.post(
            reverse("organization:sector-status", kwargs={"pk": sector.pk})
        )
        self.assertRedirects(response, reverse("organization:sector-list"))
        sector.refresh_from_db()
        self.assertFalse(sector.is_active)

    def test_common_user_can_edit_own_profile_but_not_role_or_sector(self):
        common_user = User.objects.create_user(
            username="common@example.com",
            email="common@example.com",
            password="Common-password-826!",
            first_name="Comum",
        )
        profile = UserProfile.objects.create(
            user=common_user,
            role=UserProfile.Role.COMMON,
        )
        profile.sectors.add(self.sector)
        self.client.force_login(common_user)

        response = self.client.post(
            reverse("accounts:profile"),
            {
                "first_name": "Usuário",
                "last_name": "Atualizado",
                "email": "updated@example.com",
            },
        )

        self.assertRedirects(response, reverse("accounts:profile"))
        common_user.refresh_from_db()
        self.assertEqual(common_user.email, "updated@example.com")
        self.assertEqual(common_user.username, "updated@example.com")
        self.assertEqual(common_user.profile.role, UserProfile.Role.COMMON)
        self.assertQuerySetEqual(common_user.profile.sectors.all(), [self.sector])

        response = self.client.post(
            reverse("accounts:password-change"),
            {
                "old_password": "Common-password-826!",
                "new_password1": "New-common-password-937!",
                "new_password2": "New-common-password-937!",
            },
        )

        self.assertRedirects(response, reverse("accounts:profile"))
        common_user.refresh_from_db()
        self.assertTrue(common_user.check_password("New-common-password-937!"))

    def test_profile_password_help_text_is_in_portuguese(self):
        response = self.client.get(reverse("accounts:profile"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(
            response,
            "Sua senha precisa conter pelo menos 8 caracteres.",
        )
        self.assertContains(
            response,
            "Informe a mesma senha informada anteriormente, para verificação.",
        )
        self.assertNotContains(response, "Your password")

    def test_password_pages_load_visibility_toggle_script(self):
        response = self.client.get(reverse("accounts:profile"))
        self.assertContains(response, "spark-admin/js/auth.js")

        self.client.logout()
        response = self.client.get(reverse("accounts:login"))
        self.assertContains(response, "spark-admin/js/auth.js")
