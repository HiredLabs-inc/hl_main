# Boot camp test data

`bootcamp_test_data.json` holds test applicants, community partners and one
session, for walking the boot camp process by hand on dev or stage
(docs/designs/planned/bootcamp-automation.md §3.10):

    python manage.py loaddata bootcamp_test_data

**Never load it in prod.** Loading it twice is safe: the ids are fixed (900001
and up). Every test user's password is `bootcamp-test`. Their emails are plus
addresses on info@hiredlabs.org, so stage emails land in the shared inbox.

It also holds form requests for the test session: two commitment forms waiting
for answers, two submitted (one flagged for staff to check), and an unsent
pre-course survey. They refer to the seeded forms by kind and title, so rename
a seeded form in admin and this fixture stops loading. The saved answers have
no question ids, because question ids differ between databases.
