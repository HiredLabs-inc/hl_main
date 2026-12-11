# BUG-050: Abandoned signups show up as participants with only an email

- **Status:** Triaged · draft 1, 2026-12-11
- **Severity:** Medium
- **Area:** userprofile (onboarding, staff People list)
- **Reported:** 2026-12-11, on prod. A user who had only verified their email appeared on the staff side as a person with no name or documents.
- **Updated:** 2026-12-11
- **Related:** PR #75 (this doc); target release: the next regular release (not a hotfix)

## Problem

Someone who verifies their email, sets a password, and then leaves the onboarding form shows up in the staff People list as a signed-up person. They have only an email address and a "Veteran unverified" badge. They never gave a name, finished the onboarding form or uploaded documents.

## Cause

1. `signup_complete_view` (`userprofile/signup.py`) creates the verified `User` and redirects to `user_home`, which sends the user to `onboarding_view`.
2. `onboarding_view` (`userprofile/views.py`) runs `Profile.objects.get_or_create(user=user)` on every request, including a GET. Just opening the form saves a `Profile` with model defaults: phone and address "None Entered", empty city and state, and `is_veteran=True`.
3. `people_view` (`userprofile/people.py`) lists every non-staff user with `profile__isnull=False`. Because `is_veteran` defaults to True, `people/veteran_badge.html` shows "Veteran unverified".

The onboarding POST is validated properly. Names, city, state, status and at least one service are required, plus the veteran fields and DD214 for veterans. A `cold_apply.Participant` and the Intake enrollment are created only in `Profile.handle_onboard_complete`, after a valid POST. So an affected person has a `User`, a verified `EmailAddress` and an empty `Profile(is_onboarded=False)`, with no `Participant` and no `Enrollment`.

Related gaps found while tracing this:

- `profile_view` also runs `get_or_create`, and passes the `(obj, created)` tuple to the template instead of the profile.
- `profile_update_view` is only `@login_required`. A user who hasn't finished onboarding can save profile fields without going through onboarding. If they have no Profile at all, the view returns a 500.

## Confirming on prod

To be run by a human with prod access (read-only) before the fix. It confirms the cause and lists everyone affected:

```python
from userprofile.models import Profile
from cold_apply.models import Participant
from pipeline.models import Enrollment
for p in Profile.objects.filter(is_onboarded=False).select_related("user"):
    u = p.user
    print(u.pk, u.email, u.date_joined, repr(u.first_name), p.city, p.service_doc,
          Participant.objects.filter(user=u).exists(),
          Enrollment.objects.filter(person=u).exists())
```

If the reported user has `is_onboarded=True`, a `Participant` or an `Enrollment`, the cause is somewhere else and this fix needs to be revisited.

## Fix

1. **`onboarding_view`**: don't save on GET.
   - Use the user's existing Profile if there is one, otherwise an unsaved `Profile(user=user)`.
   - Redirect users who have already onboarded to `welcome`.
   - On a valid POST, run `form.save()` and `profile.handle_onboard_complete()` inside one `transaction.atomic()`. Then a failure in `start_intake` can't leave a half-made Profile or Participant.
   - `ProfileForm` already works with an unsaved instance: it only reads `instance.user` and `instance.is_onboarded`.
2. **`profile_view` and `profile_update_view`**: redirect users who haven't onboarded (`guards.is_participant`) to `userprofile:onboarding_view`. Drop the `get_or_create`, and pass the profile instead of the tuple.
3. **`people_view`**: filter on `Q(profile__is_onboarded=True) | Q(enrollments__isnull=False)`. This hides Profiles that already exist but are empty. Those people are still on Stuck signups: `reminders.unfinished_users()` already includes `profile__is_onboarded=False`, and so does the purge command.
4. **Existing prod rows**: no data migration. These are real, verified users who may come back and finish. Onboarding reuses and fills in their empty Profile, and step 3 hides them from People. Staff can remind or delete them from Stuck signups.

## Tests

In `userprofile/tests/test_onboarding.py` and `test_people.py`:

- A verified user who opens onboarding (GET) has no `Profile` row afterwards.
- An invalid POST (e.g. no names) saves no `Profile`, `Participant` or `Enrollment`.
- A valid POST onboards the Profile and creates the Participant (the existing test).
- A veteran POST without `service_doc` shows a form error and saves nothing.
- An onboarded user who opens onboarding is redirected to `welcome`.
- A user who hasn't onboarded is redirected from `profile_view` and `profile_update_view` to onboarding, and nothing is saved.
- `people_view` leaves out a user with an unfinished Profile and no enrollments. It still lists onboarded users, and users with enrollments but no Profile.

## Verification

- `ruff format` and `ruff check` on the changed files.
- The userprofile tests, then the full suite, in the project's Docker setup.
- By hand in local dev:
  1. Sign up, follow the link, set a password, open onboarding and leave. The user isn't on `/staff/people/` but is on `/staff/stuck-signups/`.
  2. Finish onboarding. The user now appears on `/staff/people/`.

## Changelog

- 2026-12-11 — Created (draft 1).
- 2026-12-11 — Moved to `bugfixes/open/` with hl_vae's header (DES-014). Still a draft.
