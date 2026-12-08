from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import UserProfile
from organization.models import Sector

from .forms import TicketDependencyForm
from .models import (
    Priority,
    Ticket,
    TicketDependency,
    TicketInteraction,
    TicketNotification,
    TicketStatus,
    TicketWorkflowSettings,
)
from .services import escalate_overdue_tickets, transition_ticket

User = get_user_model()


class TicketAccessTests(TestCase):
    def setUp(self):
        self.support = Sector.objects.create(name="Suporte")
        self.finance = Sector.objects.create(name="Financeiro")
        self.common_user = User.objects.create_user(
            username="common@example.com",
            email="common@example.com",
            password="Common-password-826!",
        )
        self.common_profile = UserProfile.objects.create(user=self.common_user)
        self.common_profile.sectors.add(self.support)
        self.admin_user = User.objects.create_user(
            username="admin@example.com",
            email="admin@example.com",
            password="Admin-password-826!",
        )
        UserProfile.objects.create(
            user=self.admin_user,
            role=UserProfile.Role.ADMIN,
        )
        self.outsider = User.objects.create_user(
            username="outsider@example.com",
            email="outsider@example.com",
            password="Outsider-password-826!",
        )
        self.status, _ = TicketStatus.objects.get_or_create(name="Aberto")
        self.priority, _ = Priority.objects.get_or_create(name="Normal")
        self.own_ticket = self.create_ticket(
            "Meu chamado", self.common_user, self.support
        )
        self.sector_ticket = self.create_ticket(
            "Chamado do setor", self.outsider, self.support
        )
        self.assigned_ticket = self.create_ticket(
            "Chamado atribuído", self.outsider, self.finance, self.common_user
        )
        self.private_ticket = self.create_ticket(
            "Chamado de outro setor", self.outsider, self.finance
        )

    def create_ticket(self, title, requester, sector, assignee=None):
        ticket = Ticket.objects.create(
            title=title,
            description=title,
            status=self.status,
            priority=self.priority,
            requester=requester,
            assignee=assignee,
        )
        ticket.sectors.add(sector)
        return ticket

    def test_common_user_sees_only_owned_assigned_or_sector_tickets(self):
        self.client.force_login(self.common_user)

        response = self.client.get(reverse("tickets:list"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, reverse("tickets:kanban"))
        visible_titles = {ticket.title for ticket in response.context["tickets"]}
        self.assertEqual(
            visible_titles,
            {"Meu chamado", "Chamado do setor", "Chamado atribuído"},
        )
        self.assertEqual(self.client.get(reverse("dashboard")).context["total_tickets"], 3)
        self.assertEqual(
            self.client.get(
                reverse("tickets:detail", kwargs={"pk": self.private_ticket.pk})
            ).status_code,
            404,
        )

    def test_dashboard_search_submits_to_ticket_list(self):
        self.client.force_login(self.common_user)

        response = self.client.get(reverse("dashboard"))

        self.assertContains(
            response,
            f'<form class="navbar-search-wrapper" method="get" action="{reverse("tickets:list")}">',
        )
        self.assertContains(
            response,
            'id="main-search" name="q" aria-label="Buscar chamados"',
        )

    def test_ticket_list_search_matches_ticket_title_case_insensitively(self):
        self.client.force_login(self.common_user)

        response = self.client.get(
            reverse("tickets:list"),
            {"q": "CHAMADO DO SETOR"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            {ticket.title for ticket in response.context["tickets"]},
            {"Chamado do setor"},
        )

    def test_app_admin_sees_all_tickets_and_common_user_cannot_manage_statuses(self):
        self.client.force_login(self.common_user)
        self.assertEqual(
            self.client.get(reverse("tickets:statuses")).status_code,
            403,
        )

        self.client.force_login(self.admin_user)
        response = self.client.get(reverse("tickets:list"))
        visible_titles = {ticket.title for ticket in response.context["tickets"]}
        self.assertEqual(
            visible_titles,
            {
                "Meu chamado",
                "Chamado do setor",
                "Chamado atribuído",
                "Chamado de outro setor",
            },
        )
        self.assertEqual(self.client.get(reverse("dashboard")).context["total_tickets"], 4)
        self.assertEqual(
            self.client.get(reverse("tickets:statuses")).status_code,
            200,
        )

    def test_kanban_shows_all_statuses_and_only_visible_tickets(self):
        TicketStatus.objects.get_or_create(
            name="Em andamento",
            defaults={"order": 2},
        )
        self.client.force_login(self.common_user)

        response = self.client.get(reverse("tickets:kanban"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Quadro Kanban")
        self.assertContains(response, 'data-can-move="true"')
        columns = response.context["board_columns"]
        self.assertEqual(
            [column["status"] for column in columns],
            list(TicketStatus.objects.all()),
        )
        visible_tickets = {
            ticket.pk
            for column in columns
            for ticket in column["tickets"]
        }
        self.assertEqual(
            visible_tickets,
            {
                self.own_ticket.pk,
                self.sector_ticket.pk,
                self.assigned_ticket.pk,
            },
        )

    def test_requester_can_move_ticket_and_change_is_recorded(self):
        next_status, _ = TicketStatus.objects.get_or_create(
            name="Em andamento",
            defaults={"order": 2},
        )
        self.client.force_login(self.common_user)

        response = self.client.post(
            reverse("tickets:status-change", kwargs={"pk": self.own_ticket.pk}),
            {"status": next_status.pk},
        )

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()["ok"])
        self.own_ticket.refresh_from_db()
        self.assertEqual(self.own_ticket.status, next_status)
        interaction = self.own_ticket.interactions.get()
        self.assertEqual(
            interaction.interaction_type,
            TicketInteraction.InteractionType.STATUS,
        )
        self.assertIn("Aberto", interaction.description)
        self.assertIn("Em andamento", interaction.description)

    def test_user_cannot_move_visible_ticket_they_do_not_own(self):
        next_status, _ = TicketStatus.objects.get_or_create(
            name="Em andamento",
            defaults={"order": 2},
        )
        self.client.force_login(self.common_user)

        response = self.client.post(
            reverse("tickets:status-change", kwargs={"pk": self.sector_ticket.pk}),
            {"status": next_status.pk},
        )

        self.assertEqual(response.status_code, 403)
        self.sector_ticket.refresh_from_db()
        self.assertEqual(self.sector_ticket.status, self.status)

    def test_requester_cannot_change_status_after_ticket_is_assigned(self):
        next_status, _ = TicketStatus.objects.get_or_create(
            name="Em andamento",
            defaults={"order": 2},
        )
        self.client.force_login(self.outsider)

        response = self.client.post(
            reverse(
                "tickets:status-change",
                kwargs={"pk": self.assigned_ticket.pk},
            ),
            {"status": next_status.pk},
        )

        self.assertEqual(response.status_code, 403)
        self.assigned_ticket.refresh_from_db()
        self.assertEqual(self.assigned_ticket.status, self.status)

    def test_requester_cannot_open_ticket_for_their_own_sector(self):
        self.client.force_login(self.common_user)

        response = self.client.post(
            reverse("tickets:create"),
            {
                "title": "Chamado do próprio setor",
                "description": "Teste",
                "priority": self.priority.pk,
                "sectors": [self.support.pk],
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertFalse(
            Ticket.objects.filter(title="Chamado do próprio setor").exists()
        )
        self.assertContains(response, "próprio setor")

    def test_assignee_can_move_their_ticket(self):
        next_status, _ = TicketStatus.objects.get_or_create(
            name="Em andamento",
            defaults={"order": 2},
        )
        self.client.force_login(self.common_user)

        response = self.client.post(
            reverse("tickets:status-change", kwargs={"pk": self.assigned_ticket.pk}),
            {"status": next_status.pk},
        )

        self.assertEqual(response.status_code, 200)
        self.assigned_ticket.refresh_from_db()
        self.assertEqual(self.assigned_ticket.status, next_status)

    def test_overdue_ticket_priority_escalates_only_once(self):
        low = Priority.objects.create(name="Escala Baixa", level=1)
        medium = Priority.objects.create(name="Escala Média", level=2)
        Priority.objects.create(name="Escala Alta", level=3)
        self.own_ticket.priority = low
        self.own_ticket.deadline = timezone.now() - timedelta(hours=1)
        self.own_ticket.save(update_fields=["priority", "deadline"])

        escalate_overdue_tickets()
        escalate_overdue_tickets()

        self.own_ticket.refresh_from_db()
        self.assertEqual(self.own_ticket.priority, medium)
        self.assertIsNotNone(self.own_ticket.priority_escalated_at)
        self.assertEqual(
            TicketNotification.objects.filter(
                ticket=self.own_ticket,
                user=self.common_user,
            ).count(),
            1,
        )

    def test_final_status_is_blocked_until_dependencies_are_complete(self):
        completed, _ = TicketStatus.objects.get_or_create(
            name="Concluído",
            defaults={"order": 3, "is_final": True},
        )
        TicketDependency.objects.create(
            ticket=self.own_ticket,
            depends_on=self.sector_ticket,
        )

        _, error = transition_ticket(
            self.own_ticket,
            completed,
            self.common_user,
            "durante o teste",
        )

        self.assertIsNotNone(error)
        self.own_ticket.refresh_from_db()
        self.assertEqual(self.own_ticket.status, self.status)

    def test_dependency_form_rejects_a_cycle(self):
        TicketDependency.objects.create(
            ticket=self.sector_ticket,
            depends_on=self.own_ticket,
        )

        form = TicketDependencyForm(
            {"depends_on": self.sector_ticket.pk},
            ticket=self.own_ticket,
        )

        self.assertFalse(form.is_valid())
        self.assertIn("ciclo", str(form.errors).lower())

    def test_admin_status_change_notifies_requester(self):
        next_status, _ = TicketStatus.objects.get_or_create(
            name="Em andamento",
            defaults={"order": 2},
        )
        self.client.force_login(self.admin_user)

        response = self.client.post(
            reverse("tickets:status-change", kwargs={"pk": self.own_ticket.pk}),
            {"status": next_status.pk},
        )

        self.assertEqual(response.status_code, 200)
        self.assertTrue(
            TicketNotification.objects.filter(
                ticket=self.own_ticket,
                user=self.common_user,
                read_at__isnull=True,
            ).exists()
        )

    def test_ticket_filters_apply_queue_and_status(self):
        self.client.force_login(self.common_user)

        response = self.client.get(
            reverse("tickets:list"),
            {"queue": "waiting", "status": self.status.pk},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            {ticket.pk for ticket in response.context["tickets"]},
            {self.own_ticket.pk, self.sector_ticket.pk},
        )

    def test_admin_can_update_workflow_settings(self):
        self.client.force_login(self.admin_user)
        url = reverse("tickets:workflow-settings")

        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Configurações do fluxo de chamados")

        response = self.client.post(
            url,
            {
                "wait_warning_hours": 12,
                "wait_critical_hours": 36,
                "reopen_window_days": 10,
            },
        )

        self.assertRedirects(response, url)
        settings = TicketWorkflowSettings.objects.get(pk=1)
        self.assertEqual(settings.wait_warning_hours, 12)
        self.assertEqual(settings.wait_critical_hours, 36)
        self.assertEqual(settings.reopen_window_days, 10)

    def test_dashboard_calculates_admin_resolution_report(self):
        self.own_ticket.completed_at = timezone.now()
        self.own_ticket.save(update_fields=["completed_at"])
        self.client.force_login(self.admin_user)

        response = self.client.get(reverse("dashboard"))

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context["can_view_ticket_reports"])
        self.assertIsNotNone(response.context["average_resolution_hours"])
        self.assertContains(response, "Chamados por setor")

    def test_notification_can_be_marked_as_read(self):
        notification = TicketNotification.objects.create(
            user=self.common_user,
            ticket=self.own_ticket,
            message="O chamado foi atualizado.",
        )
        self.client.force_login(self.common_user)

        response = self.client.post(
            reverse("tickets:notification-read", kwargs={"pk": notification.pk})
        )

        self.assertRedirects(
            response,
            reverse("tickets:detail", kwargs={"pk": self.own_ticket.pk}),
        )
        notification.refresh_from_db()
        self.assertIsNotNone(notification.read_at)

    def test_workflow_settings_are_admin_only(self):
        self.client.force_login(self.common_user)

        response = self.client.get(reverse("tickets:workflow-settings"))

        self.assertEqual(response.status_code, 403)
