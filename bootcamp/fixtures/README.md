# Boot camp test data

`bootcamp_test_data.json` holds test applicants, community partners and one
session, for walking the boot camp process by hand on dev or stage
(docs/designs/planned/bootcamp-automation.md §3.10):

    python manage.py loaddata bootcamp_test_data

**Never load it in prod.** Loading it twice is safe: the ids are fixed (900001
and up). Every test user's password is `bootcamp-test`. Their emails are plus
addresses on info@hiredlabs.org, so stage emails land in the shared inbox.
