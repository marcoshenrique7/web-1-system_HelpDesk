from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from accounts.models import UserProfile
from organization.models import Sector

from .models import Priority, Ticket, TicketInteraction, TicketStatus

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
