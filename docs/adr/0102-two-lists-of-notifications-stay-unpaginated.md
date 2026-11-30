# 0102. Two lists of notifications stay unpaginated, each held by a ceiling

- Status: accepted
- Date: 2026-11-30
- Completes: [0004](0004-versioned-rest-api.md) (cursor pagination) and
  [0043](0043-notifications-through-apprise.md) (channels)

## Context

ADR 0004 gives the lists of the API cursor pagination, up to 200 items per page. Two lists
of `/api/v1` are the exception, with `pagination_class = None` in
`housecairn/notifications/api.py`:

- `GET /api/v1/me/notification-channels/`, the notification channels of the caller;
- `GET /api/v1/me/push-devices/`, the Web Push devices of the caller.

Both are lists of the caller's own objects (a person, not a home), and the server bounds
each of them when one is added, under a lock on the person's row, so that two requests at
once cannot go over:

| List | Ceiling | Where it is enforced |
| ---- | ------- | -------------------- |
| Channels | `MAX_CHANNELS` = 10 per person | `notifications.services.add_channel` |
| Push devices | `MAX_DEVICES` = 5 per person | `notifications.devices.subscribe` |

A request over the ceiling is refused with a `400` and a translated message ("At most 10
channels.", "At most 5 devices."). Renewing a subscription that is already known does not
count as a new device. Neither list can therefore grow with the data of a home or the age of
an instance, the two things pagination is for.

## Decision

**The two lists stay unpaginated, and answer a plain JSON array**, in `/api/v1`. The
exception rests on the ceilings above and on the contract of v1 (ADR 0096): wrapping the
array in a cursor page (`next`, `previous`, `results`) changes the shape of a response that
clients already read, which oasdiff counts as a break of v1.

No change to the code was needed: both ceilings were already enforced on creation, not on
reading. `tests/test_notifications_lists_unpaginated.py` fixes the exception: the two lists
are plain arrays, they hold exactly the ceiling at most, and the next addition is a `400`.

## When the exception ends

Whichever comes first:

- **`/api/v2/` is published**: its lists are paginated like all the others, and v1 keeps
  its shape for its deprecation period (ADR 0096).
- **A ceiling is raised above 50 items per person.** The size of a response is then no
  longer negligible next to a page (up to 200), and the list is paginated by a change of
  version rather than by a change of the ceiling alone.

## Consequences

- A client may read these two lists in one request and needs no cursor loop; it must still
  accept a list that is shorter than the ceiling, and ignore what it does not know.
- Lowering a ceiling does not remove what exists: a person who has more than the new
  ceiling keeps their items and adds none until they are under it.
- A new list in the API is paginated. Another exception needs its own ADR, with the ceiling
  that holds it.
