import os
from datetime import timedelta

from django.contrib.auth.models import User
from django.contrib.staticfiles.testing import StaticLiveServerTestCase
from django.urls import reverse
from django.utils import timezone
from playwright.sync_api import expect, sync_playwright

from bootcamp.models import BootCampSession
from pipeline import services
from pipeline.models import Enrollment, Flow, Step

from .old_pipeline import seed_fresh_flows
from .test_dashboard import person


class DashboardBrowserTest(StaticLiveServerTestCase):
    """Smoke test of the dashboard's htmx controls in a real browser"""

    @classmethod
    def setUpClass(cls):
        # Playwright's sync API runs an event loop; let Django's ORM run alongside it
        os.environ["DJANGO_ALLOW_ASYNC_UNSAFE"] = "true"
        super().setUpClass()
        cls.playwright = sync_playwright().start()
        cls.browser = cls.playwright.chromium.launch()

    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        cls.browser.close()
        cls.playwright.stop()

    def setUp(self):
        # TransactionTestCases flush the database, including the flows seeded by migrations
        if not Flow.objects.exists():
            seed_fresh_flows()
        User.objects.create_user(
            "staff@example.com", "staff@example.com", "password", is_staff=True
        )
        intake = Flow.objects.get(slug="intake")
        self.person = person("new@example.com", "Nia", "New")
        self.intake = services.enroll(
            self.person,
            intake,
            None,
            step=Step.objects.filter(phase__flow=intake).last(),
        )
        self.page = self.browser.new_page()
        self.page.goto(
            f"{self.live_server_url}{reverse('account_login')}?next={reverse('staff')}"
        )
        self.page.locator("#id_login").fill("staff@example.com")
        self.page.locator("#id_password").fill("password")
        self.page.get_by_role("button", name="Sign In").click()
        expect(self.page.get_by_role("link", name="Nia New")).to_be_visible()

    def tearDown(self):
        self.page.close()

    def test_triage_move_step_and_assign_session(self):
        page = self.page
        page.get_by_role("button", name="More actions for Nia New").click()
        page.get_by_label("Boot Camp").check()
        page.locator(f"#triage-assignee-{self.intake.pk}").select_option(
            label="staff@example.com"
        )
        page.get_by_role("button", name="Complete triage").click()
        expect(page.get_by_text("Triaged into Boot Camp.")).to_be_visible()
        # The table refreshed: the completed Intake enrollment is gone from the Intake tab
        expect(page.get_by_role("link", name="Nia New")).to_have_count(0)
        self.intake.refresh_from_db()
        self.assertEqual(self.intake.status, Enrollment.Status.COMPLETED)
        boot_camp = Enrollment.objects.get(person=self.person, flow__slug="boot-camp")

        first_step = boot_camp.current_step
        last_step = Step.objects.create(
            phase=first_step.phase,
            title="Send Calendar Invite",
            order=first_step.order + 1,
        )
        page.goto(f"{self.live_server_url}{reverse('staff')}?tab=boot-camp")
        page.get_by_label("Step for Nia New").select_option(str(last_step.pk))
        expect(page.get_by_text(f"Moved to {last_step.title}.")).to_be_visible()
        boot_camp.refresh_from_db()
        self.assertEqual(boot_camp.current_step, last_step)
        # The actions row stays closed after the row is swapped
        actions = page.locator(f"#actions-{boot_camp.pk}")
        expect(actions).to_be_hidden()

        session = BootCampSession.objects.create(
            start_date=timezone.localdate() + timedelta(days=30)
        )
        page.reload()
        page.get_by_label("Boot camp session for Nia New").select_option(
            str(session.pk)
        )
        expect(page.get_by_text(f"Session set: {session.label}.")).to_be_visible()
        self.assertEqual(boot_camp.bootcamp_seat.session, session)
        expect(actions).to_be_hidden()
        page.get_by_role("button", name="More actions for Nia New").click()
        expect(actions).to_be_visible()

    def test_side_panel_opens_and_closes(self):
        page = self.page
        page.get_by_role("link", name="Nia New").click()
        dialog = page.get_by_role("dialog", name="Nia New")
        expect(dialog).to_be_visible()
        expect(dialog.get_by_text("Timeline")).to_be_visible()
        page.keyboard.press("Escape")
        expect(dialog).to_have_count(0)

    def test_board_move_with_keyboard_and_undo(self):
        page = self.page
        flow = Flow.objects.get(slug="resume-job-search")
        first = flow.first_step()
        phase = first.phase.flow.phases.create(title="Phase 2", order=1)
        flow.phases.filter(steps__completes_flow=True).update(
            order=2
        )  # keep the seeded final phase last
        second = Step.objects.create(phase=phase, title="Write bullets", order=0)
        enrollment = services.enroll(self.person, flow, None)
        page.goto(
            f"{self.live_server_url}{reverse('staff')}?tab=resume-job-search&view=board"
        )

        move = page.get_by_role("button", name="Move Nia New")
        move.focus()
        page.keyboard.press("Enter")
        # The menu opens with focus on the first step it offers
        expect(page.get_by_role("menuitem", name="Write bullets")).to_be_focused()
        page.keyboard.press("Enter")
        expect(page.get_by_text("Moved Nia New to Write bullets.")).to_be_visible()
        card = page.locator(f"#card-{enrollment.pk}")
        expect(
            page.locator(f'[data-board-cards="{second.pk}"]').locator(
                f"#card-{enrollment.pk}"
            )
        ).to_be_visible()
        expect(card.get_by_role("button", name="Move Nia New")).to_be_focused()
        expect(page.locator(f"#board-count-{second.pk}")).to_have_text("1")
        enrollment.refresh_from_db()
        self.assertEqual(enrollment.current_step, second)

        page.get_by_role("button", name="Undo").click()
        expect(
            page.locator(f'[data-board-cards="{first.pk}"]').locator(
                f"#card-{enrollment.pk}"
            )
        ).to_be_visible()
        expect(page.locator(f"#board-count-{second.pk}")).to_have_text("0")
        enrollment.refresh_from_db()
        self.assertEqual(enrollment.current_step, first)

    def drag(self, source, target):
        """Drag with the mouse, as SortableJS's fallback mode expects"""
        page = self.page
        start, end = source.bounding_box(), target.bounding_box()
        page.mouse.move(start["x"] + 10, start["y"] + start["height"] - 8)
        page.mouse.down()
        page.mouse.move(start["x"] + 30, start["y"] + start["height"], steps=5)
        page.mouse.move(end["x"] + end["width"] / 2, end["y"] + 40, steps=15)
        page.mouse.up()

    def test_board_drag_to_a_collapsed_step(self):
        page = self.page
        flow = Flow.objects.get(slug="resume-job-search")
        first = flow.first_step()
        phase = flow.phases.create(title="Phase 2", order=1)
        flow.phases.filter(steps__completes_flow=True).update(
            order=2
        )  # keep the seeded final phase last
        second = Step.objects.create(phase=phase, title="Write bullets", order=0)
        enrollment = services.enroll(self.person, flow, None)
        page.goto(
            f"{self.live_server_url}{reverse('staff')}?tab=resume-job-search&view=board"
        )

        card = page.locator(f"#card-{enrollment.pk}")
        strip = page.locator(f'[data-board-strip="{second.pk}"]')
        expect(strip).to_be_visible()
        self.drag(card, strip)
        expect(page.get_by_text("Moved Nia New to Write bullets.")).to_be_visible()
        expect(
            page.locator(f'[data-board-cards="{second.pk}"]').locator(
                f"#card-{enrollment.pk}"
            )
        ).to_be_visible()
        expect(page.locator(f"#board-count-{second.pk}")).to_have_text("1")
        enrollment.refresh_from_db()
        self.assertEqual(enrollment.current_step, second)
        self.assertEqual(enrollment.activities.filter(kind="step_change").count(), 1)

        # Back by dragging into the first step's column
        self.drag(
            page.locator(f"#card-{enrollment.pk}"),
            page.locator(f'[data-board-cards="{first.pk}"]'),
        )
        # The card moves at once; the toast says the server saved it
        expect(
            page.get_by_text("Moved Nia New to Resume & Job Search.")
        ).to_be_visible()
        expect(
            page.locator(f'[data-board-cards="{first.pk}"]').locator(
                f"#card-{enrollment.pk}"
            )
        ).to_be_visible()
        enrollment.refresh_from_db()
        self.assertEqual(enrollment.current_step, first)

    def test_board_refused_drag_puts_the_card_where_it_is(self):
        page = self.page
        flow = Flow.objects.get(slug="resume-job-search")
        first = flow.first_step()
        second = Step.objects.create(phase=first.phase, title="Write bullets", order=1)
        third = Step.objects.create(phase=first.phase, title="Apply", order=2)
        enrollment = services.enroll(self.person, flow, None)
        page.goto(
            f"{self.live_server_url}{reverse('staff')}?tab=resume-job-search&view=board"
        )
        page.get_by_label("Collapse empty steps").uncheck()

        # Someone else moves them after the board loaded
        services.move_to_step(
            enrollment, third, User.objects.get(email="staff@example.com")
        )
        self.drag(
            page.locator(f"#card-{enrollment.pk}"),
            page.locator(f'[data-board-cards="{second.pk}"]'),
        )
        card = page.locator(f'[data-board-cards="{third.pk}"]').locator(
            f"#card-{enrollment.pk}"
        )
        expect(card.get_by_role("alert")).to_have_text(
            "staff@example.com moved Nia to Apply just now."
        )
        enrollment.refresh_from_db()
        self.assertEqual(enrollment.current_step, third)
        self.assertEqual(enrollment.activities.filter(kind="step_change").count(), 1)

    def test_board_at_phone_width(self):
        page = self.page
        page.set_viewport_size({"width": 390, "height": 844})
        flow = Flow.objects.get(slug="resume-job-search")
        first = flow.first_step()
        second = Step.objects.create(phase=first.phase, title="Write bullets", order=1)
        enrollment = services.enroll(self.person, flow, None)
        page.goto(
            f"{self.live_server_url}{reverse('staff')}?tab=resume-job-search&view=board"
        )

        # One step at a time, starting on the first with someone on it
        picker = page.locator("[data-board-picker]")
        expect(picker).to_have_value(str(first.pk))
        expect(page.locator(f"#board-count-{first.pk}")).to_be_visible()
        expect(page.locator(f"#board-count-{second.pk}")).to_be_hidden()
        page.get_by_role("button", name="Next step").click()
        expect(picker).to_have_value(str(second.pk))
        expect(page.locator(f"#board-count-{second.pk}")).to_be_visible()
        expect(page.locator(f"#card-{enrollment.pk}")).to_be_hidden()
        self.assertEqual(page.evaluate("document.documentElement.scrollWidth"), 390)

        # Move opens a bottom sheet; the picker's counts follow the move
        page.get_by_role("button", name="Previous step").click()
        page.get_by_role("button", name="Move Nia New").click()
        expect(page.get_by_text("Move Nia New to…")).to_be_visible()
        page.get_by_role("menuitem", name="Write bullets").click()
        expect(page.get_by_text("Moved Nia New to Write bullets.")).to_be_visible()
        expect(picker.locator(f'option[value="{second.pk}"]')).to_have_text(
            "Resume & Job Search · Write bullets (1)"
        )
        enrollment.refresh_from_db()
        self.assertEqual(enrollment.current_step, second)

    def big_column(self):
        """The job search flow's first step with 31 people (a compact column, 25 shown), and a second step"""
        flow = Flow.objects.get(slug="resume-job-search")
        first = flow.first_step()
        second = Step.objects.create(phase=first.phase, title="Write bullets", order=1)
        now = timezone.now()
        for i in range(31):
            enrollment = services.enroll(
                person(f"p{i:02}@example.com", "P", f"{i:02}"), flow, None
            )
            Enrollment.objects.filter(pk=enrollment.pk).update(
                step_entered_at=now - timedelta(days=100 - i)
            )
        return flow, first, second

    def test_board_show_more_after_a_card_moves_in(self):
        # The card is the newest in step, so the last page returns it again
        page = self.page
        flow, first, second = self.big_column()
        enrollment = services.enroll(self.person, flow, None, step=second)
        page.goto(
            f"{self.live_server_url}{reverse('staff')}?tab=resume-job-search&view=board"
        )

        page.get_by_role("button", name="Move Nia New").click()
        page.get_by_role("menuitem", name="Resume & Job Search").click()
        expect(
            page.get_by_text("Moved Nia New to Resume & Job Search.")
        ).to_be_visible()
        cards = page.locator(f'[data-board-cards="{first.pk}"] [data-board-card]')
        expect(cards).to_have_count(26)
        page.get_by_role("button", name="Show 6 more").click()
        expect(cards).to_have_count(32)
        expect(page.locator(f'[id="card-{enrollment.pk}"]')).to_have_count(1)

    def test_board_compact_card_preview_hides_while_its_menu_is_open(self):
        # The preview stays above the open Move menu
        page = self.page
        self.big_column()
        page.goto(
            f"{self.live_server_url}{reverse('staff')}?tab=resume-job-search&view=board"
        )

        card = page.locator(
            f"#card-{Enrollment.objects.get(person__email='p00@example.com').pk}"
        )
        preview = card.locator(':scope > [aria-hidden="true"]')
        card.hover()
        expect(preview).to_be_visible()
        card.get_by_role("button", name="Move P 00").click()
        expect(card.get_by_role("menu")).to_be_visible()
        expect(preview).to_be_hidden()
        page.keyboard.press("Escape")
        expect(card.get_by_role("menu")).to_be_hidden()
        expect(preview).to_be_visible()
